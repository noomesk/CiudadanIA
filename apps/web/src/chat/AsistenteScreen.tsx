import { useCallback, useEffect, useRef, useState, type ChangeEvent, type ReactNode } from "react";
import taxonomia from "../mocks/taxonomia-guiada.json";
import type { FuenteOficial, Foto, RouteCard, SeccionRuta, Via } from "../api/protocol";
import { Icon, type IconName } from "../components/Icon";
import type { OrbState } from "../components/Orb";
import { PulseOrb } from "../components/PulseOrb";
import { useDictation, useReadAloud } from "../hooks/useSpeech";
import type { OrientationState } from "../hooks/useOrientation";
import { DEMO_EXAMPLES } from "../mocks/mockStream";
import { prepararFoto } from "../lib/foto";
import { responderLocal, resumen } from "./intenciones";
import { abrirMapa, pideMapa } from "./mapa";
import { FuentesCitadas, UrgenciaBanner, isEmergencia } from "./ruta";
import { PIDE_FUENTES } from "./useHilo";
import { AccesosRuta, MiniTarjeta } from "./TarjetasChat";
import type { Hilo } from "./useHilo";

type Sub = { id: string; nombre: string; ejemplos: string };
const RAMAS = (taxonomia as { ramas: { id: string; submaterias: Sub[] }[] }).ramas;

/** `seccion` y `tarjeta`: la respuesta trae una tarjeta pequeña de esa parte de la ruta. `lineas`: aviso para llamar. */
type Msg = { id: number; who: "asistente" | "tu" | "nota"; node: ReactNode; speak?: string; seccion?: SeccionRuta; tarjeta?: RouteCard; lineas?: RouteCard; fuentes?: FuenteOficial[] };
type Phase = "contar" | "pensando" | "pregunta" | "confirmar" | "no-es" | "listo" | "error";

const MUNICIPIO_Q = "¿En qué municipio vive?";
const THINKING = ["Entendiendo tu caso…", "Buscando la puerta correcta…", "Revisando la norma…"];
const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

/** Sugerencias rápidas para preguntas de opción ("¿X o Y?"). Migrado de la antigua ClarifyScreen. */
function options(q: string): string[] {
  const m = q.match(/¿(.+)\?/);
  if (!m) return [];
  const parts = m[1].split(/,\s*|\s+o\s+/i).map((s) => s.trim()).filter(Boolean);
  return parts.length >= 2 && parts.length <= 4 ? parts.map((p) => p.charAt(0).toUpperCase() + p.slice(1)) : [];
}

/** Hasta 3 situaciones parecidas (misma rama de la taxonomía) para el "No es eso". */
function parecidas(card: RouteCard): Sub[] {
  const rama = RAMAS.find((r) => r.id === card.submateria_id.slice(0, 3));
  return (rama?.submaterias ?? []).filter((s) => s.id !== card.submateria_id).slice(0, 3);
}

type Props = {
  state: OrientationState;
  run: (relato: string, answers?: string[], opts?: { via?: Via; foto?: Foto | null }) => Promise<void>;
  reset: () => void;
  initialRelato?: string;
  startWithVoice?: boolean;
  onListo: () => void;
  onClose: () => void;
  onTemas: () => void;
  a11y: boolean;
  onToggleA11y: () => void;
  /** La conversación va por voz: las otras pantallas siguen hablando y escuchando. */
  onModoVoz?: (voz: boolean) => void;
  /** Un problema nuevo contado desde "Tu situación" o "Tus puertas" (POST /v1/explicar con nuevo_caso). */
  nuevoRelato?: { id: number; texto: string; via: Via } | null;
  /** La conversación va por voz (también si empezó en otra pantalla). */
  modoVoz?: boolean;
  /** La tarjeta con la sede de la ubicación elegida. */
  card?: RouteCard | null;
  /** El hilo de preguntas sobre la ruta, compartido con "Tu situación" y "Tus puertas". */
  hilo?: Hilo;
  /** Hasta dónde llegó la persona en esta ruta (para el botón de volver). */
  visto?: "situacion" | "puertas" | null;
  /** El chat está a la vista (no en "Tu situación" ni en "Tus puertas"). */
  activo?: boolean;
  onIr?: (dest: "situacion" | "puertas") => void;
  onIrSeccion?: (s: SeccionRuta) => void;
  onUbicacion?: () => void;
};

/** Accesos rápidos: qué se pregunta para armar la respuesta con la tarjeta (sin IA). */
const PREGUNTA_ACCESO: Record<SeccionRuta, string> = {
  puertas: "¿Qué es mi primera puerta?", sede: "¿Dónde queda?", checklist: "¿Qué tengo que llevar?",
  conciliacion: "¿Hay que conciliar antes?", explicacion: "",
};
const RAPIDAS_LISTO = ["Explícamelo más fácil", "¿Qué hago primero?"];
// Comandos de voz con la ruta lista.
const A_OPCIONES = /\b(ver|muestrame|mostrar|ir a|vamos a|volver a|abrir)\s+(mis\s+|las\s+)?(opciones|puertas)\b/;
const A_SITUACION = /\b(ver|muestrame|ir a|vamos a|volver a)\s+(mi|la)\s+situacion\b/;
const OTRO_PROBLEMA = /\b(contar|tengo|es)\s+otro\s+(problema|caso)\b/;

/** Momentos en que la app espera que la persona hable: al terminar de hablar, se vuelve a abrir el micrófono. */
// Al entrar el micrófono no se enciende solo: la persona elige escribir o tocar el micrófono.
const SALUDO = "Hola. Escribe o da clic en el micrófono para empezar. Cuéntame qué te pasó, con tus palabras: no necesitas saber de leyes.";
const ESPERA_RESPUESTA: Phase[] = ["contar", "pregunta", "confirmar", "no-es", "error"];

export function AsistenteScreen({ state, run, reset, initialRelato, startWithVoice, onListo, onClose, onTemas, a11y, onToggleA11y, onModoVoz, nuevoRelato,
  modoVoz, card: cardVista, hilo, visto, activo = true, onIr, onIrSeccion, onUbicacion }: Props) {
  const greeting: Msg = { id: 0, who: "asistente", node: SALUDO, speak: SALUDO };
  const [msgs, setMsgs] = useState<Msg[]>([greeting]);
  const [phase, setPhase] = useState<Phase>("contar");
  const [chips, setChips] = useState<{ label: string; primary?: boolean; onClick: () => void }[]>([]);
  const [mode, setMode] = useState<"voz" | "texto">("voz");
  const [cc, setCc] = useState(true);
  const [draft, setDraft] = useState("");
  const [menu, setMenu] = useState(false);
  const [info, setInfo] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [foto, setFoto] = useState(false);
  const fotoUrls = useRef<string[]>([]);
  const galeriaRef = useRef<HTMLInputElement>(null);
  const camaraRef = useRef<HTMLInputElement>(null);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [thinkStep, setThinkStep] = useState(0);
  const relatoRef = useRef("");
  // Cómo llegó el último mensaje: si fue dictado, el backend responde más corto, para escucharse.
  const viaRef = useRef<Via>("texto");
  const takeVia = () => { const v = viaRef.current; viaRef.current = "texto"; return v; };
  const idRef = useRef(1);
  const lastPhase = useRef<OrientationState["phase"]>("idle");
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const [leyendoFoto, setLeyendoFoto] = useState(false);
  // Al terminar de hablar: si la app espera una respuesta, se vuelve a escuchar; si la ruta quedó lista, se avanza.
  const phaseRef = useRef<Phase>("contar");
  const avanzarRef = useRef(false);
  const alTerminarDeHablar = useRef<() => void>(() => {});
  const voice = useReadAloud(() => alTerminarDeHablar.current());
  const aviso = useReadAloud(); // frases de espera: al terminar no se abre el micrófono

  const autoSpeakRef = useRef(autoSpeak);
  autoSpeakRef.current = autoSpeak;
  useEffect(() => { onModoVoz?.(autoSpeak); }, [autoSpeak, onModoVoz]);
  // Si la persona empezó a hablar en "Tu situación" o "Tus puertas", al volver el chat también habla.
  useEffect(() => { if (modoVoz) setAutoSpeak(true); }, [modoVoz]);
  const hablaRef = useRef(state.habla);
  hablaRef.current = state.habla;
  const speakOut = voice.speak;
  const say = useCallback((who: Msg["who"], node: ReactNode, speak?: string) => {
    setMsgs((m) => [...m, { id: idRef.current++, who, node, speak }]);
    if (who === "asistente" && speak && autoSpeakRef.current) void speakOut(speak, hablaRef.current);
  }, [speakOut]);

  // ---- Enviar el relato y responder a lo que devuelve la orientación ----
  const send = useCallback((text: string) => {
    const t = text.trim();
    if (t.length < 3) return;
    relatoRef.current = t;
    say("tu", t);
    setChips([]);
    setPhase("pensando");
    void run(t, [], { via: takeVia() });
  }, [run, say]);

  const answer = useCallback((opt: string) => {
    say("tu", opt);
    setChips([]);
    setPhase("pensando");
    void run(relatoRef.current, [opt], { via: takeVia() });
  }, [run, say]);

  const confirmYes = useCallback(() => {
    say("tu", "Sí, es eso");
    if (state.card?.certeza === "baja") say("nota", "No estoy del todo seguro de la ruta: también te diré a quién preguntarle gratis.");
    const t = autoSpeakRef.current
      ? "Listo. Ya sé a dónde puedes ir. Te muestro tu situación, y si algo no lo entiendes, me preguntas."
      : "Listo. Ya sé a dónde puedes ir. Te preparé los pasos y una lista de lo que necesitas llevar.";
    avanzarRef.current = autoSpeakRef.current; // en voz, al terminar de decirlo se pasa a "Tu situación"
    say("asistente", t, t);
    setPhase("listo");
  }, [say, state.card]);

  const startAgain = useCallback((msg = "Claro. Cuéntamelo otra vez, con otras palabras.") => {
    say("asistente", msg, msg);
    setChips([]);
    setPhase("contar");
    reset();
  }, [reset, say]);

  const confirmNo = useCallback(() => {
    say("tu", "No es eso");
    const card = state.card;
    const subs = card ? parecidas(card) : [];
    const t = subs.length ? "¿Es alguna de estas?" : "Entiendo. ¿Lo cuentas de nuevo o prefieres elegir el tema?";
    say("asistente", t, t);
    setPhase("no-es");
    setChips([
      ...subs.map((s) => ({ label: s.nombre, onClick: () => send(s.ejemplos.split(";")[0].trim()) })),
      { label: "Lo cuento de nuevo", onClick: () => startAgain() },
      { label: "Elegir el tema yo", onClick: onTemas },
    ]);
  }, [onTemas, say, send, startAgain, state.card]);

  // Transiciones de la orientación → mensajes del asistente.
  useEffect(() => {
    if (state.phase === lastPhase.current) return;
    lastPhase.current = state.phase;
    if (state.phase === "clarifying") {
      const qs = state.questions.filter((q) => q !== MUNICIPIO_Q); // la ubicación nunca se pide antes de responder
      if (!qs.length) { void run(relatoRef.current, ["No sé"]); return; }
      const q = qs[0];
      say("asistente", <>Una pregunta más: <strong className="font-medium">{q}</strong></>, `Una pregunta más: ${q}`);
      setPhase("pregunta");
      setChips([...options(q), "No sé"].map((o, i) => ({ label: o, primary: i === 0, onClick: () => answer(o) })));
    } else if (state.phase === "result" && state.card) {
      const card = state.card;
      if (isEmergencia(card)) {
        const lineas = card.emergencia?.lineas.map((l) => l.numero).join(" o al ") ?? "";
        const t = autoSpeakRef.current && lineas
          ? `Gracias por contarlo. Si estás en peligro ahora, llama ya al ${lineas}. Te muestro a dónde ir para que te protejan.`
          : "Gracias por contarlo. Te muestro a dónde ir para que te protejan.";
        avanzarRef.current = autoSpeakRef.current;
        say("asistente", t, t);
        setPhase("listo");
      } else if (card.submateria_id === "FUERA_DE_ALCANCE") {
        // No es un tema de justicia que se oriente aquí (§7.1): sin "¿Es eso?", directo a quién preguntar gratis.
        const t = "No encontré una ruta clara para lo que me cuentas. Te muestro dónde te pueden orientar gratis, o cuéntamelo con otras palabras.";
        say("asistente", t, t);
        setPhase("listo");
      } else {
        // Tema de violencia sin peligro claro: el aviso para llamar está arriba; en voz, también se dice.
        const numeros = card.emergencia?.lineas.map((l) => l.numero) ?? [];
        const aviso = numeros.length ? `Si estás en peligro ahora, puedes llamar ya al ${numeros.join(" o al ")}. ` : "";
        const sub = card.submateria.toLowerCase();
        if (card.tipo === "mas_cercano") {
          say("asistente", <>Lo más parecido que encontré es <strong className="font-medium">{sub}</strong>. ¿Es eso?</>,
            `${aviso}Lo más parecido que encontré es ${sub}. ¿Es eso?`);
        } else {
          say("asistente", <>Entiendo: tu caso es sobre <strong className="font-medium">{sub}</strong>. ¿Es eso?</>,
            `${aviso}Entiendo: tu caso es sobre ${sub}. ¿Es eso?`);
        }
        setPhase("confirmar");
      }
    } else if (state.phase === "error") {
      const t = state.error?.message ?? "Algo salió mal.";
      say("asistente", t, t);
      setPhase("error");
      // rate_limited: el servidor pide esperar un minuto (§8.2); no se ofrece reintentar enseguida.
      const esperar = state.error?.code === "rate_limited";
      setChips([
        ...(esperar ? [] : [{ label: "Intentar de nuevo", primary: true, onClick: () => { setPhase("pensando"); setChips([]); void run(relatoRef.current); } }]),
        { label: "Elegir el tema yo", primary: esperar, onClick: onTemas },
      ]);
    }
  }, [state.phase, state.card, state.questions, state.error, answer, onTemas, run, say]);

  useEffect(() => {
    if (phase === "confirmar") setChips([{ label: "Sí, es eso", primary: true, onClick: confirmYes }, { label: "No es eso", onClick: confirmNo }]);
    if (phase === "listo") setChips(chipsListo());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  // ---- Con la ruta lista: seguir conversando aquí mismo (useHilo) ----
  const otroProblema = () => { setMsgs([greeting]); startAgain("Cuéntame el otro problema."); };
  const chipsListo = () => [
    ...RAPIDAS_LISTO.map((label) => ({ label, onClick: () => void preguntarRef.current(label, "texto") })),
    { label: "↺ Contar otro problema", onClick: otroProblema },
  ];
  const nuevoPendiente = useRef<{ texto: string; via: Via } | null>(null);
  const lanzarNuevo = () => {
    const p = nuevoPendiente.current;
    if (!p) return;
    nuevoPendiente.current = null;
    viaRef.current = p.via;
    say("nota", "Otro problema: lo reviso como un caso nuevo.");
    send(p.texto);
  };
  const preguntarRef = useRef<(t: string, via: Via) => Promise<void>>(async () => {});
  preguntarRef.current = async (t, via) => {
    if (!hilo) return;
    if (via !== "texto") {
      const n = norm(t).replace(/[¿?¡!.,]/g, "");
      if (A_OPCIONES.test(n)) return onIr?.("puertas");
      if (A_SITUACION.test(n)) return onIr?.("situacion");
      if (OTRO_PROBLEMA.test(n)) return otroProblema();
    }
    avanzarRef.current = false;
    const c = cardVista ?? state.card;
    if (c && pideMapa(t)) { // se abre aquí mismo, antes de esperar nada: así cuenta como el toque de la persona
      const m = abrirMapa(c);
      hilo.anotar(t, m.texto, "chat", "sede");
      if (m.estado === "sin_sede") onUbicacion?.();
      if (autoSpeakRef.current) void speakOut(m.texto, hablaRef.current);
      return;
    }
    setChips([]);
    // Buscar en leyes y sentencias tarda unos segundos: en voz se avisa (sin abrir el micrófono al terminar).
    if (autoSpeakRef.current && PIDE_FUENTES.test(t)) void aviso.speak("Déjame buscarlo en fuentes oficiales.", hablaRef.current);
    const r = await hilo.preguntar(t, via, "chat");
    setChips(chipsListo());
    if (!r) return;
    nuevoPendiente.current = r.nuevoCaso ? { texto: t, via } : null;
    if (autoSpeakRef.current) void speakOut(r.texto, hablaRef.current); // al terminar: caso nuevo o volver a escuchar
    else if (r.nuevoCaso) setTimeout(lanzarNuevo, 1500);
  };

  // Lo que se pregunta en cualquier pantalla queda en esta conversación, con su tarjeta si la tiene.
  const turnosVistos = useRef(new Set<number>());
  const ultimoDonde = useRef<string>("chat");
  useEffect(() => {
    if (!hilo) return;
    const nuevos = hilo.turnos.filter((t) => !turnosVistos.current.has(t.id));
    if (!nuevos.length) return;
    const add: Msg[] = [];
    for (const t of nuevos) {
      turnosVistos.current.add(t.id);
      if (t.who === "tu" && t.donde !== ultimoDonde.current) {
        if (t.donde !== "chat") add.push({ id: idRef.current++, who: "nota", node: `Preguntaste en ${t.donde === "puertas" ? "Tus puertas" : "Tu situación"}:` });
        ultimoDonde.current = t.donde;
      }
      add.push({ id: idRef.current++, who: t.who, node: t.texto, seccion: t.seccion, tarjeta: state.card ?? undefined, lineas: t.lineas, fuentes: t.fuentes });
    }
    setMsgs((m) => [...m, ...add]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hilo?.turnos]);

  // Un acceso rápido ("Qué llevar", "Dónde queda"…): respuesta corta con los datos de la tarjeta y su tarjeta.
  const abrirAcceso = (seccion: SeccionRuta) => {
    const c = cardVista ?? state.card;
    if (!c) return;
    const texto = seccion === "explicacion" ? resumen({ card: c, explicacion: state.text }) : responderLocal(PREGUNTA_ACCESO[seccion], { card: c, explicacion: state.text }).texto;
    setMsgs((m) => [...m, { id: idRef.current++, who: "asistente", node: texto, seccion, tarjeta: c }]);
    if (autoSpeakRef.current) { avanzarRef.current = false; void speakOut(texto, hablaRef.current); }
  };

  // Al volver de "Tu situación" o "Tus puertas", el asistente retoma la conversación (y escucha si va por voz).
  const estabaActivo = useRef(activo);
  useEffect(() => {
    if (activo && !estabaActivo.current && phaseRef.current === "listo" && visto) {
      const t = "Aquí sigo con tu caso. ¿Qué quieres que te explique? También puedes tocar una de las tarjetas.";
      say("asistente", t, t);
      setChips(chipsListo());
    }
    if (!activo && estabaActivo.current) { mic.stop(); voice.cancel(); } // oculto: ni escucha ni habla
    estabaActivo.current = activo;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activo]);

  phaseRef.current = phase;
  alTerminarDeHablar.current = () => {
    if (nuevoPendiente.current) return lanzarNuevo();
    if (avanzarRef.current) { avanzarRef.current = false; onListo(); return; }
    const espera = ESPERA_RESPUESTA.includes(phaseRef.current) || (phaseRef.current === "listo" && Boolean(hilo));
    if (autoSpeakRef.current && espera && !mic.listening) mic.start();
  };

  // Pasos de "pensando" (migrado de la antigua pantalla de espera).
  useEffect(() => {
    if (phase !== "pensando") return;
    setThinkStep(0);
    const t = setInterval(() => setThinkStep((s) => Math.min(s + 1, THINKING.length - 1)), 600);
    return () => clearInterval(t);
  }, [phase]);

  // ---- Voz: lo que se dicta se interpreta según el momento de la conversación ----
  const onVoice = useRef<(t: string, fromVoice?: boolean) => void>(() => {});
  onVoice.current = (t: string, fromVoice = true) => {
    if (fromVoice) setAutoSpeak(true); // si la persona habla, el asistente le responde en voz alta
    viaRef.current = fromVoice ? "voz_tiempo_real" : "texto";
    const n = norm(t);
    if (phase === "contar" || phase === "error") return send(t);
    if (phase === "pregunta") {
      const hit = chips.find((c) => n.includes(norm(c.label)) || norm(c.label).includes(n));
      return hit ? hit.onClick() : answer(t);
    }
    if (phase === "confirmar") {
      if (/^(si|eso|correcto|exacto|claro)\b/.test(n)) return confirmYes();
      if (/^no\b/.test(n)) return confirmNo();
    }
    if (phase === "no-es") {
      const hit = chips.find((c) => n.includes(norm(c.label)));
      if (hit) return hit.onClick();
      return send(t);
    }
    if (phase === "listo") return void preguntarRef.current(t, fromVoice ? "voz_tiempo_real" : "texto");
  };
  const onFinal = useCallback((t: string) => onVoice.current(t), []);
  const mic = useDictation(onFinal);

  // Arranque: con relato escrito en la landing, o con el saludo (el micrófono solo se activa con un clic).
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    if (!mic.supported) setMode("texto");
    if (initialRelato) send(initialRelato);
    else if (startWithVoice) void speakOut(SALUDO, hablaRef.current); // si entró por voz, se lo dice; el micrófono espera el clic
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Un problema nuevo contado en "Tu situación" o "Tus puertas": se cuenta aquí como un relato más.
  const ultimoNuevo = useRef<number | null>(null);
  useEffect(() => {
    if (!nuevoRelato || ultimoNuevo.current === nuevoRelato.id) return;
    ultimoNuevo.current = nuevoRelato.id;
    viaRef.current = nuevoRelato.via;
    if (nuevoRelato.via !== "texto") setAutoSpeak(true);
    say("nota", "Otro problema: lo reviso como un caso nuevo.");
    send(nuevoRelato.texto);
  }, [nuevoRelato, say, send]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [msgs, chips, mic.interim, phase]);

  
  const buscando = Boolean(hilo?.pensando) && activo;
  const orbState: OrbState = mic.listening ? "listening" : phase === "pensando" || buscando ? "thinking" : voice.speaking ? "speaking" : "idle";
  const card = state.card;
  const toggleMic = () => {
    if (mic.listening) return mic.stop();
    avanzarRef.current = false;
    voice.cancel();
    setMode("voz");
    mic.start();
  };
  // "Detener": se calla y deja de esperar la respuesta; no vuelve a escuchar sola (la persona decide qué sigue).
  const ocupado = voice.speaking || aviso.speaking || buscando;
  const detener = () => {
    voice.cancel();
    aviso.cancel();
    hilo?.cancelar();
    avanzarRef.current = false;
    nuevoPendiente.current = null;
    if (phase === "listo") setChips(chipsListo());
  };
  const submitDraft = () => {
    if (!draft.trim()) return;
    const t = draft;
    setDraft("");
    onVoice.current(t, false);
  };
  // La foto se envía a la API para leer qué documento es (contrato §4.4) y se descarta; aquí se muestra con una URL local.
  const onFoto = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    setFoto(false);
    if (!file || !file.type.startsWith("image/") || phase === "pensando") return;
    const url = URL.createObjectURL(file);
    fotoUrls.current.push(url);
    setMsgs((m) => [...m, { id: idRef.current++, who: "tu", node: <img src={url} alt="Foto que adjuntaste" onLoad={() => listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" })} className="mt-1 max-h-60 rounded-xl object-cover" /> }]);
    setLeyendoFoto(true);
    let lista: Foto;
    try {
      lista = await prepararFoto(file);
    } catch (err) {
      setLeyendoFoto(false);
      const t = (err as Error).message || "No pude abrir esa foto. Prueba con otra.";
      say("asistente", t, t);
      return;
    }
    setLeyendoFoto(false);
    // Si ya contó algo, la foto acompaña ese relato; si no, se pregunta por el documento.
    const relato = relatoRef.current || "Me llegó este documento. ¿Qué hago?";
    relatoRef.current = relato;
    setChips([]);
    setPhase("pensando");
    void run(relato, [], { via: takeVia(), foto: lista });
  };
  useEffect(() => () => fotoUrls.current.forEach((u) => URL.revokeObjectURL(u)), []);

  const doReset = () => {
    setConfirmReset(false);
    voice.cancel();
    mic.stop();
    reset();
    fotoUrls.current.forEach((u) => URL.revokeObjectURL(u));
    fotoUrls.current = [];
    setMsgs([greeting]);
    setChips([]);
    setPhase("contar");
    lastPhase.current = "idle";
  };

  return (
    <div className="on-dark relative flex h-dvh flex-col bg-night text-white">
      {/* Barra superior: inicio · información · subtítulos */}
      <div className="mx-auto flex w-full max-w-[900px] items-center gap-2 px-4 pt-3 sm:px-8">
        <button onClick={onClose} className="group flex min-h-11 items-center gap-2 text-sm font-medium">
          <Icon name="back" className="size-4 transition-transform group-hover:-translate-x-1" strokeWidth={1.8} />
          <span className="font-semibold uppercase tracking-[0.32em]">Entiapp</span><span className="inline-block size-1.5 rounded-full bg-lime" />
        </button>
        <div className="ml-auto flex items-center gap-1.5">
          <TopIcon label="Información" icon="info" onClick={() => setInfo(true)} />
          <button onClick={() => setCc((v) => !v)} aria-pressed={cc} title="Subtítulos"
            className={`grid h-9 min-w-11 place-items-center rounded-lg px-2 text-xs font-semibold ${cc ? "bg-white text-night" : "border border-white/25 text-white/80"}`}>CC</button>
        </div>
      </div>

      {/* Aviso para llamar: en emergencias y también en temas de violencia sin peligro claro (contrato §7.6). */}
      {card && card.emergencia?.lineas.length ? <div className="mx-auto w-full max-w-[900px] px-4 pt-3 sm:px-8"><UrgenciaBanner card={card} compact /></div> : null}

      {/* Esfera + conversación */}
      <div ref={listRef} className="chat-scroll w-full flex-1 overflow-y-auto" aria-live="polite">
        <div className="mx-auto flex w-full max-w-[680px] flex-col px-4 pb-4 sm:px-6">
        <div className={`transition-all duration-500 ${msgs.length > 1 ? "pt-4" : "pt-10 sm:pt-16"}`}>
          <PulseOrb state={orbState} size={msgs.length > 1 ? "sm" : "lg"} />
          <p className="mt-4 text-center text-xs font-medium uppercase tracking-[0.2em] text-white/60">
            {mic.listening ? "Escuchando" : buscando ? (hilo?.buscandoFuentes ? "Buscando en fuentes oficiales" : "Buscando en tu ruta") : leyendoFoto ? "Preparando la foto…" : phase === "pensando" ? (state.status || THINKING[thinkStep]) : voice.speaking ? "Hablando" : mode === "texto" ? "Escríbelo como se lo contarías a alguien" : "Toca el micrófono o escribe abajo"}
          </p>
        </div>

        {cc && (
          <div className="mt-6 flex flex-col gap-2.5">
            {msgs.map((m) => {
              // La tarjeta pequeña usa la sede vigente si sigue siendo el mismo caso.
              const t = m.tarjeta && cardVista?.submateria_id === m.tarjeta.submateria_id ? cardVista : m.tarjeta;
              return (
                <div key={m.id} className="contents">
                  <Bubble who={m.who}>{m.node}{m.fuentes && <FuentesCitadas fuentes={m.fuentes} oscuro />}</Bubble>
                  {m.lineas && <div className="w-full max-w-[560px] self-center"><UrgenciaBanner card={m.lineas} compact /></div>}
                  {m.seccion && t && onIrSeccion && (
                    <div className="w-full max-w-[560px] self-center">
                      <MiniTarjeta card={t} seccion={m.seccion} onVer={onIrSeccion} onUbicacion={() => onUbicacion?.()} />
                    </div>
                  )}
                </div>
              );
            })}
            {mic.listening && mic.interim && <Bubble who="tu" live>{mic.interim}</Bubble>}
          </div>
        )}

        {phase === "listo" && card && (
          <button onClick={onListo} className="group mt-3 flex min-h-14 items-center justify-center gap-1.5 rounded-full bg-white px-4 text-[0.95rem] min-[400px]:text-base sm:gap-2 sm:px-7 font-medium text-night transition hover:bg-lime sm:self-center">
            {visto === "puertas" ? "Volver a mis opciones" : visto === "situacion" ? "Volver a mi situación" : isEmergencia(card) ? "Ver mis opciones" : "Ver mi situación y qué puedo hacer"}
            <Icon name="arrow" className="size-5 transition-transform group-hover:translate-x-1" strokeWidth={1.8} />
          </button>
        )}
        {phase === "listo" && card && hilo && <AccesosRuta card={card} onAbrir={abrirAcceso} />}

        {chips.length > 0 && (
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            {chips.map((c) => (
              <button key={c.label} onClick={c.onClick}
                className={`min-h-12 rounded-full px-5 text-[0.95rem] font-medium transition ${c.primary ? "bg-lime text-night hover:bg-lime-strong" : "border border-white/25 text-white hover:bg-white hover:text-night"}`}>
                {c.label}
              </button>
            ))}
          </div>
        )}


        {phase === "contar" && msgs.length === 1 && (
          <div className="mt-6">
            <p className="mb-2 text-center text-sm text-white/60">Prueba con un ejemplo</p>
            <div className="flex flex-wrap justify-center gap-2">
              {DEMO_EXAMPLES.map((ex) => (
                <button key={ex.key} onClick={() => send(ex.relato)} className="min-h-11 rounded-full border border-white/20 px-4 text-sm transition hover:bg-white hover:text-night">{ex.label}</button>
              ))}
            </div>
          </div>
        )}
        </div>
      </div>

      {ocupado && (
        <div className="mx-auto flex w-full max-w-[680px] justify-center gap-2 px-4 pb-2 sm:px-6">
          <button type="button" onClick={detener} className="inline-flex min-h-11 items-center gap-2 rounded-full bg-white px-5 text-sm font-medium text-night shadow transition hover:bg-lime">
            <Icon name="stop" className="size-4" strokeWidth={2} /> Detener
          </button>
          {mic.supported && (
            <button type="button" onClick={() => { detener(); toggleMic(); }} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-white/30 px-5 text-sm font-medium transition hover:bg-white hover:text-night">
              <Icon name="mic" className="size-4" strokeWidth={1.8} /> Detener y hablar yo
            </button>
          )}
        </div>
      )}

      {/* Caja de texto, siempre visible (Aa la enfoca) */}
      <form className="mx-auto w-full max-w-[680px] px-4 sm:px-6" onSubmit={(e) => { e.preventDefault(); submitDraft(); }}>
          <div className="flex items-end gap-2 rounded-[1.5rem] bg-white/10 p-2 focus-within:ring-2 focus-within:ring-lime">
            <label htmlFor="chat-input" className="sr-only">Escribe tu mensaje</label>
            <textarea id="chat-input" ref={inputRef} value={draft} onChange={(e) => setDraft(e.target.value)} onFocus={() => setMode("texto")} rows={2} maxLength={4000}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submitDraft(); } }}
              placeholder={phase === "contar" ? "Escribe aquí qué te pasó…" : phase === "listo" ? "Pregúntame lo que no te quede claro" : "Escribe tu respuesta"}
              className="chat-scroll max-h-40 min-h-12 flex-1 resize-none bg-transparent px-3 py-2 text-white outline-none placeholder:text-white/40" />
            <button type="submit" disabled={!draft.trim()} className="grid size-12 shrink-0 place-items-center rounded-full bg-lime text-night disabled:opacity-35" aria-label="Enviar">
              <Icon name="arrow" className="size-5" strokeWidth={1.8} />
            </button>
          </div>
          <p className="mt-1.5 px-2 text-center text-xs text-white/50">
            No incluyas nombres, cédulas ni teléfonos: no los necesitamos.
            {mic.supported && <> Tu voz la transcribe tu navegador (en Chrome, el servicio de Google); nosotros solo recibimos el texto. Si prefieres, escribe.</>}
          </p>
        </form>

      {/* Barra inferior: reiniciar · escribir · micrófono · foto · más (cerrar está arriba, en ← ENTIAPP) */}
      <nav aria-label="Controles del asistente" className="mx-auto flex w-full max-w-[560px] items-center justify-between px-6 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
        <BarBtn label="Empezar de nuevo" icon="refresh" onClick={() => setConfirmReset(true)} />
        <BarBtn label="Escribir" text="Aa" on={mode === "texto"} onClick={() => { setMode("texto"); inputRef.current?.focus(); }} />
        {mic.supported && (
          <button onClick={toggleMic} aria-pressed={mic.listening} aria-label={mic.listening ? "Pausar el micrófono" : ocupado ? "Interrumpir y hablar" : "Hablar"}
          className={`relative grid size-16 place-items-center rounded-full transition disabled:opacity-35 ${mic.listening ? "bg-flame text-white" : "bg-lime text-night hover:bg-lime-strong"}`}>
          {mic.listening && <span className="absolute inset-0 rounded-full bg-flame animate-pulse-ring" aria-hidden="true" />}
          <Icon name={mic.listening ? "stop" : "mic"} className="relative size-7" strokeWidth={1.8} />
        </button>
        )}
        <BarBtn label="Subir o tomar una foto" icon="camera" on={foto} onClick={() => setFoto(true)} />
        <BarBtn label="Más opciones" text="•••" on={menu} onClick={() => setMenu((v) => !v)} />
      </nav>
      <input ref={galeriaRef} type="file" accept="image/*" className="hidden" onChange={onFoto} />
      <input ref={camaraRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={onFoto} />

      {foto && (
        <Sheet onClose={() => setFoto(false)} title="Adjuntar una foto">
          <p className="mb-2 text-sm text-white/65">Por ejemplo, una carta, una citación, una orden médica o un contrato. La foto se lee para orientarte y se descarta: no la guardamos. Si puedes, tapa o recorta nombres y números de documento.</p>
          <MenuItem icon="camera" onClick={() => camaraRef.current?.click()}>Tomar foto</MenuItem>
          <MenuItem icon="image" onClick={() => galeriaRef.current?.click()}>Subir foto de la galería</MenuItem>
        </Sheet>
      )}

      {/* Menú ••• */}
      {menu && (
        <Sheet onClose={() => setMenu(false)} title="Más opciones">
          <MenuItem icon="grid" onClick={() => { setMenu(false); onTemas(); }}>No sé cómo contarlo: ver los temas</MenuItem>
          <MenuItem icon="type" onClick={onToggleA11y}>{a11y ? "Letra normal" : "Letra más grande"}</MenuItem>
          <MenuItem icon="speaker" onClick={() => setAutoSpeak((v) => !v)}>{autoSpeak ? "No leer las respuestas en voz alta" : "Leer las respuestas en voz alta"}</MenuItem>
          <MenuItem icon="close" onClick={() => { setMenu(false); onClose(); }}>Cerrar y borrar la conversación</MenuItem>
        </Sheet>
      )}

      {info && (
        <Sheet onClose={() => setInfo(false)} title="Sobre EntiApp">
          <p className="text-lg leading-snug">No es asesoría legal: <span className="serif-em">te decimos a dónde ir.</span></p>
          <p className="mt-3 text-white/70">Datos: LegalApp (MinJusticia), directorio de puertas y taxonomía del equipo de Derecho. La IA solo entiende tu relato; las puertas las deciden reglas y tablas verificadas. No guardamos tu relato ni tu voz.</p>
        </Sheet>
      )}

      {confirmReset && (
        <Sheet onClose={() => setConfirmReset(false)} title="¿Empezar de nuevo?">
          <p className="text-white/75">Se borra lo que contaste.</p>
          <div className="mt-5 flex flex-wrap gap-2">
            <button onClick={doReset} className="min-h-12 rounded-full bg-lime px-6 font-medium text-night">Sí, empezar de nuevo</button>
            <button onClick={() => setConfirmReset(false)} className="min-h-12 rounded-full border border-white/25 px-6">Cancelar</button>
          </div>
        </Sheet>
      )}
    </div>
  );
}

function Bubble({ who, live, children }: { who: Msg["who"]; live?: boolean; children: ReactNode }) {
  if (who === "nota") return <p className="px-1 text-center text-sm text-white/55">{children}</p>;
  const tu = who === "tu";
  return (
    <div className={`max-w-[85%] animate-fade-up rounded-[1.25rem] px-4 py-3 text-[1.02rem] leading-snug ${tu ? "self-end bg-lime text-night" : "self-center bg-white/10 text-center"} ${live ? "opacity-70" : ""}`}>
      <span className={`mb-0.5 block text-[0.68rem] font-medium uppercase tracking-[0.16em] ${tu ? "text-night/60" : "text-white/50"}`}>{tu ? "Tú" : "Asistente"}</span>
      {children}
    </div>
  );
}

function TopIcon({ label, icon, onClick }: { label: string; icon: IconName; onClick: () => void }) {
  return (
    <button onClick={onClick} aria-label={label} title={label} className="grid size-9 place-items-center rounded-lg text-white/80 hover:bg-white/10">
      <Icon name={icon} className="size-5" strokeWidth={1.6} />
    </button>
  );
}

function BarBtn({ label, icon, text, on, onClick }: { label: string; icon?: IconName; text?: string; on?: boolean; onClick: () => void }) {
  return (
    <button onClick={onClick} aria-label={label} title={label} aria-pressed={on}
      className={`grid size-12 place-items-center rounded-full text-sm font-semibold transition ${on ? "bg-white text-night" : "bg-white/10 text-white hover:bg-white/20"}`}>
      {icon ? <Icon name={icon} className="size-5" strokeWidth={1.7} /> : text}
    </button>
  );
}

function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-black/50 sm:items-center" role="dialog" aria-modal="true" aria-label={title} onClick={onClose}>
      <div className="w-full max-w-md rounded-t-[2rem] bg-night-2 p-6 text-white animate-fade-up sm:rounded-[2rem]" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-2xl tracking-tight">{title}</h2>
          <button onClick={onClose} className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Cerrar"><Icon name="close" /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

function MenuItem({ icon, onClick, children }: { icon: IconName; onClick: () => void; children: ReactNode }) {
  return (
    <button onClick={onClick} className="flex min-h-14 w-full items-center gap-3 border-t border-white/10 text-left first:border-t-0 hover:text-lime">
      <Icon name={icon} className="size-5" strokeWidth={1.6} /> {children}
    </button>
  );
}

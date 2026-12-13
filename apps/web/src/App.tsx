import { useEffect, useRef, useState } from "react";
import { USE_MOCK } from "./api/protocol";
import { Header } from "./components/Header";
import { Icon } from "./components/Icon";
import { LocationSheet } from "./components/LocationSheet";
import { Button, Card } from "./components/ui";
import { useOrientation } from "./hooks/useOrientation";
import { useOnline, usePrefs } from "./hooks/usePrefs";
import { ClarifyScreen } from "./screens/ClarifyScreen";
import { GuidedScreen } from "./screens/GuidedScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { ResultScreen } from "./screens/ResultScreen";
import { ThinkingScreen } from "./screens/ThinkingScreen";
import { demoRelato } from "./mocks/mockStream";

export default function App() {
  const prefs = usePrefs();
  const online = useOnline();
  const { state, run, reset } = useOrientation(prefs.ubicacion);
  const [guided, setGuided] = useState<false | { rama?: string }>(false);
  const [sheet, setSheet] = useState(false);
  const answersRef = useRef<string[]>([]);

  // Si la persona elige o cambia su ubicación ya viendo el resultado, se pide de nuevo la ruta
  // con esa ubicación (y las mismas respuestas) para mostrar la sede que le corresponde.
  const lastUbicacion = useRef(prefs.ubicacion);
  useEffect(() => {
    if (lastUbicacion.current === prefs.ubicacion) return;
    lastUbicacion.current = prefs.ubicacion;
    if (state.phase === "result" && prefs.ubicacion) void run(state.relato, answersRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefs.ubicacion, run]);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [state.phase, guided]);

  // Atajo para revisar y para el pitch: ?demo=arriendo | eps | alimentos | ruido | violencia | dudoso
  useEffect(() => {
    const relato = demoRelato(new URLSearchParams(window.location.search).get("demo"));
    if (relato) void run(relato);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const goHome = () => {
    reset();
    setGuided(false);
  };

  const submit = (text: string) => {
    setGuided(false);
    answersRef.current = [];
    void run(text);
  };

  let content;
  const dark = state.phase === "thinking";
  if (state.phase === "thinking") content = <ThinkingScreen relato={state.relato} />;
  else if (state.phase === "clarifying")
    content = (
      <ClarifyScreen relato={state.relato} questions={state.questions}
        onAnswer={(answers) => { answersRef.current = answers; void run(state.relato, answers); }} onPickUbicacion={() => setSheet(true)} />
    );
  else if (state.phase === "result" && state.card)
    content = (
      <ResultScreen card={state.card} text={state.text} streaming={state.streaming} relato={state.relato}
        onRestart={goHome} onEdit={goHome} ubicacion={prefs.ubicacion} onPickUbicacion={() => setSheet(true)} />
    );
  else if (state.phase === "error")
    content = (
      <div className="mx-auto max-w-[900px] px-3 pt-8 sm:px-10">
        <Card>
          <Icon name="wifiOff" className="size-10" strokeWidth={1.6} />
          <p className="mt-5 text-[clamp(2rem,5vw,3.4rem)] leading-none tracking-[-0.03em]">Algo <span className="serif-em">salió mal</span></p>
          <p className="mt-3 text-muted">{state.error?.message}</p>
          <div className="mt-6 flex flex-wrap gap-2">
            {state.error?.guided && <Button trailing="arrow" onClick={() => { reset(); setGuided({}); }}>Usar el modo guiado</Button>}
            <Button variant="secondary" icon="refresh" onClick={() => void run(state.relato)}>Intentar de nuevo</Button>
          </div>
        </Card>
      </div>
    );
  else if (guided) content = <GuidedScreen onPick={submit} onBack={() => setGuided(false)} initialRama={guided.rama} />;
  else content = <HomeScreen onSubmit={submit} onGuided={(rama) => setGuided({ rama })} />;

  return (
    <div className={`min-h-dvh transition-colors duration-500 ${dark ? "bg-night" : ""}`}>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-full focus:bg-lime focus:px-4 focus:py-2">
        Saltar al contenido
      </a>
      <Header a11y={prefs.a11y} onToggleA11y={() => prefs.setA11y(!prefs.a11y)} ubicacion={prefs.ubicacion}
        onPickUbicacion={() => setSheet(true)} onHome={goHome} dark={dark} />

      {!online && (
        <div className="bg-cream px-4 py-2 text-center text-sm font-medium text-night" role="status">
          Sin conexión: puedes usar el modo guiado y las rutas guardadas.
        </div>
      )}
      {USE_MOCK && (
        <div className="bg-night px-4 py-1 text-center text-xs tracking-wide text-lime">
          Maqueta con datos de ejemplo (VITE_USE_MOCK)
        </div>
      )}

      <main id="main">
        {content}
      </main>

      {state.phase === "idle" && (
        <footer className="mx-auto flex max-w-[1440px] flex-col gap-6 px-5 pb-32 pt-4 text-sm text-muted sm:flex-row sm:items-end sm:justify-between sm:px-10">
          <p className="max-w-sm leading-snug">
            ~ EntiApp, orientación ciudadana para saber a qué puerta tocar. Orienta: no es asesoría legal ni reemplaza a un abogado.
          </p>
          <p className="max-w-sm leading-snug sm:text-right">
            Datos: LegalApp (MinJusticia), directorio de puertas y taxonomía del equipo de Derecho.
          </p>
        </footer>
      )}

      {sheet && (
        <LocationSheet onClose={() => setSheet(false)} onPick={(u) => { prefs.setUbicacion(u); setSheet(false); }} />
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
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
  const [guided, setGuided] = useState(false);
  const [sheet, setSheet] = useState(false);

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
    void run(text);
  };

  let content;
  if (state.phase === "thinking") content = <ThinkingScreen relato={state.relato} />;
  else if (state.phase === "clarifying")
    content = (
      <ClarifyScreen relato={state.relato} questions={state.questions}
        onAnswer={(answers) => void run(state.relato, answers)} onPickUbicacion={() => setSheet(true)} />
    );
  else if (state.phase === "result" && state.card)
    content = (
      <ResultScreen card={state.card} text={state.text} streaming={state.streaming} relato={state.relato}
        onRestart={goHome} onEdit={goHome} />
    );
  else if (state.phase === "error")
    content = (
      <Card className="mt-6 text-center">
        <Icon name="wifiOff" className="mx-auto size-12 text-danger" />
        <p className="mt-3 text-xl font-bold">Algo salió mal</p>
        <p className="mt-2 text-muted">{state.error?.message}</p>
        <div className="mt-5 grid gap-2">
          {state.error?.guided && <Button icon="grid" onClick={() => { reset(); setGuided(true); }}>Usar el modo guiado</Button>}
          <Button variant="secondary" icon="refresh" onClick={() => void run(state.relato)}>Intentar de nuevo</Button>
        </div>
      </Card>
    );
  else if (guided) content = <GuidedScreen onPick={submit} onBack={() => setGuided(false)} />;
  else content = <HomeScreen onSubmit={submit} onGuided={() => setGuided(true)} />;

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-accent focus:px-3 focus:py-2">
        Saltar al contenido
      </a>
      <Header a11y={prefs.a11y} onToggleA11y={() => prefs.setA11y(!prefs.a11y)} ubicacion={prefs.ubicacion}
        onPickUbicacion={() => setSheet(true)} onHome={goHome} />

      {!online && (
        <div className="bg-warning-soft px-4 py-2 text-center text-sm font-semibold text-warning" role="status">
          Sin conexión: puedes usar el modo guiado y las rutas guardadas.
        </div>
      )}
      {USE_MOCK && (
        <div className="bg-accent-soft px-4 py-1 text-center text-xs font-semibold text-warning">
          Maqueta con datos de ejemplo (VITE_USE_MOCK)
        </div>
      )}

      <main
        id="main"
        className={state.phase === "idle" && !guided ? "mx-auto w-full max-w-[1280px] px-4 py-5 sm:px-8" : "mx-auto w-full max-w-xl px-4 py-5"}
      >
        {content}
      </main>

      {state.phase === "idle" && (
        <footer className="mx-auto max-w-xl px-4 pb-8 text-center text-xs text-muted">
          Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado.
          <br />
          Datos: LegalApp (MinJusticia), directorio de puertas y taxonomía del equipo CiudadanIA.
        </footer>
      )}

      {sheet && (
        <LocationSheet onClose={() => setSheet(false)} onPick={(u) => { prefs.setUbicacion(u); setSheet(false); }} />
      )}
    </div>
  );
}

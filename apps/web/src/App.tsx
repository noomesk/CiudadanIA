import { useEffect, useState } from "react";
import { USE_MOCK } from "./api/protocol";
import { ChatPage } from "./chat/ChatPage";
import { Header } from "./components/Header";
import { LocationSheet } from "./components/LocationSheet";
import { useOnline, usePrefs } from "./hooks/usePrefs";
import { navigate, openChat, useRoute } from "./lib/router";
import { demoRelato } from "./mocks/mockStream";
import { GuidedScreen } from "./screens/GuidedScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { TableroScreen } from "./screens/TableroScreen";

export default function App() {
  const prefs = usePrefs();
  const online = useOnline();
  const route = useRoute();
  const [sheet, setSheet] = useState(false);
  const toggleA11y = () => prefs.setA11y(!prefs.a11y);

  // Atajo para revisar y para el pitch: ?demo=arriendo | eps | alimentos | ruido | violencia | dudoso
  useEffect(() => {
    const relato = demoRelato(new URLSearchParams(window.location.search).get("demo"));
    if (relato) navigate("/chat", { relato }, true);
  }, []);

  // Modo guiado (temas) dentro de la landing: "/#temas" o "/#temas-FAM".
  const temas = route.path === "/" && route.hash.startsWith("temas") ? { rama: route.hash.split("-")[1] } : null;
  useEffect(() => { window.scrollTo({ top: 0 }); }, [route.path, temas?.rama, Boolean(temas)]);

  const offline = !online && (
    <div className="bg-cream px-4 py-2 text-center text-sm font-medium text-night" role="status">
      Sin conexión: puedes usar el modo guiado y las rutas guardadas.
    </div>
  );

  if (route.path === "/chat") {
    return (
      <div className="min-h-dvh">
        {offline}
        <ChatPage hash={route.hash} entry={route.state} ubicacion={prefs.ubicacion} setUbicacion={prefs.setUbicacion}
          a11y={prefs.a11y} onToggleA11y={toggleA11y} />
      </div>
    );
  }

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-full focus:bg-lime focus:px-4 focus:py-2">
        Saltar al contenido
      </a>
      <Header a11y={prefs.a11y} onToggleA11y={toggleA11y} ubicacion={prefs.ubicacion}
        onPickUbicacion={() => setSheet(true)} onHome={() => navigate("/")} />

      {offline}
      {USE_MOCK && (
        <div className="bg-night px-4 py-1 text-center text-xs tracking-wide text-lime">
          Maqueta con datos de ejemplo (VITE_USE_MOCK)
        </div>
      )}

      <main id="main">
        {route.path === "/tablero" ? (
          <TableroScreen />
        ) : temas ? (
          <GuidedScreen key={temas.rama ?? "todos"} onPick={(relato) => openChat({ relato })} onBack={() => navigate("/")} initialRama={temas.rama} />
        ) : (
          <HomeScreen onGuided={(rama) => navigate(rama ? `/#temas-${rama}` : "/#temas")} />
        )}
      </main>

      {!temas && route.path !== "/tablero" && (
        <footer className="mx-auto flex max-w-[1440px] flex-col gap-6 px-5 pb-32 pt-4 text-sm text-muted sm:flex-row sm:items-end sm:justify-between sm:px-10">
          <p className="max-w-sm leading-snug">
            ~ EntiApp, orientación ciudadana para saber a qué puerta tocar. Orienta: no es asesoría legal ni reemplaza a un abogado.
          </p>
          <p className="max-w-sm leading-snug sm:text-right">
            Datos: LegalApp (MinJusticia), directorio de puertas y taxonomía del equipo de Derecho.
            {" "}<a href="/tablero" onClick={(e) => { e.preventDefault(); navigate("/tablero"); }} className="link-line hover:opacity-70">Tablero de impacto</a>
          </p>
        </footer>
      )}

      {sheet && <LocationSheet onClose={() => setSheet(false)} onPick={(u) => { prefs.setUbicacion(u); setSheet(false); }} />}
    </div>
  );
}

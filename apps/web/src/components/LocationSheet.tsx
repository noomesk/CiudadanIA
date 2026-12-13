import { useMemo, useState } from "react";
import municipios from "../mocks/municipios.json";
import { Icon } from "./Icon";
import type { Ubicacion } from "../hooks/usePrefs";

type Municipio = { c: string; m: string; d: string };
const LIST = municipios as Municipio[];

const norm = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export function LocationSheet({ onClose, onPick }: { onClose: () => void; onPick: (u: Ubicacion) => void }) {
  const [q, setQ] = useState("");
  const [gpsState, setGpsState] = useState<"idle" | "loading" | "error">("idle");

  const results = useMemo(() => {
    const n = norm(q.trim());
    if (!n) return LIST.filter((x) => ["11001", "05001", "76001", "08001", "68001", "54001"].includes(x.c));
    return LIST.filter((x) => norm(x.m).includes(n) || norm(x.d).includes(n)).slice(0, 30);
  }, [q]);

  const useGps = () => {
    if (!navigator.geolocation) return setGpsState("error");
    setGpsState("loading");
    navigator.geolocation.getCurrentPosition(
      (p) => onPick({ kind: "gps", lat: p.coords.latitude, lon: p.coords.longitude, nombre: "Mi ubicación" }),
      () => setGpsState("error"),
      { enableHighAccuracy: false, timeout: 10000 },
    );
  };

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center sm:items-center bg-night/60 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Elegir municipio" onClick={onClose}>
      <div className="flex max-h-[85vh] w-full max-w-xl flex-col rounded-t-[2rem] bg-surface p-6 sm:mb-6 sm:rounded-[2rem] animate-fade-up" onClick={(e) => e.stopPropagation()}>
        <div className="mx-auto mb-4 h-1.5 w-12 rounded-full bg-line" />
        <div className="mb-1 flex items-center justify-between">
          <h2 className="text-3xl tracking-tight">¿En qué municipio vives?</h2>
          <button onClick={onClose} className="grid size-10 place-items-center rounded-full hover:bg-canvas" aria-label="Cerrar">
            <Icon name="close" />
          </button>
        </div>
        <p className="mb-4 text-muted">Así te mostramos la sede más cercana. No guardamos tu ubicación en el servidor.</p>

        <button onClick={useGps} className="mb-3 flex min-h-14 items-center gap-3 rounded-full bg-lime px-5 font-medium text-night hover:bg-lime-strong">
          <Icon name="target" />
          {gpsState === "loading" ? "Buscando tu ubicación…" : "Usar mi ubicación actual"}
        </button>
        {gpsState === "error" && <p className="mb-3 text-sm text-danger">No pudimos obtener tu ubicación. Elige tu municipio en la lista.</p>}

        <label className="relative mb-3 block">
          <Icon name="search" className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-muted" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Escribe tu municipio"
            className="min-h-14 w-full rounded-full border border-line bg-mist pl-12 pr-4 outline-none focus:border-night"
          />
        </label>

        <ul className="-mx-2 overflow-y-auto">
          {!q && <li className="px-2 pb-1 text-sm font-semibold text-muted">Ciudades principales</li>}
          {results.map((x) => (
            <li key={x.c}>
              <button
                onClick={() => onPick({ kind: "municipio", codigo_dane: x.c, nombre: x.m })}
                className="flex w-full items-center justify-between rounded-xl px-3 py-3 text-left hover:bg-canvas"
              >
                <span>
                  <span className="font-semibold">{x.m}</span>
                  <span className="block text-sm text-muted">{x.d}</span>
                </span>
                <Icon name="chevron" className="size-5 text-muted" />
              </button>
            </li>
          ))}
          {results.length === 0 && <li className="px-3 py-4 text-muted">No encontramos ese municipio.</li>}
        </ul>
      </div>
    </div>
  );
}

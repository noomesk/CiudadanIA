import { useEffect, useState } from "react";

export type Ubicacion =
  | { kind: "municipio"; codigo_dane: string; nombre: string }
  | { kind: "gps"; lat: number; lon: number; nombre: string }
  | null;

function useStored<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    localStorage.setItem(key, JSON.stringify(value));
  }, [key, value]);
  return [value, setValue] as const;
}

/**
 * Preferencias: el modo accesible se recuerda en el teléfono; la ubicación vive solo en memoria
 * mientras la página está abierta (contrato §10: no se guarda en localStorage ni en cookies).
 * No se guarda nada del relato.
 */
export function usePrefs() {
  const [a11y, setA11y] = useStored("ciudadania.a11y", false);
  const [ubicacion, setUbicacion] = useState<Ubicacion>(null);
  useEffect(() => {
    try { localStorage.removeItem("ciudadania.ubicacion"); } catch { /* versiones anteriores la guardaban */ }
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle("a11y", a11y);
  }, [a11y]);
  return { a11y, setA11y, ubicacion, setUbicacion };
}

export function useOnline() {
  const [online, setOnline] = useState(typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return online;
}

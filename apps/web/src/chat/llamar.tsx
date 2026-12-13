import { useEffect, useState, type MouseEvent } from "react";
import { createPortal } from "react-dom";
import { Icon } from "../components/Icon";
import { Button } from "../components/ui";

/** Celular o tableta: el enlace tel: abre el marcador. En computador no hay cómo marcar. */
const canDial = () => window.matchMedia("(pointer: coarse)").matches;

type Llamada = { numero: string; label?: string };

/**
 * Enlaces "Llamar": en el celular marcan directo; en computador abren una ventana con el número
 * para copiarlo (Windows mandaba el tel: a "Elegir una aplicación" o al navegador).
 */
export function useLlamar() {
  const [llamada, setLlamada] = useState<Llamada | null>(null);
  const onCall = (numero: string, label?: string) => (e: MouseEvent<HTMLElement>) => {
    if (canDial()) return;
    e.preventDefault();
    setLlamada({ numero, label });
  };
  const dialog = llamada ? <LlamarDialog {...llamada} onClose={() => setLlamada(null)} /> : null;
  return { onCall, dialog };
}

function LlamarDialog({ numero, label, onClose }: Llamada & { onClose: () => void }) {
  const [copiado, setCopiado] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(numero);
      setCopiado(true);
    } catch {
      /* sin permiso de portapapeles: el número queda a la vista */
    }
  };
  // Portal al body: así no hereda los colores del bloque rojo de urgencia ni de las tarjetas oscuras.
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-0 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label={`Llamar al ${numero}`} onClick={onClose}>
      <div className="w-full max-w-sm rounded-t-[2rem] bg-white p-6 text-night animate-fade-up sm:rounded-[2rem]" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] opacity-70"><span aria-hidden="true">~</span> Llamar</p>
          <button onClick={onClose} className="-mr-2 -mt-2 grid size-10 place-items-center rounded-full hover:bg-mist" aria-label="Cerrar"><Icon name="close" /></button>
        </div>
        <p className="mt-2 text-[2.6rem] font-normal leading-none tracking-[-0.03em] tabular-nums">{numero}</p>
        {label && <p className="mt-2 text-muted">{label}</p>}
        <p className="mt-4 text-sm text-muted">Desde el computador no se puede marcar. <span className="serif-em text-base text-night">Márcalo desde tu celular.</span></p>
        <div className="mt-5 flex flex-wrap gap-2">
          <Button icon={copiado ? "check" : "list"} variant={copiado ? "lime" : "primary"} onClick={copiar}>{copiado ? "Número copiado" : "Copiar número"}</Button>
          <Button href={`tel:${numero}`} icon="phone" variant="ghost" className="px-2">Llamar desde este equipo</Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}

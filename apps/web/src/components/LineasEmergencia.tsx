import { reportar } from "../api/metricas";
import { useLlamar } from "../chat/llamar";
import { CIUDADES_SOLO_123, LINEAS_CIUDADES, LINEAS_NACIONALES, type Linea } from "../data/lineas-emergencia";
import { parseTelefono } from "../lib/telefono";
import { Icon } from "./Icon";
import type { MouseEvent } from "react";

/**
 * Líneas de emergencia dentro del bloque rojo del inicio: las nacionales (gratis, todo el país) y las propias de
 * las ciudades principales. En el celular marcan directo; en computador muestran el número para copiarlo.
 */
export function LineasEmergencia() {
  const { onCall, dialog } = useLlamar();

  const enlace = (l: Linea) => {
    const t = parseTelefono(l.numero);
    if (l.canal === "whatsapp") {
      return { href: `https://wa.me/57${l.numero.replace(/\D/g, "")}`, target: "_blank", rel: "noopener noreferrer" };
    }
    const llamar = onCall(t ?? l.numero, l.para);
    return {
      href: t?.href ?? `tel:${t?.tel ?? l.numero}`,
      onClick: (e: MouseEvent<HTMLElement>) => { reportar({ tipo: "llamar_linea", linea: l.numero }); llamar(e); },
    };
  };

  return (
    <div className="mt-12 border-t border-white/25 pt-8 sm:mt-16 sm:pt-10">
      <h2 className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] text-white/85">
        <span aria-hidden="true">~</span> Líneas nacionales · gratis desde celular o fijo
      </h2>
      <ul className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {LINEAS_NACIONALES.map((l, i) => (
          <li key={l.numero}>
            <a {...enlace(l)} aria-label={`Llamar al ${l.numero}: ${l.para}`}
              className={`group flex h-full flex-col justify-between gap-3 rounded-[1.25rem] p-4 transition duration-300 ${
                i === 0 ? "bg-white text-night hover:bg-lime" : "bg-white/12 hover:bg-white hover:text-night"
              }`}>
              <span className="flex items-center justify-between">
                <span className="text-4xl leading-none tracking-[-0.03em] tabular-nums sm:text-5xl">{l.numero}</span>
                <Icon name="phone" className="size-5 opacity-70 group-hover:opacity-100" strokeWidth={1.8} />
              </span>
              <span className="text-sm leading-snug">{l.para}</span>
            </a>
          </li>
        ))}
      </ul>

      <h2 className="mt-10 flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] text-white/85">
        <span aria-hidden="true">~</span> En las ciudades principales · además del 123
      </h2>
      <ul className="mt-4 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
        {LINEAS_CIUDADES.map((c) => (
          <li key={c.ciudad} className="border-t border-white/25 pt-4">
            <p className="serif-em text-2xl">{c.ciudad}</p>
            <ul className="mt-2 space-y-1">
              {c.lineas.map((l) => (
                <li key={l.numero}>
                  <a {...enlace(l)} className="group flex min-h-11 flex-col justify-center rounded-lg py-1 underline-offset-4 hover:underline">
                    <span className="flex items-center gap-2 font-medium tabular-nums">
                      <Icon name={l.canal === "whatsapp" ? "chat" : "phone"} className="size-4 shrink-0" strokeWidth={1.8} />
                      {l.canal === "whatsapp" ? `WhatsApp ${l.numero}` : l.numero}
                    </span>
                    <span className="pl-6 text-sm text-white/80">{l.para}</span>
                  </a>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <p className="mt-6 max-w-2xl text-sm text-white/80">
        En {CIUDADES_SOLO_123.join(", ")} y el resto del país, ante cualquier emergencia marca el <strong className="font-semibold text-white">123</strong>.
        Números tomados de los sitios oficiales de cada entidad.
      </p>
      {dialog}
    </div>
  );
}

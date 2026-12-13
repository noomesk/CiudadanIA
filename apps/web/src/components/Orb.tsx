export type OrbState = "idle" | "listening" | "thinking" | "speaking";

/**
 * La "cosa que respira": esfera lima con el vano oscuro de la puerta de EntiApp.
 * Respira lento en reposo, rápido escuchando y gira suave mientras piensa.
 */
export function Orb({ state = "idle", size = "lg" }: { state?: OrbState; size?: "lg" | "sm" | "xs" }) {
  const dims = { lg: "size-40 sm:size-48", sm: "size-24", xs: "size-14" }[size];
  return (
    <div className={`orb relative mx-auto shrink-0 ${dims} orb-${state}`} aria-hidden="true">
      <span className="orb-glow absolute inset-0 rounded-full" />
      <span className="orb-ball absolute inset-0 rounded-full" />
      {/* vano de la puerta, guiño a la marca */}
      <span className="orb-door absolute left-1/2 top-[28%] h-[50%] w-[30%] -translate-x-1/2 rounded-t-full" />
      {state === "listening" && <span className="absolute inset-0 rounded-full border-2 border-lime animate-pulse-ring" />}
    </div>
  );
}

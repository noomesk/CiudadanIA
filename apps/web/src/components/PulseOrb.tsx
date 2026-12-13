import { useEffect, useRef } from "react";
import type { OrbState } from "./Orb";

/**
 * Esfera de puntos del asistente (sustituye a la puerta que respira dentro del chat).
 * Adaptada de "Circle Animations Collection N°2": un patrón por estado, en lima EntiApp
 * y con el mismo halo difuminado del orbe original.
 *   reposo     → Orbital Pulse   (anillos que respiran)
 *   escuchando → Radial Pulse    (ondas que salen del centro)
 *   pensando   → Sequential Pulse (pulso que gira, tipo cargando)
 *   hablando   → Pulse Wave      (anillos que laten)
 */
const LIME = "220, 244, 142";
const C = 90; // centro del lienzo lógico de 180×180
const TAU = Math.PI * 2;

type Draw = (ctx: CanvasRenderingContext2D, t: number) => void;

function dot(ctx: CanvasRenderingContext2D, x: number, y: number, r: number, a: number) {
  ctx.beginPath();
  ctx.arc(x, y, Math.max(r, 0.1), 0, TAU);
  ctx.fillStyle = `rgba(${LIME}, ${a})`;
  ctx.fill();
}

const ORBITS = [15, 25, 35, 45, 55, 65].map((radius, i) => ({ radius, count: 6 + i * 4 }));
const orbital: Draw = (ctx, t) => {
  dot(ctx, C, C, 3, 0.9);
  for (const o of ORBITS) {
    ctx.beginPath();
    ctx.arc(C, C, o.radius, 0, TAU);
    ctx.strokeStyle = `rgba(${LIME}, 0.07)`;
    ctx.lineWidth = 1;
    ctx.stroke();
    const phase = (((t * 0.5 - (o.radius / 75) * 1.5) % 1) + 1) % 1;
    const p = Math.max(Math.sin(phase * Math.PI) * 2, 0);
    for (let i = 0; i < o.count; i++) {
      const a = (i / o.count) * TAU;
      dot(ctx, C + Math.cos(a) * (o.radius + p), C + Math.sin(a) * (o.radius + p), 2 + (p / 2) * 1.5, 0.7 + (p / 2) * 0.3);
    }
  }
};

const radial: Draw = (ctx, t) => {
  dot(ctx, C, C, 3, 0.9);
  for (let i = 0; i < 8; i++) {
    const phase = (t * 0.6 + i / 8) % 1; // un poco más rápido que el original: está escuchando
    const r = phase * 75;
    if (r < 5) continue;
    for (let j = 0; j < 12; j++) {
      const a = (j / 12) * TAU;
      dot(ctx, C + Math.cos(a) * r, C + Math.sin(a) * r, 2.5 * (1 - phase * 0.5), 1 - phase);
    }
  }
};

const sequential: Draw = (ctx, t) => {
  dot(ctx, C, C, 3, 0.9);
  ctx.beginPath();
  ctx.arc(C, C, 70, 0, TAU);
  ctx.strokeStyle = `rgba(${LIME}, 0.07)`;
  ctx.lineWidth = 1;
  ctx.stroke();
  for (let i = 0; i < 16; i++) {
    const a = (i / 16) * TAU;
    const f = Math.sin(((t * 0.5 + i / 16) % 1) * TAU);
    const r = 70 + f * 5;
    const x = C + Math.cos(a) * r;
    const y = C + Math.sin(a) * r;
    ctx.beginPath();
    ctx.moveTo(C, C);
    ctx.lineTo(x, y);
    ctx.strokeStyle = `rgba(${LIME}, ${Math.max(0.1 + f * 0.2, 0.03)})`;
    ctx.stroke();
    dot(ctx, x, y, 2 + f * 2, 0.9);
  }
};

const WAVE = [15, 30, 45, 60, 75].map((radius, i) => ({ radius, count: 6 * (i + 1) }));
const pulseWave: Draw = (ctx, t) => {
  dot(ctx, C, C, 2, 0.9);
  WAVE.forEach((ring, k) => {
    const rp = Math.sin(t * 3 - k * 0.4) * 3; // más vivo que el original: está hablando
    for (let i = 0; i < ring.count; i++) {
      const a = (i / ring.count) * TAU;
      const op = 0.4 + Math.sin(t * 3 - k * 0.4 + i * 0.2) * 0.6;
      dot(ctx, C + Math.cos(a) * (ring.radius + rp), C + Math.sin(a) * (ring.radius + rp), 2, Math.max(op, 0.05));
    }
  });
};

const DRAW: Record<OrbState, Draw> = { idle: orbital, listening: radial, thinking: sequential, speaking: pulseWave };

export function PulseOrb({ state = "idle", size = "lg" }: { state?: OrbState; size?: "lg" | "sm" }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let t = 0;
    let last = 0;

    const fit = () => {
      const px = canvas.clientWidth * (window.devicePixelRatio || 1);
      if (canvas.width !== px) canvas.width = canvas.height = px;
      ctx.setTransform(px / 180, 0, 0, px / 180, 0, 0);
    };
    const frame = (now: number) => {
      t += last ? Math.min(now - last, 100) / 1000 : 0;
      last = now;
      fit();
      ctx.clearRect(0, 0, 180, 180);
      DRAW[stateRef.current](ctx, t);
      if (!reduce) raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    // Con movimiento reducido se dibuja un cuadro fijo y se repinta solo al cambiar de estado.
    const id = reduce ? window.setInterval(() => requestAnimationFrame(frame), 500) : 0;
    return () => { cancelAnimationFrame(raf); window.clearInterval(id); };
  }, []);

  const dims = { lg: "size-40 sm:size-48", sm: "size-24" }[size];
  return (
    <div className={`relative mx-auto shrink-0 transition-all duration-500 ${dims}`} aria-hidden="true">
      <span className="orb-glow absolute inset-[18%] rounded-full transition-opacity duration-500" style={{ opacity: state === "listening" ? 0.6 : 0.38 }} />
      <canvas ref={ref} className="relative size-full" />
    </div>
  );
}

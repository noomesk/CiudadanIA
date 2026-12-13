/** Motivo propio de EntiApp: una puerta entreabierta en lima, flotando (decorativo). */
export function DoorArt({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 340 440" className={className} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="door-frame" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ecfbb8" />
          <stop offset="0.55" stopColor="#dcf48e" />
          <stop offset="1" stopColor="#b9dc4a" />
        </linearGradient>
        <linearGradient id="door-leaf" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#c6e85a" />
          <stop offset="1" stopColor="#e9fab0" />
        </linearGradient>
        <linearGradient id="door-gap" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#181717" />
          <stop offset="1" stopColor="#3e3e3e" />
        </linearGradient>
      </defs>
      {/* sombra en el piso */}
      <ellipse cx="170" cy="420" rx="120" ry="12" fill="#181717" opacity="0.12" />
      {/* marco con arco */}
      <path d="M40 410V150C40 78 98 20 170 20s130 58 130 130v260H40Z" fill="url(#door-frame)" />
      {/* vano oscuro */}
      <path d="M72 410V156c0-54 44-98 98-98s98 44 98 98v254H72Z" fill="url(#door-gap)" />
      {/* luz que sale del vano */}
      <path d="M150 410 268 300v110H150Z" fill="#dcf48e" opacity="0.18" />
      {/* hoja de la puerta, entreabierta hacia el lector */}
      <path d="M72 410V156c0-54 30-92 70-98l40 14c-30 10-50 44-50 86v272l-60-20Z" fill="url(#door-leaf)" />
      <circle cx="116" cy="262" r="7" fill="#181717" />
      {/* asterisco, guiño a la nota al pie */}
      <path d="M292 46v36M274 55l36 18M310 55l-36 18" stroke="#181717" strokeWidth="5" strokeLinecap="round" />
    </svg>
  );
}

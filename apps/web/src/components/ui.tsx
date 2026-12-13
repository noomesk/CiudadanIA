import type { MouseEvent, ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

type Tone = "plain" | "night" | "lime" | "cream" | "flame";

const CARD_TONES: Record<Tone, string> = {
  plain: "bg-surface text-ink",
  night: "on-dark bg-night text-white",
  lime: "bg-lime text-night",
  cream: "bg-cream text-night",
  flame: "on-dark bg-flame text-white",
};

export function Card({ children, className = "", tone = "plain" }: { children: ReactNode; className?: string; tone?: Tone }) {
  return <section className={`rounded-card p-6 sm:p-8 animate-fade-up ${CARD_TONES[tone]} ${className}`}>{children}</section>;
}

/** Rótulo pequeño en mayúsculas espaciadas, como los "eyebrows" de la referencia. */
export function Eyebrow({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <p className={`flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] opacity-70 ${className}`}>
      <span aria-hidden="true">~</span> {children}
    </p>
  );
}

export function SectionTitle({ icon, children, tone: _tone }: { icon: IconName; children: ReactNode; tone?: "primary" | "success" | "warning" | "danger" }) {
  return (
    <h2 className="flex items-center gap-3 text-xl font-medium tracking-tight">
      <span className="grid size-9 shrink-0 place-items-center rounded-full border border-current/20">
        <Icon name={icon} className="size-[1.1rem]" strokeWidth={1.6} />
      </span>
      {children}
    </h2>
  );
}

type ButtonProps = {
  children: ReactNode;
  onClick?: (e: MouseEvent<HTMLElement>) => void;
  icon?: IconName;
  /** Ícono a la derecha (flecha), como los CTA de la referencia. */
  trailing?: IconName;
  variant?: "primary" | "secondary" | "ghost" | "danger" | "light" | "lime";
  className?: string;
  disabled?: boolean;
  type?: "button" | "submit";
  href?: string;
};

export function Button({ children, onClick, icon, trailing, variant = "primary", className = "", disabled, type = "button", href }: ButtonProps) {
  const styles = {
    primary: "bg-night text-white hover:bg-night-3",
    secondary: "border border-night/80 text-night hover:bg-night hover:text-white",
    ghost: "text-night link-line hover:opacity-70",
    danger: "bg-flame text-white hover:brightness-110",
    light: "bg-white text-night hover:bg-lime",
    lime: "bg-lime text-night hover:bg-lime-strong",
  };
  const cls = `group inline-flex min-h-12 items-center justify-center gap-2 rounded-button px-6 font-medium transition duration-300 ease-out-soft disabled:pointer-events-none disabled:opacity-35 ${styles[variant]} ${className}`;
  const content = (
    <>
      {icon && <Icon name={icon} className="size-[1.15rem]" strokeWidth={1.8} />}
      {children}
      {trailing && <Icon name={trailing} className="size-[1.15rem] transition-transform duration-300 group-hover:translate-x-1" strokeWidth={1.8} />}
    </>
  );
  if (href) {
    return (
      <a href={href} onClick={onClick} className={cls} target={href.startsWith("http") ? "_blank" : undefined} rel="noreferrer">
        {content}
      </a>
    );
  }
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={cls}>
      {content}
    </button>
  );
}

export function Pill({ children, tone = "neutral", className = "" }: { children: ReactNode; tone?: "neutral" | "success" | "warning" | "danger" | "primary" | "outline"; className?: string }) {
  const tones = {
    neutral: "bg-mist text-ink",
    outline: "border border-current/25",
    primary: "bg-night text-white",
    success: "bg-lime text-night",
    warning: "bg-cream text-night",
    danger: "bg-flame text-white",
  };
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium ${tones[tone]} ${className}`}>{children}</span>;
}

/** Fila grande con flecha (lista de "expertises" de la referencia). */
export function ArrowRow({ index, title, hint, onClick, dark }: { index?: string; title: ReactNode; hint?: string; onClick: () => void; dark?: boolean }) {
  return (
    <button
      onClick={onClick}
      className={`group flex w-full items-center gap-4 border-t py-5 text-left transition-colors sm:gap-8 sm:py-7 ${dark ? "border-white/15 hover:text-lime" : "border-night/15 hover:text-night/60"}`}
    >
      {index && <span className="w-8 shrink-0 text-sm tabular-nums opacity-60">{index}</span>}
      <span className="min-w-0 flex-1">
        <span className="block text-2xl font-normal leading-tight tracking-tight sm:text-4xl">{title}</span>
        {hint && <span className="mt-1 block text-sm opacity-60 sm:text-base">{hint}</span>}
      </span>
      <span className={`grid size-11 shrink-0 place-items-center rounded-full border transition duration-300 group-hover:-rotate-45 ${dark ? "border-white/30 group-hover:border-lime group-hover:bg-lime group-hover:text-night" : "border-night/30 group-hover:bg-night group-hover:text-white"}`}>
        <Icon name="arrow" className="size-5" strokeWidth={1.6} />
      </span>
    </button>
  );
}

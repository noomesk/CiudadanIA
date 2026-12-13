import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-card bg-surface shadow-card p-5 animate-fade-up ${className}`}>{children}</section>;
}

export function SectionTitle({ icon, children, tone = "primary" }: { icon: IconName; children: ReactNode; tone?: "primary" | "success" | "warning" | "danger" }) {
  const tones = {
    primary: "bg-primary-soft text-primary",
    success: "bg-success-soft text-success",
    warning: "bg-warning-soft text-warning",
    danger: "bg-danger-soft text-danger",
  };
  return (
    <h2 className="flex items-center gap-3 text-lg font-bold text-ink">
      <span className={`grid size-10 shrink-0 place-items-center rounded-full ${tones[tone]}`}>
        <Icon name={icon} className="size-5" />
      </span>
      {children}
    </h2>
  );
}

type ButtonProps = {
  children: ReactNode;
  onClick?: () => void;
  icon?: IconName;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  className?: string;
  disabled?: boolean;
  type?: "button" | "submit";
  href?: string;
};

export function Button({ children, onClick, icon, variant = "primary", className = "", disabled, type = "button", href }: ButtonProps) {
  const styles = {
    primary: "bg-[#E4E4E7] text-[#09090B] hover:bg-white",
    secondary: "bg-surface text-primary ring-2 ring-inset ring-primary/25 hover:bg-primary-soft",
    ghost: "text-primary hover:bg-primary-soft",
    danger: "border border-danger/30 bg-[#3B181A] text-[#FCA5A5] hover:brightness-125",
  };
  const cls = `inline-flex min-h-12 items-center justify-center gap-2 rounded-button px-5 font-semibold transition disabled:opacity-40 ${styles[variant]} ${className}`;
  const content = (
    <>
      {icon && <Icon name={icon} className="size-5" />}
      {children}
    </>
  );
  if (href) {
    return (
      <a href={href} className={cls} target={href.startsWith("http") ? "_blank" : undefined} rel="noreferrer">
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

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "success" | "warning" | "danger" | "primary" }) {
  const tones = {
    neutral: "bg-canvas text-muted",
    primary: "bg-primary-soft text-primary",
    success: "bg-success-soft text-success",
    warning: "bg-warning-soft text-warning",
    danger: "bg-danger-soft text-danger",
  };
  return <span className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-sm font-semibold ${tones[tone]}`}>{children}</span>;
}

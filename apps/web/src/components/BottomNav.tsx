import { Icon, type IconName } from "./Icon";

export type NavTab = { key: string; label: string; onClick: () => void; disabled?: boolean };

type Props = {
  tabs: NavTab[];
  active?: string;
  action?: { icon: IconName; label: string; onClick: () => void; pressed?: boolean; disabled?: boolean };
};

/**
 * Píldora oscura flotante abajo, como la navegación de la referencia.
 * En móvil queda al alcance del pulgar, por eso es la navegación principal.
 */
export function BottomNav({ tabs, active, action }: Props) {
  return (
    <nav
      aria-label="Navegación principal"
      className="on-dark fixed inset-x-0 bottom-[max(1rem,env(safe-area-inset-bottom))] z-30 flex justify-center px-2 pointer-events-none min-[360px]:px-4"
    >
      <div className="pointer-events-auto flex items-center gap-1.5 rounded-full bg-night p-1.5 text-white shadow-float animate-fade-up">
        {tabs.map((t) => {
          const on = t.key === active;
          return (
            <button
              key={t.key}
              onClick={t.onClick}
              disabled={t.disabled}
              aria-current={on ? "page" : undefined}
              className={`min-h-12 whitespace-nowrap rounded-full px-2.5 text-[0.8rem] font-medium min-[360px]:px-4 min-[360px]:text-sm transition duration-300 disabled:opacity-35 sm:px-6 sm:text-[0.95rem] ${
                on ? "bg-white text-night" : "text-white/85 hover:bg-white/10 hover:text-white"
              }`}
            >
              {t.label}
            </button>
          );
        })}
        {action && (
          <button
            onClick={action.onClick}
            disabled={action.disabled}
            aria-label={action.label}
            aria-pressed={action.pressed}
            title={action.label}
            className={`relative grid size-12 shrink-0 place-items-center rounded-full transition duration-300 disabled:opacity-35 ${
              action.pressed ? "bg-flame text-white" : "bg-lime text-night hover:bg-lime-strong"
            }`}
          >
            {action.pressed && <span className="absolute inset-0 rounded-full bg-flame animate-pulse-ring" aria-hidden="true" />}
            <Icon name={action.icon} className="relative size-5" strokeWidth={1.8} />
          </button>
        )}
      </div>
    </nav>
  );
}

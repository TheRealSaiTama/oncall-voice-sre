import type { StatusPresentation } from "@/lib/presentation/console-state";

import type {
  ButtonHTMLAttributes,
  HTMLAttributes,
  PropsWithChildren,
} from "react";

export type StatusTone = "neutral" | "green" | "blue" | "amber" | "red" | "violet";
export type ButtonVariant = "default" | "danger" | "primary";
export type ButtonSize = "regular" | "small";

type ConsoleShellProps = PropsWithChildren<
  HTMLAttributes<HTMLElement>
>;

type PanelProps = PropsWithChildren<
  HTMLAttributes<HTMLElement> & {
    as?: "section" | "aside" | "div";
  }
>;

type StatusChipProps = PropsWithChildren<{
  tone?: StatusTone;
}>;

type ServiceCardProps = {
  name: string;
  image: string;
  replicas: number;
  detail: string;
  status: StatusPresentation;
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

function classNames(...values: Array<string | undefined>) {
  return values.filter(Boolean).join(" ");
}

export function ConsoleShell({
  children,
  className,
  ...props
}: ConsoleShellProps) {
  return (
    <main className={classNames("console-shell", className)} {...props}>
      {children}
    </main>
  );
}

export function Panel({
  as: Element = "section",
  children,
  className,
  ...props
}: PanelProps) {
  return (
    <Element className={classNames("panel", className)} {...props}>
      {children}
    </Element>
  );
}

export function StatusChip({
  children,
  tone = "neutral",
}: StatusChipProps) {
  return (
    <span className={`status-chip ${tone}`}>
      {tone !== "neutral" && <span className="status-dot" aria-hidden="true" />}
      {children}
    </span>
  );
}

export function ServiceCard({
  name,
  image,
  replicas,
  detail,
  status,
}: ServiceCardProps) {
  const podLabel = replicas === 1 ? "pod" : "pods";

  return (
    <article className={`service-card service-card--${status.tone}`}>
      <div className="service-card__heading">
        <div>
          <h3>{name}</h3>
          <p className="mono">
            {image} · {replicas} {replicas === 1 ? "replica" : "replicas"}
          </p>
        </div>
        <StatusChip tone={status.tone}>{status.label}</StatusChip>
      </div>
      <div className="pods" aria-label={`${replicas} ${status.label.toLowerCase()} ${podLabel}`}>
        {Array.from({ length: replicas }, (_, index) => (
          <span className="pod" key={index} />
        ))}
      </div>
      <p className="service-card__detail">{detail}</p>
    </article>
  );
}

export function Button({
  children,
  className,
  size = "regular",
  type = "button",
  variant = "default",
  ...props
}: ButtonProps) {
  return (
    <button
      className={classNames(
        "button",
        size === "small" ? "button--small" : undefined,
        variant === "danger" ? "button--danger" : undefined,
        variant === "primary" ? "button--primary" : undefined,
        className,
      )}
      type={type}
      {...props}
    >
      {children}
    </button>
  );
}

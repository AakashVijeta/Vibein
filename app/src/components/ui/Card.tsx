import { HTMLAttributes } from "react";

interface Props extends HTMLAttributes<HTMLDivElement> {
  glow?: boolean;
}

export function Card({ glow = false, className = "", children, ...rest }: Props) {
  return (
    <div
      className={`
        bg-bg-surface
        border border-border-subtle
        rounded-card
        ${glow ? "shadow-glow" : ""}
        ${className}
      `}
      {...rest}
    >
      {children}
    </div>
  );
}

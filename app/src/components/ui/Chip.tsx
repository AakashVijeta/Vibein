import { HTMLAttributes } from "react";

interface Props extends HTMLAttributes<HTMLSpanElement> {
  active?: boolean;
}

export function Chip({ active = false, className = "", children, ...rest }: Props) {
  return (
    <span
      className={`
        inline-flex items-center px-2 py-1 rounded-chip text-[10px] uppercase tracking-[0.15em]
        ${active
          ? "bg-[color:var(--glow)] text-accent border border-border-active"
          : "bg-bg-elevated text-text-secondary border border-border-subtle"}
        ${className}
      `}
      {...rest}
    >
      {children}
    </span>
  );
}

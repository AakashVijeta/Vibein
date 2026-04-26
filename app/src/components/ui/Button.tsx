import { ButtonHTMLAttributes, forwardRef } from "react";

type Variant = "primary" | "ghost" | "outline";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

const CLS: Record<Variant, string> = {
  primary:
    "bg-accent hover:brightness-110 text-bg-base font-semibold",
  ghost:
    "bg-transparent hover:bg-bg-elevated text-text-secondary hover:text-text-primary",
  outline:
    "bg-transparent border border-border-subtle hover:border-border-active text-text-primary",
};

export const Button = forwardRef<HTMLButtonElement, Props>(
  ({ variant = "ghost", className = "", children, ...rest }, ref) => (
    <button
      ref={ref}
      className={`rounded-btn px-3 py-2 text-sm transition-colors ${CLS[variant]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  )
);
Button.displayName = "Button";

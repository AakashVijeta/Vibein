interface Props {
  name: string;
  className?: string;
  filled?: boolean;
}

export function Icon({ name, className = "", filled = false }: Props) {
  return (
    <span
      className={`material-symbols-outlined ${className}`}
      style={{
        fontVariationSettings: `"FILL" ${filled ? 1 : 0}`,
        fontSize: "inherit",
      }}
    >
      {name}
    </span>
  );
}

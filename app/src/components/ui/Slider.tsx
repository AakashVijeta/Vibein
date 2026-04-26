import { useEffect, useRef } from "react";

interface Props {
  value: number;
  onChange: (value: number) => void;
  onCommit?: (value: number) => void;
  className?: string;
}

export function Slider({ value, onChange, onCommit, className = "" }: Props) {
  const trackRef = useRef<HTMLDivElement>(null);
  const draggingRef = useRef(false);

  function valueFromEvent(e: MouseEvent | React.MouseEvent) {
    const el = trackRef.current;
    if (!el) return 0;
    const rect = el.getBoundingClientRect();
    const pct = (e.clientX - rect.left) / rect.width;
    return Math.min(1, Math.max(0, pct));
  }

  const handleDown = (e: React.MouseEvent) => {
    draggingRef.current = true;
    onChange(valueFromEvent(e));
  };

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      onChange(valueFromEvent(e));
    };
    const onUp = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      draggingRef.current = false;
      onCommit?.(valueFromEvent(e));
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [onChange, onCommit]);

  return (
    <div
      ref={trackRef}
      onMouseDown={handleDown}
      className={`relative h-[3px] bg-[rgba(255,255,255,0.08)] rounded-full cursor-pointer ${className}`}
    >
      <div
        className="absolute top-0 left-0 h-full rounded-full"
        style={{
          width: `${value * 100}%`,
          background: "linear-gradient(90deg, var(--accent-primary), var(--accent-warm))",
        }}
      />
      <div
        className="absolute top-1/2 w-3 h-3 bg-accent rounded-full -translate-y-1/2 -translate-x-1/2"
        style={{ left: `${value * 100}%` }}
      />
    </div>
  );
}

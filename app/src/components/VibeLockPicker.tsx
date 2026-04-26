import { Icon } from "./ui/Icon";
import { Card } from "./ui/Card";
import { useGameStore } from "@/stores";
import { send } from "@/ipc/vibin-client";
import type { VibeTier } from "@/ipc/types";

const OPTIONS: { tier: VibeTier; label: string; icon: string; desc: string }[] = [
  { tier: "low",  label: "AMBIENT",  icon: "nights_stay", desc: "Chill, low-energy" },
  { tier: "mid",  label: "FOCUSED",  icon: "psychology",  desc: "Balanced gameplay" },
  { tier: "high", label: "INTENSE",  icon: "bolt",        desc: "High-octane beats" },
];

export function VibeLockPicker() {
  const { vibeLock, setLock } = useGameStore();

  const pick = (tier: VibeTier | null) => {
    setLock(tier);
    send({ cmd: "set_vibe_lock", tier });
  };

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between mb-3">
        <div>
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">Vibe Lock</div>
          <div className="text-[11px] text-text-muted mt-1">
            Pin a vibe tier to disable auto-adaptation.
          </div>
        </div>
        {vibeLock && (
          <button onClick={() => pick(null)} className="text-[11px] text-accent hover:brightness-110">
            CLEAR
          </button>
        )}
      </div>
      <div className="grid grid-cols-3 gap-2">
        {OPTIONS.map((o) => (
          <button
            key={o.tier}
            onClick={() => pick(o.tier)}
            className={`
              p-3 rounded-card border transition-all flex flex-col items-center gap-1
              ${vibeLock === o.tier
                ? "bg-[color:var(--glow)] border-border-active"
                : "border-border-subtle hover:border-border-active"}
            `}
          >
            <Icon name={o.icon} filled className={vibeLock === o.tier ? "text-accent" : "text-text-secondary"} />
            <div className={`text-[11px] font-semibold tracking-wide ${vibeLock === o.tier ? "text-accent" : "text-text-primary"}`}>
              {o.label}
            </div>
            <div className="text-[10px] text-text-muted text-center">{o.desc}</div>
          </button>
        ))}
      </div>
    </Card>
  );
}

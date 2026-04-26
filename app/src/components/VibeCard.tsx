import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { useGameStore } from "@/stores";
import type { VibeTier } from "@/ipc/types";

const TIER_LABEL:  Record<VibeTier, string> = { low: "AMBIENT",  mid: "FOCUSED", high: "INTENSE" };
const TIER_DESC:   Record<VibeTier, string> = {
  low:  "Chill backdrop for menus and low-intensity play",
  mid:  "Balanced energy for normal gameplay",
  high: "High-octane beats matched to intense action",
};
const TIER_ICON:   Record<VibeTier, string> = { low: "nights_stay", mid: "psychology", high: "bolt" };
const TIER_BARS:   Record<VibeTier, number> = { low: 2, mid: 3, high: 5 };

export function VibeCard() {
  const { currentVibe, vibeLock } = useGameStore();
  const label = TIER_LABEL[currentVibe];

  return (
    <Card className="p-4 relative overflow-hidden"
      style={{ background: "linear-gradient(135deg, #1a1a1a, #1f1810)" }}>
      <div className="absolute -top-8 -right-8 w-24 h-24 rounded-full"
        style={{ background: "radial-gradient(circle, rgba(255,107,53,0.08) 0%, transparent 70%)" }} />
      <div className="relative">
        <div className="flex items-center justify-between mb-2">
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">Current Vibe</div>
          {vibeLock && (
            <div className="flex items-center gap-1 text-[10px] text-accent">
              <Icon name="lock" /> LOCKED
            </div>
          )}
        </div>
        <div className="flex items-center gap-2 mb-1.5">
          <Icon name={TIER_ICON[currentVibe]} filled className="text-accent-warm text-xl" />
          <span className="text-text-primary text-[18px] font-bold tracking-wide">{label}</span>
        </div>
        <div className="text-text-muted text-[11px] mb-2.5">{TIER_DESC[currentVibe]}</div>
        <div className="flex gap-1">
          {[0,1,2,3,4].map((i) => (
            <div key={i}
              className="flex-1 h-[3px] rounded-sm"
              style={{ background: i < TIER_BARS[currentVibe] ? "var(--accent-primary)" : "rgba(255,255,255,0.06)" }}
            />
          ))}
        </div>
      </div>
    </Card>
  );
}

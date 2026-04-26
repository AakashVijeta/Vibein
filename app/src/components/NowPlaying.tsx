import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { usePlayerStore } from "@/stores";

export function NowPlaying() {
  const { currentTrack, thumbnail } = usePlayerStore();

  return (
    <Card className="p-5 flex flex-col items-center relative overflow-hidden min-h-[240px]">
      <div className="absolute inset-0"
        style={{ background: "radial-gradient(circle at 50% 40%, rgba(255,107,53,0.06) 0%, transparent 60%)" }} />
      <div className="relative flex flex-col items-center">
        <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Now Playing</div>
        <div className="w-28 h-28 rounded-lg flex items-center justify-center mb-3"
          style={{
            background: thumbnail
              ? `center / cover no-repeat url(${thumbnail})`
              : "linear-gradient(135deg, #2a2018, #1a1210)",
            border: "1px solid var(--border-active)",
          }}>
          {!thumbnail && <Icon name="music_note" className="text-4xl text-text-muted" />}
        </div>
        <div className="text-text-primary text-[15px] font-semibold text-center max-w-full truncate">
          {currentTrack?.title ?? "—"}
        </div>
        <div className="text-text-muted text-[12px] mt-0.5">{currentTrack?.artist ?? "Open a game to start"}</div>
      </div>
    </Card>
  );
}

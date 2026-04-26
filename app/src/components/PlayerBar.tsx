import { Icon } from "./ui/Icon";
import { Slider } from "./ui/Slider";
import { usePlayerStore, useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";
import { useShallow } from "zustand/react/shallow";

function formatTime(sec: number): string {
  if (!isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function PlayerBar() {
  const { isPlaying, currentTrack, position, durationMs, volume, shuffle, repeat } =
    usePlayerStore(useShallow((s) => ({
      isPlaying: s.isPlaying,
      currentTrack: s.currentTrack,
      position: s.position,
      durationMs: s.durationMs,
      volume: s.volume,
      shuffle: s.shuffle,
      repeat: s.repeat,
    })));
  const { liked, setLiked } = useProfileStore(useShallow((s) => ({
    liked: s.liked,
    setLiked: s.setLiked,
  })));

  const isLiked = currentTrack
    ? liked.some((t) => t.title === currentTrack.title && t.artist === currentTrack.artist)
    : false;

  const toggleLike = () => {
    if (!currentTrack) return;
    const next = isLiked
      ? liked.filter((t) => !(t.title === currentTrack.title && t.artist === currentTrack.artist))
      : [...liked, currentTrack];
    setLiked(next);
    savePersisted("liked", next);
  };

  const cycleRepeat = () => {
    const next = repeat === "off" ? "all" : repeat === "all" ? "one" : "off";
    send({ cmd: "set_repeat", mode: next });
  };

  const curSec = (durationMs / 1000) * position;
  const totSec = durationMs / 1000;

  return (
    <footer className="h-18 bg-[#0e0e0e] border-t border-border-subtle flex items-center px-4 gap-4 py-2">
      {/* LEFT — track info */}
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <div className="w-10 h-10 rounded-md flex-shrink-0 flex items-center justify-center"
          style={{ background: "linear-gradient(135deg, #2a2018, #1a1210)" }}>
          <Icon name="music_note" className="text-text-muted" />
        </div>
        <div className="min-w-0">
          <div className="text-[13px] text-text-primary font-medium truncate">
            {currentTrack?.title ?? "—"}
          </div>
          <div className="text-[11px] text-text-secondary truncate">
            {currentTrack?.artist ?? ""}
          </div>
        </div>
        <button title="Like" onClick={toggleLike} className="text-accent hover:brightness-110">
          <Icon name="favorite" filled={isLiked} />
        </button>
      </div>

      {/* CENTER — controls + seek */}
      <div className="flex flex-col items-center gap-1.5 flex-[1.5]">
        <div className="flex items-center gap-5">
          <button
            title="Shuffle"
            onClick={() => send({ cmd: "toggle_shuffle" })}
            className={shuffle ? "text-accent" : "text-text-muted"}
          >
            <Icon name="shuffle" />
          </button>
          <button
            title="Previous"
            onClick={() => send({ cmd: "prev_track" })}
            className="text-text-secondary hover:text-text-primary"
          >
            <Icon name="skip_previous" />
          </button>
          <button
            title={isPlaying ? "Pause" : "Play"}
            onClick={() => send({ cmd: "play_pause" })}
            className="w-9 h-9 rounded-full bg-accent flex items-center justify-center text-bg-base"
          >
            <Icon name={isPlaying ? "pause" : "play_arrow"} filled />
          </button>
          <button
            title="Next"
            onClick={() => send({ cmd: "next_track" })}
            className="text-text-secondary hover:text-text-primary"
          >
            <Icon name="skip_next" />
          </button>
          <button title="Repeat" onClick={cycleRepeat} className={repeat !== "off" ? "text-accent" : "text-text-muted"}>
            <Icon name={repeat === "one" ? "repeat_one" : "repeat"} />
          </button>
        </div>

        <div className="flex items-center gap-2 w-full">
          <span className="text-[10px] text-text-muted w-8 text-right">{formatTime(curSec)}</span>
          <Slider
            value={position}
            onChange={() => {}}
            onCommit={(pos) => send({ cmd: "seek", position: pos })}
            className="flex-1"
          />
          <span className="text-[10px] text-text-muted w-8">{formatTime(totSec)}</span>
        </div>
      </div>

      {/* RIGHT — volume */}
      <div className="flex items-center justify-end gap-2 flex-[0.8]">
        <Icon
          name={volume === 0 ? "volume_off" : "volume_up"}
          className="text-text-muted"
        />
        <Slider
          value={volume / 100}
          onChange={(v) => usePlayerStore.getState().set({ volume: Math.round(v * 100) })}
          onCommit={(v) => send({ cmd: "set_volume", volume: Math.round(v * 100) })}
          className="w-20"
        />
        <span className="text-[10px] text-text-muted w-8">{volume}%</span>
      </div>
    </footer>
  );
}

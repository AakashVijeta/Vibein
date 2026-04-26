import { Chip } from "./ui/Chip";
import type { Track } from "@/ipc/types";

interface Props {
  tracks: Track[];
  activeIndex?: number;
  onPlay: (index: number) => void;
  onRemove?: (index: number) => void;
  draggable?: boolean;
  onReorder?: (from: number, to: number) => void;
}

export function TrackList({ tracks, activeIndex, onPlay, onRemove, draggable, onReorder }: Props) {
  return (
    <div className="flex flex-col">
      <div className="grid grid-cols-[32px_1.3fr_1fr_0.7fr_48px] gap-3 px-3 py-2 text-[10px] uppercase tracking-[0.15em] text-text-muted border-b border-border-subtle">
        <span>#</span>
        <span>Title</span>
        <span>Artist</span>
        <span>Tag</span>
        <span></span>
      </div>
      {tracks.map((t, i) => (
        <div
          key={`${t.title}-${t.artist}-${i}`}
          draggable={draggable}
          onDragStart={(e) => e.dataTransfer.setData("text/plain", String(i))}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            const from = Number(e.dataTransfer.getData("text/plain"));
            onReorder?.(from, i);
          }}
          onDoubleClick={() => onPlay(i)}
          className={`
            grid grid-cols-[32px_1.3fr_1fr_0.7fr_48px] gap-3 px-3 py-2.5 items-center
            cursor-pointer border-b border-border-subtle hover:bg-bg-elevated
            ${i === activeIndex ? "bg-[color:var(--glow)]" : ""}
          `}
        >
          <span className="text-[11px] text-text-muted">{i + 1}</span>
          <span className={`text-[13px] truncate ${i === activeIndex ? "text-accent" : "text-text-primary"}`}>
            {t.title}
          </span>
          <span className="text-[12px] text-text-secondary truncate">{t.artist}</span>
          <span className="text-[11px]">
            {t.tag && <Chip>{t.tag}</Chip>}
          </span>
          {onRemove ? (
            <button
              onClick={(e) => { e.stopPropagation(); onRemove(i); }}
              className="text-text-muted hover:text-text-primary text-[14px]"
            >×</button>
          ) : <span />}
        </div>
      ))}
    </div>
  );
}

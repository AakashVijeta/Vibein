import { TrackList } from "@/components/TrackList";
import { useFadeIn } from "@/hooks/useFadeIn";
import { useQueueStore, useGameStore } from "@/stores";
import { send } from "@/ipc/vibin-client";

export function QueuePage() {
  const { tracks, currentIndex } = useQueueStore();
  const duckLevel = useGameStore((s) => s.duckLevel);
  const isDucked  = duckLevel < 0.5;

  const ref = useFadeIn();
  return (
    <div ref={ref} className="flex flex-col p-5 overflow-y-auto">
      <header className="mb-4">
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">QUEUE</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
        <div className="flex items-center justify-between">
          <span className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">
            {tracks.length} tracks
          </span>
          {isDucked && (
            <div className="flex items-center gap-2 text-[10px] text-accent">
              <span className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
              DUCKING
            </div>
          )}
        </div>
      </header>

      <TrackList
        tracks={tracks}
        activeIndex={currentIndex}
        draggable
        onPlay={(i)         => send({ cmd: "play_index", index: i })}
        onReorder={(from,to)=> send({ cmd: "reorder_queue", from, to })}
      />
    </div>
  );
}

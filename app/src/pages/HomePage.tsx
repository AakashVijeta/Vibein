import { useEffect, useState } from "react";
import { useFadeIn } from "@/hooks/useFadeIn";
import { SearchBar }  from "@/components/SearchBar";
import { GameCard }   from "@/components/GameCard";
import { VibeCard }   from "@/components/VibeCard";
import { NowPlaying } from "@/components/NowPlaying";
import { Card }       from "@/components/ui/Card";
import { Icon }       from "@/components/ui/Icon";
import { send, subscribe } from "@/ipc/vibin-client";
import { useProfileStore } from "@/stores";
import type { RecTrack } from "@/ipc/types";

export function HomePage() {
  const { profile, history } = useProfileStore();
  const [recs, setRecs] = useState<RecTrack[]>([]);

  useEffect(() => {
    const unsub = subscribe((e) => {
      if (e.event === "recommendations") setRecs(e.tracks);
    });
    return unsub;
  }, []);

  const refreshRecs = () => {
    send({
      cmd: "get_recommendations",
      profile,
      history_titles: history.map((t) => `${t.artist}||${t.title}`.toLowerCase()),
    });
  };

  useEffect(() => {
    if (profile.tracks_played >= 3) refreshRecs();
    // Intentional empty deps: refresh only on mount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ref = useFadeIn();
  return (
    <div ref={ref} className="flex flex-col gap-4 p-5 overflow-y-auto">
      <SearchBar />

      <div className="grid grid-cols-[1fr_1.2fr] gap-4">
        <div className="flex flex-col gap-3">
          <GameCard />
          <VibeCard />
        </div>
        <NowPlaying />
      </div>

      {recs.length > 0 && (
        <section>
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] uppercase tracking-[0.15em] text-text-secondary">For You</span>
            <button onClick={refreshRecs} className="text-text-muted hover:text-text-primary">
              <Icon name="refresh" />
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {recs.slice(0, 8).map((r, i) => (
              <Card
                key={i}
                onClick={() => send({ cmd: "add_to_queue", title: r.title, artist: r.artist, tag: r.tag, play: true })}
                className="p-3 cursor-pointer hover:border-border-active"
              >
                <div className="text-[13px] text-text-primary truncate">{r.title}</div>
                <div className="text-[11px] text-text-muted truncate">{r.artist}</div>
                <div className="text-[10px] text-accent mt-1 truncate">{r.reason}</div>
              </Card>
            ))}
          </div>
        </section>
      )}

      {history.length > 0 && (
        <section>
          <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-2">Recently Played</div>
          <div className="flex flex-col gap-1">
            {history.slice(0, 10).map((t, i) => (
              <div key={i}
                onClick={() => send({ cmd: "add_to_queue", title: t.title, artist: t.artist, tag: t.tag, play: true })}
                className="px-3 py-2 rounded hover:bg-bg-elevated cursor-pointer flex items-center gap-3">
                <Icon name="history" className="text-text-muted" />
                <div className="min-w-0">
                  <div className="text-[13px] text-text-primary truncate">{t.title}</div>
                  <div className="text-[11px] text-text-muted truncate">{t.artist}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

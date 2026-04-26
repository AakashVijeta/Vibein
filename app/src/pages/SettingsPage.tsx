import { useState } from "react";
import { useFadeIn } from "@/hooks/useFadeIn";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { Slider } from "@/components/ui/Slider";
import { VibeLockPicker } from "@/components/VibeLockPicker";
import { usePlayerStore, useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";

const GENRES = [
  "tactical_shooter", "battle_royale", "action_rpg", "open_world_rpg",
  "chill_simulation", "racing", "horror", "sports",
];

export function SettingsPage() {
  const { volume, shuffle, repeat } = usePlayerStore();
  const { customGames, setCustomGames } = useProfileStore();
  const [exe, setExe]     = useState("");
  const [genre, setGenre] = useState(GENRES[0]);

  const addGame = () => {
    if (!exe.trim()) return;
    const clean = exe.trim();
    const name  = clean.replace(/\.exe$/i, "");
    const next  = [...customGames, { exe: clean, name, genre }];
    setCustomGames(next);
    savePersisted("custom-games", next);
    send({ cmd: "add_custom_game", exe: clean, name, genre });
    setExe("");
  };

  const ref = useFadeIn();
  return (
    <div ref={ref} className="flex flex-col p-5 overflow-y-auto gap-4">
      <header>
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">SETTINGS</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
      </header>

      <div className="grid grid-cols-2 gap-4">

        {/* LEFT */}
        <div className="flex flex-col gap-4">
          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Audio Control</div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-[12px] text-text-primary">Master Volume</span>
              <span className="text-[12px] text-accent">{volume}%</span>
            </div>
            <Slider
              value={volume / 100}
              onChange={(v) => usePlayerStore.getState().set({ volume: Math.round(v * 100) })}
              onCommit={(v) => send({ cmd: "set_volume", volume: Math.round(v * 100) })}
            />
          </Card>

          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Playback Modes</div>
            <div className="flex items-center justify-between mb-3">
              <div>
                <div className="text-[13px] text-text-primary font-medium">Shuffle</div>
                <div className="text-[11px] text-text-muted">Randomize queue order</div>
              </div>
              <button
                onClick={() => send({ cmd: "toggle_shuffle" })}
                className={`w-10 h-10 rounded-btn flex items-center justify-center border ${shuffle ? "border-border-active text-accent bg-[color:var(--glow)]" : "border-border-subtle text-text-muted"}`}
              >
                <Icon name="shuffle" />
              </button>
            </div>
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-2">Repeat Mode</div>
            <div className="flex gap-2">
              {(["off", "all", "one"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => send({ cmd: "set_repeat", mode: m })}
                  className={`flex-1 py-2 rounded-btn text-[11px] uppercase tracking-[0.15em] border
                    ${repeat === m ? "bg-[color:var(--glow)] border-border-active text-accent" : "border-border-subtle text-text-secondary"}`}
                >
                  {m}
                </button>
              ))}
            </div>
          </Card>

          <VibeLockPicker />
        </div>

        {/* RIGHT */}
        <div className="flex flex-col gap-4">
          <Card className="p-4">
            <div className="text-[10px] uppercase tracking-[0.15em] text-text-secondary mb-3">Add Custom Game</div>
            <div className="flex flex-col gap-2">
              <input
                value={exe}
                onChange={(e) => setExe(e.target.value)}
                placeholder="process_name.exe"
                className="bg-bg-elevated border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary"
              />
              <select
                value={genre}
                onChange={(e) => setGenre(e.target.value)}
                className="bg-bg-elevated border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary"
              >
                {GENRES.map((g) => (
                  <option key={g} value={g}>{g.replaceAll("_", " ").toUpperCase()}</option>
                ))}
              </select>
              <Button variant="primary" onClick={addGame}>Add Game</Button>
            </div>
            {customGames.length > 0 && (
              <div className="mt-3 flex flex-col gap-1">
                {customGames.map((g, i) => (
                  <div key={i} className="flex items-center justify-between text-[12px] text-text-secondary">
                    <span>{g.exe}</span>
                    <span className="text-text-muted text-[10px]">{g.genre}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

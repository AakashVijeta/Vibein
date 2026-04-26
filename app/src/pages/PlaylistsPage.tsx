import { useState } from "react";
import { useFadeIn } from "@/hooks/useFadeIn";
import { TrackList } from "@/components/TrackList";
import { Button } from "@/components/ui/Button";
import { Icon } from "@/components/ui/Icon";
import { useProfileStore } from "@/stores";
import { send, savePersisted } from "@/ipc/vibin-client";

export function PlaylistsPage() {
  const { liked, playlists, setPlaylists, setLiked } = useProfileStore();
  const [selected, setSelected] = useState<string>("liked");
  const [creating, setCreating] = useState(false);
  const [newName, setNewName]   = useState("");

  const createPlaylist = () => {
    if (!newName.trim()) return;
    const next = [...playlists, { id: crypto.randomUUID(), name: newName.trim(), tracks: [] }];
    setPlaylists(next);
    savePersisted("playlists", next);
    setNewName("");
    setCreating(false);
  };

  const current = selected === "liked"
    ? liked
    : playlists.find((p) => p.id === selected)?.tracks ?? [];

  const play = (i: number) => {
    send({ cmd: "play_playlist", tracks: current.slice(i).concat(current.slice(0, i)) });
  };

  const ref = useFadeIn();
  return (
    <div ref={ref} className="flex flex-col p-5 overflow-y-auto">
      <header className="mb-4">
        <h1 className="text-[22px] font-bold tracking-wide text-text-primary">PLAYLISTS</h1>
        <div className="h-[1px] bg-accent/40 my-2" />
      </header>

      <div className="flex flex-wrap items-center gap-2 mb-4">
        <button
          onClick={() => setSelected("liked")}
          className={`px-3 py-1.5 rounded-chip text-[11px] uppercase tracking-[0.15em] border
            ${selected === "liked" ? "bg-[color:var(--glow)] text-accent border-border-active" : "border-border-subtle text-text-secondary"}`}
        >
          ♥ Liked ({liked.length})
        </button>
        {playlists.map((p) => (
          <button
            key={p.id}
            onClick={() => setSelected(p.id)}
            className={`px-3 py-1.5 rounded-chip text-[11px] uppercase tracking-[0.15em] border
              ${selected === p.id ? "bg-[color:var(--glow)] text-accent border-border-active" : "border-border-subtle text-text-secondary"}`}
          >
            {p.name} ({p.tracks.length})
          </button>
        ))}
        <Button variant="outline" onClick={() => setCreating(true)}>
          <Icon name="add" /> NEW
        </Button>
      </div>

      {creating && (
        <div className="flex items-center gap-2 mb-4">
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Playlist name..."
            className="bg-bg-surface border border-border-subtle rounded px-3 py-2 text-[13px] text-text-primary flex-1"
          />
          <Button variant="primary" onClick={createPlaylist}>Create</Button>
        </div>
      )}

      <TrackList
        tracks={current}
        onPlay={play}
        onRemove={(i) => {
          if (selected === "liked") {
            const next = liked.filter((_, j) => j !== i);
            setLiked(next);
            savePersisted("liked", next);
          } else {
            const next = playlists.map((p) =>
              p.id === selected ? { ...p, tracks: p.tracks.filter((_, j) => j !== i) } : p);
            setPlaylists(next);
            savePersisted("playlists", next);
          }
        }}
      />
    </div>
  );
}

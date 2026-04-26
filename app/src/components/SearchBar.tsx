import { useEffect, useRef, useState } from "react";
import { Icon } from "./ui/Icon";
import { useUiStore } from "@/stores";
import { send } from "@/ipc/vibin-client";

export function SearchBar() {
  const [local, setLocal] = useState("");
  const { searchResults, isSearching, setSearching } = useUiStore();
  const debounce = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (debounce.current) clearTimeout(debounce.current);
    if (!local.trim()) return;
    setSearching(true);
    debounce.current = setTimeout(() => {
      send({ cmd: "search", query: local.trim() });
    }, 450);
    return () => { if (debounce.current) clearTimeout(debounce.current); };
  }, [local, setSearching]);

  return (
    <div className="relative">
      <div className="bg-bg-surface border border-border-subtle rounded-card px-4 py-2.5 flex items-center gap-3">
        <Icon name="search" className="text-text-muted" />
        <input
          type="text"
          value={local}
          onChange={(e) => setLocal(e.target.value)}
          placeholder="Search YouTube..."
          className="flex-1 bg-transparent outline-none text-text-primary text-[13px] placeholder:text-text-muted"
        />
        {local && (
          <button onClick={() => setLocal("")} className="text-text-muted hover:text-text-primary">
            <Icon name="close" />
          </button>
        )}
      </div>

      {local && (searchResults.length > 0 || isSearching) && (
        <div className="absolute left-0 right-0 top-full mt-2 bg-bg-surface border border-border-subtle rounded-card max-h-80 overflow-y-auto z-10">
          {isSearching && <div className="p-3 text-[12px] text-text-muted">Searching…</div>}
          {searchResults.map((r, i) => (
            <button
              key={i}
              onClick={() => {
                send({ cmd: "add_to_queue", title: r.title, artist: r.artist, tag: "search", play: true });
                setLocal("");
              }}
              className="w-full text-left px-3 py-2 flex items-center gap-3 hover:bg-bg-elevated"
            >
              <img src={r.thumb} className="w-10 h-10 rounded object-cover flex-shrink-0" />
              <div className="min-w-0">
                <div className="text-[13px] text-text-primary truncate">{r.title}</div>
                <div className="text-[11px] text-text-muted truncate">{r.artist}</div>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
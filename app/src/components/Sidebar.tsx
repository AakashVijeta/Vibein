import { Icon } from "./ui/Icon";
import { useUiStore } from "@/stores";

const ITEMS: { id: "home" | "queue" | "playlists" | "settings"; icon: string; label: string }[] = [
  { id: "home",      icon: "home",          label: "HOME" },
  { id: "queue",     icon: "queue_music",   label: "QUEUE" },
  { id: "playlists", icon: "library_music", label: "PLAYLISTS" },
  { id: "settings",  icon: "settings",      label: "SETTINGS" },
];

export function Sidebar() {
  const activePage = useUiStore((s) => s.activePage);
  const setPage    = useUiStore((s) => s.setPage);

  return (
    <nav className="w-16 bg-[#0e0e0e] border-r border-border-subtle flex flex-col items-center py-4 gap-6">
      <div className="w-9 h-9 rounded-btn flex items-center justify-center font-bold text-bg-base"
        style={{ background: "linear-gradient(135deg, var(--accent-primary), var(--accent-warm))" }}>
        V
      </div>
      <div className="flex flex-col gap-4 mt-2">
        {ITEMS.map(({ id, icon, label }) => (
          <button
            key={id}
            onClick={() => setPage(id)}
            title={label}
            className={`
              w-10 h-10 flex items-center justify-center rounded-btn transition-colors
              ${activePage === id
                ? "bg-[color:var(--glow)] text-accent border border-border-active"
                : "text-text-secondary hover:text-text-primary hover:bg-bg-elevated"}
            `}
          >
            <Icon name={icon} />
          </button>
        ))}
      </div>
    </nav>
  );
}

import { Icon } from "./ui/Icon";
import { useGameStore } from "@/stores";
import { windowControl } from "@/ipc/vibin-client";

export function TitleBar() {
  const game = useGameStore((s) => s.detectedGame);

  return (
    <header
      className="h-9 bg-[#0e0e0e] border-b border-border-subtle flex items-center justify-between px-4 select-none"
      style={{ WebkitAppRegion: "drag" } as React.CSSProperties}
    >
      <div className="flex items-center gap-2">
        <span
          className={`w-1.5 h-1.5 rounded-full ${game ? "bg-green-400" : "bg-text-muted"}`}
        />
        <span className="text-[11px] text-text-secondary tracking-wider">
          {game ? `${game.name.toUpperCase()} DETECTED` : "IDLE"}
        </span>
      </div>

      <div
        className="flex gap-1"
        style={{ WebkitAppRegion: "no-drag" } as React.CSSProperties}
      >
        <button
          title="Minimize"
          onClick={() => windowControl("minimize")}
          className="w-7 h-7 flex items-center justify-center hover:bg-bg-elevated rounded text-text-secondary"
        >
          <Icon name="remove" />
        </button>
        <button
          title="Maximize"
          onClick={() => windowControl("maximize")}
          className="w-7 h-7 flex items-center justify-center hover:bg-bg-elevated rounded text-text-secondary"
        >
          <Icon name="crop_square" />
        </button>
        <button
          title="Close"
          onClick={() => windowControl("close")}
          className="w-7 h-7 flex items-center justify-center hover:bg-red-500/20 hover:text-red-400 rounded text-text-secondary"
        >
          <Icon name="close" />
        </button>
      </div>
    </header>
  );
}

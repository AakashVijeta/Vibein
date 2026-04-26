import { Card } from "./ui/Card";
import { Icon } from "./ui/Icon";
import { Chip } from "./ui/Chip";
import { useGameStore } from "@/stores";

const GENRE_LABEL: Record<string, string> = {
  tactical_shooter: "Tactical Shooter",
  battle_royale:    "Battle Royale",
  action_rpg:       "Action RPG",
  open_world_rpg:   "Open-World RPG",
  chill_simulation: "Chill Sim",
  racing:           "Racing",
  horror:           "Horror",
  sports:           "Sports",
};

export function GameCard() {
  const game = useGameStore((s) => s.detectedGame);

  return (
    <Card className="p-4">
      <div className="flex items-center justify-between mb-3">
        <Chip active={!!game}>Active Game</Chip>
        <Icon name="sports_esports" className="text-text-muted" />
      </div>
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg flex items-center justify-center"
          style={{ background: "linear-gradient(135deg, rgba(255,107,53,0.2), rgba(247,201,72,0.1))" }}>
          <Icon name="sports_esports" />
        </div>
        <div>
          <div className="text-text-primary text-[15px] font-semibold">
            {game?.name ?? "No Game"}
          </div>
          <div className="text-text-muted text-[11px]">
            {game ? (GENRE_LABEL[game.genre] ?? game.genre) : "Waiting for process…"}
          </div>
        </div>
      </div>
    </Card>
  );
}

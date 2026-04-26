import { useEffect } from "react";
import { TitleBar }  from "./components/TitleBar";
import { Sidebar }   from "./components/Sidebar";
import { PlayerBar } from "./components/PlayerBar";
import { HomePage }       from "./pages/HomePage";
import { QueuePage }      from "./pages/QueuePage";
import { PlaylistsPage }  from "./pages/PlaylistsPage";
import { SettingsPage }   from "./pages/SettingsPage";
import { subscribe, send, loadPersisted } from "./ipc/vibin-client";
import { handleEvent } from "./ipc/dispatch";
import { useUiStore, useProfileStore } from "./stores";
import type { Track, Playlist, CustomGame, Profile } from "./ipc/types";

export default function App() {
  const activePage = useUiStore((s) => s.activePage);
  const { setLiked, setPlaylists, setHistory, setCustomGames, setProfile } = useProfileStore();

  useEffect(() => {
    // Subscribe to Python events
    const unsub = subscribe(handleEvent);

    // Load persisted data, then request backend state
    (async () => {
      const [liked, playlists, history, customGames, profile] = await Promise.all([
        loadPersisted<Track[]>("liked"),
        loadPersisted<Playlist[]>("playlists"),
        loadPersisted<Track[]>("history"),
        loadPersisted<CustomGame[]>("custom-games"),
        loadPersisted<Profile>("profile"),
      ]);
      setLiked(liked ?? []);
      setPlaylists(playlists ?? []);
      setHistory(history ?? []);
      setCustomGames(customGames ?? []);
      setProfile(profile ?? { artists: {}, tags: {}, tracks_played: 0, last_updated: 0 });

      send({ cmd: "get_state" });
    })();

    return unsub;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="h-screen w-screen flex flex-col bg-bg-base">
      <TitleBar />
      <div className="flex-1 flex min-h-0">
        <Sidebar />
        <main className="flex-1 min-w-0 flex flex-col">
          {activePage === "home"      && <HomePage />}
          {activePage === "queue"     && <QueuePage />}
          {activePage === "playlists" && <PlaylistsPage />}
          {activePage === "settings"  && <SettingsPage />}
        </main>
      </div>
      <PlayerBar />
    </div>
  );
}

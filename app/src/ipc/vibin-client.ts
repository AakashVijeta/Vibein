import type { ClientCommand, ServerEvent, VibinBridge } from "./types";

function getBridge(): VibinBridge {
  if (typeof window === "undefined" || !window.vibin) {
    throw new Error("window.vibin not available — preload did not run");
  }
  return window.vibin;
}

export function send(cmd: ClientCommand): void {
  getBridge().send(cmd);
}

export function subscribe(listener: (e: ServerEvent) => void): () => void {
  return getBridge().onEvent(listener);
}

export const windowControl = (a: "minimize" | "maximize" | "close") =>
  getBridge().windowControl(a);

export const loadPersisted = <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile") =>
  getBridge().loadPersisted<T>(key);

export const savePersisted = <T>(key: "liked" | "playlists" | "history" | "custom-games" | "profile", value: T) =>
  getBridge().savePersisted<T>(key, value);

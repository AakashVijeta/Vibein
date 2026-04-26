const { app, BrowserWindow, ipcMain, globalShortcut } = require("electron");
const path   = require("path");
const fs     = require("fs");
const { spawn } = require("child_process");

let mainWindow = null;
let pyProcess  = null;


// -----------------------------------------------------------------------
// SETTINGS PERSISTENCE
// Saves volume and vibe_lock to disk so they survive app restarts.
// -----------------------------------------------------------------------

const SETTINGS_DEFAULTS = { volume: 80, vibe_lock: null, shuffle: false, repeat: "off" };

function settingsPath() {
  return path.join(app.getPath("userData"), "vibn-settings.json");
}

function loadSettings() {
  try {
    const raw = fs.readFileSync(settingsPath(), "utf8");
    return { ...SETTINGS_DEFAULTS, ...JSON.parse(raw) };
  } catch {
    return { ...SETTINGS_DEFAULTS };
  }
}

function saveSettings(patch) {
  try {
    const current = loadSettings();
    fs.writeFileSync(settingsPath(), JSON.stringify({ ...current, ...patch }));
  } catch (e) {
    console.error("[vibe'n] Failed to save settings:", e);
  }
}


// -----------------------------------------------------------------------
// DATA PERSISTENCE (liked, playlists, history, custom games)
// -----------------------------------------------------------------------

function dataPath(name) {
  return path.join(app.getPath("userData"), `vibn-${name}.json`);
}

function loadJSON(name, fallback) {
  try { return JSON.parse(fs.readFileSync(dataPath(name), "utf8")); }
  catch { return fallback; }
}

function saveJSON(name, data) {
  try { fs.writeFileSync(dataPath(name), JSON.stringify(data)); }
  catch (e) { console.error(`[vibe'n] save ${name}:`, e); }
}


// -----------------------------------------------------------------------
// WINDOW
// -----------------------------------------------------------------------

function createWindow() {
  mainWindow = new BrowserWindow({
    width:           980,
    height:          640,
    minWidth:        780,
    minHeight:       520,
    resizable:       true,
    frame:           false,
    backgroundColor: "#121212",
    webPreferences: {
      preload:          path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration:  false,
    },
  });

  if (process.env.VIBIN_DEV === "1") {
    mainWindow.loadURL("http://localhost:5173");
    mainWindow.webContents.openDevTools({ mode: "detach" });
  } else {
    mainWindow.loadFile(path.join(__dirname, "../app/dist/index.html"));
  }

  mainWindow.on("closed", () => { mainWindow = null; });
}


// -----------------------------------------------------------------------
// PYTHON BACKEND
// -----------------------------------------------------------------------

function startPython() {
  /**
   * Spawns the Python backend as a child process.
   * In dev: runs python/main.py directly.
   * In production: runs the bundled vibn-backend.exe from PyInstaller.
   */

  const isPacked = app.isPackaged;
  let cmd, args, cwd;

  if (isPacked) {
    // Production: bundled exe sits in resources/python/vibn-backend/vibn-backend.exe
    const exePath = path.join(process.resourcesPath, "python", "vibn-backend", "vibn-backend.exe");
    cmd  = exePath;
    args = ["--ui-mode"];
    cwd  = path.dirname(exePath);
  } else {
    // Dev: run Python script directly
    cmd  = "python";
    args = [path.join(__dirname, "../python/main.py"), "--ui-mode"];
    cwd  = path.resolve(path.join(__dirname, "../python"));
  }

  pyProcess = spawn(cmd, args, {
    cwd:  cwd,
    env:  { ...process.env, PYTHONPATH: cwd },
    stdio: ["pipe", "pipe", "pipe"],
  });

  // Handle JSON messages from Python → send to renderer
  let buffer = "";
  pyProcess.stdout.on("data", (data) => {
    buffer += data.toString();
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep incomplete line in buffer

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("{")) continue; // skip non-JSON lines

      try {
        const msg = JSON.parse(trimmed);
        if (mainWindow) {
          mainWindow.webContents.send("from-python", msg);
        }
      } catch (e) {
        // Not JSON — ignore (Python print() debug output etc.)
      }
    }
  });

  pyProcess.stderr.on("data", (data) => {
    console.error("[Python]", data.toString());
  });

  pyProcess.on("close", (code) => {
    console.log(`[vibe'n] Python process exited with code ${code}`);
  });
}

function sendToPython(msg) {
  /**
   * Sends a JSON command to Python via stdin.
   * Python's main.py reads these and acts on them.
   */
  if (pyProcess && pyProcess.stdin.writable) {
    pyProcess.stdin.write(JSON.stringify(msg) + "\n");
  }
}


// -----------------------------------------------------------------------
// IPC — messages from renderer → main → python
// -----------------------------------------------------------------------

// Window controls (since we have a frameless window)
ipcMain.on("window-minimize", () => mainWindow?.minimize());
ipcMain.on("window-maximize", () => {
  if (!mainWindow) return;
  mainWindow.isMaximized() ? mainWindow.unmaximize() : mainWindow.maximize();
});
ipcMain.on("window-close", () => app.quit());

// Commands from the UI forwarded to Python
// Also persist volume/vibe_lock changes and restore them when the renderer boots.
ipcMain.on("to-python", (_, msg) => {
  sendToPython(msg);

  if (msg.cmd === "set_volume")     saveSettings({ volume:    msg.volume });
  if (msg.cmd === "set_vibe_lock" && msg.tier !== undefined)  saveSettings({ vibe_lock: msg.tier });
  if (msg.cmd === "toggle_shuffle") {
    const s = loadSettings();
    saveSettings({ shuffle: !s.shuffle });
  }
  if (msg.cmd === "set_repeat")     saveSettings({ repeat:  msg.mode });

  if (msg.cmd === "get_state") {
    const s = loadSettings();
    if (mainWindow) {
      mainWindow.webContents.send("from-python", { event: "volume", value: s.volume });
    }
    setTimeout(() => {
      sendToPython({ cmd: "set_volume",    volume: s.volume  });
      sendToPython({ cmd: "restore_prefs", vibe_lock: s.vibe_lock, shuffle: s.shuffle, repeat: s.repeat });
      const games = loadJSON("custom-games", []);
      for (const g of games) {
        sendToPython({ cmd: "add_custom_game", exe: g.exe, name: g.name, genre: g.genre });
      }
    }, 300);
  }
});


// -----------------------------------------------------------------------
// DATA IPC (liked, playlists, history, custom games)
// -----------------------------------------------------------------------

ipcMain.handle("load-liked",     ()  => loadJSON("liked", []));
ipcMain.on(    "save-liked",     (_, d) => saveJSON("liked", d));
ipcMain.handle("load-playlists", ()  => loadJSON("playlists", []));
ipcMain.on(    "save-playlists", (_, d) => saveJSON("playlists", d));
ipcMain.handle("load-history",   ()  => loadJSON("history", []));
ipcMain.on(    "save-history",   (_, d) => saveJSON("history", d));
ipcMain.handle("load-custom-games", ()  => loadJSON("custom-games", []));
ipcMain.on(    "save-custom-games", (_, d) => saveJSON("custom-games", d));
ipcMain.handle("load-profile",      ()  => loadJSON("profile", { artists: {}, tags: {}, tracks_played: 0, last_updated: 0 }));
ipcMain.on(    "save-profile",      (_, d) => saveJSON("profile", d));


// -----------------------------------------------------------------------
// APP LIFECYCLE
// -----------------------------------------------------------------------

app.whenReady().then(() => {
  createWindow();
  startPython();

  // Media key support — works with earphone/headphone inline controls
  globalShortcut.register("MediaPlayPause",     () => sendToPython({ cmd: "play_pause" }));
  globalShortcut.register("MediaNextTrack",     () => sendToPython({ cmd: "next_track" }));
  globalShortcut.register("MediaPreviousTrack", () => sendToPython({ cmd: "prev_track" }));
});

app.on("window-all-closed", () => {
  globalShortcut.unregisterAll();
  if (pyProcess) pyProcess.kill();
  app.quit();
});
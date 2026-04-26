const { contextBridge, ipcRenderer } = require("electron");

const bridge = {
  send(cmd) { ipcRenderer.send("to-python", cmd); },

  onEvent(listener) {
    const wrapped = (_event, payload) => {
      try { listener(payload); } catch (e) { console.error("[vibin] listener error:", e); }
    };
    ipcRenderer.on("from-python", wrapped);
    return () => ipcRenderer.removeListener("from-python", wrapped);
  },

  windowControl(action) {
    ipcRenderer.send(`window-${action}`);
  },

  loadPersisted(key) { return ipcRenderer.invoke(`load-${key}`); },
  savePersisted(key, value) { ipcRenderer.send(`save-${key}`, value); },
};

contextBridge.exposeInMainWorld("vibin", bridge);

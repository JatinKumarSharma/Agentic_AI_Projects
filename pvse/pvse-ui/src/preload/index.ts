/**
 * Electron Preload Script
 * Exposes safe APIs to the renderer process via contextBridge.
 */

import { contextBridge, ipcRenderer, IpcRendererEvent } from "electron";

// Expose protected APIs to the renderer
contextBridge.exposeInMainWorld("electronAPI", {
  getApiBase: () => ipcRenderer.invoke("get-api-base"),
  onApiBase: (callback: (base: string) => void) => {
    const listener = (_event: IpcRendererEvent, base: string) => callback(base);
    ipcRenderer.on("api-base", listener);
    return () => ipcRenderer.removeListener("api-base", listener);
  },
  openExternal: (url: string) => ipcRenderer.invoke("open-external", url),
});

declare global {
  interface Window {
    electronAPI: {
      getApiBase: () => Promise<string>;
      onApiBase: (callback: (base: string) => void) => () => void;
      openExternal: (url: string) => Promise<void>;
    };
    __PVSE_API_BASE__?: string;
  }
}

/**
 * PVSE Studio - Electron Preload Script
 * Exposes safe APIs to the renderer process via contextBridge
 */

import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('electronAPI', {
  openFile: () => ipcRenderer.invoke('dialog:openFile'),
  saveFile: (defaultPath: string) => ipcRenderer.invoke('dialog:saveFile', defaultPath),
  getVersion: () => ipcRenderer.invoke('app:getVersion'),
  getPlatform: () => ipcRenderer.invoke('app:getPlatform'),
  onFileChosen: (callback: (filePath: string) => void) => {
    const listener = (_event: Electron.IpcRendererEvent, filePath: string) => callback(filePath);
    ipcRenderer.on('menu:fileChosen', listener);
    return () => ipcRenderer.removeListener('menu:fileChosen', listener);
  },
  onDeepLink: (callback: (link: string) => void) => {
    const listener = (_event: Electron.IpcRendererEvent, link: string) => callback(link);
    ipcRenderer.on('deep:link', listener);
    return () => ipcRenderer.removeListener('deep:link', listener);
  },
});

declare global {
  interface Window {
    electronAPI: {
      openFile: () => Promise<string | undefined>;
      saveFile: (defaultPath: string) => Promise<string | undefined>;
      getVersion: () => Promise<string>;
      getPlatform: () => Promise<string>;
      onFileChosen: (callback: (filePath: string) => void) => () => void;
      onDeepLink: (callback: (link: string) => void) => () => void;
    };
  }
}
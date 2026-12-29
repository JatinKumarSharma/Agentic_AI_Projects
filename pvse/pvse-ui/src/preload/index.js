/**
 * Electron Preload Script
 * Exposes safe APIs to the renderer process via contextBridge.
 */
import { contextBridge, ipcRenderer } from "electron";
// Expose protected APIs to the renderer
contextBridge.exposeInMainWorld("electronAPI", {
    getApiBase: function () { return ipcRenderer.invoke("get-api-base"); },
    onApiBase: function (callback) {
        var listener = function (_event, base) { return callback(base); };
        ipcRenderer.on("api-base", listener);
        return function () { return ipcRenderer.removeListener("api-base", listener); };
    },
    openExternal: function (url) { return ipcRenderer.invoke("open-external", url); },
});

/**
 * Electron Preload Script
 * Exposes safe APIs to the renderer process via contextBridge.
 */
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
export {};

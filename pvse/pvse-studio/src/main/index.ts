/**
 * PVSE Studio - Electron Main Process
 * Manages the application window and bridges communication
 */

import {
  app,
  BrowserWindow,
  ipcMain,
  dialog,
  Menu,
  MenuItemConstructorOptions,
  screen,
  session,
  shell,
  WebContents,
} from 'electron';
import fs from 'fs';
import path from 'path';
import {
  apiBaseUrl,
  bundledEngineRoot,
  DesktopServer,
  EngineHandle,
  ensureEngine,
  findRepoRoot,
  pickFreePort,
  startDesktopServer,
  stopEngine,
  waitForApi,
} from './runtime';
import {
  ALLOWED_PERMISSIONS,
  contentSecurityPolicy,
  parseDeepLink,
  SHELL,
  SHORTCUTS,
  WINDOW_CONFIG,
} from './shell-config';

function resolveIconPath(): string {
  const candidates = [
    path.join(__dirname, '..', 'renderer', 'icon.png'),
    path.join(app.getAppPath(), 'src', 'renderer', 'assets', 'icon.png'),
  ];
  return candidates.find((candidate) => fs.existsSync(candidate)) ?? candidates[0];
}

function devServerUrl(): string | null {
  const flag = process.argv.find((arg) => arg.startsWith('--dev-server='));
  if (flag) return flag.slice('--dev-server='.length);
  if (process.env.NODE_ENV === 'development' && process.env.ELECTRON_RENDERER_URL) {
    return process.env.ELECTRON_RENDERER_URL;
  }
  return null;
}

function splashHtml(): string {
  let icon = '';
  try {
    const png = fs.readFileSync(resolveIconPath());
    icon = `<img src="data:image/png;base64,${png.toString('base64')}" width="96" height="96" alt="" />`;
  } catch {
    icon = '';
  }
  return `<!doctype html><html lang="en"><head><meta charset="utf-8" />
<title>PVSE Studio</title>
<style>
  html, body { height: 100%; margin: 0; }
  body {
    display: flex; align-items: center; justify-content: center;
    background: #F6F1E7; color: #1B1A17;
    font-family: Georgia, 'Times New Roman', serif;
  }
  main { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 24px; text-align: center; }
  img { border-radius: 16px; box-shadow: 0 6px 18px rgba(27, 26, 23, 0.16); }
  h1 { margin: 0; font-size: 26px; font-weight: 600; letter-spacing: 0.01em; }
  p { margin: 0; font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 14px; color: #5c564c; }
  .tick { width: 34px; height: 4px; border-radius: 2px; background: #EAB308; }
  @media (prefers-reduced-motion: no-preference) {
    .tick { animation: pulse 1.4s ease-in-out infinite; }
    @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
  }
</style></head>
<body><main>${icon}<h1>PVSE Studio</h1><div class="tick"></div><p>Starting the engine and studio&hellip;</p></main></body></html>`;
}

let mainWindow: BrowserWindow | null = null;
let desktopServer: DesktopServer | null = null;
let engineHandle: EngineHandle | null = null;
let loading: Promise<void> | null = null;

interface WindowState {
  x?: number;
  y?: number;
  width: number;
  height: number;
  maximized?: boolean;
}

const DEFAULT_WINDOW: WindowState = {
  width: WINDOW_CONFIG.defaultWidth,
  height: WINDOW_CONFIG.defaultHeight,
};

function windowStateFile(): string {
  return path.join(app.getPath('userData'), WINDOW_CONFIG.stateFile);
}

function isOnDisplay(state: WindowState): boolean {
  if (state.x === undefined || state.y === undefined) return true;
  const { x, y } = state;
  return screen.getAllDisplays().some(({ workArea }) =>
    x < workArea.x + workArea.width - 80 &&
    x + state.width > workArea.x + 80 &&
    y >= workArea.y - 40 &&
    y < workArea.y + workArea.height - 80,
  );
}

function loadWindowState(): WindowState {
  try {
    const raw = JSON.parse(fs.readFileSync(windowStateFile(), 'utf8')) as Partial<WindowState>;
    if (typeof raw.width !== 'number' || typeof raw.height !== 'number') return { ...DEFAULT_WINDOW };
    const state: WindowState = {
      x: typeof raw.x === 'number' ? Math.round(raw.x) : undefined,
      y: typeof raw.y === 'number' ? Math.round(raw.y) : undefined,
      width: Math.max(WINDOW_CONFIG.minWidth, Math.round(raw.width)),
      height: Math.max(WINDOW_CONFIG.minHeight, Math.round(raw.height)),
      maximized: Boolean(raw.maximized),
    };
    return isOnDisplay(state) ? state : { ...DEFAULT_WINDOW };
  } catch {
    return { ...DEFAULT_WINDOW };
  }
}

function trackWindowState(win: BrowserWindow): void {
  let timer: NodeJS.Timeout | null = null;
  const write = (): void => {
    if (win.isDestroyed()) return;
    const bounds = win.getNormalBounds();
    const state: WindowState = {
      x: Math.round(bounds.x),
      y: Math.round(bounds.y),
      width: Math.round(bounds.width),
      height: Math.round(bounds.height),
      maximized: win.isMaximized(),
    };
    try {
      fs.mkdirSync(path.dirname(windowStateFile()), { recursive: true });
      fs.writeFileSync(windowStateFile(), JSON.stringify(state));
    } catch (err) {
      console.error('[pvse] could not save window state:', err);
    }
  };
  const schedule = (): void => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(write, 300);
  };
  win.on('resize', schedule);
  win.on('move', schedule);
  win.on('maximize', schedule);
  win.on('unmaximize', schedule);
  win.on('close', () => {
    if (timer) clearTimeout(timer);
    write();
  });
}

function createWindow(): void {
  const state = loadWindowState();
  const positioned = state.x !== undefined && state.y !== undefined;
  mainWindow = new BrowserWindow({
    x: state.x,
    y: state.y,
    width: state.width,
    height: state.height,
    minWidth: WINDOW_CONFIG.minWidth,
    minHeight: WINDOW_CONFIG.minHeight,
    center: !positioned,
    show: false,
    icon: resolveIconPath(),
    backgroundColor: WINDOW_CONFIG.backgroundColor,
    titleBarStyle: 'default',
    webPreferences: {
      preload: path.join(__dirname, '..', 'preload', 'index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      devTools: Boolean(devServerUrl()) || process.env.NODE_ENV === 'development',
    },
  });
  trackWindowState(mainWindow);
  if (state.maximized) mainWindow.maximize();
  mainWindow.webContents.on('did-finish-load', () => {
    const pending = pendingDeepLink;
    pendingDeepLink = null;
    sendDeepLink(pending);
  });

  mainWindow.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(splashHtml())}`);

  mainWindow.once('ready-to-show', () => {
    mainWindow?.show();
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

let pendingDeepLink: string | null = null;

function sendDeepLink(link: string | null): void {
  if (!link) return;
  if (mainWindow && !mainWindow.isDestroyed() && !mainWindow.webContents.isLoading()) {
    mainWindow.webContents.send('deep:link', link);
  } else {
    pendingDeepLink = link;
  }
}

function isAllowedShellUrl(url: string): boolean {
  if (url.startsWith('data:text/html') || url === 'about:blank') return true;
  const dev = devServerUrl();
  if (dev && url.startsWith(dev)) return true;
  const desktop = desktopServer?.url;
  return Boolean(desktop && url.startsWith(desktop));
}

function configureSecurity(): void {
  const ses = session.defaultSession;
  ses.setPermissionRequestHandler((_wc, permission, callback) => {
    callback(ALLOWED_PERMISSIONS.has(permission));
  });
  ses.setPermissionCheckHandler((_wc, permission) => ALLOWED_PERMISSIONS.has(permission));
  const csp = contentSecurityPolicy(Boolean(devServerUrl()));
  if (csp) {
    ses.webRequest.onHeadersReceived((details, callback) => {
      if (!/^http:\/\/127\.0\.0\.1:/.test(details.url)) {
        callback({ responseHeaders: details.responseHeaders });
        return;
      }
      callback({
        responseHeaders: { ...details.responseHeaders, 'Content-Security-Policy': [csp] },
      });
    });
  }
}

function handleDeepLinks(): void {
  if (process.defaultApp && process.argv.length >= 2) {
    app.setAsDefaultProtocolClient(SHELL.protocol, process.execPath, [path.resolve(process.argv[1])]);
  } else {
    app.setAsDefaultProtocolClient(SHELL.protocol);
  }
  sendDeepLink(parseDeepLink(process.argv));
  app.on('open-url', (event, url) => {
    event.preventDefault();
    sendDeepLink(parseDeepLink([url]));
  });
}

function openAudioFromMenu(): void {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const filePaths = dialog.showOpenDialogSync(mainWindow, {
    title: 'Open Audio File',
    properties: ['openFile'],
    filters: [
      { name: 'Audio Files', extensions: ['wav', 'mp3', 'ogg', 'flac'] },
      { name: 'All Files', extensions: ['*'] },
    ],
  });
  if (filePaths?.[0]) mainWindow.webContents.send('menu:fileChosen', filePaths[0]);
}

function buildMenu(): void {
  const dev = Boolean(devServerUrl()) || process.env.NODE_ENV === 'development';
  const template: MenuItemConstructorOptions[] = [
    ...(process.platform === 'darwin'
      ? ([
          {
            label: app.name,
            submenu: [
              { role: 'about' },
              { type: 'separator' },
              { role: 'hide' },
              { role: 'hideOthers' },
              { role: 'unhide' },
              { type: 'separator' },
              { role: 'quit' },
            ],
          },
        ] as MenuItemConstructorOptions[])
      : []),
    {
      label: '&File',
      submenu: [
        { label: 'Open Audio File…', accelerator: SHORTCUTS.openAudio, click: openAudioFromMenu },
        { type: 'separator' },
        process.platform === 'darwin'
          ? { role: 'close' }
          : { role: 'quit', label: `Quit ${SHELL.productName}`, accelerator: SHORTCUTS.quit },
      ],
    },
    {
      label: '&Edit',
      submenu: [
        { role: 'undo' },
        { role: 'redo' },
        { type: 'separator' },
        { role: 'cut' },
        { role: 'copy' },
        { role: 'paste' },
        { role: 'selectAll' },
      ],
    },
    {
      label: '&View',
      submenu: [
        { role: 'reload' },
        { role: 'forceReload' },
        ...(dev ? ([{ role: 'toggleDevTools' }] as MenuItemConstructorOptions[]) : []),
        { type: 'separator' },
        { role: 'resetZoom', accelerator: SHORTCUTS.zoomReset },
        { role: 'zoomIn' },
        { role: 'zoomOut' },
        { type: 'separator' },
        { role: 'togglefullscreen', accelerator: SHORTCUTS.fullscreen },
      ],
    },
    {
      label: '&Help',
      submenu: [
        {
          label: 'About PVSE Studio',
          click: () => {
            const options = {
              type: 'info' as const,
              title: 'About PVSE Studio',
              message: `PVSE Studio ${app.getVersion()}`,
              detail:
                'Builds finished videos on this PC: vector animation, building and house visualisation, and 3D characters.',
              buttons: ['OK'],
            };
            if (mainWindow && !mainWindow.isDestroyed()) void dialog.showMessageBox(mainWindow, options);
            else void dialog.showMessageBox(options);
          },
        },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

async function loadStudio(): Promise<void> {
  let apiBase = apiBaseUrl();
  const bundled = app.isPackaged ? bundledEngineRoot(process.resourcesPath) : null;
  if (!(await waitForApi(apiBase, 800))) {
    const root = bundled ?? findRepoRoot(process.env.PVSE_ROOT || app.getAppPath());
    if (bundled && !process.env.PVSE_API_URL && !process.env.PVSE_API_PORT) {
      apiBase = `http://127.0.0.1:${await pickFreePort()}`;
    }
    const userData = app.getPath('userData');
    const options = bundled
      ? {
          dataDir: process.env.PVSE_DATA_DIR || path.join(userData, 'data'),
          logFile: path.join(userData, 'logs', 'engine.log'),
        }
      : {};
    engineHandle = await ensureEngine(root, apiBase, 45000, options);
    if (!engineHandle.ready) {
      const message = engineHandle.error ?? 'unknown error';
      console.error(`[pvse] engine unavailable: ${message}`);
      if (bundled) {
        dialog.showErrorBox(
          'PVSE Studio could not start its engine',
          `${message}\n\nLog file: ${options.logFile ?? path.join(userData, 'logs', 'engine.log')}`,
        );
      }
    }
  }

  if (!mainWindow || mainWindow.isDestroyed()) return;

  const devUrl = devServerUrl();
  if (devUrl) {
    await mainWindow.loadURL(devUrl);
    return;
  }

  if (!desktopServer) {
    desktopServer = await startDesktopServer(path.join(__dirname, '..', 'renderer'), apiBase);
  }
  await mainWindow.loadURL(desktopServer.url);
}

function boot(): void {
  createWindow();
  loading = loadStudio().catch((err) => {
    console.error('[pvse] failed to load studio:', err);
  });
}

function shutdown(): void {
  stopEngine(engineHandle);
  engineHandle = null;
  const server = desktopServer;
  desktopServer = null;
  if (server) void server.close();
}

app.setName(SHELL.productName);
app.setAppUserModelId(SHELL.appId);

app.on('web-contents-created', (_event, contents: WebContents) => {
  contents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) void shell.openExternal(url);
    return { action: 'deny' };
  });
  contents.on('will-navigate', (event, url) => {
    if (isAllowedShellUrl(url)) return;
    event.preventDefault();
    if (/^https?:\/\//i.test(url)) void shell.openExternal(url);
  });
  contents.on('will-attach-webview', (event) => event.preventDefault());
});

const hasSingleInstanceLock = app.requestSingleInstanceLock();
if (!hasSingleInstanceLock) {
  app.quit();
} else {
  app.on('second-instance', (_event, argv) => {
    if (!mainWindow) return;
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
    sendDeepLink(parseDeepLink(argv));
  });
}

app.whenReady().then(() => {
  if (!hasSingleInstanceLock) return;
  configureSecurity();
  handleDeepLinks();
  buildMenu();
  boot();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) boot();
  });
});

app.on('before-quit', shutdown);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

// ============================================================================
// IPC Handlers
// ============================================================================

ipcMain.handle('dialog:openFile', async () => {
  const result = await dialog.showOpenDialog(mainWindow!, {
    properties: ['openFile'],
    filters: [
      { name: 'Audio Files', extensions: ['wav', 'mp3', 'ogg', 'flac'] },
      { name: 'All Files', extensions: ['*'] },
    ],
  });
  return result.filePaths[0];
});

ipcMain.handle('dialog:saveFile', async (_, defaultPath: string) => {
  const result = await dialog.showSaveDialog(mainWindow!, {
    defaultPath,
    filters: [
      { name: 'Video Files', extensions: ['mp4', 'mov', 'webm'] },
      { name: 'All Files', extensions: ['*'] },
    ],
  });
  return result.filePath;
});

ipcMain.handle('app:getVersion', () => app.getVersion());
ipcMain.handle('app:getPlatform', () => process.platform);

export { loading };

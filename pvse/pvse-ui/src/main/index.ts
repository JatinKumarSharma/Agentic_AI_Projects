/**
 * Electron Main Process
 * Manages the application window, embeds the FastAPI backend,
 * and bridges communication between the renderer and Python API.
 */

import { app, BrowserWindow, ipcMain, screen } from "electron";
import path from "path";
import { spawn, ChildProcess } from "child_process";
import fs from "fs";
import os from "os";

let mainWindow: BrowserWindow | null = null;
let pythonProcess: ChildProcess | null = null;
const API_PORT = 8000;
const API_BASE = `http://127.0.0.1:${API_PORT}/api/v1`;

// ---------------------------------------------------------------------------
// Python backend management
// ---------------------------------------------------------------------------

function getPythonExecutable(): string {
  // In production, Python is bundled with the app
  if (process.resourcesPath) {
    const possiblePaths = [
      path.join(process.resourcesPath, "python", "python.exe"),
      path.join(process.resourcesPath, "python", "bin", "python3"),
      path.join(__dirname, "python-backend", "venv", "bin", "python"),
      path.join(__dirname, "python-backend", "venv", "Scripts", "python.exe"),
    ];
    for (const p of possiblePaths) {
      if (fs.existsSync(p)) return p;
    }
  }
  // Development: use system python
  return process.platform === "win32" ? "python" : "python3";
}

function startPythonBackend(): void {
  const pythonExe = getPythonExecutable();
  const backendDir = path.join(__dirname, "python-backend");
  const mainPy = path.join(backendDir, "main.py");

  if (!fs.existsSync(mainPy)) {
    console.error("Python backend main.py not found at:", mainPy);
    return;
  }

  pythonProcess = spawn(pythonExe, [mainPy], {
    cwd: backendDir,
    env: {
      ...process.env,
      PVSE_API_PORT: String(API_PORT),
      PVSE_API_HOST: "127.0.0.1",
      PVSE_DEBUG: "true",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });

  pythonProcess.stdout?.on("data", (data) => {
    console.log(`[Python] ${data}`);
  });

  pythonProcess.stderr?.on("data", (data) => {
    console.error(`[Python Err] ${data}`);
  });

  pythonProcess.on("exit", (code) => {
    console.log(`Python backend exited with code ${code}`);
    pythonProcess = null;
  });
}

function stopPythonBackend(): void {
  if (pythonProcess && !pythonProcess.killed) {
    pythonProcess.kill();
  }
}

// ---------------------------------------------------------------------------
// Window creation
// ---------------------------------------------------------------------------

function createWindow(): void {
  const { width, height } = screen.getPrimaryDisplay().workAreaSize;

  mainWindow = new BrowserWindow({
    width: Math.min(1400, width),
    height: Math.min(900, height),
    minWidth: 1000,
    minHeight: 700,
    center: true,
    show: false,
    titleBarStyle: "default",
    webPreferences: {
      preload: path.join(__dirname, "preload", "index.js"),
      contextIsolation: true,
      nodeIntegration: false,
      devTools: process.env.NODE_ENV === "development" ? true : false,
    },
  });

  // Load the Vite dev server in development, or the built files in production
  if (process.env.NODE_ENV === "development" && process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "..", "renderer", "dist", "index.html"));
  }

  mainWindow.once("ready-to-show", () => {
    mainWindow?.show();
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });

  // Expose API base to preload
  mainWindow.webContents.on("did-finish-load", () => {
    mainWindow?.webContents.send("api-base", API_BASE);
  });
}

// ---------------------------------------------------------------------------
// App lifecycle
// ---------------------------------------------------------------------------

app.whenReady().then(() => {
  startPythonBackend();
  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  stopPythonBackend();
  if (process.platform !== "darwin") app.quit();
});

app.on("before-quit", () => {
  stopPythonBackend();
});

// ---------------------------------------------------------------------------
// IPC handlers (renderer -> main)
// ---------------------------------------------------------------------------

ipcMain.handle("get-api-base", () => API_BASE);
ipcMain.handle("open-external", async (_event, url: string) => {
  const { shell } = require("electron");
  await shell.openExternal(url);
});

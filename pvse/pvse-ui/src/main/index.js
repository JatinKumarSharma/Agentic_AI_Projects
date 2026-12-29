/**
 * Electron Main Process
 * Manages the application window, embeds the FastAPI backend,
 * and bridges communication between the renderer and Python API.
 */
var __assign = (this && this.__assign) || function () {
    __assign = Object.assign || function(t) {
        for (var s, i = 1, n = arguments.length; i < n; i++) {
            s = arguments[i];
            for (var p in s) if (Object.prototype.hasOwnProperty.call(s, p))
                t[p] = s[p];
        }
        return t;
    };
    return __assign.apply(this, arguments);
};
var __awaiter = (this && this.__awaiter) || function (thisArg, _arguments, P, generator) {
    function adopt(value) { return value instanceof P ? value : new P(function (resolve) { resolve(value); }); }
    return new (P || (P = Promise))(function (resolve, reject) {
        function fulfilled(value) { try { step(generator.next(value)); } catch (e) { reject(e); } }
        function rejected(value) { try { step(generator["throw"](value)); } catch (e) { reject(e); } }
        function step(result) { result.done ? resolve(result.value) : adopt(result.value).then(fulfilled, rejected); }
        step((generator = generator.apply(thisArg, _arguments || [])).next());
    });
};
var __generator = (this && this.__generator) || function (thisArg, body) {
    var _ = { label: 0, sent: function() { if (t[0] & 1) throw t[1]; return t[1]; }, trys: [], ops: [] }, f, y, t, g = Object.create((typeof Iterator === "function" ? Iterator : Object).prototype);
    return g.next = verb(0), g["throw"] = verb(1), g["return"] = verb(2), typeof Symbol === "function" && (g[Symbol.iterator] = function() { return this; }), g;
    function verb(n) { return function (v) { return step([n, v]); }; }
    function step(op) {
        if (f) throw new TypeError("Generator is already executing.");
        while (g && (g = 0, op[0] && (_ = 0)), _) try {
            if (f = 1, y && (t = op[0] & 2 ? y["return"] : op[0] ? y["throw"] || ((t = y["return"]) && t.call(y), 0) : y.next) && !(t = t.call(y, op[1])).done) return t;
            if (y = 0, t) op = [op[0] & 2, t.value];
            switch (op[0]) {
                case 0: case 1: t = op; break;
                case 4: _.label++; return { value: op[1], done: false };
                case 5: _.label++; y = op[1]; op = [0]; continue;
                case 7: op = _.ops.pop(); _.trys.pop(); continue;
                default:
                    if (!(t = _.trys, t = t.length > 0 && t[t.length - 1]) && (op[0] === 6 || op[0] === 2)) { _ = 0; continue; }
                    if (op[0] === 3 && (!t || (op[1] > t[0] && op[1] < t[3]))) { _.label = op[1]; break; }
                    if (op[0] === 6 && _.label < t[1]) { _.label = t[1]; t = op; break; }
                    if (t && _.label < t[2]) { _.label = t[2]; _.ops.push(op); break; }
                    if (t[2]) _.ops.pop();
                    _.trys.pop(); continue;
            }
            op = body.call(thisArg, _);
        } catch (e) { op = [6, e]; y = 0; } finally { f = t = 0; }
        if (op[0] & 5) throw op[1]; return { value: op[0] ? op[1] : void 0, done: true };
    }
};
import { app, BrowserWindow, ipcMain, screen } from "electron";
import path from "path";
import { spawn } from "child_process";
import fs from "fs";
var mainWindow = null;
var pythonProcess = null;
var API_PORT = 8000;
var API_BASE = "http://127.0.0.1:".concat(API_PORT, "/api/v1");
// ---------------------------------------------------------------------------
// Python backend management
// ---------------------------------------------------------------------------
function getPythonExecutable() {
    // In production, Python is bundled with the app
    if (process.resourcesPath) {
        var possiblePaths = [
            path.join(process.resourcesPath, "python", "python.exe"),
            path.join(process.resourcesPath, "python", "bin", "python3"),
            path.join(__dirname, "python-backend", "venv", "bin", "python"),
            path.join(__dirname, "python-backend", "venv", "Scripts", "python.exe"),
        ];
        for (var _i = 0, possiblePaths_1 = possiblePaths; _i < possiblePaths_1.length; _i++) {
            var p = possiblePaths_1[_i];
            if (fs.existsSync(p))
                return p;
        }
    }
    // Development: use system python
    return process.platform === "win32" ? "python" : "python3";
}
function startPythonBackend() {
    var _a, _b;
    var pythonExe = getPythonExecutable();
    var backendDir = path.join(__dirname, "python-backend");
    var mainPy = path.join(backendDir, "main.py");
    if (!fs.existsSync(mainPy)) {
        console.error("Python backend main.py not found at:", mainPy);
        return;
    }
    pythonProcess = spawn(pythonExe, [mainPy], {
        cwd: backendDir,
        env: __assign(__assign({}, process.env), { PVSE_API_PORT: String(API_PORT), PVSE_API_HOST: "127.0.0.1", PVSE_DEBUG: "true" }),
        stdio: ["ignore", "pipe", "pipe"],
    });
    (_a = pythonProcess.stdout) === null || _a === void 0 ? void 0 : _a.on("data", function (data) {
        console.log("[Python] ".concat(data));
    });
    (_b = pythonProcess.stderr) === null || _b === void 0 ? void 0 : _b.on("data", function (data) {
        console.error("[Python Err] ".concat(data));
    });
    pythonProcess.on("exit", function (code) {
        console.log("Python backend exited with code ".concat(code));
        pythonProcess = null;
    });
}
function stopPythonBackend() {
    if (pythonProcess && !pythonProcess.killed) {
        pythonProcess.kill();
    }
}
// ---------------------------------------------------------------------------
// Window creation
// ---------------------------------------------------------------------------
function createWindow() {
    var _a = screen.getPrimaryDisplay().workAreaSize, width = _a.width, height = _a.height;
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
    }
    else {
        mainWindow.loadFile(path.join(__dirname, "..", "renderer", "dist", "index.html"));
    }
    mainWindow.once("ready-to-show", function () {
        mainWindow === null || mainWindow === void 0 ? void 0 : mainWindow.show();
    });
    mainWindow.on("closed", function () {
        mainWindow = null;
    });
    // Expose API base to preload
    mainWindow.webContents.on("did-finish-load", function () {
        mainWindow === null || mainWindow === void 0 ? void 0 : mainWindow.webContents.send("api-base", API_BASE);
    });
}
// ---------------------------------------------------------------------------
// App lifecycle
// ---------------------------------------------------------------------------
app.whenReady().then(function () {
    startPythonBackend();
    createWindow();
    app.on("activate", function () {
        if (BrowserWindow.getAllWindows().length === 0)
            createWindow();
    });
});
app.on("window-all-closed", function () {
    stopPythonBackend();
    if (process.platform !== "darwin")
        app.quit();
});
app.on("before-quit", function () {
    stopPythonBackend();
});
// ---------------------------------------------------------------------------
// IPC handlers (renderer -> main)
// ---------------------------------------------------------------------------
ipcMain.handle("get-api-base", function () { return API_BASE; });
ipcMain.handle("open-external", function (_event, url) { return __awaiter(void 0, void 0, void 0, function () {
    var shell;
    return __generator(this, function (_a) {
        switch (_a.label) {
            case 0:
                shell = require("electron").shell;
                return [4 /*yield*/, shell.openExternal(url)];
            case 1:
                _a.sent();
                return [2 /*return*/];
        }
    });
}); });

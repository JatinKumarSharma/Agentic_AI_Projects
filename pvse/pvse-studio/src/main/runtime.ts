import { ChildProcess, spawn } from 'child_process';
import fs from 'fs';
import http, { IncomingMessage, ServerResponse } from 'http';
import net from 'net';
import path from 'path';

export interface DesktopServer {
  url: string;
  close: () => Promise<void>;
}

export interface EngineHandle {
  spawned: boolean;
  ready: boolean;
  child?: ChildProcess;
  error?: string;
  closeLog?: () => void;
}

const MIME_TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.mp3': 'audio/mpeg',
  '.wav': 'audio/wav',
  '.txt': 'text/plain; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
};

export function apiBaseUrl(): string {
  if (process.env.PVSE_API_URL) return process.env.PVSE_API_URL.replace(/\/+$/, '');
  return `http://127.0.0.1:${process.env.PVSE_API_PORT || 8000}`;
}

export function findRepoRoot(startDir: string): string | null {
  let dir = path.resolve(startDir);
  for (let i = 0; i < 8; i += 1) {
    if (
      fs.existsSync(path.join(dir, 'pyproject.toml')) &&
      fs.existsSync(path.join(dir, 'src', 'pvse', 'api', 'main.py'))
    ) {
      return dir;
    }
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return null;
}

export function bundledEngineRoot(resourcesPath: string): string | null {
  if (!resourcesPath) return null;
  const candidate = path.join(resourcesPath, 'engine');
  return fs.existsSync(path.join(candidate, 'src', 'pvse', 'api', 'main.py')) ? candidate : null;
}

export function resolvePython(root: string): string {
  if (process.env.PVSE_PYTHON) return process.env.PVSE_PYTHON;
  const bundled =
    process.platform === 'win32'
      ? path.join(root, 'python', 'python.exe')
      : path.join(root, 'python', 'bin', 'python3');
  if (fs.existsSync(bundled)) return bundled;
  const candidates =
    process.platform === 'win32'
      ? [path.join(root, '.venv', 'Scripts', 'python.exe'), path.join(root, 'venv', 'Scripts', 'python.exe')]
      : [path.join(root, '.venv', 'bin', 'python'), path.join(root, 'venv', 'bin', 'python')];
  return candidates.find((candidate) => fs.existsSync(candidate)) ?? (process.platform === 'win32' ? 'python' : 'python3');
}

export interface EngineOptions {
  dataDir?: string;
  logFile?: string;
}

export function engineEnv(root: string, options: EngineOptions = {}): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = { ...process.env, PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' };
  for (const key of Object.keys(env)) {
    if (key.toUpperCase() === 'PYTHONPATH' && key !== 'PYTHONPATH') delete env[key];
  }
  const pylib = path.join(root, 'pylib');
  const bundled = fs.existsSync(pylib);
  env.PYTHONPATH = [path.join(root, 'src'), bundled ? pylib : null, process.env.PYTHONPATH]
    .filter(Boolean)
    .join(path.delimiter);
  if (!bundled) return env;

  env.PVSE_BUNDLED = '1';
  const exe = (name: string): string => (process.platform === 'win32' ? `${name}.exe` : name);
  const binDir = path.join(root, 'bin');
  if (fs.existsSync(binDir)) {
    const pathKey = Object.keys(env).find((key) => key.toUpperCase() === 'PATH') ?? 'PATH';
    env[pathKey] = [binDir, env[pathKey]].filter(Boolean).join(path.delimiter);
    const node = path.join(binDir, exe('node'));
    if (fs.existsSync(node)) env.PVSE_NODE = node;
    const ffmpeg = path.join(binDir, exe('ffmpeg'));
    if (fs.existsSync(ffmpeg)) env.PVSE_FFMPEG = ffmpeg;
  }
  const browser = path.join(root, 'remotion-browser', exe('chrome-headless-shell'));
  if (fs.existsSync(browser)) env.REMOTION_BROWSER_EXECUTABLE = browser;
  if (options.dataDir) env.PVSE_DEFAULT_DATA_DIR = options.dataDir;
  return env;
}

export function pickFreePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      const port = typeof address === 'object' && address ? address.port : 8000;
      server.close(() => resolve(port));
    });
  });
}

function pingApi(apiBase: string): Promise<boolean> {
  return new Promise((resolve) => {
    let settled = false;
    const finish = (ok: boolean) => {
      if (settled) return;
      settled = true;
      resolve(ok);
    };
    let url: URL;
    try {
      url = new URL('/api/v1/health', apiBase);
    } catch {
      finish(false);
      return;
    }
    const req = http.get(url, { timeout: 1000 }, (res) => {
      if ((res.statusCode ?? 500) >= 400) {
        res.resume();
        finish(false);
        return;
      }
      let body = '';
      res.setEncoding('utf8');
      res.on('data', (chunk: string) => {
        if (body.length < 2000) body += chunk;
      });
      res.on('end', () => {
        try {
          const parsed = JSON.parse(body) as { status?: unknown; service?: unknown };
          finish(parsed.status === 'ok' && typeof parsed.service === 'string');
        } catch {
          finish(false);
        }
      });
    });
    req.on('error', () => finish(false));
    req.on('timeout', () => {
      req.destroy();
      finish(false);
    });
  });
}

export async function waitForApi(apiBase: string, timeoutMs: number): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await pingApi(apiBase)) return true;
    await new Promise((resolve) => setTimeout(resolve, 300));
  }
  return pingApi(apiBase);
}

export function killProcessTree(child: ChildProcess): void {
  if (!child.pid) return;
  if (process.platform === 'win32') {
    const killer = spawn('taskkill', ['/pid', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' });
    killer.on('error', () => {
      try {
        child.kill();
      } catch {
        // already gone
      }
    });
    return;
  }
  try {
    child.kill();
  } catch {
    // already gone
  }
}

export async function ensureEngine(
  root: string | null,
  apiBase: string,
  waitMs = 45000,
  options: EngineOptions = {},
): Promise<EngineHandle> {
  if (await waitForApi(apiBase, 700)) return { spawned: false, ready: true };
  if (!root) return { spawned: false, ready: false, error: 'PVSE engine source was not found; set PVSE_ROOT or run scripts/start-local' };

  let target: URL;
  try {
    target = new URL(apiBase);
  } catch {
    return { spawned: false, ready: false, error: `Invalid engine URL: ${apiBase}` };
  }
  if (!['127.0.0.1', 'localhost', '::1'].includes(target.hostname)) {
    return { spawned: false, ready: false, error: `Engine is remote and not reachable: ${apiBase}` };
  }

  let logFd: number | null = null;
  if (options.logFile) {
    try {
      fs.mkdirSync(path.dirname(options.logFile), { recursive: true });
      logFd = fs.openSync(options.logFile, 'w');
      fs.writeSync(logFd, `[pvse] starting engine from ${root} on ${apiBase}\n`);
    } catch {
      logFd = null;
    }
  }

  const python = resolvePython(root);
  const env = engineEnv(root, options);
  const child = spawn(
    python,
    ['-m', 'uvicorn', 'pvse.api.main:app', '--host', '127.0.0.1', '--port', target.port || '8000'],
    { cwd: root, env, windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] },
  );
  let stderr = '';
  child.stderr?.on('data', (chunk: Buffer) => {
    const text = chunk.toString();
    stderr = (stderr + text).slice(-4000);
    if (logFd !== null) {
      try {
        fs.writeSync(logFd, text);
      } catch {
        // log file closed
      }
    }
  });
  child.on('error', (err) => {
    stderr += err.message;
    if (logFd !== null) {
      try {
        fs.writeSync(logFd, `${err.message}\n`);
      } catch {
        // log file closed
      }
    }
  });

  const closeLog = (): void => {
    if (logFd === null) return;
    const fd = logFd;
    logFd = null;
    try {
      fs.closeSync(fd);
    } catch {
      // already closed
    }
  };
  child.on('exit', closeLog);
  child.on('close', closeLog);

  const ready = await waitForApi(apiBase, waitMs);
  if (!ready) {
    killProcessTree(child);
    closeLog();
    return { spawned: true, ready: false, child, error: stderr.trim() || 'Engine did not become ready in time' };
  }
  return { spawned: true, ready: true, child, closeLog };
}

export function stopEngine(handle: EngineHandle | null): void {
  if (!handle) return;
  if (handle.spawned && handle.child && !handle.child.killed) {
    killProcessTree(handle.child);
  }
  handle.closeLog?.();
}

function sendText(res: ServerResponse, status: number, body: string): void {
  res.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', 'X-Content-Type-Options': 'nosniff' });
  res.end(body);
}

function proxyApi(req: IncomingMessage, res: ServerResponse, parsed: URL, apiBase: string): void {
  let target: URL;
  try {
    target = new URL(parsed.pathname + parsed.search, apiBase);
  } catch {
    sendText(res, 502, 'Engine is not reachable');
    return;
  }
  const headers: http.OutgoingHttpHeaders = { ...req.headers, host: target.host };
  const upstream = http.request(target, { method: req.method, headers }, (up) => {
    res.writeHead(up.statusCode ?? 502, up.headers);
    up.pipe(res);
  });
  upstream.on('error', () => {
    if (!res.headersSent) res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ detail: 'Engine is not reachable' }));
  });
  req.on('aborted', () => upstream.destroy());
  res.on('close', () => {
    if (!res.writableEnded) upstream.destroy();
  });
  req.pipe(upstream);
}

function serveStatic(pathname: string, res: ServerResponse, rootDir: string): void {
  let decoded: string;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    sendText(res, 400, 'Bad request');
    return;
  }
  const relative = decoded.replace(/^\/+/, '');
  const candidate = path.resolve(rootDir, relative);
  if (candidate !== rootDir && !candidate.startsWith(rootDir + path.sep)) {
    sendText(res, 403, 'Forbidden');
    return;
  }

  let filePath = candidate;
  let stat: fs.Stats | null = null;
  try {
    stat = fs.statSync(filePath);
  } catch {
    stat = null;
  }
  if (!stat || stat.isDirectory()) {
    if (path.extname(relative)) {
      sendText(res, 404, 'Not found');
      return;
    }
    filePath = path.join(rootDir, 'index.html');
  }

  fs.readFile(filePath, (err, data) => {
    if (err) {
      sendText(res, 404, 'Not found');
      return;
    }
    const name = path.basename(filePath);
    res.writeHead(200, {
      'Content-Type': MIME_TYPES[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': name === 'index.html' ? 'no-cache' : 'public, max-age=3600',
      'X-Content-Type-Options': 'nosniff',
    });
    res.end(data);
  });
}

export function startDesktopServer(rendererDir: string, apiBase: string): Promise<DesktopServer> {
  const rootDir = path.resolve(rendererDir);
  const server = http.createServer((req, res) => {
    if (!req.url) {
      sendText(res, 400, 'Bad request');
      return;
    }
    const parsed = new URL(req.url, 'http://127.0.0.1');
    if (parsed.pathname === '/api' || parsed.pathname.startsWith('/api/')) {
      proxyApi(req, res, parsed, apiBase);
      return;
    }
    serveStatic(parsed.pathname, res, rootDir);
  });

  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      const port = typeof address === 'object' && address ? address.port : 0;
      resolve({
        url: `http://127.0.0.1:${port}`,
        close: () =>
          new Promise<void>((done) => {
            server.closeAllConnections?.();
            server.close(() => done());
          }),
      });
    });
  });
}

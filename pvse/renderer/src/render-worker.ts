/**
 * PVSE Remotion Render Worker
 *
 * Usage: node dist/render-worker.js <props.json> <output.mp4>
 *
 * Bundles the Remotion entry (esbuild, no extra install needed), selects the
 * "Scene" composition and renders an H.264 MP4. Progress is streamed as JSON
 * lines on stdout so the Python engine can forward it to the studio.
 */
import { renderMedia, selectComposition } from '@remotion/renderer';
import * as fs from 'fs';
import * as os from 'os';
import * as path from 'path';

const RENDERER_ROOT = path.resolve(__dirname, '..');
const SITE_DIR = path.join(os.tmpdir(), 'pvse-render-cache', 'site');
const BUNDLE_FILE = path.join(SITE_DIR, 'bundle.js');
const ENTRY = path.join(RENDERER_ROOT, 'src', 'render-entry.tsx');

type Emit = (payload: Record<string, unknown>) => void;
const emit: Emit = (payload) => {
  process.stdout.write(`${JSON.stringify(payload)}\n`);
};

const newestSourceMtime = (): number => {
  let newest = fs.statSync(path.join(RENDERER_ROOT, 'package.json')).mtimeMs;
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else {
        newest = Math.max(newest, fs.statSync(full).mtimeMs);
      }
    }
  };
  walk(path.join(RENDERER_ROOT, 'src'));
  return newest;
};

const findEsbuild = (): string => {
  const candidates = [
    path.join(RENDERER_ROOT, 'node_modules', 'esbuild'),
    path.join(RENDERER_ROOT, '..', 'pvse-studio', 'node_modules', 'esbuild'),
  ];
  for (const candidate of candidates) {
    try {
      return require.resolve(candidate);
    } catch {
      // try next location
    }
  }
  throw new Error(
    'No bundler found. Install @remotion/bundler in renderer/ or keep pvse-studio dependencies installed.',
  );
};

const HTML = `<!DOCTYPE html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>PVSE render</title>
    <style>
      html, body { margin: 0; padding: 0; background: #000; overflow: hidden; }
      #video-container { position: absolute; top: 0; left: 0; width: 100%; height: 100%; }
    </style>
  </head>
  <body>
    <div id="video-container"></div>
    <script>
      window.siteVersion = '12';
      window.remotion_version = '4.0.550';
    </script>
    <script src="bundle.js"></script>
  </body>
</html>
`;

const ensureSite = async (): Promise<void> => {
  fs.mkdirSync(SITE_DIR, { recursive: true });
  fs.writeFileSync(path.join(SITE_DIR, 'index.html'), HTML);
  const fresh = fs.existsSync(BUNDLE_FILE) && fs.statSync(BUNDLE_FILE).mtimeMs > newestSourceMtime();
  if (fresh) {
    return;
  }
  const esbuild = require(findEsbuild()) as {
    build: (options: Record<string, unknown>) => Promise<unknown>;
  };
  await esbuild.build({
    entryPoints: [ENTRY],
    bundle: true,
    format: 'iife',
    platform: 'browser',
    outfile: BUNDLE_FILE,
    jsx: 'automatic',
    target: ['chrome100'],
    define: {
      'process.env.NODE_ENV': '"production"',
      global: 'globalThis',
    },
    nodePaths: [path.join(RENDERER_ROOT, 'node_modules')],
    logLevel: 'silent',
  });
  fs.writeFileSync(path.join(SITE_DIR, 'index.html'), HTML);
};

const findBrowser = (): string | null => {
  const fromEnv = process.env.REMOTION_BROWSER_EXECUTABLE;
  if (fromEnv && fs.existsSync(fromEnv)) {
    return fromEnv;
  }
  const candidates: string[] = [];
  if (process.platform === 'win32') {
    const programFiles = process.env.PROGRAMFILES ?? 'C:\\Program Files';
    const programFilesX86 = process.env['PROGRAMFILES(X86)'] ?? 'C:\\Program Files (x86)';
    const localAppData = process.env.LOCALAPPDATA ?? path.join(os.homedir(), 'AppData', 'Local');
    candidates.push(
      path.join(programFiles, 'Google', 'Chrome', 'Application', 'chrome.exe'),
      path.join(programFilesX86, 'Google', 'Chrome', 'Application', 'chrome.exe'),
      path.join(localAppData, 'Google', 'Chrome', 'Application', 'chrome.exe'),
      path.join(programFiles, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
      path.join(programFilesX86, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    );
  } else if (process.platform === 'darwin') {
    candidates.push(
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      '/Applications/Chromium.app/Contents/MacOS/Chromium',
      '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    );
  } else {
    candidates.push(
      '/usr/bin/google-chrome',
      '/usr/bin/google-chrome-stable',
      '/usr/bin/chromium',
      '/usr/bin/chromium-browser',
      '/usr/bin/microsoft-edge',
    );
  }
  return candidates.find((candidate) => fs.existsSync(candidate)) ?? null;
};

const parseFrameRange = (raw: string | undefined): [number, number] | null => {
  if (!raw) {
    return null;
  }
  const match = /^(\d+)-(\d+)$/.exec(raw);
  if (!match) {
    throw new Error(`Invalid frame range: ${raw}`);
  }
  const start = Number(match[1]);
  const end = Number(match[2]);
  if (!(end > start)) {
    throw new Error(`Invalid frame range: ${raw}`);
  }
  return [start, end];
};

const main = async (): Promise<void> => {
  const [propsPath, outputPath, rangeArg] = process.argv.slice(2);
  if (!propsPath || !outputPath) {
    throw new Error('Usage: node render-worker.js <props.json> <output.mp4> [start-end]');
  }
  const frameRange = parseFrameRange(rangeArg);
  const remotionFrameRange: [number, number] | null = frameRange ? [frameRange[0], frameRange[1] - 1] : null;
  const inputProps = JSON.parse(fs.readFileSync(propsPath, 'utf8'));

  emit({ type: 'stage', stage: 'bundling' });
  await ensureSite();

  const browserExecutable = findBrowser();
  const headlessShell = browserExecutable
    ? /headless[-_]?shell/i.test(path.basename(browserExecutable))
    : true;
  const chromeMode: 'chrome-for-testing' | 'headless-shell' = headlessShell
    ? 'headless-shell'
    : 'chrome-for-testing';
  const common = {
    serveUrl: SITE_DIR,
    inputProps,
    browserExecutable,
    chromeMode,
    logLevel: 'error' as const,
  };

  emit({ type: 'stage', stage: 'selecting_composition' });
  const composition = await selectComposition({ ...common, id: 'Scene' });
  emit({
    type: 'stage',
    stage: 'rendering',
    durationInFrames: composition.durationInFrames,
    fps: composition.fps,
    width: composition.width,
    height: composition.height,
    browser: browserExecutable ?? 'remotion-headless-shell',
  });

  let lastReported = -1;
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  await renderMedia({
    ...common,
    composition,
    codec: 'h264',
    crf: 18,
    pixelFormat: 'yuv420p',
    outputLocation: outputPath,
    overwrite: true,
    frameRange: remotionFrameRange,
    concurrency: Math.max(1, Math.min(4, Math.floor(os.cpus().length / 2))),
    timeoutInMilliseconds: 120000,
    onProgress: ({ progress }: { progress: number }) => {
      const percent = Math.floor(progress * 100);
      if (percent !== lastReported) {
        lastReported = percent;
        emit({ type: 'progress', progress });
      }
    },
  });

  const frames = frameRange ? frameRange[1] - frameRange[0] : composition.durationInFrames;
  emit({ type: 'complete', output: outputPath, frames });
};

main().catch((error: unknown) => {
  const message = error instanceof Error ? error.message : String(error);
  emit({ type: 'error', message });
  process.exit(1);
});

#!/usr/bin/env node
// Stage the self-contained engine runtime into pvse-studio/bundle/engine.
// electron-builder ships this directory as resources/engine next to the app:
// bundled CPython + wheels (pylib), pvse source, VSDL schemas, the Remotion
// renderer with Node, ffmpeg and the headless-shell browser it renders with.
//
// Usage: node scripts/stage-engine.mjs [--platform win32|linux]
import { spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const STUDIO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = path.resolve(STUDIO, '..');
const CACHE = path.join(STUDIO, '.bundle-cache');
const OUT = path.join(STUDIO, 'bundle', 'engine');
const REQUIREMENTS = path.join(STUDIO, 'packaging', 'engine-requirements.txt');

const PY = { version: '3.13.18', tag: '20261215' };
const NODE_VERSION = 'v24.23.0';
const REMOTION_VERSION = '4.0.551';
const REMOTION_CHROME_VERSION = '158.0.8127.2';
const ESBUILD_VERSION = '0.21.5';
const FFMPEG_TAG = 'b6.1.1';

const args = process.argv.slice(2);
const platformIndex = args.indexOf('--platform');
const platformArg = platformIndex >= 0 ? args[platformIndex + 1] : process.platform;
const target = platformArg === 'win32' ? 'win32' : platformArg === 'linux' ? 'linux' : null;
if (!target) {
  console.error(`Unsupported platform: ${platformArg} (use win32 or linux)`);
  process.exit(2);
}

function run(cmd, cmdArgs, opts = {}) {
  const result = spawnSync(cmd, cmdArgs, { stdio: opts.capture ? 'pipe' : 'inherit', cwd: opts.cwd });
  if (result.status !== 0) {
    const detail = opts.capture ? result.stderr?.toString() : '';
    throw new Error(`${cmd} ${cmdArgs.join(' ')} failed (${result.status}) ${detail ?? ''}`.trim());
  }
  return result.stdout?.toString() ?? '';
}

function download(url, dest) {
  if (fs.existsSync(dest) && fs.statSync(dest).size > 0) return dest;
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  const partial = `${dest}.part`;
  console.log(`  download ${url}`);
  run('curl', ['-fL', '--retry', '3', '--connect-timeout', '30', '-o', partial, url]);
  fs.renameSync(partial, dest);
  return dest;
}

function extractTar(archive, dest) {
  fs.rmSync(dest, { recursive: true, force: true });
  fs.mkdirSync(dest, { recursive: true });
  run('tar', ['-xzf', archive, '-C', dest]);
}

function extractZip(archive, dest) {
  fs.rmSync(dest, { recursive: true, force: true });
  fs.mkdirSync(dest, { recursive: true });
  run('unzip', ['-q', '-o', archive, '-d', dest]);
}

function copyTree(src, dest, skip = () => false) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, entry.name);
    const to = path.join(dest, entry.name);
    if (skip(entry.name, from)) continue;
    if (entry.isDirectory()) {
      copyTree(from, to, skip);
    } else if (entry.isSymbolicLink()) {
      const link = fs.readlinkSync(from);
      const resolved = path.resolve(path.dirname(from), link);
      if (fs.existsSync(resolved)) {
        if (fs.statSync(resolved).isDirectory()) copyTree(resolved, to, skip);
        else fs.copyFileSync(resolved, to);
      }
    } else {
      fs.copyFileSync(from, to);
    }
  }
}

function npmPackage(spec) {
  const dir = path.join(CACHE, 'npm');
  fs.mkdirSync(dir, { recursive: true });
  const name = spec.replace(/^@/, '').replace('/', '-').replace(/@(?=[^@]+$)/, '-');
  const tarball = path.join(dir, `${name}.tgz`);
  if (!fs.existsSync(tarball)) {
    console.log(`  npm pack ${spec}`);
    run('npm', ['pack', '--silent', '--pack-destination', dir, spec]);
    const produced = fs.readdirSync(dir).filter((f) => f.endsWith('.tgz') && f.includes(name.split('-')[0]));
    if (!produced.includes(path.basename(tarball))) {
      const match = produced.find((f) => f.startsWith(name.slice(0, 12)));
      if (!match) throw new Error(`npm pack ${spec} produced no tarball`);
      fs.renameSync(path.join(dir, match), tarball);
    }
  }
  const extracted = path.join(CACHE, 'npm', `${name}-extracted`);
  extractTar(tarball, extracted);
  return path.join(extracted, 'package');
}

function prunePython(pyDir) {
  const drop = [
    'Lib/test',
    'Lib/idlelib',
    'Lib/turtledemo',
    'Lib/tkinter',
    'Lib/ensurepip',
    'lib/python3.13/test',
    'lib/python3.13/idlelib',
    'lib/python3.13/turtledemo',
    'lib/python3.13/tkinter',
    'include',
    'libs',
    'share/man',
    'share/doc',
    'tcl',
  ];
  for (const rel of drop) fs.rmSync(path.join(pyDir, rel), { recursive: true, force: true });
  for (const entry of fs.readdirSync(pyDir)) {
    if (entry.endsWith('.pdb')) fs.rmSync(path.join(pyDir, entry), { force: true });
  }
}

function stagePython() {
  const asset =
    target === 'win32'
      ? `cpython-${PY.version}+${PY.tag}-x86_64-pc-windows-msvc-install_only.tar.gz`
      : `cpython-${PY.version}+${PY.tag}-x86_64-unknown-linux-gnu-install_only.tar.gz`;
  const url = `https://github.com/astral-sh/python-build-standalone/releases/download/${PY.tag}/${asset.replace('+', '%2B')}`;
  const archive = download(url, path.join(CACHE, `${target}-python.tar.gz`));
  const work = path.join(CACHE, `${target}-python-extract`);
  extractTar(archive, work);
  const extracted = path.join(work, 'python');
  const dest = path.join(OUT, 'python');
  fs.renameSync(extracted, dest);
  prunePython(dest);
}

function stageWheels() {
  const requirements = fs.readFileSync(REQUIREMENTS, 'utf8');
  const hash = crypto.createHash('sha256').update(requirements).digest('hex').slice(0, 12);
  const wheelsDir = path.join(CACHE, `wheels-${target}`);
  const stamp = path.join(wheelsDir, '.requirements-hash');
  const fresh = fs.existsSync(stamp) && fs.readFileSync(stamp, 'utf8') === hash;
  if (!fresh) {
    fs.rmSync(wheelsDir, { recursive: true, force: true });
    fs.mkdirSync(wheelsDir, { recursive: true });
    const platformArgs =
      target === 'win32'
        ? ['--platform', 'win_amd64']
        : [
            '--platform',
            'manylinux_2_28_x86_64',
            '--platform',
            'manylinux_2_17_x86_64',
            '--platform',
            'manylinux2014_x86_64',
            '--platform',
            'linux_x86_64',
          ];
    console.log(`  wheel download for ${target}`);
    run('python3', [
      '-m',
      'pip',
      'download',
      '-q',
      '--dest',
      wheelsDir,
      '--only-binary=:all:',
      ...platformArgs,
      '--python-version',
      '3.13',
      '--implementation',
      'cp',
      '--abi',
      'cp313',
      '-r',
      REQUIREMENTS,
    ]);
    fs.writeFileSync(stamp, hash);
  }
  const pylib = path.join(OUT, 'pylib');
  fs.mkdirSync(pylib, { recursive: true });
  for (const file of fs.readdirSync(wheelsDir).filter((name) => name.endsWith('.whl'))) {
    run('unzip', ['-q', '-o', path.join(wheelsDir, file), '-d', pylib]);
  }
  for (const entry of fs.readdirSync(pylib)) {
    if (entry.endsWith('.data')) fs.rmSync(path.join(pylib, entry), { recursive: true, force: true });
  }
  pruneWheelTests(pylib);
}

function pruneWheelTests(pylib) {
  const stack = [pylib];
  while (stack.length > 0) {
    const dir = stack.pop();
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (entry.name === 'tests' || entry.name === '_tests' || entry.name === 'test') {
          fs.rmSync(full, { recursive: true, force: true });
        } else {
          stack.push(full);
        }
      } else if (/^(test_.+|conftest)\.py$/.test(entry.name)) {
        fs.rmSync(full, { force: true });
      }
    }
  }
}

function stageNode() {
  const bin = path.join(OUT, 'bin');
  fs.mkdirSync(bin, { recursive: true });
  if (target === 'win32') {
    const archive = download(
      `https://nodejs.org/dist/${NODE_VERSION}/node-${NODE_VERSION}-win-x64.zip`,
      path.join(CACHE, `${NODE_VERSION}-win-x64.zip`),
    );
    const work = path.join(CACHE, 'node-win-extract');
    extractZip(archive, work);
    fs.copyFileSync(path.join(work, `node-${NODE_VERSION}-win-x64`, 'node.exe'), path.join(bin, 'node.exe'));
  } else {
    fs.copyFileSync(process.execPath, path.join(bin, 'node'));
    fs.chmodSync(path.join(bin, 'node'), 0o755);
  }
}

function stageFfmpeg() {
  const bin = path.join(OUT, 'bin');
  fs.mkdirSync(bin, { recursive: true });
  if (target === 'win32') {
    const archive = download(
      `https://github.com/eugeneware/ffmpeg-static/releases/download/${FFMPEG_TAG}/ffmpeg-win32-x64.gz`,
      path.join(CACHE, `ffmpeg-${FFMPEG_TAG}-win32-x64.gz`),
    );
    fs.writeFileSync(path.join(bin, 'ffmpeg.exe'), zlib.gunzipSync(fs.readFileSync(archive)));
  } else {
    const local = path.join(STUDIO, 'node_modules', 'ffmpeg-static', 'ffmpeg');
    fs.copyFileSync(local, path.join(bin, 'ffmpeg'));
    fs.chmodSync(path.join(bin, 'ffmpeg'), 0o755);
  }
}

function stageBrowser() {
  const dest = path.join(OUT, 'remotion-browser');
  if (target === 'win32') {
    const archive = download(
      `https://storage.googleapis.com/chrome-for-testing-public/${REMOTION_CHROME_VERSION}/win64/chrome-headless-shell-win64.zip`,
      path.join(CACHE, `chrome-headless-shell-${REMOTION_CHROME_VERSION}-win64.zip`),
    );
    const work = path.join(CACHE, 'chrome-win-extract');
    extractZip(archive, work);
    fs.rmSync(dest, { recursive: true, force: true });
    fs.renameSync(path.join(work, 'chrome-headless-shell-win64'), dest);
  } else {
    const src = path.join(
      REPO,
      'renderer',
      'node_modules',
      '.remotion',
      'chrome-headless-shell',
      `${REMOTION_CHROME_VERSION}-remotion-v3`,
      'linux64',
      'chrome-headless-shell-linux64',
    );
    if (!fs.existsSync(src)) throw new Error(`Local headless shell not found at ${src}`);
    fs.rmSync(dest, { recursive: true, force: true });
    copyTree(src, dest);
    fs.chmodSync(path.join(dest, 'chrome-headless-shell'), 0o755);
  }
}

function stageRenderer() {
  const rendererSrc = path.join(REPO, 'renderer');
  const rendererOut = path.join(OUT, 'renderer');
  fs.mkdirSync(rendererOut, { recursive: true });
  copyTree(path.join(rendererSrc, 'dist'), path.join(rendererOut, 'dist'));
  copyTree(path.join(rendererSrc, 'src'), path.join(rendererOut, 'src'));
  fs.copyFileSync(path.join(rendererSrc, 'package.json'), path.join(rendererOut, 'package.json'));

  const skipTop = new Set(['.remotion', '.cache', '.bin', 'typescript', '@types']);
  const nmSource = path.join(rendererSrc, 'node_modules');
  const nmOut = path.join(rendererOut, 'node_modules');
  fs.mkdirSync(nmOut, { recursive: true });
  for (const entry of fs.readdirSync(nmSource, { withFileTypes: true })) {
    const from = path.join(nmSource, entry.name);
    const to = path.join(nmOut, entry.name);
    if (skipTop.has(entry.name)) continue;
    if (entry.name === '@remotion') {
      fs.mkdirSync(to, { recursive: true });
      for (const sub of fs.readdirSync(from)) {
        if (sub.startsWith('compositor-')) continue;
        copyTree(path.join(from, sub), path.join(to, sub));
      }
      continue;
    }
    if (entry.name === '@esbuild') continue;
    if (entry.isDirectory()) copyTree(from, to);
    else if (entry.isFile()) fs.copyFileSync(from, to);
  }

  const esbuildPkg = path.join(STUDIO, 'node_modules', 'esbuild');
  copyTree(esbuildPkg, path.join(nmOut, 'esbuild'), (name) => name === 'bin' || name === 'node_modules');

  if (target === 'win32') {
    const compositor = npmPackage(`@remotion/compositor-win32-x64-msvc@${REMOTION_VERSION}`);
    copyTree(compositor, path.join(nmOut, '@remotion', 'compositor-win32-x64-msvc'));
    const esbuildBin = npmPackage(`@esbuild/win32-x64@${ESBUILD_VERSION}`);
    copyTree(esbuildBin, path.join(nmOut, '@esbuild', 'win32-x64'));
  } else {
    copyTree(
      path.join(nmSource, '@remotion', 'compositor-linux-x64-gnu'),
      path.join(nmOut, '@remotion', 'compositor-linux-x64-gnu'),
    );
    copyTree(path.join(STUDIO, 'node_modules', '@esbuild', 'linux-x64'), path.join(nmOut, '@esbuild', 'linux-x64'));
  }
}

function dirSize(dir) {
  let total = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) total += dirSize(full);
    else if (entry.isFile()) total += fs.statSync(full).size;
  }
  return total;
}

console.log(`Staging ${target} engine runtime -> ${path.relative(REPO, OUT)}`);
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(CACHE, { recursive: true });

console.log('1/7 pvse source and schemas');
copyTree(path.join(REPO, 'src', 'pvse'), path.join(OUT, 'src', 'pvse'), (name) => name === '__pycache__' || name.endsWith('.pyc'));
copyTree(path.join(REPO, 'schemas'), path.join(OUT, 'schemas'));

console.log('2/7 Python runtime');
stagePython();

console.log('3/7 Python packages');
stageWheels();

console.log('4/7 Node');
stageNode();

console.log('5/7 ffmpeg');
stageFfmpeg();

console.log('6/7 headless browser');
stageBrowser();

console.log('7/7 renderer');
stageRenderer();

console.log(`Staged ${target} engine runtime: ${(dirSize(OUT) / 1024 / 1024).toFixed(1)} MB`);

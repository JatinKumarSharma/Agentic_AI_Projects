#!/usr/bin/env node
// Compiles the per-user PVSE Studio setup .exe from release/win-unpacked with
// electron-builder's NSIS toolchain (Linux/macOS/Windows makensis, no wine).
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const STUDIO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const CACHE = path.join(STUDIO, '.bundle-cache', 'nsis');
const APP_DIR = path.join(STUDIO, 'release', 'win-unpacked');
const pkg = JSON.parse(fs.readFileSync(path.join(STUDIO, 'package.json'), 'utf8'));
const version = pkg.version;
const outFile = path.join(STUDIO, 'release', `${pkg.productName} Setup ${version}.exe`);

function run(cmd, args, opts = {}) {
  const result = spawnSync(cmd, args, { stdio: 'inherit', cwd: opts.cwd, env: opts.env ?? process.env });
  if (result.status !== 0) throw new Error(`${path.basename(cmd)} failed (${result.status})`);
}

function download(url, dest) {
  if (fs.existsSync(dest) && fs.statSync(dest).size > 0) return dest;
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  const partial = `${dest}.part`;
  console.log(`download ${url}`);
  run('curl', ['-fL', '--retry', '3', '--connect-timeout', '30', '-o', partial, url]);
  fs.renameSync(partial, dest);
  return dest;
}

function dirSizeBytes(dir) {
  let total = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) total += dirSizeBytes(full);
    else if (entry.isFile()) total += fs.statSync(full).size;
  }
  return total;
}

function sevenZip() {
  const candidates =
    process.platform === 'win32'
      ? [path.join(STUDIO, 'node_modules', '7zip-bin', 'win', 'x64', '7za.exe')]
      : [path.join(STUDIO, 'node_modules', '7zip-bin', 'linux', 'x64', '7za')];
  const binary = candidates.find((candidate) => fs.existsSync(candidate));
  if (binary) return binary;
  return '7za';
}

function nsisToolchain() {
  const nsisDir = path.join(CACHE, 'nsis');
  const resourcesDir = path.join(CACHE, 'nsis-resources');
  const makensis =
    process.platform === 'win32'
      ? path.join(nsisDir, 'makensis.exe')
      : process.platform === 'darwin'
        ? path.join(nsisDir, 'mac', 'makensis')
        : path.join(nsisDir, 'linux', 'makensis');
  if (!fs.existsSync(makensis)) {
    const archive = download(
      'https://github.com/electron-userland/electron-builder-binaries/releases/download/nsis-3.0.4.1/nsis-3.0.4.1.7z',
      path.join(CACHE, 'nsis.7z'),
    );
    fs.rmSync(nsisDir, { recursive: true, force: true });
    run(sevenZip(), ['x', '-y', `-o${nsisDir}`, archive]);
  }
  if (!fs.existsSync(resourcesDir)) {
    const archive = download(
      'https://github.com/electron-userland/electron-builder-binaries/releases/download/nsis-resources-3.4.1/nsis-resources-3.4.1.7z',
      path.join(CACHE, 'nsis-resources.7z'),
    );
    fs.rmSync(resourcesDir, { recursive: true, force: true });
    run(sevenZip(), ['x', '-y', `-o${resourcesDir}`, archive]);
  }
  if (process.platform !== 'win32') fs.chmodSync(makensis, 0o755);
  return makensis;
}

function main() {
  if (!fs.existsSync(path.join(APP_DIR, `${pkg.productName}.exe`))) {
    throw new Error(`Missing ${path.relative(STUDIO, APP_DIR)}; run electron-builder --win dir --x64 first`);
  }
  const art = path.join(STUDIO, 'installer', 'branding');
  const sidebar = path.join(art, 'sidebar.bmp');
  const header = path.join(art, 'header.bmp');
  if (!fs.existsSync(sidebar) || !fs.existsSync(header)) {
    run(process.execPath, [path.join(STUDIO, 'scripts', 'build-installer-art.cjs')]);
  }
  const appExe = path.join(APP_DIR, `${pkg.productName}.exe`);
  run(process.execPath, [
    path.join(STUDIO, 'scripts', 'patch-win-exe.mjs'),
    appExe,
    path.join(STUDIO, 'src', 'renderer', 'assets', 'icon.ico'),
    version,
  ]);
  const makensis = nsisToolchain();
  const script = path.join(STUDIO, 'installer', 'installer.nsi');
  const sizeKb = Math.max(1, Math.round(dirSizeBytes(APP_DIR) / 1024));
  const versionParts = version.split('.').map((part) => Number.parseInt(part, 10) || 0);
  while (versionParts.length < 4) versionParts.push(0);

  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  fs.rmSync(outFile, { force: true });

  run(
    makensis,
    [
      '-V3',
      `-DAPP_SOURCE=${APP_DIR}`,
      `-DOUTFILE=${outFile}`,
      `-DICON_ICO=${path.join(STUDIO, 'src', 'renderer', 'assets', 'icon.ico')}`,
      `-DSIDEBAR_BMP=${sidebar}`,
      `-DHEADER_BMP=${header}`,
      `-DAPP_VERSION=${version}`,
      `-DAPP_VERSION_4=${versionParts.slice(0, 4).join('.')}`,
      `-DESTIMATED_SIZE_KB=${sizeKb}`,
      script,
    ],
    { env: { ...process.env, NSISDIR: path.join(CACHE, 'nsis') } },
  );

  const stats = fs.statSync(outFile);
  console.log(`${path.relative(STUDIO, outFile)} (${(stats.size / 1024 / 1024).toFixed(1)} MB)`);
}

main();

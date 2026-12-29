#!/usr/bin/env node
// Rebuild every PVSE Studio icon raster (PNG, ICO, ICNS, web favicons) from the SVG masters.
// Usage: npm run build:icons  (needs `sharp`, which ships with the studio's node_modules)
const fs = require('fs');
const path = require('path');

let sharp;
try {
  sharp = require('sharp');
} catch (err) {
  console.error('build:icons needs the "sharp" package; run npm install in pvse-studio first.');
  process.exit(1);
}

const ROOT = path.join(__dirname, '..');
const ASSETS = path.join(ROOT, 'src', 'renderer', 'assets');
const PUBLIC = path.join(ROOT, 'public');
fs.mkdirSync(PUBLIC, { recursive: true });

const fullSvg = fs.readFileSync(path.join(ASSETS, 'icon.svg'));
const smallSvg = fs.readFileSync(path.join(ASSETS, 'icon-small.svg'));
const tinySvg = fs.readFileSync(path.join(ASSETS, 'icon-16.svg'));

async function render(svg, size) {
  return sharp(svg, { density: 384 }).resize(size, size).png({ compressionLevel: 9 }).toBuffer();
}

function bmpEntry(pngBuf, size) {
  return sharp(pngBuf).ensureAlpha().raw().toBuffer({ resolveWithObject: true }).then(({ data }) => {
    const w = size;
    const h = size;
    const xor = Buffer.alloc(w * h * 4);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const src = ((h - 1 - y) * w + x) * 4;
        const dst = (y * w + x) * 4;
        const a = data[src + 3];
        // straight BGRA; set RGB to 0 where fully transparent
        xor[dst] = a === 0 ? 0 : data[src + 2];
        xor[dst + 1] = a === 0 ? 0 : data[src + 1];
        xor[dst + 2] = a === 0 ? 0 : data[src];
        xor[dst + 3] = a;
      }
    }
    const maskRow = Math.ceil(w / 32) * 4;
    const and = Buffer.alloc(maskRow * h, 0);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const src = ((h - 1 - y) * w + x) * 4;
        if (data[src + 3] < 128) and[y * maskRow + (x >> 3)] |= 0x80 >> (x & 7);
      }
    }
    const header = Buffer.alloc(40);
    header.writeUInt32LE(40, 0);
    header.writeInt32LE(w, 4);
    header.writeInt32LE(h * 2, 8);
    header.writeUInt16LE(1, 12);
    header.writeUInt16LE(32, 14);
    header.writeUInt32LE(0, 16);
    header.writeUInt32LE(xor.length + and.length, 20);
    return Buffer.concat([header, xor, and]);
  });
}

async function buildIco(entries) {
  const images = [];
  for (const e of entries) {
    const img = e.size >= 256 ? e.png : await bmpEntry(e.png, e.size);
    images.push({ size: e.size, img });
  }
  const dir = Buffer.alloc(6 + 16 * images.length);
  dir.writeUInt16LE(0, 0);
  dir.writeUInt16LE(1, 2);
  dir.writeUInt16LE(images.length, 4);
  let offset = dir.length;
  images.forEach((im, i) => {
    const o = 6 + i * 16;
    dir.writeUInt8(im.size >= 256 ? 0 : im.size, o);
    dir.writeUInt8(im.size >= 256 ? 0 : im.size, o + 1);
    dir.writeUInt8(0, o + 2);
    dir.writeUInt8(0, o + 3);
    dir.writeUInt16LE(1, o + 4);
    dir.writeUInt16LE(32, o + 6);
    dir.writeUInt32LE(im.img.length, o + 8);
    dir.writeUInt32LE(offset, o + 12);
    offset += im.img.length;
  });
  return Buffer.concat([dir, ...images.map((i) => i.img)]);
}

async function buildIcns(pngs) {
  const types = [
    ['icp4', 16], ['icp5', 32], ['icp6', 64],
    ['ic07', 128], ['ic08', 256], ['ic09', 512], ['ic10', 1024],
    ['ic11', 32], ['ic12', 64], ['ic13', 256], ['ic14', 512],
  ];
  const chunks = [];
  for (const [type, size] of types) {
    const data = pngs.get(size);
    const head = Buffer.alloc(8);
    head.write(type, 0, 'ascii');
    head.writeUInt32BE(8 + data.length, 4);
    chunks.push(head, data);
  }
  const body = Buffer.concat(chunks);
  const head = Buffer.alloc(8);
  head.write('icns', 0, 'ascii');
  head.writeUInt32BE(8 + body.length, 4);
  return Buffer.concat([head, body]);
}

// Each master serves the sizes it was drawn for: the 16 px grid master for the taskbar,
// the heavier small master for 24-32 px, and the full master for everything larger.
const MASTER_SIZES = [
  { svg: tinySvg, sizes: [16] },
  { svg: smallSvg, sizes: [24, 32] },
  { svg: fullSvg, sizes: [48, 64, 128, 180, 192, 256, 512, 1024] },
];

const ICO_SIZES = [16, 24, 32, 48, 64, 128, 256];
const FAVICON_SIZES = [16, 32, 48];
const ICNS_SIZES = [16, 32, 64, 128, 256, 512, 1024];
const LINUX_SIZES = [16, 24, 32, 48, 64, 128, 256, 512];

(async () => {
  const pngBySize = new Map();
  for (const { svg, sizes } of MASTER_SIZES) {
    for (const size of sizes) pngBySize.set(size, await render(svg, size));
  }
  const pngFor = (size) => {
    const png = pngBySize.get(size);
    if (!png) throw new Error(`No icon master covers ${size}px`);
    return png;
  };
  const icoEntries = (sizes) => sizes.map((size) => ({ size, png: pngFor(size) }));

  // app assets
  fs.writeFileSync(path.join(ASSETS, 'icon.png'), pngFor(512));
  fs.writeFileSync(path.join(ASSETS, 'icon.ico'), await buildIco(icoEntries(ICO_SIZES)));
  fs.writeFileSync(path.join(ASSETS, 'icon.icns'), await buildIcns(new Map(ICNS_SIZES.map((s) => [s, pngFor(s)]))));

  // public web assets
  fs.writeFileSync(path.join(PUBLIC, 'icon.svg'), fullSvg);
  fs.writeFileSync(path.join(PUBLIC, 'favicon.svg'), smallSvg);
  fs.writeFileSync(path.join(PUBLIC, 'icon.png'), pngFor(512));
  fs.writeFileSync(path.join(PUBLIC, 'icon-192.png'), pngFor(192));
  fs.writeFileSync(path.join(PUBLIC, 'apple-touch-icon.png'), pngFor(180));
  fs.writeFileSync(path.join(PUBLIC, 'favicon.ico'), await buildIco(icoEntries(FAVICON_SIZES)));

  // Linux hicolor theme sizes (flat <size>x<size>.png names for electron-builder and .desktop installs)
  const LINUX_ICONS = path.join(ROOT, 'build', 'icons');
  fs.mkdirSync(LINUX_ICONS, { recursive: true });
  for (const size of LINUX_SIZES) {
    fs.writeFileSync(path.join(LINUX_ICONS, `${size}x${size}.png`), pngFor(size));
  }
  console.log('PVSE Studio icons rebuilt from SVG masters.');
})();

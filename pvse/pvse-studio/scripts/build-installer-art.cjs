#!/usr/bin/env node
// Renders the NSIS welcome/finish sidebar (164x314) and header (150x57) bitmaps
// from the selected "Assembly Line Mark" design: warm paper #F6F1E7, ink #1B1A17,
// one golden yellow #EAB308 station tick, serif wordmark.
const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

const STUDIO = path.resolve(__dirname, '..');
const OUT_DIR = path.join(STUDIO, 'installer', 'branding');
const PAPER = '#F6F1E7';
const INK = '#1B1A17';
const ACCENT = '#EAB308';
const SERIF = "'DejaVu Serif', 'Liberation Serif', Georgia, serif";

const MONOGRAM =
  'M 138 82 L 278 82 C 350 82 392 122 392 181 C 392 241 348 282 274 282 L 194 282 L 194 400 L 234 400 L 234 428 L 104 428 L 104 400 L 138 400 Z ' +
  'M 194 130 L 194 234 L 260 234 C 306 234 330 213 330 182 C 330 149 306 130 262 130 Z';

function mark(x, y, size) {
  const inner = `
    <defs>
      <clipPath id="f1"><rect x="68" y="76" width="376" height="96" rx="12"/></clipPath>
      <clipPath id="f2"><rect x="68" y="208" width="376" height="96" rx="12"/></clipPath>
      <clipPath id="f3"><rect x="68" y="340" width="376" height="96" rx="12"/></clipPath>
      <path id="m" fill-rule="evenodd" d="${MONOGRAM}"/>
    </defs>
    <g fill="${INK}">
      <use href="#m" clip-path="url(#f1)"/>
      <use href="#m" clip-path="url(#f2)"/>
      <use href="#m" clip-path="url(#f3)"/>
    </g>
    <g fill="none" stroke="${INK}" stroke-width="16">
      <rect x="62" y="70" width="388" height="108" rx="18"/>
      <rect x="62" y="202" width="388" height="108" rx="18"/>
      <rect x="62" y="334" width="388" height="108" rx="18"/>
    </g>
    <g fill="${INK}">
      <rect x="82" y="96" width="12" height="12" rx="2"/><rect x="82" y="118" width="12" height="12" rx="2"/><rect x="82" y="140" width="12" height="12" rx="2"/>
      <rect x="418" y="96" width="12" height="12" rx="2"/><rect x="418" y="118" width="12" height="12" rx="2"/><rect x="418" y="140" width="12" height="12" rx="2"/>
      <rect x="82" y="228" width="12" height="12" rx="2"/><rect x="82" y="250" width="12" height="12" rx="2"/><rect x="82" y="272" width="12" height="12" rx="2"/>
      <rect x="418" y="228" width="12" height="12" rx="2"/><rect x="418" y="250" width="12" height="12" rx="2"/><rect x="418" y="272" width="12" height="12" rx="2"/>
      <rect x="82" y="360" width="12" height="12" rx="2"/><rect x="82" y="382" width="12" height="12" rx="2"/><rect x="82" y="404" width="12" height="12" rx="2"/>
      <rect x="418" y="360" width="12" height="12" rx="2"/><rect x="418" y="382" width="12" height="12" rx="2"/><rect x="418" y="404" width="12" height="12" rx="2"/>
    </g>
    <rect x="432" y="218" width="34" height="76" rx="10" fill="${ACCENT}"/>`;
  const scale = size / 512;
  const cx = x + size / 2;
  const cy = y + size / 2;
  return `<g transform="translate(${cx} ${cy}) scale(${scale}) translate(-256 -256)">${inner}</g>`;
}

function sidebarSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="164" height="314" viewBox="0 0 164 314">
  <rect width="164" height="314" fill="${PAPER}"/>
  <rect x="10.5" y="10.5" width="143" height="293" rx="6" fill="none" stroke="${INK}" stroke-opacity="0.16"/>
  ${mark(38, 34, 88)}
  <text x="83" y="161" text-anchor="middle" font-family="${SERIF}" font-weight="bold" font-size="27" letter-spacing="3" fill="${INK}">PVSE</text>
  <text x="84.5" y="181" text-anchor="middle" font-family="${SERIF}" font-size="10" letter-spacing="4.2" fill="${INK}" fill-opacity="0.84">STUDIO</text>
  <rect x="72" y="195" width="20" height="3" rx="1.5" fill="${ACCENT}"/>
  <text x="82" y="228" text-anchor="middle" font-family="${SERIF}" font-size="10" fill="${INK}" fill-opacity="0.88">Vector animation</text>
  <text x="82" y="245" text-anchor="middle" font-family="${SERIF}" font-size="10" fill="${INK}" fill-opacity="0.88">Building visualisation</text>
  <text x="82" y="262" text-anchor="middle" font-family="${SERIF}" font-size="10" fill="${INK}" fill-opacity="0.88">3D character studio</text>
  <text x="82" y="292" text-anchor="middle" font-family="${SERIF}" font-size="7.6" letter-spacing="0.4" fill="${INK}" fill-opacity="0.62">Runs locally on your PC</text>
</svg>`;
}

function headerSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="150" height="57" viewBox="0 0 150 57">
  <rect width="150" height="57" fill="${PAPER}"/>
  ${mark(8, 8, 41)}
  <text x="55" y="27" font-family="${SERIF}" font-weight="bold" font-size="13.2" fill="${INK}">PVSE Studio</text>
  <text x="55.5" y="40" font-family="${SERIF}" font-size="6.9" letter-spacing="1.1" fill="${INK}" fill-opacity="0.72">LOCAL PRODUCTION</text>
  <rect x="55.5" y="45.5" width="16" height="2.4" rx="1.2" fill="${ACCENT}"/>
</svg>`;
}

function writeBmp(file, info, data) {
  const { width, height, channels } = info;
  const rowSize = Math.ceil((width * 3) / 4) * 4;
  const pixelSize = rowSize * height;
  const buf = Buffer.alloc(54 + pixelSize);
  buf.write('BM', 0, 'ascii');
  buf.writeUInt32LE(54 + pixelSize, 2);
  buf.writeUInt32LE(54, 10);
  buf.writeUInt32LE(40, 14);
  buf.writeInt32LE(width, 18);
  buf.writeInt32LE(height, 22);
  buf.writeUInt16LE(1, 26);
  buf.writeUInt16LE(24, 28);
  buf.writeUInt32LE(0, 30);
  buf.writeUInt32LE(pixelSize, 34);
  buf.writeInt32LE(2835, 38);
  buf.writeInt32LE(2835, 42);
  for (let y = 0; y < height; y += 1) {
    const srcRow = (height - 1 - y) * width * channels;
    const dstRow = 54 + y * rowSize;
    for (let x = 0; x < width; x += 1) {
      const s = srcRow + x * channels;
      const d = dstRow + x * 3;
      buf[d] = data[s + 2];
      buf[d + 1] = data[s + 1];
      buf[d + 2] = data[s];
    }
  }
  fs.writeFileSync(file, buf);
}

async function render(name, svg, width, height) {
  const { data, info } = await sharp(Buffer.from(svg))
    .flatten({ background: PAPER })
    .raw()
    .toBuffer({ resolveWithObject: true });
  if (info.width !== width || info.height !== height) {
    throw new Error(`${name}: expected ${width}x${height}, rendered ${info.width}x${info.height}`);
  }
  const file = path.join(OUT_DIR, `${name}.bmp`);
  writeBmp(file, info, data);
  console.log(`wrote ${path.relative(STUDIO, file)} (${info.width}x${info.height})`);
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  await render('sidebar', sidebarSvg(), 164, 314);
  await render('header', headerSvg(), 150, 57);
}

main().catch((err) => {
  console.error(err.message || err);
  process.exit(1);
});

#!/usr/bin/env node
// Patches the Windows launcher PE with the Assembly Line Mark icon and product
// metadata using resedit (pure JavaScript, no wine needed on Linux builds).
import fs from 'node:fs';
import path from 'node:path';
import * as PELibrary from 'pe-library';
import * as ResEdit from 'resedit';

const [exePath, iconPath, version] = process.argv.slice(2);
if (!exePath || !iconPath) {
  console.error('Usage: node scripts/patch-win-exe.mjs <exe> <icon.ico> [version]');
  process.exit(2);
}
const versionString = version || '1.0.0';

const data = fs.readFileSync(exePath);
const exe = PELibrary.NtExecutable.from(data, { ignoreCert: true });
const res = PELibrary.NtExecutableResource.from(exe);
const iconFile = ResEdit.Data.IconFile.from(fs.readFileSync(iconPath));
const icons = iconFile.icons.map((item) => item.data);

const groups = ResEdit.Resource.IconGroupEntry.fromEntries(res.entries);
if (groups.length === 0) {
  const iconData = ResEdit.Resource.IconGroupEntry.createIconEntriesFromIcons(icons, 1, 1033);
  for (const entry of iconData) res.entries.push(entry);
} else {
  for (const group of groups) {
    ResEdit.Resource.IconGroupEntry.replaceIconsForResource(res.entries, group.id, group.lang, icons);
  }
}

const viList = ResEdit.Resource.VersionInfo.fromEntries(res.entries);
if (viList.length > 0) {
  const vi = viList[0];
  vi.setFileVersion(versionString, 1033);
  vi.setProductVersion(versionString, 1033);
  vi.setStringValues(
    { lang: 1033, codepage: 1200 },
    {
      CompanyName: 'PVSE',
      FileDescription: 'PVSE Studio',
      FileVersion: versionString,
      InternalName: 'PVSE Studio',
      LegalCopyright: 'PVSE',
      OriginalFilename: 'PVSE Studio.exe',
      ProductName: 'PVSE Studio',
      ProductVersion: versionString,
    },
  );
  vi.outputToResourceEntries(res.entries);
} else {
  console.warn('warning: launcher has no version resource to update');
}

res.outputResource(exe);
const output = Buffer.from(exe.generate());
fs.writeFileSync(exePath, output);
console.log(`patched ${path.basename(exePath)}: ${icons.length} icon sizes, version ${versionString}`);

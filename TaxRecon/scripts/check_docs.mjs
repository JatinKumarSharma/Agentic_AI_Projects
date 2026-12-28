#!/usr/bin/env node
// Docs hygiene: balanced code fences and resolvable relative links in docs/*.md
import fs from "node:fs";
import path from "node:path";

const docsDir = path.resolve("docs");
let ok = true;

for (const f of fs.readdirSync(docsDir).filter((x) => x.endsWith(".md"))) {
  const full = path.join(docsDir, f);
  const text = fs.readFileSync(full, "utf8");
  const fences = (text.match(/^```/gm) || []).length;
  if (fences % 2) {
    ok = false;
    console.error(`FENCE UNBALANCED: docs/${f}`);
  }
  const dir = path.dirname(full);
  for (const m of text.matchAll(/\]\(([^)#\s]+)(?:#[^)]*)?\)/g)) {
    const target = m[1];
    if (/^https?:|^mailto:|^#/.test(target)) continue;
    if (!fs.existsSync(path.resolve(dir, target))) {
      ok = false;
      console.error(`BROKEN LINK: docs/${f} -> ${target}`);
    }
  }
}

console.log(ok ? "DOC CHECKS OK" : "DOC CHECKS FAILED");
process.exit(ok ? 0 : 1);

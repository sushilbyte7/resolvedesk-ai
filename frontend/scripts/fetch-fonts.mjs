// Downloads the Satoshi woff2 files (Fontshare, Indian Type Foundry) into
// src/assets/fonts/. The font binaries are deliberately NOT committed to the
// repo — this script fetches them at build time instead, so the deployed
// site still self-hosts the font. Runs automatically before `npm run build`
// (prebuild) and skips files that already exist; pass --force to re-fetch.
import { mkdir, writeFile, access } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEIGHTS = [400, 500, 700];
const outDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'src', 'assets', 'fonts');
const force = process.argv.includes('--force');

await mkdir(outDir, { recursive: true });

const missing = [];
for (const weight of WEIGHTS) {
  const file = join(outDir, `satoshi-${weight}.woff2`);
  if (!force) {
    try {
      await access(file);
      continue;
    } catch {
      // not downloaded yet
    }
  }
  missing.push(weight);
}

if (missing.length === 0) {
  console.log('Satoshi fonts already present, skipping download.');
  process.exit(0);
}

const cssUrl = `https://api.fontshare.com/v2/css?f[]=satoshi@${WEIGHTS.join(',')}&display=swap`;
const css = await (await fetch(cssUrl)).text();

for (const block of css.matchAll(/@font-face\s*\{([^}]*)\}/g)) {
  const weight = Number(block[1].match(/font-weight:\s*(\d+)/)?.[1]);
  const url = block[1].match(/url\('(?:https:)?\/\/([^']+\.woff2)'\)/)?.[1];
  if (!missing.includes(weight) || !url) continue;
  const res = await fetch(`https://${url}`);
  if (!res.ok) throw new Error(`Font download failed for weight ${weight}: HTTP ${res.status}`);
  await writeFile(join(outDir, `satoshi-${weight}.woff2`), Buffer.from(await res.arrayBuffer()));
  console.log(`Downloaded satoshi-${weight}.woff2`);
}

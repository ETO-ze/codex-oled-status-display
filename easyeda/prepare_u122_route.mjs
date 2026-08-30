import { readFile, writeFile } from "node:fs/promises";

const input = process.argv[2] || "D:/codex/codex-oled/design/router/u122-grid-preview.json";
const output = process.argv[3] || "D:/codex/codex-oled/design/router/u122-route.json";
const preview = JSON.parse(await readFile(input, "utf8"));
if (preview.failure) throw new Error(JSON.stringify(preview.failure));

const paths = preview.paths.slice(2);
paths.push(
  { net: "+3V3", layer: 16, x1: 892.5, y1: 920, x2: 892.875, y2: 920, width: 6 },
  { net: "+3V3", layer: 2, x1: 892.875, y1: 844.155, x2: 892.875, y2: 920, width: 6 },
);
const vias = [{ net: "+3V3", x: 892.875, y: 920, hole: 8, diameter: 12 }];
await writeFile(output, JSON.stringify({ net: "+3V3", root: "4371f2126e279551e91", paths, vias }, null, 2));
console.log(JSON.stringify({ output, paths: paths.length, vias: vias.length }));

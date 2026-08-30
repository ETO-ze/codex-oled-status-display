import { readFile } from "node:fs/promises";

const input = process.argv[2];
if (!input) throw new Error("Usage: node analyze_ses.mjs <file.ses>");

function extractNetBlocks(text) {
  const blocks = [];
  let cursor = 0;
  while ((cursor = text.indexOf("(net ", cursor)) >= 0) {
    let depth = 0;
    let quoted = false;
    let escaped = false;
    let end = cursor;
    for (; end < text.length; end += 1) {
      const ch = text[end];
      if (quoted) {
        if (escaped) escaped = false;
        else if (ch === "\\") escaped = true;
        else if (ch === '"') quoted = false;
      } else if (ch === '"') quoted = true;
      else if (ch === "(") depth += 1;
      else if (ch === ")" && --depth === 0) { end += 1; break; }
    }
    blocks.push(text.slice(cursor, end));
    cursor = end;
  }
  return blocks;
}

const text = await readFile(input, "utf8");
const nets = [];
for (const block of extractNetBlocks(text)) {
  const name = block.match(/^\(net\s+"?([^"\s()]+)"?/s)?.[1];
  if (!name) continue;
  const layers = [...new Set([...block.matchAll(/\(path\s+([^\s()]+)/g)].map((m) => m[1]))];
  const paths = [...block.matchAll(/\(path\s+[^\s()]+/g)].length;
  const vias = [...block.matchAll(/\(via\s+/g)].length;
  nets.push({ name, layers, paths, vias });
}
const inner1 = nets.filter((n) => n.name !== "GND" && n.layers.includes("Inner1"));
console.log(JSON.stringify({
  file: input,
  netCount: nets.length,
  pathCount: nets.reduce((sum, n) => sum + n.paths, 0),
  viaCount: nets.reduce((sum, n) => sum + n.vias, 0),
  nonGroundInner1: inner1,
  nets,
}, null, 2));

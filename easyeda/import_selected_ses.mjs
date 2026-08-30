import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const sesPath = process.env.SES_PATH;
const selected = new Set((process.env.NETS || "").split(",").map((x) => x.trim()).filter(Boolean));
const allowVias = process.env.ALLOW_VIAS === "1";
const allowedLayers = new Set((process.env.ALLOW_LAYERS || "BottomLayer")
  .split(",").map((x) => x.trim()).filter(Boolean));
const layerIds = { TopLayer: 1, BottomLayer: 2, Inner1: 15, Inner2: 16 };
if (!sesPath || selected.size === 0) throw new Error("SES_PATH and NETS are required");

async function execute(code, timeoutMs = 90_000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${BRIDGE}/execute`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ code, windowId: WINDOW_ID }),
      signal: controller.signal,
    });
    const body = await response.json();
    if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
    return body.result;
  } finally {
    clearTimeout(timer);
  }
}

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

function parseSelected(text) {
  const segments = [];
  const vias = [];
  const found = new Set();
  for (const block of extractNetBlocks(text)) {
    const name = block.match(/^\(net\s+"?([^"\s()]+)"?/s)?.[1];
    if (!selected.has(name)) continue;
    found.add(name);
    const pathPattern = /\(path\s+([^\s()]+)\s+(\d+)\s+([\s\S]*?)\s*\)/g;
    for (const match of block.matchAll(pathPattern)) {
      const [, layerName, widthRaw, body] = match;
      if (!allowedLayers.has(layerName)) {
        throw new Error(`${name} uses ${layerName}, allowed: ${[...allowedLayers].join(", ")}`);
      }
      const numbers = [...body.matchAll(/-?\d+/g)].map((m) => Number(m[0]) / 1000);
      if (numbers.length < 4 || numbers.length % 2 !== 0) continue;
      for (let i = 0; i + 3 < numbers.length; i += 2) {
        const [startX, startY, endX, endY] = numbers.slice(i, i + 4);
        if (startX === endX && startY === endY) continue;
        segments.push({ net: name, layer: layerIds[layerName], startX, startY, endX, endY, width: Number(widthRaw) / 1000 });
      }
    }
    for (const match of block.matchAll(/\(via\s+[^\s()]+\s+(-?\d+)\s+(-?\d+)/g)) {
      vias.push({ net: name, x: Number(match[1]) / 1000, y: Number(match[2]) / 1000 });
    }
  }
  const missing = [...selected].filter((net) => !found.has(net));
  if (missing.length) throw new Error(`Selected nets not found in SES: ${missing.join(", ")}`);
  if (vias.length && !allowVias) throw new Error(`Selected critical routes contain ${vias.length} vias`);
  for (const via of vias) {
    via.layers = [...new Set(segments
      .filter((s) => s.net === via.net && (
        (Math.abs(s.startX - via.x) <= 0.002 && Math.abs(s.startY - via.y) <= 0.002) ||
        (Math.abs(s.endX - via.x) <= 0.002 && Math.abs(s.endY - via.y) <= 0.002)
      ))
      .map((s) => s.layer))];
  }
  return { segments, vias };
}

const text = await readFile(sesPath, "utf8");
const geometry = parseSelected(text);
const created = [];
for (let offset = 0; offset < geometry.segments.length; offset += 120) {
  const batch = geometry.segments.slice(offset, offset + 120);
  const ids = await execute(`
    const batch = ${JSON.stringify(batch)};
    const ids = [];
    for (const s of batch) {
      const p = await eda.pcb_PrimitiveLine.create(s.net, s.layer, s.startX, s.startY, s.endX, s.endY, s.width, true);
      ids.push(p && (p.primitiveId || p.id || p.uuid || p));
    }
    return ids;
  `);
  created.push(...ids);
}
const createdVias = [];
if (allowVias) {
  for (let offset = 0; offset < geometry.vias.length; offset += 120) {
    const batch = geometry.vias.slice(offset, offset + 120);
    const ids = await execute(`
      const batch = ${JSON.stringify(batch)};
      const ids = [];
      for (const v of batch) {
        const p = await eda.pcb_PrimitiveVia.create(v.net, v.x, v.y, 12.0078, 24.0158);
        ids.push(p && (p.primitiveId || p.id || p.uuid || p));
        for (const layer of v.layers) {
          await eda.pcb_PrimitiveLine.create(v.net, layer, v.x - 2, v.y, v.x + 2, v.y, 10.05, true);
        }
      }
      return ids;
    `);
    createdVias.push(...ids);
  }
}
console.log(JSON.stringify({
  sesPath,
  nets: [...selected],
  layers: [...allowedLayers],
  segments: geometry.segments.length,
  vias: geometry.vias.length,
  created: created.length,
  createdVias: createdVias.length,
}));

import { readFile } from "node:fs/promises";

const input = process.argv[2] || "D:/codex/codex-oled/design/router/board2-current.json";
const net = process.argv[3] || "GND";
const centreOnly = process.argv[4] === "centre";
const g = JSON.parse(await readFile(input, "utf8"));

const lines = g.lines.filter((p) => p.net === net).map((p) => ({ ...p, kind: "line" }));
const vias = g.vias.filter((p) => p.net === net).map((p) => ({ ...p, kind: "via" }));
const pads = g.pads.filter((p) => p.net === net).map((p) => ({ ...p, kind: "pad" }));
const objects = [...lines, ...vias, ...pads];

const parent = objects.map((_, i) => i);
function find(i) {
  while (parent[i] !== i) {
    parent[i] = parent[parent[i]];
    i = parent[i];
  }
  return i;
}
function join(i, j) {
  const a = find(i), b = find(j);
  if (a !== b) parent[b] = a;
}
function layers(p) {
  if (p.kind === "via") return new Set([1, 2, 15, 16]);
  return new Set([p.layer]);
}
function layerOverlap(a, b) {
  const la = layers(a), lb = layers(b);
  for (const x of la) if (lb.has(x)) return true;
  return false;
}
function pointSegDist(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  if (dx === 0 && dy === 0) return Math.hypot(px - x1, py - y1);
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}
function orient(ax, ay, bx, by, cx, cy) {
  return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
}
function segIntersect(a, b) {
  const o1 = orient(a.x1, a.y1, a.x2, a.y2, b.x1, b.y1);
  const o2 = orient(a.x1, a.y1, a.x2, a.y2, b.x2, b.y2);
  const o3 = orient(b.x1, b.y1, b.x2, b.y2, a.x1, a.y1);
  const o4 = orient(b.x1, b.y1, b.x2, b.y2, a.x2, a.y2);
  return o1 * o2 <= 1e-8 && o3 * o4 <= 1e-8;
}
function lineLineDist(a, b) {
  if (segIntersect(a, b)) return 0;
  return Math.min(
    pointSegDist(a.x1, a.y1, b.x1, b.y1, b.x2, b.y2),
    pointSegDist(a.x2, a.y2, b.x1, b.y1, b.x2, b.y2),
    pointSegDist(b.x1, b.y1, a.x1, a.y1, a.x2, a.y2),
    pointSegDist(b.x2, b.y2, a.x1, a.y1, a.x2, a.y2),
  );
}
function padHalf(p) {
  if (!Array.isArray(p.pad)) return [0, 0];
  if (p.pad[0] === "RECT" || p.pad[0] === "OVAL") {
    let hx = Number(p.pad[1]) / 2, hy = Number(p.pad[2]) / 2;
    const turns = Math.abs(Math.sin(Number(p.rotation) || 0)) > 0.7;
    if (turns) [hx, hy] = [hy, hx];
    return [hx, hy];
  }
  if (p.pad[0] === "POLYGON" && Array.isArray(p.pad[1])) {
    const nums = p.pad[1].filter((x) => typeof x === "number");
    const xs = nums.filter((_, i) => i % 2 === 0), ys = nums.filter((_, i) => i % 2 === 1);
    return [(Math.max(...xs) - Math.min(...xs)) / 2, (Math.max(...ys) - Math.min(...ys)) / 2];
  }
  return [0, 0];
}
function center(p) {
  if (p.kind === "line") return [(p.x1 + p.x2) / 2, (p.y1 + p.y2) / 2];
  return [p.x, p.y];
}
function connected(a, b) {
  if (!layerOverlap(a, b)) return false;
  if (centreOnly) {
    const same = (x1, y1, x2, y2) => Math.abs(x1 - x2) <= 0.11 && Math.abs(y1 - y2) <= 0.11;
    if (a.kind === "line" && b.kind === "line") {
      return same(a.x1, a.y1, b.x1, b.y1) || same(a.x1, a.y1, b.x2, b.y2) || same(a.x2, a.y2, b.x1, b.y1) || same(a.x2, a.y2, b.x2, b.y2);
    }
    if (a.kind === "line" || b.kind === "line") {
      const l = a.kind === "line" ? a : b, q = a.kind === "line" ? b : a;
      return same(l.x1, l.y1, q.x, q.y) || same(l.x2, l.y2, q.x, q.y);
    }
    return same(a.x, a.y, b.x, b.y);
  }
  if (a.kind === "line" && b.kind === "line") return lineLineDist(a, b) <= (a.width + b.width) / 2 + 0.05;
  if (a.kind === "line" || b.kind === "line") {
    const l = a.kind === "line" ? a : b, q = a.kind === "line" ? b : a;
    if (q.kind === "via") return pointSegDist(q.x, q.y, l.x1, l.y1, l.x2, l.y2) <= q.diameter / 2 + l.width / 2 + 0.05;
    const [hx, hy] = padHalf(q);
    const samples = [[q.x, q.y], [q.x - hx, q.y], [q.x + hx, q.y], [q.x, q.y - hy], [q.x, q.y + hy]];
    return samples.some(([x, y]) => pointSegDist(x, y, l.x1, l.y1, l.x2, l.y2) <= l.width / 2 + 0.1);
  }
  const [ax, ay] = center(a), [bx, by] = center(b);
  if (a.kind === "via" && b.kind === "via") return Math.hypot(ax - bx, ay - by) <= (a.diameter + b.diameter) / 2 + 0.05;
  const [ahx, ahy] = a.kind === "pad" ? padHalf(a) : [a.diameter / 2, a.diameter / 2];
  const [bhx, bhy] = b.kind === "pad" ? padHalf(b) : [b.diameter / 2, b.diameter / 2];
  return Math.abs(ax - bx) <= ahx + bhx + 0.05 && Math.abs(ay - by) <= ahy + bhy + 0.05;
}

for (let i = 0; i < objects.length; i++) {
  for (let j = i + 1; j < objects.length; j++) if (connected(objects[i], objects[j])) join(i, j);
}
const groups = new Map();
for (let i = 0; i < objects.length; i++) {
  const root = find(i);
  if (!groups.has(root)) groups.set(root, []);
  groups.get(root).push(objects[i]);
}
const summary = [...groups.values()].map((items, index) => ({
  island: index + 1,
  count: items.length,
  pads: items.filter((x) => x.kind === "pad").map((x) => ({ id: x.id, x: x.x, y: x.y, layer: x.layer })),
  vias: items.filter((x) => x.kind === "via").map((x) => ({ id: x.id, x: x.x, y: x.y })),
  lines: items.filter((x) => x.kind === "line").length,
})).sort((a, b) => b.count - a.count);

console.log(JSON.stringify({ net, objectCount: objects.length, islandCount: summary.length, islands: summary }, null, 2));

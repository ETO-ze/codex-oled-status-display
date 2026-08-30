import { readFile, writeFile } from "node:fs/promises";

const input = process.argv[2] || "D:/codex/codex-oled/design/router/board2-geometry.json";
const output = process.argv[3] || "D:/codex/codex-oled/design/router/board2-grid-1v1.json";
const targetNet = process.argv[4] || "+1V1";
const requestedTargetIds = new Set((process.argv[5] || "").split(",").filter(Boolean));
const requestedRootId = process.argv[6] || "";
const g = JSON.parse(await readFile(input, "utf8"));

const STEP = 2.5;
const TRACE_WIDTH = Number(process.argv[7] || 8);
const CLEARANCE = Number(process.argv[9] || 6);
const VIA_DIAMETER = Number(process.argv[8] || 14);
const requestedRootX = process.argv[10] === undefined ? null : Number(process.argv[10]);
const requestedRootY = process.argv[11] === undefined ? null : Number(process.argv[11]);
const requestedRootLayer = process.argv[12] === undefined ? null : Number(process.argv[12]);
const VIA_RADIUS = VIA_DIAMETER / 2;
const LAYERS = targetNet === "GND" ? [1, 2, 15, 16] : [1, 2, 16];
const left = g.board.left;
const top = g.board.top;
const nx = Math.floor((g.board.right - left) / STEP) + 1;
const ny = Math.floor((g.board.bottom - top) / STEP) + 1;
const cellCount = nx * ny;
const blocked = LAYERS.map(() => new Uint8Array(cellCount));
const viaBlocked = new Uint8Array(cellCount);

const idx = (ix, iy) => iy * nx + ix;
const xy = (cell) => [left + (cell % nx) * STEP, top + Math.floor(cell / nx) * STEP];
const toCell = (x, y) => idx(Math.max(0, Math.min(nx - 1, Math.round((x - left) / STEP))), Math.max(0, Math.min(ny - 1, Math.round((y - top) / STEP))));

function layerIndexesForPad(p) {
  if (p.hole) return [0, 1, 2];
  const li = LAYERS.indexOf(p.layer);
  return li < 0 ? [] : [li];
}

function markCircle(array, x, y, radius) {
  const ix0 = Math.max(0, Math.floor((x - radius - left) / STEP));
  const ix1 = Math.min(nx - 1, Math.ceil((x + radius - left) / STEP));
  const iy0 = Math.max(0, Math.floor((y - radius - top) / STEP));
  const iy1 = Math.min(ny - 1, Math.ceil((y + radius - top) / STEP));
  const r2 = radius * radius;
  for (let iy = iy0; iy <= iy1; iy++) for (let ix = ix0; ix <= ix1; ix++) {
    const dx = left + ix * STEP - x;
    const dy = top + iy * STEP - y;
    if (dx * dx + dy * dy <= r2) array[idx(ix, iy)] = 1;
  }
}

function distanceToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const d2 = dx * dx + dy * dy;
  const t = d2 ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / d2)) : 0;
  const qx = x1 + t * dx;
  const qy = y1 + t * dy;
  return Math.hypot(px - qx, py - qy);
}

function markLine(array, line, radius) {
  const ix0 = Math.max(0, Math.floor((Math.min(line.x1, line.x2) - radius - left) / STEP));
  const ix1 = Math.min(nx - 1, Math.ceil((Math.max(line.x1, line.x2) + radius - left) / STEP));
  const iy0 = Math.max(0, Math.floor((Math.min(line.y1, line.y2) - radius - top) / STEP));
  const iy1 = Math.min(ny - 1, Math.ceil((Math.max(line.y1, line.y2) + radius - top) / STEP));
  for (let iy = iy0; iy <= iy1; iy++) for (let ix = ix0; ix <= ix1; ix++) {
    const x = left + ix * STEP;
    const y = top + iy * STEP;
    if (distanceToSegment(x, y, line.x1, line.y1, line.x2, line.y2) <= radius) array[idx(ix, iy)] = 1;
  }
}

function padSize(p) {
  const w = Number(p.pad?.[1] || 20);
  const h = Number(p.pad?.[2] || w);
  return [w, h];
}

function markPad(array, p, inflate) {
  const [w, h] = padSize(p);
  const radius = Math.hypot(w / 2, h / 2) + inflate;
  const ix0 = Math.max(0, Math.floor((p.x - radius - left) / STEP));
  const ix1 = Math.min(nx - 1, Math.ceil((p.x + radius - left) / STEP));
  const iy0 = Math.max(0, Math.floor((p.y - radius - top) / STEP));
  const iy1 = Math.min(ny - 1, Math.ceil((p.y + radius - top) / STEP));
  const a = -(Number(p.rotation || 0) * Math.PI / 180);
  const c = Math.cos(a), s = Math.sin(a);
  for (let iy = iy0; iy <= iy1; iy++) for (let ix = ix0; ix <= ix1; ix++) {
    const dx = left + ix * STEP - p.x;
    const dy = top + iy * STEP - p.y;
    const lx = dx * c - dy * s;
    const ly = dx * s + dy * c;
    const ox = Math.max(Math.abs(lx) - w / 2, 0);
    const oy = Math.max(Math.abs(ly) - h / 2, 0);
    if (Math.hypot(ox, oy) <= inflate) array[idx(ix, iy)] = 1;
  }
}

const traceInflate = TRACE_WIDTH / 2 + CLEARANCE;
const viaInflate = VIA_RADIUS + CLEARANCE;
for (const line of g.lines) {
  if (line.net === targetNet) continue;
  const li = LAYERS.indexOf(line.layer);
  if (li >= 0) markLine(blocked[li], line, Number(line.width || 10) / 2 + traceInflate);
  markLine(viaBlocked, line, Number(line.width || 10) / 2 + viaInflate);
}
for (const pad of g.pads) {
  if (pad.net !== targetNet) for (const li of layerIndexesForPad(pad)) markPad(blocked[li], pad, traceInflate);
  markPad(viaBlocked, pad, pad.net === targetNet ? 5 : viaInflate);
}
for (const via of g.vias) {
  if (via.net === targetNet) continue;
  const rTrace = Number(via.diameter || 24) / 2 + traceInflate;
  const rVia = Number(via.diameter || 24) / 2 + viaInflate;
  for (const b of blocked) markCircle(b, via.x, via.y, rTrace);
  markCircle(viaBlocked, via.x, via.y, rVia);
}

// Keep through-vias out of component bodies. Pad extents are a reliable local
// proxy for the assembly courtyard in this project, including the RP2040 QFN.
for (const comp of g.components) {
  const cpads = g.pads.filter(p => p.id.startsWith(comp.id));
  if (!cpads.length) continue;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const p of cpads) {
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x);
    y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  const margin = 5;
  const ix0 = Math.max(0, Math.floor((x0 - margin - left) / STEP));
  const ix1 = Math.min(nx - 1, Math.ceil((x1 + margin - left) / STEP));
  const iy0 = Math.max(0, Math.floor((y0 - margin - top) / STEP));
  const iy1 = Math.min(ny - 1, Math.ceil((y1 + margin - top) / STEP));
  for (let iy = iy0; iy <= iy1; iy++) for (let ix = ix0; ix <= ix1; ix++) viaBlocked[idx(ix, iy)] = 1;
}

class Heap {
  constructor() { this.a = []; }
  push(item) { let i = this.a.length; this.a.push(item); while (i) { const p = (i - 1) >> 1; if (this.a[p][0] <= item[0]) break; this.a[i] = this.a[p]; i = p; } this.a[i] = item; }
  pop() { if (!this.a.length) return null; const root = this.a[0]; const last = this.a.pop(); if (this.a.length) { let i = 0; while (true) { let c = i * 2 + 1; if (c >= this.a.length) break; if (c + 1 < this.a.length && this.a[c + 1][0] < this.a[c][0]) c++; if (this.a[c][0] >= last[0]) break; this.a[i] = this.a[c]; i = c; } this.a[i] = last; } return root; }
  get length() { return this.a.length; }
}

const stateCount = cellCount * LAYERS.length;
const tree = new Set();
const allPaths = [];
const allVias = [];
function padCells(p) {
  const [w,h] = padSize(p);
  const a = -(Number(p.rotation || 0) * Math.PI / 180), c=Math.cos(a), s=Math.sin(a);
  const r=Math.hypot(w/2,h/2), out=[];
  const ix0=Math.max(0,Math.floor((p.x-r-left)/STEP)), ix1=Math.min(nx-1,Math.ceil((p.x+r-left)/STEP));
  const iy0=Math.max(0,Math.floor((p.y-r-top)/STEP)), iy1=Math.min(ny-1,Math.ceil((p.y+r-top)/STEP));
  for(let iy=iy0;iy<=iy1;iy++)for(let ix=ix0;ix<=ix1;ix++){
    const dx=left+ix*STEP-p.x,dy=top+iy*STEP-p.y,lx=dx*c-dy*s,ly=dx*s+dy*c;
    if(Math.abs(lx)<=w/2&&Math.abs(ly)<=h/2)out.push(idx(ix,iy));
  }
  return out;
}
let targets = g.pads.filter(p => p.net === targetNet && LAYERS.includes(p.layer));
if (targets.length < 2) throw new Error(`Need at least two pads for ${targetNet}`);
targets.sort((a, b) => (b.x + b.y) - (a.x + a.y));
const root = requestedRootId
  ? targets.find(p => p.id === requestedRootId)
  : targets[0];
if (!root) throw new Error(`Root pad not found: ${requestedRootId}`);
const goalX = requestedRootX ?? root.x;
const goalY = requestedRootY ?? root.y;
targets = requestedTargetIds.size
  ? targets.filter(p => requestedTargetIds.has(p.id) && p.id !== root.id)
  : targets.filter(p => p.id !== root.id);
if (!targets.length) throw new Error("No target pads selected");
if (requestedRootX !== null && requestedRootY !== null) {
  const rootLayer = requestedRootLayer ?? root.layer;
  if (!LAYERS.includes(rootLayer)) throw new Error(`Unsupported root layer: ${rootLayer}`);
  tree.add(LAYERS.indexOf(rootLayer) * cellCount + toCell(requestedRootX, requestedRootY));
} else {
  for(const c of padCells(root))tree.add(LAYERS.indexOf(root.layer) * cellCount + c);
}

const moves = [[1,0,10],[-1,0,10],[0,1,10],[0,-1,10],[1,1,14],[1,-1,14],[-1,1,14],[-1,-1,14]];
function routeOne(pad) {
  const startStates = padCells(pad).map(c=>LAYERS.indexOf(pad.layer)*cellCount+c).filter(s=>!blocked[Math.floor(s/cellCount)][s%cellCount]);
  if(!startStates.length)startStates.push(LAYERS.indexOf(pad.layer)*cellCount+toCell(pad.x,pad.y));
  const start = startStates[0];
  const dist = new Float64Array(stateCount); dist.fill(Infinity);
  const prev = new Int32Array(stateCount); prev.fill(-1);
  const heap = new Heap(); for(const s of startStates){dist[s]=0;prev[s]=-2;heap.push([0,s]);}
  let goal = -1;
  let visited = 0, viaClearVisited = 0, nearest = Infinity, nearestState = -1;
  while (heap.length) {
    const [d, state] = heap.pop();
    if (d !== dist[state]) continue;
    visited++;
    if(!viaBlocked[state%cellCount])viaClearVisited++;
    const cc=state%cellCount,[cx,cy]=xy(cc),near=Math.hypot(cx-goalX,cy-goalY);
    if(near<nearest){nearest=near;nearestState=state;}
    if (tree.has(state)) { goal = state; break; }
    const li = Math.floor(state / cellCount);
    const cell = state % cellCount;
    const ix = cell % nx, iy = Math.floor(cell / nx);
    for (const [dx, dy, cost] of moves) {
      const jx = ix + dx, jy = iy + dy;
      if (jx < 0 || jy < 0 || jx >= nx || jy >= ny) continue;
      const nc = idx(jx, jy);
      if (blocked[li][nc]) continue;
      if (dx && dy && (blocked[li][idx(ix + dx, iy)] || blocked[li][idx(ix, iy + dy)])) continue;
      const ns = li * cellCount + nc;
      const nd = d + cost;
      if (nd < dist[ns]) { dist[ns] = nd; prev[ns] = state; heap.push([nd, ns]); }
    }
    if (!viaBlocked[cell]) for (let lj = 0; lj < LAYERS.length; lj++) if (lj !== li && !blocked[lj][cell]) {
      const ns = lj * cellCount + cell;
      const nd = d + 120;
      if (nd < dist[ns]) { dist[ns] = nd; prev[ns] = state; heap.push([nd, ns]); }
    }
  }
  if (goal < 0) {
    const sc = start % cellCount, six = sc % nx, siy = Math.floor(sc / nx), sli = Math.floor(start / cellCount);
    const around = moves.map(([dx,dy]) => ({dx,dy,blocked: six+dx<0||siy+dy<0||six+dx>=nx||siy+dy>=ny ? true : !!blocked[sli][idx(six+dx,siy+dy)]}));
    const nearestPoint = nearestState < 0 ? [null, null] : xy(nearestState % cellCount);
    throw new Error(`No route from pad ${pad.id} at ${pad.x},${pad.y}; visited=${visited} viaClearVisited=${viaClearVisited} nearest=${nearest.toFixed(2)} nearestPoint=${nearestPoint[0]},${nearestPoint[1]} nearestLayer=${nearestState<0?'?':LAYERS[Math.floor(nearestState/cellCount)]} startBlocked=${!!blocked[sli][sc]} viaBlocked=${!!viaBlocked[sc]} around=${JSON.stringify(around)}`);
  }
  const states = [];
  for (let s = goal; s >= 0; s = prev[s]) { states.push(s); if (prev[s] === -2) break; }
  states.reverse();
  for (const s of states) tree.add(s);
  const points = states.map(s => ({ layer: LAYERS[Math.floor(s / cellCount)], ...(() => { const [x,y]=xy(s%cellCount); return {x,y}; })() }));
  if(points[0].x!==pad.x||points[0].y!==pad.y)points.unshift({layer:pad.layer,x:pad.x,y:pad.y});
  for (let i = 1; i < points.length; i++) if (points[i].layer !== points[i-1].layer) allVias.push({ net: targetNet, x: points[i].x, y: points[i].y, hole: 8, diameter: VIA_DIAMETER });
  let a = points[0], lastDx = null, lastDy = null;
  for (let i = 1; i < points.length; i++) {
    const b = points[i];
    if (b.layer !== a.layer) { a = b; lastDx = lastDy = null; continue; }
    const dx = Math.sign(b.x - points[i-1].x), dy = Math.sign(b.y - points[i-1].y);
    if (lastDx === null) { lastDx = dx; lastDy = dy; }
    const next = points[i+1];
    const ndx = next && next.layer === b.layer ? Math.sign(next.x - b.x) : null;
    const ndy = next && next.layer === b.layer ? Math.sign(next.y - b.y) : null;
    if (!next || next.layer !== b.layer || ndx !== dx || ndy !== dy) {
      if (a.x !== b.x || a.y !== b.y) allPaths.push({ net: targetNet, layer: b.layer, x1: a.x, y1: a.y, x2: b.x, y2: b.y, width: TRACE_WIDTH });
      a = b; lastDx = lastDy = null;
    }
  }
  return { pad: pad.id, cost: dist[goal], states: states.length };
}

const routed = [];
let failure = null;
for (const pad of targets) {
  try { routed.push(routeOne(pad)); }
  catch (error) { failure = { pad: pad.id, message: error.message }; break; }
}
const uniqueVias = [...new Map(allVias.map(v => [`${v.x},${v.y}`, v])).values()];
await writeFile(output, JSON.stringify({ net: targetNet, root: root.id, routed, failure, paths: allPaths, vias: uniqueVias }, null, 2));
console.log(JSON.stringify({ output, net: targetNet, pads: routed.length + 1, paths: allPaths.length, vias: uniqueVias.length, routed, failure }));

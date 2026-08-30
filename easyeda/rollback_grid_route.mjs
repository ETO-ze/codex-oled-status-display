import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const input = process.argv[2];
const extraPath = process.argv[3] ? JSON.parse(process.argv[3]) : null;
if (!input) throw new Error("Usage: node rollback_grid_route.mjs route.json [extraPathJson]");
const route = JSON.parse(await readFile(input, "utf8"));
const paths = [...route.paths];
if (extraPath) paths.push(extraPath);
for (const v of route.vias) {
  for (const layer of [1, 2, 16]) {
    paths.push({ net: v.net, layer, x1: v.x - 2, y1: v.y, x2: v.x + 2, y2: v.y });
  }
}

async function execute(code) {
  const response = await fetch(BRIDGE, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ code, windowId: WINDOW_ID }),
  });
  const body = await response.json();
  if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
  return body.result;
}

const result = await execute(`
  const paths=${JSON.stringify(paths)};
  const vias=${JSON.stringify(route.vias)};
  const eq=(a,b)=>Math.abs(a-b)<0.001;
  const deletedLines=[];
  for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveLine.get(id);
    const hit=paths.some(s=>p.net===s.net&&p.layer===s.layer&&(
      (eq(p.startX,s.x1)&&eq(p.startY,s.y1)&&eq(p.endX,s.x2)&&eq(p.endY,s.y2))||
      (eq(p.startX,s.x2)&&eq(p.startY,s.y2)&&eq(p.endX,s.x1)&&eq(p.endY,s.y1))
    ));
    if(hit){await eda.pcb_PrimitiveLine.delete(id);deletedLines.push(id);}
  }
  const deletedVias=[];
  for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveVia.get(id);
    if(vias.some(v=>p.net===v.net&&eq(p.x,v.x)&&eq(p.y,v.y))){
      await eda.pcb_PrimitiveVia.delete(id);deletedVias.push(id);
    }
  }
  for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
  await eda.pcb_Document.save();
  return {lines:deletedLines.length,vias:deletedVias.length};
`);
console.log(JSON.stringify(result));

import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const PCB_UUID = "2aa13d2fde5ffabb";
const snapshotPath = process.argv[2];
const net = process.argv[3];
if (!snapshotPath || !net) throw new Error("Usage: node restore_net_from_snapshot.mjs snapshot.json NET");

const geometry = JSON.parse(await readFile(snapshotPath, "utf8"));
const lines = geometry.lines.filter((p) => p.net === net);
const vias = geometry.vias.filter((p) => p.net === net);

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
  const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(!info||info.uuid!==${JSON.stringify(PCB_UUID)})throw new Error('Pinned PCB is not active');
  const net=${JSON.stringify(net)},lines=${JSON.stringify(lines)},vias=${JSON.stringify(vias)};
  const oldLineIds=[];
  for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveLine.get(id);if(p&&p.net===net)oldLineIds.push(id);
  }
  if(oldLineIds.length)await eda.pcb_PrimitiveLine.delete(oldLineIds);
  const oldViaIds=[];
  for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveVia.get(id);if(p&&p.net===net)oldViaIds.push(id);
  }
  if(oldViaIds.length)await eda.pcb_PrimitiveVia.delete(oldViaIds);
  const createdVias=[];
  for(const v of vias){const p=await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType??0,undefined,0,false);createdVias.push(p&&(p.primitiveId||p.id||p));}
  const createdLines=[];
  for(const s of lines){const p=await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);createdLines.push(p&&(p.primitiveId||p.id||p));}
  for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
  await eda.pcb_Document.save();
  const drc=await eda.pcb_Drc.check(true,false,true);
  const summary={};for(const g of drc)summary[g.name]=g.count;
  return {net,deleted:{lines:oldLineIds.length,vias:oldViaIds.length},created:{lines:createdLines.length,vias:createdVias.length},summary,drc};
`);

console.log(JSON.stringify(result, null, 2));

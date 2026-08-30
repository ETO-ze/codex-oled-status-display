import { writeFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const OUTPUT = process.argv[2] || "D:/codex/codex-oled/design/router/board2-geometry.json";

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

const lines = await execute(`
  const out=[];
  for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveLine.get(id);
    out.push({id,net:p.net,layer:p.layer,x1:p.startX,y1:p.startY,x2:p.endX,y2:p.endY,width:p.lineWidth});
  }
  return out;
`);
const pads = await execute(`
  const out=[];
  for(const id of await eda.pcb_PrimitivePad.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitivePad.get(id);
    out.push({id,net:p.net,layer:p.layer,x:p.x,y:p.y,rotation:p.rotation,pad:p.pad,hole:p.hole,padType:p.padType});
  }
  return out;
`);
const vias = await execute(`
  const out=[];
  for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveVia.get(id);
    out.push({id,net:p.net,x:p.x,y:p.y,hole:p.holeDiameter,diameter:p.diameter,viaType:p.viaType});
  }
  return out;
`);
const components = await execute(`
  const out=[];
  for(const id of await eda.pcb_PrimitiveComponent.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveComponent.get(id);
    out.push({id,designator:p.designator,layer:p.layer,x:p.x,y:p.y,rotation:p.rotation,pads:p.pads});
  }
  return out;
`);

await writeFile(OUTPUT, JSON.stringify({ board: { left: 20, top: 20, right: 1751.65, bottom: 1239.84 }, lines, pads, vias, components }, null, 2));
console.log(JSON.stringify({ output: OUTPUT, lines: lines.length, pads: pads.length, vias: vias.length, components: components.length }));

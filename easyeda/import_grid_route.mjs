import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const input = process.argv[2];
if (!input) throw new Error("Usage: node import_grid_route.mjs route.json");
const route = JSON.parse(await readFile(input, "utf8"));

async function execute(code) {
  const response = await fetch(BRIDGE, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ code, windowId: WINDOW_ID }) });
  const body = await response.json();
  if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
  return body.result;
}

const result = await execute(`
  const paths=${JSON.stringify(route.paths)};
  const vias=${JSON.stringify(route.vias)};
  const lineIds=[],viaIds=[];
  const existingVias=[];
  for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
    const v=await eda.pcb_PrimitiveVia.get(id);
    existingVias.push({id,net:v.net,x:v.x,y:v.y});
  }
  for(const s of paths){const p=await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);lineIds.push(p&&(p.primitiveId||p.id||p));}
  for(const v of vias){
    const same=existingVias.find(e=>e.net===v.net&&Math.abs(e.x-v.x)<0.001&&Math.abs(e.y-v.y)<0.001);
    if(!same){
      const p=await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,0,undefined,0,false);
      viaIds.push(p&&(p.primitiveId||p.id||p));
      existingVias.push({id:p&&(p.primitiveId||p.id||p),net:v.net,x:v.x,y:v.y});
    }
    // EasyEDA's connectivity graph needs a same-net primitive touching the
    // via center on every routing layer used by this board.  Short center
    // stubs are geometrically contained by the via keepout used by the grid
    // router and make the inter-layer junction explicit.
    for(const layer of (v.net==='GND'?[1,2,15,16]:[1,2,16])){
      const s=await eda.pcb_PrimitiveLine.create(v.net,layer,v.x-2,v.y,v.x+2,v.y,8,false);
      lineIds.push(s&&(s.primitiveId||s.id||s));
    }
  }
  return {lineIds,viaIds};
`);
console.log(JSON.stringify({ input, net: route.net, ...result }));

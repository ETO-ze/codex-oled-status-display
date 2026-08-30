import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const PCB_UUID = "2aa13d2fde5ffabb";
const snapshot = JSON.parse(await readFile("D:/codex/codex-oled/design/router/board2-after-d1.json", "utf8"));
const oldLines = snapshot.lines.filter(p => p.net === "LCD_RST_N");
const oldVias = snapshot.vias.filter(p => p.net === "LCD_RST_N");
const candidateLines = oldLines
  .filter(p => !["52cd00d79ce71d26", "4856469991df791d"].includes(p.id))
  .map(({ net, layer, x1, y1, x2, y2, width }) => ({ net, layer, x1, y1, x2, y2, width }));
candidateLines.push(
  { net: "LCD_RST_N", layer: 1, x1: 880.16, y1: 1218.98, x2: 880.16, y2: 1182.318, width: 10.05 },
  { net: "LCD_RST_N", layer: 1, x1: 880.16, y1: 1182.318, x2: 900, y2: 1162.478, width: 10.05 },
  { net: "LCD_RST_N", layer: 1, x1: 900, y1: 1162.478, x2: 900, y2: 1020, width: 10.05 },
  { net: "LCD_RST_N", layer: 1, x1: 900, y1: 1020, x2: 1002.682, y2: 1020, width: 10.05 },
  { net: "LCD_RST_N", layer: 1, x1: 1002.682, y1: 1020, x2: 1002.682, y2: 1081.887, width: 10.05 },
);

async function execute(code) {
  const response = await fetch(BRIDGE, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ code, windowId: WINDOW_ID }) });
  const body = await response.json();
  if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
  return body.result;
}

const result = await execute(`
  const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(!info||info.uuid!==${JSON.stringify(PCB_UUID)})throw new Error('Pinned PCB is not active');
  const net='LCD_RST_N',oldLines=${JSON.stringify(oldLines)},oldVias=${JSON.stringify(oldVias)},candidateLines=${JSON.stringify(candidateLines)};
  const summarize=(drc)=>{const o={connection:0,netlist:0,hard:0,names:{}};for(const g of drc||[]){const n=Number(g.count||0);o.names[g.name]=n;if(g.name==='Connection Error')o.connection+=n;else if(g.name==='Netlist Error')o.netlist+=n;else o.hard+=n;}return o;};
  const deleteNet=async()=>{
    const ls=[];for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveLine.get(id);if(p&&p.net===net)ls.push(id);}if(ls.length)await eda.pcb_PrimitiveLine.delete(ls);
    const vs=[];for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveVia.get(id);if(p&&p.net===net)vs.push(id);}if(vs.length)await eda.pcb_PrimitiveVia.delete(vs);
  };
  const createNet=async(lines,vias)=>{for(const v of vias)await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType??0,undefined,0,false);for(const s of lines)await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);};
  const before=summarize(await eda.pcb_Drc.check(true,false,true));
  await deleteNet();
  try{
    await createNet(candidateLines,oldVias);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    const verbose=await eda.pcb_Drc.check(true,false,true),after=summarize(verbose);
    if(after.hard>0||after.connection>before.connection)throw new Error('LCD_RST reroute gate failed '+JSON.stringify({before,after,verbose}));
    await eda.pcb_Document.save();
    return {committed:true,before,after,lines:candidateLines.length,vias:oldVias.length};
  }catch(error){
    await deleteNet();await createNet(oldLines,oldVias);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    await eda.pcb_Document.save();
    return {committed:false,error:String(error&&error.stack||error),rolledBack:summarize(await eda.pcb_Drc.check(true,false,true))};
  }
`);
console.log(JSON.stringify(result, null, 2));

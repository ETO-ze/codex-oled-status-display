import { readFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const PCB_UUID = "2aa13d2fde5ffabb";
const snapshot = JSON.parse(await readFile("D:/codex/codex-oled/design/router/board2-pre-u122-reroute.json", "utf8"));
const oldLines = snapshot.lines.filter((p) => p.net === "RGB_DATA_3V3");
const oldVias = snapshot.vias.filter((p) => p.net === "RGB_DATA_3V3");

async function execute(code) {
  const response = await fetch(BRIDGE, {method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({code,windowId:WINDOW_ID})});
  const body = await response.json();
  if(!response.ok||!body.success)throw new Error(body.error||`HTTP ${response.status}`);
  return body.result;
}

const result=await execute(`
  const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(!info||info.uuid!==${JSON.stringify(PCB_UUID)})throw new Error('Pinned PCB is not active');
  const oldLines=${JSON.stringify(oldLines)},oldVias=${JSON.stringify(oldVias)},net='RGB_DATA_3V3';
  const summarize=(drc)=>{const o={connection:0,netlist:0,hard:0,names:{}};for(const g of drc||[]){const n=Number(g.count||0);o.names[g.name]=n;if(g.name==='Connection Error')o.connection+=n;else if(g.name==='Netlist Error')o.netlist+=n;else o.hard+=n;}return o;};
  const before=summarize(await eda.pcb_Drc.check(true,false,true));
  const deleteNet=async()=>{
    const ls=[];for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveLine.get(id);if(p&&p.net===net)ls.push(id);}if(ls.length)await eda.pcb_PrimitiveLine.delete(ls);
    const vs=[];for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveVia.get(id);if(p&&p.net===net)vs.push(id);}if(vs.length)await eda.pcb_PrimitiveVia.delete(vs);
    return {lines:ls.length,vias:vs.length};
  };
  const deleted=await deleteNet();
  const paths=[
    {x1:750.845,y1:780.865,x2:727.774,y2:780.865,width:7.878},
    {x1:727.774,y1:780.865,x2:726.688,y2:781.951,width:7.878},
    {x1:726.688,y1:781.951,x2:726.688,y2:789.663,width:7.878},
    {x1:726.688,y1:789.663,x2:719.849,y2:796.502,width:10.05},
    {x1:719.849,y1:796.502,x2:720,y2:830,width:10.05},
    {x1:720,y1:830,x2:585,y2:830,width:10.05},
    {x1:585,y1:830,x2:585,y2:920,width:10.05},
    {x1:585,y1:920,x2:490,y2:920,width:10.05},
    {x1:490,y1:920,x2:490,y2:1043.11,width:10.05},
    {x1:490,y1:1043.11,x2:520,y2:1043.11,width:10.05}
  ];
  try{
    const created=[];
    for(const s of paths){const p=await eda.pcb_PrimitiveLine.create(net,2,s.x1,s.y1,s.x2,s.y2,s.width,false);created.push(p&&(p.primitiveId||p.id||p));}
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    const afterVerbose=await eda.pcb_Drc.check(true,false,true),after=summarize(afterVerbose);
    if(after.hard>0||after.connection>before.connection)throw new Error('Bottom RGB gate failed '+JSON.stringify({before,after,afterVerbose}));
    await eda.pcb_Document.save();
    return {committed:true,before,after,deleted,created};
  }catch(error){
    await deleteNet();
    for(const v of oldVias)await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType??0,undefined,0,false);
    for(const s of oldLines)await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    await eda.pcb_Document.save();
    const rolledBack=summarize(await eda.pcb_Drc.check(true,false,true));
    return {committed:false,error:String(error&&error.stack||error),before,rolledBack};
  }
`);
console.log(JSON.stringify(result,null,2));

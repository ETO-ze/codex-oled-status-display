const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const PCB_UUID = "2aa13d2fde5ffabb";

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
  const oldLineIds=['dafce044049a69d7','9f6742062f02eb79','ff2f640fc9f3da2a','048bad05fff6ae4a','7fe73297b4d38e22','0e25f79de231840a'];
  const oldViaId='930834af053cd14d';
  const oldLines=[];
  for(const id of oldLineIds){
    const p=await eda.pcb_PrimitiveLine.get(id);
    if(!p)throw new Error('Missing RGB baseline line '+id);
    oldLines.push({net:p.net,layer:p.layer,x1:p.startX,y1:p.startY,x2:p.endX,y2:p.endY,width:p.lineWidth,primitiveLock:!!p.primitiveLock});
  }
  const ov=await eda.pcb_PrimitiveVia.get(oldViaId);
  if(!ov)throw new Error('Missing RGB baseline via '+oldViaId);
  const oldVia={net:ov.net,x:ov.x,y:ov.y,hole:ov.holeDiameter,diameter:ov.diameter,viaType:ov.viaType??0,primitiveLock:!!ov.primitiveLock};
  const summarize=(drc)=>{
    const out={connection:0,netlist:0,hard:0,names:{}};
    for(const g of drc||[]){const n=Number(g.count||0);out.names[g.name]=n;if(g.name==='Connection Error')out.connection+=n;else if(g.name==='Netlist Error')out.netlist+=n;else out.hard+=n;}return out;
  };
  const before=summarize(await eda.pcb_Drc.check(true,false,true));
  const created=[];
  let newViaId=null;
  try{
    await eda.pcb_PrimitiveLine.delete(oldLineIds);
    await eda.pcb_PrimitiveVia.delete(oldViaId);
    const nv=await eda.pcb_PrimitiveVia.create('RGB_DATA_3V3',718,810,12,24,0,undefined,0,false);
    newViaId=nv&&(nv.primitiveId||nv.id||nv);
    const paths=[
      {layer:2,x1:719.849,y1:796.502,x2:718,y2:810,width:10.05},
      {layer:16,x1:718,y1:810,x2:718,y2:922.425,width:10.05},
      {layer:16,x1:718,y1:922.425,x2:640.512,y2:999.913,width:10.05},
      {layer:16,x1:716,y1:810,x2:720,y2:810,width:10.05},
      {layer:2,x1:716,y1:810,x2:720,y2:810,width:10.05},
      {layer:16,x1:638.512,y1:999.913,x2:642.512,y2:999.913,width:10.05}
    ];
    for(const s of paths){const p=await eda.pcb_PrimitiveLine.create('RGB_DATA_3V3',s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);created.push(p&&(p.primitiveId||p.id||p));}
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    const afterVerbose=await eda.pcb_Drc.check(true,false,true);
    const after=summarize(afterVerbose);
    if(after.hard>0||after.connection>before.connection)throw new Error('RGB reroute gate failed '+JSON.stringify({before,after,afterVerbose}));
    await eda.pcb_Document.save();
    return {committed:true,before,after,deleted:{lines:oldLineIds,via:oldViaId},created:{lines:created,via:newViaId}};
  }catch(error){
    const remove=[];
    for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
      const p=await eda.pcb_PrimitiveLine.get(id);
      if(p&&p.net==='RGB_DATA_3V3'&&created.includes(id))remove.push(id);
    }
    if(remove.length)await eda.pcb_PrimitiveLine.delete(remove);
    if(newViaId&&await eda.pcb_PrimitiveVia.get(newViaId))await eda.pcb_PrimitiveVia.delete(newViaId);
    const rv=await eda.pcb_PrimitiveVia.create(oldVia.net,oldVia.x,oldVia.y,oldVia.hole,oldVia.diameter,oldVia.viaType,undefined,0,oldVia.primitiveLock);
    for(const s of oldLines)await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,s.primitiveLock);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    await eda.pcb_Document.save();
    const rolledBack=summarize(await eda.pcb_Drc.check(true,false,true));
    return {committed:false,error:String(error&&error.stack||error),before,rolledBack,restoredVia:rv&&(rv.primitiveId||rv.id||rv)};
  }
`);

console.log(JSON.stringify(result, null, 2));

import { readFile } from "node:fs/promises";

const BRIDGE="http://127.0.0.1:49620/execute";
const WINDOW_ID="c6a1bbf9-7f1f-4ec2-a460-631791418522";
const PCB_UUID="2aa13d2fde5ffabb";
const snapshot=JSON.parse(await readFile("D:/codex/codex-oled/design/router/board2-pre-u122-reroute.json","utf8"));
const oldLines=snapshot.lines.filter(p=>p.net==="XIN"||p.net==="XOUT");
const oldVias=snapshot.vias.filter(p=>p.net==="XIN"||p.net==="XOUT");

async function execute(code){
  const response=await fetch(BRIDGE,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({code,windowId:WINDOW_ID})});
  const body=await response.json();if(!response.ok||!body.success)throw new Error(body.error||`HTTP ${response.status}`);return body.result;
}

const result=await execute(`
  const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(!info||info.uuid!==${JSON.stringify(PCB_UUID)})throw new Error('Pinned PCB is not active');
  const y1Id='1f566bad0fd75a91',oldLines=${JSON.stringify(oldLines)},oldVias=${JSON.stringify(oldVias)};
  const y1=await eda.pcb_PrimitiveComponent.get(y1Id);if(!y1)throw new Error('Y1 missing');
  const oldPlacement={x:y1.x,y:y1.y,rotation:y1.rotation,layer:y1.layer};
  const summarize=(drc)=>{const o={connection:0,netlist:0,hard:0,names:{}};for(const g of drc||[]){const n=Number(g.count||0);o.names[g.name]=n;if(g.name==='Connection Error')o.connection+=n;else if(g.name==='Netlist Error')o.netlist+=n;else o.hard+=n;}return o;};
  const deleteNets=async()=>{
    const ls=[];for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveLine.get(id);if(p&&(p.net==='XIN'||p.net==='XOUT'))ls.push(id);}if(ls.length)await eda.pcb_PrimitiveLine.delete(ls);
    const vs=[];for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){const p=await eda.pcb_PrimitiveVia.get(id);if(p&&(p.net==='XIN'||p.net==='XOUT'))vs.push(id);}if(vs.length)await eda.pcb_PrimitiveVia.delete(vs);
    return {lines:ls.length,vias:vs.length};
  };
  const before=summarize(await eda.pcb_Drc.check(true,false,true));
  const deleted=await deleteNets();
  try{
    await eda.pcb_PrimitiveComponent.modify(y1Id,{x:785.205,y:1010,rotation:180});
    const padXin=await eda.pcb_PrimitivePad.get('1f566bad0fd75a91e13');
    const padXout=await eda.pcb_PrimitivePad.get('1f566bad0fd75a91e15');
    if(Math.abs(padXin.x-828.515)>0.05||Math.abs(padXin.y-976.535)>0.05||Math.abs(padXout.x-741.895)>0.05||Math.abs(padXout.y-1043.465)>0.05)throw new Error('Unexpected Y1 pad transform '+JSON.stringify({padXin,padXout}));
    const xin=oldLines.filter(s=>s.net==='XIN'&&s.id!=='443c41a43d2a2797').map(s=>({net:s.net,layer:s.layer,x1:s.x1,y1:s.y1,x2:s.x2,y2:s.y2,width:s.width}));
    xin.push(
      {net:'XIN',layer:2,x1:780,y1:880,x2:780,y2:976.535,width:6},
      {net:'XIN',layer:2,x1:780,y1:976.535,x2:828.515,y2:976.535,width:6}
    );
    const xout=[
      {net:'XOUT',layer:2,x1:877.125,y1:844.155,x2:877.125,y2:1009.5,width:6},
      {net:'XOUT',layer:2,x1:877.125,y1:1009.5,x2:785.205,y2:1009.5,width:6},
      {net:'XOUT',layer:2,x1:785.205,y1:1009.5,x2:785.205,y2:1043.465,width:6},
      {net:'XOUT',layer:2,x1:785.205,y1:1043.465,x2:741.895,y2:1043.465,width:8},
      {net:'XOUT',layer:2,x1:682.56,y1:900,x2:682.56,y2:1043.465,width:8},
      {net:'XOUT',layer:2,x1:682.56,y1:1043.465,x2:741.895,y2:1043.465,width:8}
    ];
    const viaIds=[];
    for(const v of oldVias){const p=await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType??0,undefined,0,false);viaIds.push(p&&(p.primitiveId||p.id||p));}
    const lineIds=[];
    for(const s of [...xin,...xout]){const p=await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);lineIds.push(p&&(p.primitiveId||p.id||p));}
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    const afterVerbose=await eda.pcb_Drc.check(true,false,true),after=summarize(afterVerbose);
    if(after.hard>0||after.connection>before.connection)throw new Error('Y1 placement gate failed '+JSON.stringify({before,after,afterVerbose}));
    await eda.pcb_Document.save();
    return {committed:true,before,after,oldPlacement,newPlacement:{x:785.205,y:1010,rotation:180},deleted,created:{lines:lineIds,vias:viaIds},pads:{xin:{x:padXin.x,y:padXin.y},xout:{x:padXout.x,y:padXout.y}}};
  }catch(error){
    await deleteNets();
    await eda.pcb_PrimitiveComponent.modify(y1Id,oldPlacement);
    for(const v of oldVias)await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType??0,undefined,0,false);
    for(const s of oldLines)await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    await eda.pcb_Document.save();
    const rolledBack=summarize(await eda.pcb_Drc.check(true,false,true));
    return {committed:false,error:String(error&&error.stack||error),before,rolledBack};
  }
`);
console.log(JSON.stringify(result,null,2));

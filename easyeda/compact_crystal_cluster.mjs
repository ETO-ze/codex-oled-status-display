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
  const PCB_UUID=${JSON.stringify(PCB_UUID)};
  const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(!info||info.uuid!==PCB_UUID)throw new Error('Pinned PCB is not active: '+JSON.stringify(info));

  const compIds={
    Y1:'1f566bad0fd75a91',
    C11:'f58a502491331307',
    C12:'0141b99b63905919'
  };
  const oldPlacement={};
  for(const [name,id] of Object.entries(compIds)){
    const c=await eda.pcb_PrimitiveComponent.get(id);
    if(!c)throw new Error('Missing component '+name+' '+id);
    oldPlacement[name]={x:c.x,y:c.y,rotation:c.rotation,layer:c.layer};
  }

  const oldLines=[];
  for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveLine.get(id);
    if(p&&(p.net==='XIN'||p.net==='XOUT'))oldLines.push({
      id,net:p.net,layer:p.layer,x1:p.startX,y1:p.startY,x2:p.endX,y2:p.endY,
      width:p.lineWidth,primitiveLock:!!p.primitiveLock
    });
  }
  const oldVias=[];
  for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
    const p=await eda.pcb_PrimitiveVia.get(id);
    if(p&&(p.net==='XIN'||p.net==='XOUT'))oldVias.push({
      id,net:p.net,x:p.x,y:p.y,hole:p.holeDiameter,diameter:p.diameter,
      viaType:p.viaType??0,primitiveLock:!!p.primitiveLock
    });
  }

  const summarize=(drc)=>{
    const out={connection:0,netlist:0,hard:0,names:{}};
    for(const group of drc||[]){
      const count=Number(group.count||0);
      out.names[group.name]=count;
      if(group.name==='Connection Error')out.connection+=count;
      else if(group.name==='Netlist Error')out.netlist+=count;
      else out.hard+=count;
    }
    return out;
  };
  const before=summarize(await eda.pcb_Drc.check(true,false,true));
  const newLineIds=[];
  let failedDrc=null;
  let committed=false;
  try{
    if(oldLines.length)await eda.pcb_PrimitiveLine.delete(oldLines.map(x=>x.id));
    if(oldVias.length)await eda.pcb_PrimitiveVia.delete(oldVias.map(x=>x.id));

    // Compact oscillator cluster on the RP2040 bottom side.  Y1 is rotated so
    // its two signal pads can be reached without crossing the U1_22 power escape.
    await eda.pcb_PrimitiveComponent.modify(compIds.Y1,{x:790,y:950,rotation:90});
    await eda.pcb_PrimitiveComponent.modify(compIds.C11,{x:660,y:907,rotation:180});
    await eda.pcb_PrimitiveComponent.modify(compIds.C12,{x:930,y:993,rotation:0});

    const padIds={
      u1Xin:'4371f2126e279551e89',u1Xout:'4371f2126e279551e90',
      yXin:'1f566bad0fd75a91e13',yXout:'1f566bad0fd75a91e15',
      cXin:'f58a502491331307e15',cXout:'0141b99b63905919e15'
    };
    const pads={};
    for(const [name,id] of Object.entries(padIds)){
      const p=await eda.pcb_PrimitivePad.get(id);
      if(!p)throw new Error('Missing pad after placement '+name+' '+id);
      pads[name]={x:p.x,y:p.y,layer:p.layer,net:p.net};
    }
    const expected={
      yXin:[756.535,906.69],yXout:[823.465,993.31],
      cXin:[687.56,907],cXout:[902.44,993]
    };
    for(const [name,xy] of Object.entries(expected)){
      const p=pads[name];
      if(Math.abs(p.x-xy[0])>0.05||Math.abs(p.y-xy[1])>0.05)
        throw new Error('Unexpected transformed pad '+name+': '+JSON.stringify(p));
    }

    const paths=[
      // XIN: drop below the U1 pad row, cross the open channel above Y1,
      // then enter the Y1 pad from its own side.
      {net:'XIN',layer:2,x1:pads.u1Xin.x,y1:pads.u1Xin.y,x2:pads.u1Xin.x,y2:870,width:8},
      {net:'XIN',layer:2,x1:pads.u1Xin.x,y1:870,x2:793.225,y2:870,width:8},
      {net:'XIN',layer:2,x1:793.225,y1:870,x2:pads.yXin.x,y2:pads.yXin.y,width:8},
      {net:'XIN',layer:2,x1:pads.yXin.x,y1:pads.yXin.y,x2:pads.cXin.x,y2:pads.cXin.y,width:8},
      // XOUT: a straight, separated corridor beside the crystal body; the
      // horizontal segment also joins the nearby load capacitor.
      {net:'XOUT',layer:2,x1:pads.u1Xout.x,y1:pads.u1Xout.y,x2:875,y2:850,width:8},
      {net:'XOUT',layer:2,x1:875,y1:850,x2:875,y2:pads.yXout.y,width:8},
      {net:'XOUT',layer:2,x1:pads.yXout.x,y1:pads.yXout.y,x2:pads.cXout.x,y2:pads.cXout.y,width:8}
    ];
    for(const s of paths){
      const p=await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,false);
      const id=p&&(p.primitiveId||p.id||p);
      if(!id)throw new Error('Line creation failed '+JSON.stringify(s));
      newLineIds.push(id);
    }
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    const afterVerbose=await eda.pcb_Drc.check(true,false,true);
    const after=summarize(afterVerbose);
    if(after.hard>0||after.connection>before.connection){
      failedDrc=afterVerbose;
      throw new Error('Placement/routing gate failed: '+JSON.stringify({before,after}));
    }
    await eda.pcb_Document.save();
    committed=true;
    return {committed,before,after,oldPlacement,newPlacement:{Y1:{x:790,y:950,rotation:90},C11:{x:660,y:907,rotation:180},C12:{x:930,y:993,rotation:0}},deleted:{lines:oldLines.length,vias:oldVias.length},createdLineIds:newLineIds,pads};
  }catch(error){
    const currentLines=[];
    for(const id of await eda.pcb_PrimitiveLine.getAllPrimitiveId()){
      const p=await eda.pcb_PrimitiveLine.get(id);
      if(p&&(p.net==='XIN'||p.net==='XOUT'))currentLines.push(id);
    }
    if(currentLines.length)await eda.pcb_PrimitiveLine.delete(currentLines);
    const currentVias=[];
    for(const id of await eda.pcb_PrimitiveVia.getAllPrimitiveId()){
      const p=await eda.pcb_PrimitiveVia.get(id);
      if(p&&(p.net==='XIN'||p.net==='XOUT'))currentVias.push(id);
    }
    if(currentVias.length)await eda.pcb_PrimitiveVia.delete(currentVias);
    for(const [name,id] of Object.entries(compIds))await eda.pcb_PrimitiveComponent.modify(id,oldPlacement[name]);
    for(const v of oldVias)await eda.pcb_PrimitiveVia.create(v.net,v.x,v.y,v.hole,v.diameter,v.viaType,undefined,0,v.primitiveLock);
    for(const s of oldLines)await eda.pcb_PrimitiveLine.create(s.net,s.layer,s.x1,s.y1,s.x2,s.y2,s.width,s.primitiveLock);
    for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();
    await eda.pcb_Document.save();
    const rolledBack=summarize(await eda.pcb_Drc.check(true,false,true));
    return {committed:false,error:String(error&&error.stack||error),before,failedDrc,rolledBack};
  }
`);

console.log(JSON.stringify(result, null, 2));

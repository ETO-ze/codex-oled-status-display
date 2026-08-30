import { writeFile } from "node:fs/promises";

const bridge = "http://127.0.0.1:49620/execute";
const windowId = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const projectUuid = "c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325";
const pcbUuid = "2aa13d2fde5ffabb";
const pageUuid = "bdb5503503f7c202";

async function execute(code) {
  const response = await fetch(bridge, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ code, windowId }),
  });
  const body = await response.json();
  if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
  return body.result;
}

const pcbNetlist = await execute(`
  const tab=await eda.dmt_EditorControl.openDocument("${pcbUuid}");
  await eda.dmt_EditorControl.activateDocument(tab);
  return await eda.pcb_Net.getNetlist();
`);
const schematicNetlist = await execute(`
  const tab=await eda.dmt_EditorControl.openDocument("${pageUuid}");
  await eda.dmt_EditorControl.activateDocument(tab);
  return await eda.sch_Netlist.getNetlist();
`);
await execute(`
  const tab=await eda.dmt_EditorControl.openDocument("${pcbUuid}");
  await eda.dmt_EditorControl.activateDocument(tab);
  return await eda.dmt_SelectControl.getCurrentDocumentInfo();
`);

await writeFile("D:/codex/codex-oled/design/router/pcb.net", pcbNetlist ?? "", "utf8");
await writeFile("D:/codex/codex-oled/design/router/schematic.net", schematicNetlist ?? "", "utf8");
console.log(JSON.stringify({ projectUuid, pcbLength: pcbNetlist?.length, schematicLength: schematicNetlist?.length }));

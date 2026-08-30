import { writeFile } from "node:fs/promises";

const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const output = process.argv[2] || "D:/codex/codex-oled/design/router/board2-rendered.png";

const response = await fetch(BRIDGE, {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({
    windowId: WINDOW_ID,
    code: `
      const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();
      const blob=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(info.tabId);
      const bytes=new Uint8Array(await blob.arrayBuffer());
      let binary='';
      for(let i=0;i<bytes.length;i+=0x8000)binary+=String.fromCharCode(...bytes.subarray(i,i+0x8000));
      return {mime:blob.type,data:btoa(binary)};
    `,
  }),
});
const body = await response.json();
if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
await writeFile(output, Buffer.from(body.result.data, "base64"));
console.log(JSON.stringify({ output, mime: body.result.mime }));

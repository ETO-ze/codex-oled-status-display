const BRIDGE = "http://127.0.0.1:49620/execute";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const code = Buffer.concat(chunks).toString("utf8");
if (!code.trim()) throw new Error("JavaScript code is required on stdin");

const response = await fetch(BRIDGE, {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ code, windowId: WINDOW_ID }),
});
const body = await response.json();
if (!response.ok || !body.success) {
  throw new Error(body.error || `EasyEDA bridge HTTP ${response.status}`);
}
console.log(JSON.stringify(body.result));

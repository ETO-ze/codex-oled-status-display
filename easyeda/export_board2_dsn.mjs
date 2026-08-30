import { mkdir, writeFile } from "node:fs/promises";
import { dirname } from "node:path";

const BRIDGE = "http://127.0.0.1:49620";
const WINDOW_ID = "c6a1bbf9-7f1f-4ec2-a460-631791418522";
const OUTPUT = "D:/codex/codex-oled/design/router/board2-constrained.dsn";
const CRITICAL_OUTPUT = "D:/codex/codex-oled/design/router/board2-critical-bottom-only.dsn";

async function execute(code) {
  const response = await fetch(`${BRIDGE}/execute`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ code, windowId: WINDOW_ID }),
  });
  const body = await response.json();
  if (!response.ok || !body.success) throw new Error(body.error || `HTTP ${response.status}`);
  return body.result;
}

function constrainLayers(dsn) {
  const layerNames = { 1: "TopLayer", 2: "BottomLayer", 15: "Inner1", 16: "Inner2" };
  dsn = dsn.replace(/\(path\s+(1|2|15|16)\s+/g, (_, layerId) => `(path ${layerNames[layerId]} `);
  const inner1Signal = "    (layer Inner1\n      (type signal)\n    )";
  const inner1Ground = "    (layer Inner1\n      (type power)\n      (use_net GND)\n    )";
  let prepared = dsn.replace(inner1Signal, inner1Ground);
  if (prepared === dsn) throw new Error("Could not convert Inner1 to a GND plane");
  prepared = prepared.replaceAll(
    "        (use_via via0)",
    "        (use_via via0)\n        (use_layer TopLayer BottomLayer Inner2)",
  );
  const bottomOnly = [
    "XIN", "XOUT",
    "QSPI_SS", "QSPI_SCLK", "QSPI_SD0", "QSPI_SD1", "QSPI_SD2", "QSPI_SD3",
    "USB_DM_CONN", "USB_DP_CONN",
  ];
  for (const net of bottomOnly) {
    const general = `(class ${net} '${net}'\n      (circuit \n        (use_via via0)\n        (use_layer TopLayer BottomLayer Inner2)`;
    const bottom = `(class ${net} '${net}'\n      (circuit \n        (use_via via0)\n        (use_layer BottomLayer)`;
    if (!prepared.includes(general)) throw new Error(`Missing class ${net}`);
    prepared = prepared.replace(general, bottom);
  }
  return prepared;
}

const file = await execute(`
  const f = await eda.pcb_ManufactureData.getDsnFile("CodexOLED_Board2_modern");
  return { name: f.name, size: f.size, text: await f.text() };
`);
const constrained = constrainLayers(file.text);
const criticalBottomOnly = constrained
  .replace(
    "    (layer TopLayer\n      (type signal)\n    )",
    "    (layer TopLayer\n      (type power)\n      (use_net GND)\n    )",
  )
  .replace(
    "    (layer Inner2\n      (type signal)\n    )",
    "    (layer Inner2\n      (type power)\n      (use_net GND)\n    )",
  );
if (criticalBottomOnly === constrained) throw new Error("Could not create the Bottom-only critical DSN");
await mkdir(dirname(OUTPUT), { recursive: true });
await writeFile(OUTPUT, constrained, "utf8");
await writeFile(CRITICAL_OUTPUT, criticalBottomOnly, "utf8");
console.log(JSON.stringify({
  output: OUTPUT,
  criticalOutput: CRITICAL_OUTPUT,
  sourceSize: file.size,
  outputSize: constrained.length,
  criticalOutputSize: criticalBottomOnly.length,
}));

const BRIDGE = "http://127.0.0.1:49620";
const ROUTER = "ws://127.0.0.1:3579/router";
const WINDOW_ID = "20d8d039-993a-47f7-bff1-a13585712953";

async function execute(code, timeoutMs = 60_000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${BRIDGE}/execute`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ code, windowId: WINDOW_ID }),
      signal: controller.signal,
    });
    const body = await response.json();
    if (!response.ok || !body.success) {
      throw new Error(body.error || `EasyEDA bridge HTTP ${response.status}`);
    }
    return body.result;
  } finally {
    clearTimeout(timer);
  }
}

function prepareDsn(dsn) {
  let prepared = dsn.replaceAll(
    "        (use_via via0)",
    "        (use_via via0)\n        (use_layer TopLayer BottomLayer Inner2)",
  );

  const bottomOnly = [
    "XIN", "XOUT",
    "QSPI_SS", "QSPI_SCLK", "QSPI_SD0", "QSPI_SD1", "QSPI_SD2", "QSPI_SD3",
    "USB_DM_CONN", "USB_DP_CONN", "USB_DM", "USB_DP",
  ];
  for (const net of bottomOnly) {
    const marker = `(class ${net} '${net}'\n      (circuit \n        (use_via via0)\n        (use_layer TopLayer BottomLayer Inner2)`;
    const replacement = `(class ${net} '${net}'\n      (circuit \n        (use_via via0)\n        (use_layer BottomLayer)`;
    if (!prepared.includes(marker)) throw new Error(`Missing DSN class for ${net}`);
    prepared = prepared.replace(marker, replacement);
  }
  const groundMarker = `(class GND 'GND'\n      (circuit \n        (use_via via0)\n        (use_layer TopLayer BottomLayer Inner2)`;
  const groundReplacement = `(class GND 'GND'\n      (circuit \n        (use_via via0)\n        (use_layer Inner1)`;
  if (!prepared.includes(groundMarker)) throw new Error("Missing DSN class for GND");
  prepared = prepared.replace(groundMarker, groundReplacement);
  return prepared;
}

function runRouter(dsn) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(ROUTER);
    const watchdog = setTimeout(() => {
      socket.close();
      reject(new Error("Router did not finish within 7 minutes"));
    }, 780_000);
    socket.addEventListener("open", () => {
      socket.send(JSON.stringify({
        a: "startRoute",
        data: dsn,
        timeout: 600,
        progressInterval: 15,
        optimizeTime: 12,
      }));
    });
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(String(event.data));
      if (message.a === "heartbeat") {
        socket.send(JSON.stringify({ a: "heartbeat" }));
      } else if (message.a === "routingProgress") {
        console.log(JSON.stringify({
          stage: "routing",
          incomplete: message.inCompleteNetNum,
          netsWithGeometry: message.data ? Object.keys(message.data).length : 0,
        }));
      } else if (message.a === "routingResult") {
        clearTimeout(watchdog);
        socket.close();
        resolve(message);
      }
    });
    socket.addEventListener("error", () => {
      clearTimeout(watchdog);
      reject(new Error("WebSocket connection to the local router failed"));
    });
  });
}

function normalizeRouterData(data) {
  const entries = Object.values(data || {});
  const layerMap = new Map([[1, 1], [2, 2], [15, 15], [16, 16]]);
  const segments = [];
  const vias = [];
  const sourceLayers = new Set();
  for (const entry of entries) {
    if (!entry?.net) continue;
    if (entry.net === "GND") continue;
    for (const wire of entry.wires || []) {
      const sourceLayer = Number(wire.layerid);
      sourceLayers.add(sourceLayer);
      const layer = layerMap.get(sourceLayer);
      if (!layer) throw new Error(`Unexpected router layer ID ${wire.layerid}`);
      if (layer === 15) throw new Error(`Router attempted ordinary signal ${entry.net} on reserved Inner1`);
      const points = wire.points || [];
      if (points.length < 4 || points.length % 2 !== 0) continue;
      for (let i = 0; i + 3 < points.length; i += 2) {
        const [startX, startY, endX, endY] = points.slice(i, i + 4).map(Number);
        if (startX === endX && startY === endY) continue;
        segments.push({ net: entry.net, layer, startX, startY, endX, endY, width: Number(wire.width) });
      }
    }
    for (const via of entry.vias || []) {
      vias.push({ net: entry.net, x: Number(via.x), y: Number(via.y) });
    }
  }
  return { entries, segments, vias, sourceLayers: [...sourceLayers].sort((a, b) => a - b) };
}

async function importGeometry(geometry) {
  const BATCH = 140;
  const created = { lines: [], vias: [] };
  for (let offset = 0; offset < geometry.segments.length; offset += BATCH) {
    const batch = geometry.segments.slice(offset, offset + BATCH);
    const result = await execute(`
      const batch = ${JSON.stringify(batch)};
      const ids = [];
      for (const s of batch) {
        const p = await eda.pcb_PrimitiveLine.create(s.net, s.layer, s.startX, s.startY, s.endX, s.endY, s.width, false);
        ids.push(p && (p.primitiveId || p.id || p.uuid || p));
      }
      return ids;
    `, 90_000);
    created.lines.push(...result);
    console.log(JSON.stringify({ stage: "import-lines", imported: Math.min(offset + BATCH, geometry.segments.length), total: geometry.segments.length }));
  }
  for (let offset = 0; offset < geometry.vias.length; offset += BATCH) {
    const batch = geometry.vias.slice(offset, offset + BATCH);
    const result = await execute(`
      const batch = ${JSON.stringify(batch)};
      const ids = [];
      for (const v of batch) {
        const p = await eda.pcb_PrimitiveVia.create(v.net, v.x, v.y, 12.0078, 24.0158);
        ids.push(p && (p.primitiveId || p.id || p.uuid || p));
      }
      return ids;
    `, 90_000);
    created.vias.push(...result);
    console.log(JSON.stringify({ stage: "import-vias", imported: Math.min(offset + BATCH, geometry.vias.length), total: geometry.vias.length }));
  }
  return created;
}

const exported = await execute(`
  const f = await eda.pcb_ManufactureData.getDsnFile("CodexOLED_Board2_route");
  return { name: f.name, size: f.size, text: await f.text() };
`);
console.log(JSON.stringify({ stage: "dsn", name: exported.name, size: exported.size }));

const prepared = process.env.EASYEDA_ROUTE_RAW_DSN === "1" ? exported.text : prepareDsn(exported.text);
const routed = await runRouter(prepared);
console.log(JSON.stringify({
  stage: "router-result",
  complete: routed.complete,
  incomplete: routed.inCompleteNetNum,
  netsWithGeometry: routed.data ? Object.keys(routed.data).length : 0,
}));
if (routed.complete !== 1 && !routed.data) throw new Error(`Router failed with code ${routed.complete}`);

const geometry = normalizeRouterData(routed.data);
console.log(JSON.stringify({
  stage: "normalized",
  sourceLayers: geometry.sourceLayers,
  segments: geometry.segments.length,
  vias: geometry.vias.length,
}));

const created = await importGeometry(geometry);
const verification = await execute(`
  const lines = await eda.pcb_PrimitiveLine.getAll();
  const vias = await eda.pcb_PrimitiveVia.getAll();
  return { lineCount: lines.length, viaCount: vias.length };
`);
console.log(JSON.stringify({ stage: "import-complete", ...verification, createdLines: created.lines.length, createdVias: created.vias.length }));

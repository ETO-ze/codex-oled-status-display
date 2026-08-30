import { readFile, writeFile } from "node:fs/promises";

const ROUTER = "ws://127.0.0.1:3579/router";
const INPUT = process.argv[2];
const OUTPUT = process.argv[3];
if (!INPUT || !OUTPUT) throw new Error("Usage: node route_preview.mjs input.dsn output.json");

const dsn = await readFile(INPUT, "utf8");
const result = await new Promise((resolve, reject) => {
  const socket = new WebSocket(ROUTER);
  const watchdog = setTimeout(() => {
    socket.close();
    reject(new Error("Router preview timed out"));
  }, 660_000);
  socket.addEventListener("open", () => socket.send(JSON.stringify({
    a: "startRoute",
    data: dsn,
    timeout: 600,
    progressInterval: 15,
    optimizeTime: 5,
  })));
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(String(event.data));
    if (message.a === "heartbeat") socket.send(JSON.stringify({ a: "heartbeat" }));
    if (message.a === "routingProgress") {
      console.log(JSON.stringify({ incomplete: message.inCompleteNetNum }));
    }
    if (message.a === "routingResult") {
      clearTimeout(watchdog);
      socket.close();
      resolve(message);
    }
  });
  socket.addEventListener("error", () => reject(new Error("Router connection failed")));
});

await writeFile(OUTPUT, JSON.stringify(result, null, 2), "utf8");
console.log(JSON.stringify({ output: OUTPUT, incomplete: result.inCompleteNetNum, nets: Object.keys(result.data || {}).length }));

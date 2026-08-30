import { readFile, writeFile } from "node:fs/promises";

const input = process.argv[2];
const output = process.argv[3];
if (!input || !output) throw new Error("Usage: node prepare_5v_route.mjs input.json output.json");

const route = JSON.parse(await readFile(input, "utf8"));
if (route.net !== "+5V_USB") throw new Error(`Expected +5V_USB, got ${route.net}`);

// The grid's rectangular-pad orientation is conservative everywhere except
// the three-pad U3 column.  Replace its first eight local segments with a
// wider left-side dogleg that clears the central GND pad.
route.paths.splice(0, 8,
  { net: "+5V_USB", layer: 2, x1: 1413.307, y1: 502.605, x2: 1375, y2: 502.605, width: 8 },
  { net: "+5V_USB", layer: 2, x1: 1375, y1: 502.605, x2: 1375, y2: 577.395, width: 8 },
  { net: "+5V_USB", layer: 2, x1: 1375, y1: 577.395, x2: 1413.307, y2: 577.395, width: 8 },
);

await writeFile(output, JSON.stringify(route, null, 2));
console.log(JSON.stringify({ output, paths: route.paths.length, vias: route.vias.length }));

param(
  [string]$BridgeUrl = 'http://127.0.0.1:49620'
)

$health = Invoke-RestMethod -Uri "$BridgeUrl/health" -TimeoutSec 5
if (-not $health.edaConnected) {
  throw 'EasyEDA is not connected. Import run-api-gateway_v1.0.5.eext, enable the extension and its external-interaction permission, then rerun this script.'
}

$code = @'
const projectUuid = await eda.dmt_Project.createProject("Codex OLED Display", "codex-oled-display", undefined, undefined, "USB serial status display with a 1.3 inch OLED");
if (!projectUuid) throw new Error("Project creation failed");
const opened = await eda.dmt_Project.openProject(projectUuid);
if (!opened) throw new Error("Project open failed");
const boardName = await eda.dmt_Board.createBoard();
if (!boardName) throw new Error("Board creation failed");
return { projectUuid, boardName, project: await eda.dmt_Project.getCurrentProjectInfo(), boards: await eda.dmt_Board.getAllBoardsInfo() };
'@

$payload = @{ code = $code } | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "$BridgeUrl/execute" -Method Post -ContentType 'application/json' -Body $payload -TimeoutSec 40 | ConvertTo-Json -Depth 10

# Runtime workflow

```mermaid
flowchart LR
  C[Codex Desktop session log] --> B[Local activity bridge]
  B -->|generic state only| J[host/status.json]
  J --> P[USB serial publisher + desktop preview]
  P -->|JSON at 115200 baud| R[RP2040-Zero]
  R --> O[1.3 in SH1106 OLED]
  R --> L[Red / Yellow / Green LEDs]
```

The bridge watches the newest local `~/.codex/sessions/**/*.jsonl` file. It
does not transmit prompts, replies, tool arguments or tool output. It maps
only local event classes to display states:

| Codex event | OLED state | LED |
|---|---|---|
| New request or reasoning | `THINK` | Yellow |
| Tool invocation/output | `TOOL` | Yellow |
| Final response or task complete | `DONE` | Green |
| Error event | `ERROR` | Red |

The bridge also reduces the current event to an ASCII-only activity label for
the OLED ticker. Examples include `PLANNING NEXT STEPS`,
`EDITING PROJECT FILES`, `RUNNING PROJECT CHECKS`, and
`WAITING FOR PROCESS`. This is an allowlist mapping: prompt content, assistant
messages, shell commands, paths, tool arguments, and tool output are not copied
to the display.

The bridge deliberately distinguishes intermediate `commentary` from a final
answer, so progress updates do not prematurely show `DONE`.

After a completion, `DONE` remains visible for 12 seconds, then the bridge
publishes `IDLE / CAT NAPPING`. This starts the firmware's DuskRain-style
standby animation and switches all status LEDs off. The next Codex event exits
standby immediately.

Each normal state has its own animation theme:

| State | OLED scene |
|---|---|
| `IDLE` | Sleeping cat, drifting Zs and twinkling night sky |
| `THINK` | Orbiting particles around a pulsing idea core |
| `TOOL` | Moving scanner and build conveyor |
| `DONE` | Revealed check mark and falling confetti |
| `ERROR` | Warning triangle with a restrained glitch pulse |

Non-idle scenes share a continuous bottom ticker for the current safe activity
label and a top-right active-task counter (`T0`, `T1`, `T2`, and so on).
When Codex is offline, the counter position displays `--`.

## Start it

Connect U1's USB-C port, then run:

```powershell
cd H:\playfround\codex_oled_display
powershell -ExecutionPolicy Bypass -File .\host\run_codex_oled.ps1
```

The launcher starts both the bridge and the desktop preview. It discovers the
RP2040 USB serial port automatically; override it with `-Port COM20` when
needed. The serial publisher tolerates unplug/replug: it closes a failed port,
keeps the current Codex state, discovers the re-enumerated port and immediately
resends that state. It also transmits a one-second state heartbeat, so a board
that has just reset and is still playing its boot animation receives the current
state as soon as its firmware begins listening.

To run the launcher automatically at Windows sign-in, install its current-user
Startup shortcut once:

```powershell
powershell -ExecutionPolicy Bypass -File .\host\install_autostart.ps1
```

The shortcut uses automatic serial discovery by default. Pass `-Port COM7` to
the installer only when a fixed COM assignment is required.

## On-wire protocol

The publisher uses one UTF-8 JSON object per newline at 115200 baud:

```json
{"frame":"TOOL","detail":"TOOL EXEC","online":true}
```

The firmware replies with `CODEX ACK ...` after accepting a changed state.
This acknowledgement is used for deployment diagnostics and is ignored by the
desktop publisher.

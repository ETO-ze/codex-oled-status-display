# Desktop freeze analysis and solution plan

## Scope and evidence

This review covers the ESP32 AIO firmware's application controller and screen-share implementation, plus the Windows workbench, Codex bridge and serial protocol client. It separates reproducible faults from architectural risks. The following behaviours were exercised against the connected device during development: serial configuration requests, Wi-Fi re-association, remote app switching, status-frame streaming, state LED updates, USB clock sync, background bridge start and clean stop.

## Confirmed faults and implemented corrections

| Severity | Fault | Why it looked like a freeze | Correction | Verification |
| --- | --- | --- | --- | --- |
| Critical | App switch used a previous LVGL screen after the exited app had cleaned it up | ESP32 `LoadProhibited` crash or an apparently frozen desktop | Recreate the launcher screen before initializing the destination app | Repeated remote app-switch test completed without the prior crash |
| High | Initial TCP `ok` acknowledgment was mistaken for an image acknowledgment | Sender advanced too early; frames backed up and the display became unresponsive | Consume the ready acknowledgment before sending the first JPEG, then require one acknowledgment per frame | Status streaming handshake test passed |
| High | Status image could be larger than the display receiver's safe chunk/read window | JPEG decode and network receive competed; UI lagged or stalled | Use compact JPEG parameters and a fixed 2 FPS bridge stream | Compact status-frame transfer test passed |
| High | Wi-Fi reconnect trusted an old boolean instead of the live radio state | Device showed an old app while no new network session could start | Reissue association when the live Wi-Fi status is no longer connected | Disconnect/reconnect test passed |
| Medium | Separate desktop EXEs and bridge threads could open the same serial device simultaneously | Timeouts, command collisions and a Workbench that appeared stuck | Single `HoloCubicHub.exe`; bridge USB operations protected by a re-entrant lock | Background start / state-file / clean-stop smoke test passed |
| Medium | Firmware diagnostics printed network credentials | Sensitive information could be exposed in terminal logs | Replace credential output with a redacted message | Source review passed |

## Remaining architectural risks

These are genuine performance risks in the upstream firmware. The current patch reduces the common freeze paths but a full production hardening pass should address them before enabling many network-heavy modules at once.

### 1. The UI loop performs blocking work

The controller currently includes deliberate delays in its idle path, and several applications perform HTTP, JPEG decode, or file-transfer work synchronously. A slow network request or a two-second socket wait runs in the same logical path that needs to service LVGL and app messages. This makes the screen feel frozen even when the watchdog has not reset the MCU.

**Required change:** use a small worker task per network producer (weather, Bilibili, stock, media metadata, FTP/screen-share receive). Workers post immutable results to a FreeRTOS queue; only the LVGL/UI task creates or deletes LVGL objects. Every worker needs a bounded connect/read timeout and cancellation token when an app is exited.

### 2. Screen-share receive must be a non-blocking state machine

Waiting for a socket byte in a `while` loop can monopolize the application flow. JPEG decode is also expensive and must only begin once a complete, size-limited frame has arrived.

**Required change:** retain a receiver state (`accepting`, `header`, `payload`, `decode`, `ack`) and process a small bounded amount of input per tick. Reject invalid dimensions and oversize frames before allocation. Acknowledge only after the frame is safely queued or displayed. Drop stale frames rather than accumulating latency.

### 3. Application transitions need one ownership rule

The LVGL stale-pointer crash shows that cleanup ordering matters. A transition must not reuse a screen handle after an application exit callback has released it.

**Required change:** route all app launches through a transition manager with the sequence: stop producer → wait/cancel → invoke app exit → release old screen → create destination screen → invoke destination init. Add assertions that every `lv_obj_t*` used by the controller is still valid. Never call LVGL from a Wi-Fi callback or worker thread; enqueue an intent instead.

### 4. Wi-Fi needs event-driven recovery and backoff

Polling plus a remembered connection flag is insufficient across access-point resets or switching bands.

**Required change:** subscribe to Wi-Fi connection/disconnection events, clear connection state immediately on loss, use exponential retry backoff, and expose a simple `connecting / connected / retrying / failed` state to every dependent app. The user-facing app should continue rendering cached data while retrying.

### 5. Resource control and observability

Repeated image loads, screen switches, JSON documents, and JPEG buffers can fragment memory. Without lightweight telemetry, a slow leak looks like a random desktop freeze.

**Required change:** record free heap, largest free block, active app, queue depth, Wi-Fi state, frame drops and last error in a diagnostics page. Enable the task watchdog for worker tasks. Stress-test 30 minutes of app switching plus Wi-Fi loss/recovery and reject a release if heap trends downward or UI tick latency crosses its target.

## Proposed delivery sequence

1. Keep the released compact Codex stream at 2 FPS and one-frame back-pressure.
2. Refactor screen sharing into the receiver state machine; add frame-size and timeout tests.
3. Move weather, stock, Bilibili and media requests to worker tasks, one module at a time.
4. Introduce the central application transition manager and enforce LVGL task ownership.
5. Add a diagnostics screen and an automated soak test before enabling all AIO modules by default.

## Release gate

A build is ready only after it passes:

- 50 remote app transitions with no reset and no stale display object access;
- 30 minutes of Codex status streaming with bounded frame latency;
- Wi-Fi loss/recovery while on the clock, stock and screen-share modules;
- Workbench configuration while the background bridge is paused and then restarted;
- USB disconnect/reconnect without busy-looping or duplicate background bridges;
- a privacy scan proving that no runtime configuration, log, address, SSID, password, username or absolute local path is staged for publication.

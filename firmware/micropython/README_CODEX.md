# Codex status firmware (MicroPython)

Upload every `.py` file in this directory to the RP2040-Zero root using Thonny,
then soft-reboot with `Ctrl+D`. `main.py` keeps the supplied DuskRain boot
animation and home screen, and then receives Codex status messages over the
module's built-in USB-C serial connection.

The Windows host already sends the required protocol:

```json
{"frame":"TOOL","detail":"Routing PCB","online":true,"active_count":2}
```

Supported normal `frame` values are `IDLE`, `THINK`, `TOOL`, `DONE`, and
`ERROR`. `TEST` is an assembly-only state that lights all three LEDs. Invalid
input is shown as `BAD SERIAL` and lights the red LED.

## Pin map

| Function | RP2040-Zero GPIO | PCB net |
|---|---:|---|
| OLED SDA | GP4 | OLED_SDA |
| OLED SCL | GP5 | OLED_SCL |
| Red fault LED | GP0 | LED_RED_CTL |
| Yellow active LED | GP1 | LED_YELLOW_CTL |
| Green complete LED | GP2 | LED_GREEN_CTL |

The three status LEDs are active-low. The firmware lights red for `ERROR`,
yellow for `THINK`/`TOOL`, and green for both `IDLE` and `DONE` only while the
desktop reports Codex online. Offline standby leaves every status LED off.
If the screen is physically upside down, set `OLED_ROTATION = 0` in `main.py`.

`IDLE` renders the low-frequency DuskRain standby loop from `idle_anim.py`:
the cat scene remains on screen while Z characters and stars move through four
frames at 700 ms intervals. The other state scenes live in `status_anim.py`:
an orbiting idea core for `THINK`, scanner/conveyor motion for `TOOL`, check and
confetti for `DONE`, and a warning/glitch scene for `ERROR`. Their bottom row is
a continuous 42-character ASCII activity ticker.

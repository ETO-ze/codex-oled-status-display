# EasyEDA Professional source

`../codex.eprj2` is the native EasyEDA Professional project archive for this
carrier board. Keep it with the repository when cloning or downloading a
release; it is the editable source of the PCB rather than a Gerber export.

## Open it

1. Open EasyEDA Professional.
2. Use the local-project/open command and select `codex.eprj2`.
3. Open `Schematic1` for the electrical reference and `PCB1` for placement,
   routing, board outline and manufacturing checks.
4. Re-run DRC before ordering whenever you alter the board.

The included `create_project.ps1` is a development helper for an installed
EasyEDA API Gateway. It creates a blank project only; it is not needed to open
the supplied finished project.

## Fabrication notes

The board is a two-layer 35.40 x 42.00 mm carrier. Its lower tail intentionally
leaves the RP2040-Zero USB-C connector exposed. Use the native project to
generate Gerber, drill and pick-and-place files from the exact revision you
intend to order.

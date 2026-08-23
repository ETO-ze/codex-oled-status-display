"""One-file HoloCubic entry point.

Without arguments it opens the local configuration workbench.  With
``--background`` it runs the invisible Codex status bridge used at login.
Keeping both roles in one executable prevents version drift and makes the
portable download a single file.
"""
from __future__ import annotations

import sys

from holocubic_codex_bridge import HoloCubicCodexBridge
from holocubic_location import HoloCubicWorkbench


def main() -> None:
    if "--background" in sys.argv[1:]:
        HoloCubicCodexBridge().run()
        return
    HoloCubicWorkbench().mainloop()


if __name__ == "__main__":
    main()

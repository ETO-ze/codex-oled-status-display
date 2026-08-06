"""Set the state consumed by the Codex OLED preview and USB publisher."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


STATUS_PATH = Path(__file__).with_name("status.json")
FRAMES = ("IDLE", "THINK", "TOOL", "DONE", "ERROR")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frame", required=True, choices=FRAMES)
    parser.add_argument("--detail", default="")
    args = parser.parse_args()
    payload = {
        "frame": args.frame,
        "detail": args.detail[:42],
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    STATUS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()

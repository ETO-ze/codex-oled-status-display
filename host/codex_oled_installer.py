"""Small Windows installer/updater for the Codex OLED portable release."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import uuid
import zipfile


REPOSITORY = "ETO-ze/codex-oled-status-display"
RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
PACKAGE_NAME = "CodexOLED-Portable-Windows-x64.zip"
CHECKSUM_NAME = f"{PACKAGE_NAME}.sha256"
USER_AGENT = "CodexOLED-Bootstrap/1.0.1"


def request_bytes(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def select_release_assets(release: dict) -> tuple[str, str]:
    assets = {
        item.get("name"): item.get("browser_download_url")
        for item in release.get("assets", [])
        if isinstance(item, dict)
    }
    package_url = assets.get(PACKAGE_NAME)
    checksum_url = assets.get(CHECKSUM_NAME)
    if not package_url or not checksum_url:
        raise RuntimeError(
            f"Latest GitHub Release must contain {PACKAGE_NAME} and {CHECKSUM_NAME}."
        )
    return package_url, checksum_url


def parse_checksum(data: bytes) -> str:
    text = data.decode("utf-8-sig").strip()
    token = text.split()[0].lower() if text else ""
    if len(token) != 64 or any(char not in "0123456789abcdef" for char in token):
        raise RuntimeError("The release checksum file is invalid.")
    return token


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_extract(archive: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            target = (destination / member.filename).resolve()
            try:
                target.relative_to(root)
            except ValueError as exc:
                raise RuntimeError("The release ZIP contains an unsafe path.") from exc
        bundle.extractall(destination)


def find_payload_root(extracted: Path) -> Path:
    if (extracted / "CodexOLED.exe").is_file():
        return extracted
    candidates = [path.parent for path in extracted.rglob("CodexOLED.exe")]
    if len(candidates) != 1:
        raise RuntimeError("The release ZIP does not contain one CodexOLED.exe payload.")
    return candidates[0]


def stop_installed_app(executable: Path) -> None:
    """Stop only CodexOLED.exe whose full path matches this installation."""
    script = (
        "$target=[IO.Path]::GetFullPath($args[0]);"
        "Get-CimInstance Win32_Process -Filter \"Name='CodexOLED.exe'\" "
        "| Where-Object {$_.ExecutablePath -and "
        "([IO.Path]::GetFullPath($_.ExecutablePath) -eq $target)} "
        "| ForEach-Object {Stop-Process -Id $_.ProcessId -Force}"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script, str(executable)],
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def replace_installation(payload: Path, install_dir: Path) -> None:
    install_dir.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    staged = install_dir.parent / f".{install_dir.name}-new-{token}"
    backup = install_dir.parent / f".{install_dir.name}-old-{token}"
    shutil.copytree(payload, staged)
    if not (staged / "CodexOLED.exe").is_file():
        shutil.rmtree(staged, ignore_errors=True)
        raise RuntimeError("The staged installation is missing CodexOLED.exe.")

    stop_installed_app(install_dir / "CodexOLED.exe")
    try:
        if install_dir.exists():
            os.replace(install_dir, backup)
        os.replace(staged, install_dir)
    except Exception:
        if backup.exists() and not install_dir.exists():
            os.replace(backup, install_dir)
        shutil.rmtree(staged, ignore_errors=True)
        raise
    shutil.rmtree(backup, ignore_errors=True)


def install_autostart(install_dir: Path) -> None:
    script = install_dir / "install_autostart.ps1"
    if not script.is_file():
        raise RuntimeError("The release is missing install_autostart.ps1.")
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def install_latest(install_dir: Path, status=lambda _message: None) -> Path:
    status("正在查询 GitHub 最新版本…")
    release = json.loads(request_bytes(RELEASE_API).decode("utf-8"))
    package_url, checksum_url = select_release_assets(release)

    with tempfile.TemporaryDirectory(prefix="CodexOLED-Setup-") as temp_name:
        temp_dir = Path(temp_name)
        archive = temp_dir / PACKAGE_NAME
        status("正在下载主程序…")
        archive.write_bytes(request_bytes(package_url))
        expected = parse_checksum(request_bytes(checksum_url))
        status("正在校验 SHA-256…")
        actual = sha256_file(archive)
        if actual != expected:
            raise RuntimeError("SHA-256 verification failed; installation was cancelled.")

        extracted = temp_dir / "payload"
        extracted.mkdir()
        status("正在安装到当前用户目录…")
        safe_extract(archive, extracted)
        replace_installation(find_payload_root(extracted), install_dir)
    return install_dir / "CodexOLED.exe"


def default_install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise RuntimeError("LOCALAPPDATA is unavailable on this Windows account.")
    return Path(base) / "CodexOLED"


def self_test() -> None:
    """Exercise bundled download-verification primitives without network access."""
    payload = b"Codex OLED setup self-test"
    expected = hashlib.sha256(payload).hexdigest()
    if parse_checksum(f"{expected}  payload.bin".encode()) != expected:
        raise RuntimeError("Checksum parser self-test failed.")
    with tempfile.TemporaryDirectory(prefix="CodexOLED-SelfTest-") as temp_name:
        path = Path(temp_name) / "payload.bin"
        path.write_bytes(payload)
        if sha256_file(path) != expected:
            raise RuntimeError("SHA-256 self-test failed.")


def run_gui(install_dir: Path) -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("Codex OLED 安装器")
    root.geometry("520x260")
    root.resizable(False, False)

    frame = ttk.Frame(root, padding=24)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Codex OLED", font=("Segoe UI", 22, "bold")).pack(anchor="w")
    ttk.Label(frame, text="下载最新版并自动安装，无需 Python 或设置 COM 口。", wraplength=470).pack(anchor="w", pady=(4, 18))
    status_var = tk.StringVar(value="准备安装")
    ttk.Label(frame, textvariable=status_var).pack(anchor="w")
    progress = ttk.Progressbar(frame, mode="indeterminate")
    progress.pack(fill="x", pady=(6, 12))
    autostart_var = tk.BooleanVar(value=True)
    launch_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(frame, text="登录 Windows 时自动启动", variable=autostart_var).pack(anchor="w")
    ttk.Checkbutton(frame, text="安装完成后立即运行", variable=launch_var).pack(anchor="w")
    install_button = ttk.Button(frame, text="一键安装")
    install_button.pack(anchor="e", pady=(14, 0))
    events: queue.Queue[tuple[str, object]] = queue.Queue()

    def set_status(message: str) -> None:
        # Tk calls from a worker thread can deadlock on Windows.  The main
        # event loop polls this queue and performs every UI update itself.
        events.put(("status", message))

    def finish(executable: Path | None, error: Exception | None) -> None:
        progress.stop()
        install_button.configure(state="normal")
        if error is not None:
            status_var.set("安装失败")
            messagebox.showerror("Codex OLED", f"安装失败：\n\n{error}")
            return
        if autostart_var.get():
            try:
                install_autostart(install_dir)
            except Exception as exc:
                messagebox.showwarning("Codex OLED", f"主程序已安装，但开机启动设置失败：\n\n{exc}")
        status_var.set("安装完成")
        if launch_var.get() and executable is not None:
            subprocess.Popen([str(executable)], cwd=str(install_dir))
        messagebox.showinfo("Codex OLED", f"安装完成：\n{install_dir}")
        root.destroy()

    def worker() -> None:
        try:
            executable = install_latest(install_dir, set_status)
        except Exception as exc:
            events.put(("done", (None, exc)))
        else:
            events.put(("done", (executable, None)))

    def poll_events() -> None:
        try:
            while True:
                event, value = events.get_nowait()
                if event == "status":
                    status_var.set(str(value))
                elif event == "done":
                    executable, error = value
                    finish(executable, error)
                    return
        except queue.Empty:
            pass
        root.after(50, poll_events)

    def start() -> None:
        install_button.configure(state="disabled")
        progress.start(12)
        threading.Thread(target=worker, daemon=True).start()

    install_button.configure(command=start)
    root.after(50, poll_events)
    root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--install-dir", type=Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    run_gui(args.install_dir or default_install_dir())


if __name__ == "__main__":
    main()

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk
from device_protocol import DeviceClient, available_ports
from providers import IpWhoIsProvider, OpenMeteoProvider, weather_name
from screen_share_client import ScreenShareClient
from codex_status_frame import CodexStatusFrame

APP_TITLE = "HoloCubic 工作台"
SETTINGS_PATH = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    / "DuskRain"
    / "HoloCubicWorkbench"
    / "defaults.json"
)


def bundled_path(relative: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / relative


class ScrollableTab(ttk.Frame):
    """A scale-safe tab body with a vertical scrollbar for 125%/150% Windows zoom."""

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg="#252423", highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = ttk.Frame(self, padding=14)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._sync_region)
        self.canvas.bind("<Configure>", self._sync_width)
        self.body.bind("<Enter>", self._activate_wheel)
        self.body.bind("<Leave>", self._deactivate_wheel)

    def _sync_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _sync_width(self, event) -> None:
        self.canvas.itemconfigure(self.window, width=event.width)

    def _activate_wheel(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _deactivate_wheel(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event) -> None:
        self.canvas.yview_scroll(-int(event.delta / 120), "units")


class HoloCubicWorkbench(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("850x690")
        self.minsize(790, 620)
        self.configure(bg="#252423")
        self.city, self.latitude, self.longitude = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.timezone, self.utc_offset = tk.StringVar(value="Asia/Shanghai"), tk.StringVar(value="28800")
        self.port, self.status = tk.StringVar(), tk.StringVar(value="准备就绪")
        self.weather_summary = tk.StringVar(value="尚未获取天气")
        self.capability_text = tk.StringVar(value="尚未连接设备")
        self.picture_source = tk.StringVar()
        self.picture_name = tk.StringVar(value="duskrain_rose.jpg")
        self.picture_interval = tk.StringVar(value="10")
        self.picture_files = tk.StringVar(value="尚未读取")
        self.picture_progress = tk.DoubleVar(value=0)
        self.stock_symbols = tk.StringVar(value="NVDA, AAPL, SNDK, AVGO, INTC, MRVL")
        self.stock_update = tk.StringVar(value="15")
        self.stock_switch = tk.StringVar(value="5")
        self.stock_hint = tk.StringVar(value="支持最多 8 只股票")
        self.share_host = tk.StringVar(value="自动检测")
        self.share_fps = tk.StringVar(value="5")
        self.share_status = tk.StringVar(value="先确认小电视和电脑在同一 Wi-Fi。")
        self.wifi_ssid = tk.StringVar()
        self.wifi_password = tk.StringVar()
        self.wifi_slot = tk.StringVar(value="0")
        self.wifi_status = tk.StringVar(value="未读取设备 Wi-Fi 设置。")
        self.share_client = ScreenShareClient()
        self.codex_status_frame = CodexStatusFrame()
        self.codex_auto = tk.BooleanVar(value=True)
        self._codex_last_active = time.monotonic()
        self._codex_auto_starting = False
        self._codex_returning = False
        self._codex_next_retry = 0.0
        self.aio_vars: dict[str, tk.StringVar] = {}
        self.aio_specs: dict[str, list[tuple[str, str, str]]] = {}
        self._save_after: str | None = None
        self.preview_photo = None
        self.location_provider, self.weather_provider = IpWhoIsProvider(), OpenMeteoProvider()
        self._build_style()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close_workbench)
        self._load_local_defaults()
        self._watch_local_defaults()
        self.refresh_ports()
        self.after(1200, self._poll_codex_activity)
        sample = bundled_path("assets/duskrain_rose.jpg")
        if sample.exists():
            self.picture_source.set(str(sample))
            self.show_preview(sample)

    def _build_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#252423")
        style.configure("Card.TFrame", background="#2d2b29", borderwidth=1, relief="solid")
        style.configure("TLabel", background="#252423", foreground="#dad5d0", font=("Microsoft YaHei UI", 10))
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 22, "bold"), foreground="#f1ece6")
        style.configure("Sub.TLabel", foreground="#b2aaa1")
        style.configure("Card.TLabel", background="#2d2b29", foreground="#dad5d0")
        style.configure("AccentLabel.TLabel", background="#2d2b29", foreground="#e9583d", font=("Microsoft YaHei UI", 14, "bold"))
        style.configure("Kicker.TLabel", foreground="#e9583d", font=("Consolas", 9, "bold"))
        style.configure("TButton", foreground="#dad5d0", background="#2d2b29", bordercolor="#625b54", font=("Microsoft YaHei UI", 10), padding=(12, 7))
        style.map("TButton", background=[("active", "#3a302c")], foreground=[("active", "#f1ece6")])
        style.configure("Accent.TButton", foreground="#ffe2d9", background="#70372d", bordercolor="#e9583d")
        style.map("Accent.TButton", background=[("active", "#e9583d")], foreground=[("active", "#252423")])
        style.configure("TEntry", fieldbackground="#f1ece6", foreground="#252423", bordercolor="#625b54", padding=6)
        style.configure("TCombobox", fieldbackground="#f1ece6", foreground="#252423", bordercolor="#625b54", padding=5)
        style.configure("TNotebook", background="#252423", borderwidth=0)
        style.configure("TNotebook.Tab", background="#2d2b29", foreground="#b2aaa1", bordercolor="#625b54", font=("Microsoft YaHei UI", 10), padding=(17, 9))
        style.map("TNotebook.Tab", background=[("selected", "#3a302c")], foreground=[("selected", "#ffe2d9")])
        style.configure("Rain.Horizontal.TProgressbar", background="#e9583d", troughcolor="#3a302c", bordercolor="#625b54")

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=18)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="RAIN CORE / DEVICE CONTROL", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(root, text="HoloCubic Workbench", style="Title.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(root, text="设备连接、股票、天气、Picture、投屏与 AIO 控制台。", style="Sub.TLabel").pack(anchor="w", pady=(3, 12))
        top = ttk.Frame(root, style="Card.TFrame", padding=10)
        top.pack(fill="x", pady=(0, 10))
        ttk.Label(top, text="USB", style="Card.TLabel").grid(row=0, column=0, padx=(0, 7))
        self.port_box = ttk.Combobox(top, textvariable=self.port, state="readonly")
        self.port_box.grid(row=0, column=1, sticky="ew")
        ttk.Button(top, text="刷新", command=self.refresh_ports).grid(row=0, column=2, padx=7)
        ttk.Button(top, text="连接检测", style="Accent.TButton", command=lambda: self.run_task(self.inspect_device)).grid(row=0, column=3)
        ttk.Button(top, text="清除本地默认", command=self.clear_local_defaults).grid(row=0, column=4, padx=(7, 0))
        top.columnconfigure(1, weight=1)
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self._overview_tab()
        self._stock_tab()
        self._weather_tab()
        self._picture_tab()
        self._screen_share_tab()
        self._aio_tab()
        self.busy_bar = ttk.Progressbar(root, mode="indeterminate", style="Rain.Horizontal.TProgressbar")
        self.busy_bar.pack(fill="x", pady=(9, 4))
        ttk.Label(root, textvariable=self.status, style="Sub.TLabel").pack(anchor="w")

    def _default_variables(self) -> dict[str, tk.StringVar]:
        """All editable fields which may safely be restored without a device read."""
        variables = {
            "port": self.port,
            "city": self.city,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "timezone": self.timezone,
            "utc_offset": self.utc_offset,
            "picture_source": self.picture_source,
            "picture_name": self.picture_name,
            "picture_interval": self.picture_interval,
            "stock_symbols": self.stock_symbols,
            "stock_update": self.stock_update,
            "stock_switch": self.stock_switch,
            "share_fps": self.share_fps,
        }
        variables.update({f"aio.{key}": value for key, value in self.aio_vars.items()})
        return variables

    def _load_local_defaults(self) -> None:
        try:
            raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            values = raw.get("values", {}) if isinstance(raw, dict) else {}
            if not isinstance(values, dict):
                return
            for key, variable in self._default_variables().items():
                value = values.get(key)
                if isinstance(value, (str, int, float)):
                    variable.set(str(value))
            if self.picture_source.get() and not Path(self.picture_source.get()).is_file():
                self.picture_source.set("")
            self.status.set("已载入上次的本地默认，可直接修改或写入设备")
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass

    def _watch_local_defaults(self) -> None:
        for variable in self._default_variables().values():
            variable.trace_add("write", self._schedule_default_save)

    def _schedule_default_save(self, *_args) -> None:
        if self._save_after:
            self.after_cancel(self._save_after)
        self._save_after = self.after(450, self.save_local_defaults)

    def save_local_defaults(self) -> None:
        self._save_after = None
        try:
            SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
            values = {key: variable.get() for key, variable in self._default_variables().items()}
            SETTINGS_PATH.write_text(
                json.dumps({"version": 1, "saved_at": int(time.time()), "values": values}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            self.append_log(f"保存本地默认失败：{exc}")

    def clear_local_defaults(self) -> None:
        try:
            SETTINGS_PATH.unlink(missing_ok=True)
            self.set_status("本地默认已清除；设备内设置不会受影响")
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"无法清除本地默认：{exc}")

    def _tab(self, title: str) -> ttk.Frame:
        tab = ScrollableTab(self.notebook)
        self.notebook.add(tab, text=title)
        return tab.body

    def _overview_tab(self) -> None:
        tab = self._tab("设备概览")
        card = ttk.Frame(tab, style="Card.TFrame", padding=18)
        card.pack(fill="x")
        ttk.Label(card, text="固件能力", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(card, textvariable=self.capability_text, style="Card.TLabel", wraplength=720, justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Label(tab, text="运行日志", style="Sub.TLabel").pack(anchor="w", pady=(15, 5))
        self.log = tk.Text(tab, height=13, bg="#0b1017", fg="#a8bdd2", relief="flat", font=("Consolas", 9), padx=10, pady=8)
        self.log.pack(fill="both", expand=True)
        self.log.insert("end", "工作台已就绪。所有写入均通过设备确认后才显示成功。\n")
        self.log.configure(state="disabled")

    def _stock_tab(self) -> None:
        tab = self._tab("股票")
        card = ttk.Frame(tab, style="Card.TFrame", padding=18)
        card.pack(fill="x")
        ttk.Label(card, text="STOCK / SYMBOL ROUTER", style="Kicker.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(card, text="股票列表", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=(14, 5))
        ttk.Entry(card, textvariable=self.stock_symbols).grid(row=1, column=1, columnspan=3, sticky="ew", pady=(14, 5))
        ttk.Label(card, text="行情刷新（秒）", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(card, textvariable=self.stock_update, width=12).grid(row=2, column=1, sticky="w", pady=5)
        ttk.Label(card, text="切换参数（秒）", style="Card.TLabel").grid(row=2, column=2, sticky="e", padx=(18, 8), pady=5)
        ttk.Entry(card, textvariable=self.stock_switch, width=12).grid(row=2, column=3, sticky="ew", pady=5)
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)
        presets = ttk.Frame(tab, style="Card.TFrame", padding=14)
        presets.pack(fill="x", pady=12)
        ttk.Label(presets, text="快速添加", style="Card.TLabel").pack(side="left", padx=(0, 8))
        for symbol in ("NVDA", "AAPL", "SNDK", "AVGO", "INTC", "MRVL"):
            ttk.Button(presets, text=symbol, command=lambda value=symbol: self._add_symbol(value)).pack(side="left", padx=2)
        actions = ttk.Frame(tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="读取设备配置", command=lambda: self.run_task(self.read_stock)).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(actions, text="写入股票配置", style="Accent.TButton", command=lambda: self.run_task(self.write_stock)).pack(side="left", fill="x", expand=True, padx=(6, 0))
        note = ttk.Frame(tab, style="Card.TFrame", padding=16)
        note.pack(fill="x", pady=(12, 0))
        ttk.Label(note, textvariable=self.stock_hint, style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(note, text="美股可直接填写代码；固件会自动转换为 gb_ 前缀。配置保存后重新进入 Stock 生效。", style="Card.TLabel", wraplength=700).pack(anchor="w", pady=(7, 0))

    def _weather_tab(self) -> None:
        tab = self._tab("天气与时区")
        card = ttk.Frame(tab, style="Card.TFrame", padding=16)
        card.pack(fill="x")
        self._field(card, "城市", self.city, 0, 0, 25)
        ttk.Button(card, text="搜索城市", command=lambda: self.run_task(self.search_city)).grid(row=0, column=2, padx=(8, 0), sticky="ew")
        self._field(card, "纬度", self.latitude, 1, 0)
        self._field(card, "经度", self.longitude, 1, 2)
        self._field(card, "时区", self.timezone, 2, 0, 25)
        self._field(card, "UTC 偏移(秒)", self.utc_offset, 2, 2)
        ttk.Button(card, text="自动定位", command=lambda: self.run_task(self.auto_locate)).grid(row=3, column=0, columnspan=2, pady=(12, 0), sticky="ew")
        ttk.Button(card, text="天气预览", command=lambda: self.run_task(self.preview_weather)).grid(row=3, column=2, columnspan=2, padx=(8, 0), pady=(12, 0), sticky="ew")
        ttk.Button(card, text="写入设备", style="Accent.TButton", command=lambda: self.run_task(self.write_weather)).grid(row=4, column=0, columnspan=4, pady=(10, 0), sticky="ew")
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)
        preview = ttk.Frame(tab, style="Card.TFrame", padding=16)
        preview.pack(fill="x", pady=12)
        ttk.Label(preview, text="当地天气预览", style="Card.TLabel").pack(anchor="w")
        ttk.Label(preview, textvariable=self.weather_summary, style="AccentLabel.TLabel").pack(anchor="w", pady=(7, 0))

    def _picture_tab(self) -> None:
        tab = self._tab("Picture 工作台")
        left = ttk.Frame(tab, style="Card.TFrame", padding=14)
        left.pack(side="left", fill="both", expand=True, padx=(0, 7))
        right = ttk.Frame(tab, style="Card.TFrame", padding=14)
        right.pack(side="right", fill="both", expand=True, padx=(7, 0))
        ttk.Label(left, text="240 × 240 预览", style="Card.TLabel").pack(anchor="w")
        self.preview_label = tk.Label(left, bg="#080b10", width=240, height=240)
        self.preview_label.pack(pady=10)
        ttk.Button(left, text="选择 JPG / PNG", command=self.choose_picture).pack(fill="x")
        ttk.Label(left, textvariable=self.picture_source, style="Card.TLabel", wraplength=310).pack(anchor="w", pady=(8, 0))
        ttk.Label(right, text="设备图片设置", style="AccentLabel.TLabel").pack(anchor="w")
        form = ttk.Frame(right, style="Card.TFrame")
        form.pack(fill="x", pady=10)
        ttk.Label(form, text="设备文件名", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.picture_name).grid(row=0, column=1, sticky="ew", pady=5)
        ttk.Label(form, text="切换间隔（秒）", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(form, textvariable=self.picture_interval).grid(row=1, column=1, sticky="ew", pady=5)
        form.columnconfigure(1, weight=1)
        ttk.Progressbar(right, variable=self.picture_progress, maximum=100).pack(fill="x", pady=(3, 8))
        ttk.Button(right, text="导入并写入 Picture", style="Accent.TButton", command=lambda: self.run_task(self.upload_picture)).pack(fill="x")
        ttk.Button(right, text="读取图库与设置", command=lambda: self.run_task(self.read_picture)).pack(fill="x", pady=(8, 0))
        ttk.Label(right, text="设备内图片", style="Card.TLabel").pack(anchor="w", pady=(15, 4))
        ttk.Label(right, textvariable=self.picture_files, style="Card.TLabel", wraplength=320, justify="left").pack(anchor="w")
        ttk.Label(right, text="电脑端自动转为 240×240 JPEG；不会格式化 TF 卡。", style="Card.TLabel", wraplength=320).pack(anchor="w", pady=(14, 0))

    def _screen_share_tab(self) -> None:
        tab = self._tab("屏幕投屏")
        ttk.Label(tab, text="CAST / LIVE DESKTOP", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(tab, text="工作台会将主显示器居中裁切为 240 × 240 JPEG，并直接发送给小电视。", style="Sub.TLabel").pack(anchor="w", pady=(3, 10))
        self.aio_specs["screen_share"] = [("性能优先（0 节能 / 1 性能）", "performance_mode", "int")]
        left = ttk.Frame(tab, style="Card.TFrame", padding=16)
        left.pack(side="left", fill="both", expand=True, padx=(0, 7))
        right = ttk.Frame(tab, style="Card.TFrame", padding=16)
        right.pack(side="right", fill="both", expand=True, padx=(7, 0))
        ttk.Label(left, text="连接小电视", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(left, text="小电视 IP（启动后通过 USB 自动识别）", style="Card.TLabel").pack(anchor="w", pady=(14, 4))
        ttk.Entry(left, textvariable=self.share_host, state="readonly").pack(fill="x")
        ttk.Label(left, text="帧率（1–10 FPS）", style="Card.TLabel").pack(anchor="w", pady=(14, 4))
        ttk.Entry(left, textvariable=self.share_fps).pack(fill="x")
        ttk.Label(left, textvariable=self.share_status, style="Card.TLabel", wraplength=310, justify="left").pack(anchor="w", pady=(16, 0))
        ttk.Button(left, text="启动屏幕投屏", style="Accent.TButton", command=lambda: self.run_task(self.start_screen_share)).pack(fill="x", pady=(16, 0))
        ttk.Button(left, text="启动 Codex 状态屏", command=lambda: self.run_task(self.start_codex_status_share)).pack(fill="x", pady=(8, 0))
        ttk.Button(left, text="停止投屏", command=self.stop_screen_share).pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(left, text="自动切换：任务时显示 Codex，空闲 5 分钟回到时间", variable=self.codex_auto).pack(anchor="w", pady=(13, 0))
        ttk.Label(right, text="设备投屏设置", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(right, text="启动时会通过 USB 自动让小电视进入 Screen share；两台设备必须在同一局域网。", style="Card.TLabel", wraplength=310, justify="left").pack(anchor="w", pady=(8, 8))
        self._aio_stack_field(right, "screen_share", "performance_mode", "性能模式（0 节能 / 1 性能）")
        self._aio_actions(right, "screen_share", "读取投屏设置", "保存投屏设置")
        ttk.Separator(right).pack(fill="x", pady=16)
        ttk.Label(right, text="小电视 Wi-Fi（仅 2.4G）", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(right, text="只会读取 SSID；密码不会从设备回读、不会保存到电脑。", style="Card.TLabel", wraplength=310).pack(anchor="w", pady=(5, 7))
        wifi_form = ttk.Frame(right, style="Card.TFrame")
        wifi_form.pack(fill="x")
        ttk.Label(wifi_form, text="槽位（0–2）", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(wifi_form, textvariable=self.wifi_slot, values=("0", "1", "2"), state="readonly", width=6).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(wifi_form, text="SSID", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(wifi_form, textvariable=self.wifi_ssid).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(wifi_form, text="密码", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(wifi_form, textvariable=self.wifi_password, show="●").grid(row=2, column=1, sticky="ew", pady=4)
        wifi_form.columnconfigure(1, weight=1)
        wifi_actions = ttk.Frame(right)
        wifi_actions.pack(fill="x", pady=(8, 0))
        ttk.Button(wifi_actions, text="读取已保存 SSID", command=lambda: self.run_task(self.read_wifi_settings)).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Button(wifi_actions, text="保存并测试连接", style="Accent.TButton", command=lambda: self.run_task(self.save_wifi_settings)).pack(side="left", fill="x", expand=True, padx=(4, 0))
        ttk.Button(right, text="自动使用当前电脑的 2.4G Wi-Fi", command=lambda: self.run_task(self.auto_configure_wifi)).pack(fill="x", pady=(8, 0))
        ttk.Label(right, textvariable=self.wifi_status, style="Card.TLabel", wraplength=310, justify="left").pack(anchor="w", pady=(8, 0))

    def _anniversary_tab(self) -> None:
        tab = self._tab("纪念日工作台")
        ttk.Label(tab, text="TIME CAPSULE / ANNIVERSARY", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(tab, text="为小电视保存两件重要的事。写入后以设备屏幕显示为准。", style="Sub.TLabel").pack(anchor="w", pady=(3, 10))
        self.aio_specs["anniversary"] = [
            ("事件 1", "event_name0", "text"), ("日期 1（年.月.日，0 为每年）", "target_date0", "text"),
            ("事件 2", "event_name1", "text"), ("日期 2（年.月.日）", "target_date1", "text"),
        ]
        self._aio_actions(tab, "anniversary", "读取纪念日", "保存到小电视", dock="bottom")
        left = ttk.Frame(tab, style="Card.TFrame", padding=16)
        left.pack(side="left", fill="both", expand=True, padx=(0, 7))
        right = ttk.Frame(tab, style="Card.TFrame", padding=16)
        right.pack(side="right", fill="both", expand=True, padx=(7, 0))
        ttk.Label(left, text="事件 A", style="AccentLabel.TLabel").pack(anchor="w")
        self._aio_stack_field(left, "anniversary", "event_name0", "事件名称")
        self._aio_stack_field(left, "anniversary", "target_date0", "目标日期")
        ttk.Label(left, text="生日等每年循环事件可用 0.月.日。", style="Card.TLabel", wraplength=300).pack(anchor="w", pady=(15, 0))
        ttk.Label(right, text="事件 B", style="AccentLabel.TLabel").pack(anchor="w")
        self._aio_stack_field(right, "anniversary", "event_name1", "事件名称")
        self._aio_stack_field(right, "anniversary", "target_date1", "目标日期")
        ttk.Label(right, text="例如：2026.12.19。", style="Card.TLabel").pack(anchor="w", pady=(15, 0))

    def _bilibili_tab(self) -> None:
        tab = self._tab("B站工作台")
        ttk.Label(tab, text="BILIBILI / FOLLOWER CARD", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(tab, text="设置要展示的 UP 主 UID 与设备刷新频率。", style="Sub.TLabel").pack(anchor="w", pady=(3, 10))
        self.aio_specs["bilibili"] = [("UID", "uid", "text"), ("刷新间隔（秒）", "update_interval_ms", "seconds")]
        self._aio_actions(tab, "bilibili", "读取 B站配置", "保存 B站配置", dock="bottom")
        left = ttk.Frame(tab, style="Card.TFrame", padding=18)
        left.pack(side="left", fill="both", expand=True, padx=(0, 7))
        right = ttk.Frame(tab, style="Card.TFrame", padding=18)
        right.pack(side="right", fill="both", expand=True, padx=(7, 0))
        ttk.Label(left, text="UP 主资料", style="AccentLabel.TLabel").pack(anchor="w")
        self._aio_stack_field(left, "bilibili", "uid", "B站 UID")
        ttk.Label(left, text="仅填写数字 UID，例如 647139390。", style="Card.TLabel", wraplength=300).pack(anchor="w", pady=(14, 0))
        ttk.Label(right, text="刷新策略", style="AccentLabel.TLabel").pack(anchor="w")
        self._aio_stack_field(right, "bilibili", "update_interval_ms", "刷新间隔（秒）")
        ttk.Label(right, text="推荐 900 秒或更长，避免频繁请求。", style="Card.TLabel", wraplength=300).pack(anchor="w", pady=(14, 0))

    def _stream_media_tab(self) -> None:
        tab = self._tab("投屏 · 媒体工作台")
        ttk.Label(tab, text="CAST / MEDIA STUDIO", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(tab, text="投屏与本地媒体各自保存设置；先读设备，再按需修改。", style="Sub.TLabel").pack(anchor="w", pady=(3, 10))
        self.aio_specs["screen_share"] = [("性能优先（0 节能 / 1 性能）", "performance_mode", "int")]
        self.aio_specs["media"] = [("自动播放下一条（0 / 1）", "auto_next", "int"), ("性能优先（0 节能 / 1 性能）", "performance_mode", "int")]
        left = ttk.Frame(tab, style="Card.TFrame", padding=18)
        left.pack(side="left", fill="both", expand=True, padx=(0, 7))
        right = ttk.Frame(tab, style="Card.TFrame", padding=18)
        right.pack(side="right", fill="both", expand=True, padx=(7, 0))
        ttk.Label(left, text="屏幕分享", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(left, text="通过设备 Screen share 应用投送桌面画面。", style="Card.TLabel", wraplength=300).pack(anchor="w", pady=(6, 7))
        self._aio_stack_field(left, "screen_share", "performance_mode", "性能模式（0 / 1）")
        self._aio_actions(left, "screen_share", "读取投屏设置", "保存投屏设置")
        ttk.Label(right, text="媒体播放器", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(right, text="控制 Media 应用的连续播放与性能偏好。", style="Card.TLabel", wraplength=300).pack(anchor="w", pady=(6, 7))
        self._aio_stack_field(right, "media", "auto_next", "自动下一条（0 / 1）")
        self._aio_stack_field(right, "media", "performance_mode", "性能模式（0 / 1）")
        self._aio_actions(right, "media", "读取媒体设置", "保存媒体设置")

    def _aio_tab(self) -> None:
        tab = self._tab("AIO 控制台")
        ttk.Label(tab, text="AIO / UNIFIED CONTROL", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(tab, text="纪念日、B站、媒体、PC 资源、系统与 RGB；页面可随 Windows 缩放滚动。", style="Sub.TLabel").pack(anchor="w", pady=(3, 10))
        self._aio_panel(tab, "anniversary", "纪念日", [
            ("事件 1", "event_name0", "text"), ("日期 1（年.月.日，0 为每年）", "target_date0", "text"),
            ("事件 2", "event_name1", "text"), ("日期 2（年.月.日）", "target_date1", "text"),
        ], columns=2)
        self._aio_panel(tab, "bilibili", "Bilibili 粉丝", [
            ("UID", "uid", "text"), ("刷新间隔（秒）", "update_interval_ms", "seconds"),
        ])
        self._aio_panel(tab, "media", "媒体播放器", [
            ("自动播放下一条（0 / 1）", "auto_next", "int"), ("性能优先（0 节能 / 1 性能）", "performance_mode", "int"),
        ])
        self._aio_panel(tab, "pc_resource", "PC 资源监控", [("PC 内网 IP", "host", "text"), ("刷新间隔（毫秒）", "update_interval_ms", "int")])
        self._aio_panel(tab, "system", "系统设置", [
            ("功耗模式（0 节能 / 1 性能）", "power_mode", "int"), ("屏幕亮度（1-100）", "backlight", "int"),
            ("屏幕旋转（0-7）", "rotation", "int"), ("自动校准陀螺仪（0 / 1）", "auto_calibration_mpu", "int"),
            ("操作方向（0-7）", "mpu_order", "int"), ("开机启动应用（None / Stock / Weather 等）", "auto_start_app", "text"),
        ])
        self._aio_panel(tab, "rgb", "RGB 灯效", [
            ("模式（0 RGB / 1 HSV）", "mode", "int"), ("最小值 0 / 1 / 2", "min0", "int"), ("最小值 1", "min1", "int"), ("最小值 2", "min2", "int"),
            ("最大值 0", "max0", "int"), ("最大值 1", "max1", "int"), ("最大值 2", "max2", "int"),
            ("步进 0", "step0", "int"), ("步进 1", "step1", "int"), ("步进 2", "step2", "int"),
            ("最小亮度（0-1000）", "min_brightness", "int"), ("最大亮度（0-1000）", "max_brightness", "int"),
            ("亮度步进（0-100）", "brightness_step", "int"), ("动画间隔（10-1000ms）", "time_ms", "int"),
        ], columns=2)
        files = ttk.Frame(tab, style="Card.TFrame", padding=14)
        files.pack(fill="x", pady=(10, 0))
        ttk.Label(files, text="文件管理", style="AccentLabel.TLabel").pack(anchor="w")
        ttk.Label(files, text="Home / Download / Upload / Delete 属于设备 File Manager 的 FTP 服务。为保护树莓派 TF 数据，工作台不提供任意路径删除；进入小电视 File Manager 后按屏幕 IP 使用 FTP 客户端连接。", style="Card.TLabel", wraplength=660, justify="left").pack(anchor="w", pady=(6, 0))

    def _aio_stack_field(self, parent, section: str, key: str, label: str) -> None:
        var_key = f"{section}.{key}"
        self.aio_vars.setdefault(var_key, tk.StringVar())
        ttk.Label(parent, text=label, style="Card.TLabel").pack(anchor="w", pady=(14, 4))
        ttk.Entry(parent, textvariable=self.aio_vars[var_key]).pack(fill="x")

    def _aio_actions(self, parent, section: str, read_label: str, write_label: str, dock: str | None = None) -> None:
        actions = ttk.Frame(parent)
        pack_args = {"fill": "x", "pady": (14, 0)}
        if dock:
            pack_args["side"] = dock
        actions.pack(**pack_args)
        ttk.Button(actions, text=read_label, command=lambda: self.run_task(lambda: self.read_aio(section))).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ttk.Button(actions, text=write_label, style="Accent.TButton", command=lambda: self.run_task(lambda: self.write_aio(section))).pack(side="left", fill="x", expand=True, padx=(5, 0))

    def _aio_panel(self, parent, section: str, title: str, fields: list[tuple[str, str, str]], columns: int = 1) -> None:
        self.aio_specs[section] = fields
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill="x", pady=(0, 10))
        ttk.Label(card, text=title, style="AccentLabel.TLabel").grid(row=0, column=0, columnspan=columns * 2, sticky="w")
        for index, (label, key, kind) in enumerate(fields):
            row, group = divmod(index, columns)
            column = group * 2
            var_key = f"{section}.{key}"
            self.aio_vars.setdefault(var_key, tk.StringVar())
            ttk.Label(card, text=label, style="Card.TLabel").grid(row=row + 1, column=column, sticky="w", padx=(0, 7), pady=(10, 4))
            ttk.Entry(card, textvariable=self.aio_vars[var_key], width=18).grid(row=row + 1, column=column + 1, sticky="ew", padx=(0, 12), pady=(10, 4))
        action_row = (len(fields) + columns - 1) // columns + 1
        ttk.Button(card, text="读取", command=lambda value=section: self.run_task(lambda: self.read_aio(value))).grid(row=action_row, column=0, columnspan=columns, sticky="ew", pady=(10, 0), padx=(0, 4))
        ttk.Button(card, text="写入", style="Accent.TButton", command=lambda value=section: self.run_task(lambda: self.write_aio(value))).grid(row=action_row, column=columns, columnspan=columns, sticky="ew", pady=(10, 0), padx=(4, 0))
        for column in range(columns * 2):
            card.columnconfigure(column, weight=1 if column % 2 else 0)

    def _field(self, parent, label, variable, row, column, width=15) -> None:
        ttk.Label(parent, text=label, style="Card.TLabel").grid(row=row, column=column, sticky="w", padx=(0, 7), pady=5)
        ttk.Entry(parent, textvariable=variable, width=width).grid(row=row, column=column + 1, sticky="ew", pady=5)

    def selected_port(self) -> str:
        selected = self.port.get().strip()
        if not selected:
            raise RuntimeError("没有检测到串口设备")
        return selected.split()[0]

    def start_screen_share(self) -> None:
        self._start_share(None)

    def start_codex_status_share(self) -> None:
        self._codex_last_active = time.monotonic()
        self._codex_auto_starting = True
        try:
            self._start_share(self.codex_status_frame)
        finally:
            self._codex_auto_starting = False

    def _poll_codex_activity(self) -> None:
        try:
            # The invisible login bridge owns automatic switching when present;
            # keeping Workbench open must not create a competing second stream.
            bridge_active = (SETTINGS_PATH.parent / "codex_bridge.json").exists()
            if self.codex_auto.get() and not bridge_active:
                frame, count = self.codex_status_frame.read_state()
                active = frame in ("THINK", "TOOL") or count > 0
                now = time.monotonic()
                if active:
                    self._codex_last_active = now
                    if (not self.share_client.running and not self._codex_auto_starting
                            and now >= self._codex_next_retry):
                        self._codex_auto_starting = True
                        threading.Thread(target=self._auto_start_codex_status, daemon=True).start()
                elif self.share_client.running and not self._codex_returning and now - self._codex_last_active >= 300:
                    self._codex_returning = True
                    threading.Thread(target=self._return_to_clock, daemon=True).start()
        finally:
            if self.winfo_exists():
                self.after(1000, self._poll_codex_activity)

    def _auto_start_codex_status(self) -> None:
        try:
            self.set_status("检测到 Codex 任务，正在切换状态屏…")
            self._start_share(self.codex_status_frame)
        except Exception as exc:
            self.append_log(f"Codex 自动状态屏未启动：{exc}")
            self._codex_next_retry = time.monotonic() + 30
        finally:
            self._codex_auto_starting = False

    def _return_to_clock(self) -> None:
        try:
            self.share_client.stop()
            deadline = time.monotonic() + 8
            while self.share_client.running and time.monotonic() < deadline:
                time.sleep(0.15)
            with DeviceClient(self.selected_port()) as device:
                device.wait_ready(timeout=5)
                device.launch_app("Weather")
            self._set_codex_led("RESTORE")
            self.set_status("Codex 已空闲 5 分钟，已回到时间界面")
        except Exception as exc:
            self.append_log(f"回到时间界面失败：{exc}")
        finally:
            self._codex_returning = False

    def _start_share(self, frame_source) -> None:
        fps = float(self.share_fps.get())
        if not 1 <= fps <= 10:
            raise ValueError("帧率应为 1 到 10 FPS")
        if self.share_client.running:
            raise RuntimeError("投屏已经在运行")
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            device.launch_app("Screen share")
        self.after(0, self.share_status.set, "小电视正在连接 Wi-Fi（首次可能需要约 15 秒）…")
        wifi = {}
        for _ in range(10):
            time.sleep(2)
            try:
                with DeviceClient(self.selected_port()) as device:
                    device.wait_ready(timeout=4)
                    wifi = device.wifi_info()
                if wifi.get("connected") and wifi.get("ip"):
                    break
            except Exception:
                continue
        if not (wifi.get("connected") and wifi.get("ip")):
            raise RuntimeError("小电视尚未连上 Wi-Fi；请确认其 Wi-Fi 配置后重试")
        host = wifi["ip"]
        self.after(0, self.share_host.set, host)
        label = "Codex 状态屏" if frame_source else "桌面投屏"
        codex_status = isinstance(frame_source, CodexStatusFrame)
        try:
            self.share_client.run(
                host, fps=fps,
                on_status=lambda text: self.after(0, self.share_status.set, text),
                frame_source=frame_source,
                on_state_change=self._set_codex_led if codex_status else None,
            )
        finally:
            if codex_status:
                self._set_codex_led("RESTORE")
        self.set_status(label + "已停止")

    def _set_codex_led(self, state: str) -> None:
        try:
            with DeviceClient(self.selected_port()) as device:
                device.wait_ready(timeout=4)
                device.set_codex_led(state)
        except Exception as exc:
            self.append_log(f"Codex 状态灯未更新：{exc}")

    def _pause_background_bridge(self) -> bool:
        state_path = SETTINGS_PATH.parent / "codex_bridge.json"
        if not state_path.exists():
            return False
        stop_path = SETTINGS_PATH.parent / "codex_bridge.stop"
        stop_path.write_text("stop", encoding="utf-8")
        deadline = time.monotonic() + 10
        while state_path.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        if state_path.exists():
            raise RuntimeError("后台 Codex 桥未能暂停，请稍后重试")
        return True

    @staticmethod
    def _restart_background_bridge() -> None:
        root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent / "dist"
        hub = root / "HoloCubicHub.exe"
        if hub.exists():
            subprocess.Popen(
                [str(hub), "--background"],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0),
                close_fds=True,
            )
            return
        bridge = root / "HoloCubicCodexBridge.exe"
        if bridge.exists():
            os.startfile(str(bridge))

    def read_wifi_settings(self) -> None:
        was_running = self._pause_background_bridge()
        try:
            with DeviceClient(self.selected_port()) as device:
                device.wait_ready()
                networks = device.wifi_settings()
            slot = int(self.wifi_slot.get())
            entry = next((item for item in networks if int(item.get("slot", -1)) == slot), {})
            self.after(0, self.wifi_ssid.set, str(entry.get("ssid", "")))
            saved = "已保存密码" if entry.get("password_saved") else "未保存密码"
            self.after(0, self.wifi_status.set, f"槽位 {slot}：{saved}；为安全起见密码不会显示。")
        finally:
            # Never keep a Wi-Fi password in the desktop UI longer than needed.
            self.after(0, self.wifi_password.set, "")
            if was_running:
                self._restart_background_bridge()

    @staticmethod
    def _current_wifi_credentials() -> tuple[str, str]:
        """Return the active 2.4G Windows WLAN profile; its key is never logged or saved."""
        # netsh follows the Windows ANSI locale (GBK on this PC), not UTF-8.
        interfaces = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, encoding="mbcs", errors="replace", check=False)
        ssid, channel = "", 0
        for line in interfaces.stdout.splitlines():
            if re.match(r"^\s*BSSID\s*:", line, re.IGNORECASE):
                continue
            match = re.match(r"^\s*SSID\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
            if match:
                ssid = match.group(1)
            match = re.match(r"^\s*(?:Channel|信道)\s*:\s*(\d+)", line, re.IGNORECASE)
            if match:
                channel = int(match.group(1))
        if not ssid:
            raise RuntimeError("Windows 未检测到已连接的 Wi-Fi，无法自动配置")
        if channel and channel > 14:
            raise RuntimeError("当前电脑连接的是 5G/6G Wi-Fi；小电视仅支持 2.4G，请先切到 2.4G 后重试")
        export_dir = Path(tempfile.mkdtemp(prefix="holocubic-wifi-"))
        try:
            result = subprocess.run(["netsh", "wlan", "export", "profile", f"name={ssid}", f"folder={export_dir}", "key=clear"], capture_output=True, text=True, encoding="mbcs", errors="replace", check=False)
            profiles = list(export_dir.glob("*.xml"))
            if result.returncode or not profiles:
                raise RuntimeError("Windows 无法读取当前 Wi-Fi 的已保存密码，请手动填写")
            root = ET.parse(profiles[0]).getroot()
            password = next((node.text or "" for node in root.iter() if node.tag.endswith("keyMaterial")), "")
            if not password:
                raise RuntimeError("当前 Wi-Fi 没有可导出的密码，请手动填写")
            return ssid, password
        finally:
            shutil.rmtree(export_dir, ignore_errors=True)

    def _apply_wifi_settings(self, ssid: str, password: str, slot: int) -> None:
        was_running = self._pause_background_bridge()
        try:
            with DeviceClient(self.selected_port()) as device:
                device.wait_ready()
                device.set_wifi_settings(ssid, password, slot)
                device.launch_app("Screen share")
            wifi = {}
            for _ in range(12):
                time.sleep(2)
                try:
                    with DeviceClient(self.selected_port()) as device:
                        device.wait_ready(timeout=4)
                        wifi = device.wifi_info()
                    if wifi.get("connected") and wifi.get("ip"):
                        break
                except Exception:
                    continue
            if not wifi.get("connected") or not wifi.get("ip"):
                raise RuntimeError("已写入 Wi-Fi，但小电视未能入网；请确认路由器开启 2.4G 和 WPA2/WPA2-WPA3 混合模式")
            self.after(0, self.share_host.set, str(wifi["ip"]))
            self.after(0, self.wifi_status.set, f"已连接：{ssid}（IP 已自动识别）")
            self.set_status("Wi-Fi 配置已保存并连接成功")
        finally:
            if was_running:
                self._restart_background_bridge()

    def save_wifi_settings(self) -> None:
        ssid, password = self.wifi_ssid.get().strip(), self.wifi_password.get()
        slot = int(self.wifi_slot.get())
        if not ssid or len(ssid.encode("utf-8")) > 32:
            raise ValueError("SSID 不能为空，且最多 32 字节")
        if len(password.encode("utf-8")) > 63:
            raise ValueError("Wi-Fi 密码最多 63 字节")
        try:
            self._apply_wifi_settings(ssid, password, slot)
        finally:
            self.after(0, self.wifi_password.set, "")

    def auto_configure_wifi(self) -> None:
        self.after(0, self.wifi_status.set, "正在读取当前电脑的 2.4G Wi-Fi 并写入小电视…")
        ssid, password = self._current_wifi_credentials()
        self._apply_wifi_settings(ssid, password, int(self.wifi_slot.get()))
        self.after(0, self.wifi_ssid.set, ssid)

    def stop_screen_share(self) -> None:
        self.share_client.stop()
        self.share_status.set("正在停止投屏并退出小电视投屏页…")
        threading.Thread(target=self._exit_screen_share_app, daemon=True).start()

    def _exit_screen_share_app(self) -> None:
        try:
            with DeviceClient(self.selected_port()) as device:
                device.wait_ready(timeout=5)
                device.exit_app()
        except Exception as exc:
            self.append_log(f"投屏停止后未能远程退出：{exc}")

    def close_workbench(self) -> None:
        self.codex_auto.set(False)
        self.share_client.stop()
        self.destroy()

    def run_task(self, action) -> None:
        self.busy_bar.start(12)
        threading.Thread(target=self._guarded, args=(action,), daemon=True).start()

    def _guarded(self, action) -> None:
        try:
            self.set_status("正在处理…")
            action()
        except Exception as exc:
            self.append_log(f"错误：{exc}")
            self.set_status("操作失败")
            self.after(0, lambda: messagebox.showerror(APP_TITLE, str(exc)))
        finally:
            self.after(0, self.busy_bar.stop)

    def set_status(self, value: str) -> None:
        self.after(0, self.status.set, value)

    def append_log(self, value: str) -> None:
        def update():
            self.log.configure(state="normal")
            self.log.insert("end", value + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(0, update)

    def refresh_ports(self) -> None:
        ports = available_ports()
        labels = [item.label for item in ports]
        self.port_box["values"] = labels
        preferred = next((item.label for item in ports if item.preferred), labels[0] if labels else "")
        # Keep the previously used port selected when it is still present.
        # A device read is no longer required just to restore the UI state.
        if preferred and self.port.get() not in labels:
            self.port.set(preferred)
        self.set_status(f"发现 {len(ports)} 个串口")

    def inspect_device(self) -> None:
        with DeviceClient(self.selected_port()) as device:
            ping, capabilities = device.wait_ready(), device.capabilities()
        data = ping.get("data", {})
        text = f"设备：{data.get('device', '未知')}\n协议：v{data.get('protocol', '?')}\n功能：" + "、".join(capabilities)
        self.after(0, self.capability_text.set, text)
        self.append_log("设备连接成功：" + ", ".join(capabilities))
        self.set_status("设备在线")

    def set_location(self, loc) -> None:
        self.after(0, self.city.set, loc.city)
        self.after(0, self.latitude.set, f"{loc.latitude:.6f}")
        self.after(0, self.longitude.set, f"{loc.longitude:.6f}")
        self.after(0, self.timezone.set, loc.timezone)
        self.after(0, self.utc_offset.set, str(loc.utc_offset_seconds))

    def auto_locate(self) -> None:
        loc = self.location_provider.locate()
        self.set_location(loc)
        self.preview_weather(loc.latitude, loc.longitude)

    def search_city(self) -> None:
        if not self.city.get().strip():
            raise ValueError("请先输入城市名称")
        loc = self.weather_provider.search_city(self.city.get().strip())
        self.set_location(loc)
        self.preview_weather(loc.latitude, loc.longitude)

    def values(self):
        city, timezone = self.city.get().strip(), self.timezone.get().strip()
        latitude, longitude, offset = float(self.latitude.get()), float(self.longitude.get()), int(self.utc_offset.get())
        if not city or not timezone or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError("位置或时区参数无效")
        return city, latitude, longitude, timezone, offset

    def preview_weather(self, latitude=None, longitude=None) -> None:
        if latitude is None:
            _, latitude, longitude, _, _ = self.values()
        current = self.weather_provider.forecast(latitude, longitude)["current"]
        summary = f"{current['temperature_2m']}°C   {current['relative_humidity_2m']}%   {weather_name(int(current['weather_code']))}   风速 {current['wind_speed_10m']} km/h"
        self.after(0, self.weather_summary.set, summary)
        self.set_status("天气数据有效")

    def _add_symbol(self, symbol: str) -> None:
        values = [item.strip().upper() for item in self.stock_symbols.get().split(",") if item.strip()]
        if symbol not in values and len(values) < 8:
            values.append(symbol)
            self.stock_symbols.set(", ".join(values))

    def normalized_symbols(self) -> str:
        values = []
        for raw in self.stock_symbols.get().replace("，", ",").split(","):
            symbol = raw.strip().lower()
            if not symbol:
                continue
            if not re.fullmatch(r"(?:gb_)?[a-z0-9._-]+|(?:sh|sz)[0-9]{6}", symbol):
                raise ValueError(f"股票代码格式无效：{raw.strip()}")
            if not symbol.startswith(("gb_", "sh", "sz")):
                symbol = "gb_" + symbol
            if symbol not in values:
                values.append(symbol)
        if not 1 <= len(values) <= 8:
            raise ValueError("请配置 1 到 8 只股票")
        return ",".join(values)

    def read_stock(self) -> None:
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "stock.settings@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持股票配置接口")
            data = device.stock_settings()
        symbols = [item.removeprefix("gb_").upper() for item in data.get("symbols", "").split(",") if item]
        self.after(0, self.stock_symbols.set, ", ".join(symbols))
        self.after(0, self.stock_update.set, str(data.get("update_interval_ms", 15000) / 1000).rstrip("0").rstrip("."))
        self.after(0, self.stock_switch.set, str(data.get("switch_interval_ms", 5000) / 1000).rstrip("0").rstrip("."))
        self.after(0, self.stock_hint.set, f"设备当前配置 {len(symbols)} 只股票")
        self.append_log("股票配置已从设备读取：" + ", ".join(symbols))
        self.set_status("股票配置已读取")

    def write_stock(self) -> None:
        symbols = self.normalized_symbols()
        update_ms = int(float(self.stock_update.get()) * 1000)
        switch_ms = int(float(self.stock_switch.get()) * 1000)
        if not 5000 <= update_ms <= 3600000:
            raise ValueError("行情刷新间隔应为 5 到 3600 秒")
        if not 2000 <= switch_ms <= 600000:
            raise ValueError("切换参数应为 2 到 600 秒")
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "stock.settings@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持股票配置接口")
            device.set_stock_settings(symbols, update_ms, switch_ms)
            confirmed = device.stock_settings()
        count = len(confirmed.get("symbols", "").split(","))
        self.after(0, self.stock_hint.set, f"已写入并回读确认：{count} 只股票")
        self.append_log("股票配置写入成功：" + confirmed.get("symbols", ""))
        self.set_status("股票配置写入成功；重新进入 Stock 生效")

    def read_aio(self, section: str) -> None:
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "aio.control@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持统一 AIO 控制接口")
            data = device.aio_settings(section)
        for _, key, kind in self.aio_specs[section]:
            value = data.get(key, "")
            if kind == "seconds" and isinstance(value, (int, float)):
                value = value / 1000
            self.after(0, self.aio_vars[f"{section}.{key}"].set, str(value).rstrip("0").rstrip(".") if isinstance(value, float) else str(value))
        self.append_log(f"AIO 配置已读取：{section}")
        self.set_status(f"{section} 已读取")

    def write_aio(self, section: str) -> None:
        settings = {}
        for _, key, kind in self.aio_specs[section]:
            raw = self.aio_vars[f"{section}.{key}"].get().strip()
            if not raw:
                raise ValueError("请填写全部设置项")
            if kind == "text":
                settings[key] = raw
            elif kind == "seconds":
                seconds = float(raw)
                if seconds <= 0:
                    raise ValueError("时间间隔必须大于 0")
                settings[key] = int(seconds * 1000)
            else:
                settings[key] = int(raw)
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "aio.control@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持统一 AIO 控制接口")
            device.set_aio_settings(section, **settings)
            confirmed = device.aio_settings(section)
        self.append_log(f"AIO 配置写入并回读确认：{section}")
        self.set_status(f"{section} 写入成功")
        for _, key, kind in self.aio_specs[section]:
            value = confirmed.get(key, "")
            if kind == "seconds" and isinstance(value, (int, float)):
                value = value / 1000
            self.after(0, self.aio_vars[f"{section}.{key}"].set, str(value).rstrip("0").rstrip(".") if isinstance(value, float) else str(value))

    def write_weather(self) -> None:
        city, latitude, longitude, timezone, offset = self.values()
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "weather.location@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持天气定位接口")
            device.set_weather_location(city=city, latitude=latitude, longitude=longitude, timezone=timezone, utc_offset_seconds=offset)
        self.append_log("天气位置和时区已写入设备")
        self.set_status("天气配置写入成功")

    def choose_picture(self) -> None:
        selected = filedialog.askopenfilename(title="选择图片", filetypes=[("图片", "*.jpg *.jpeg *.png *.webp *.bmp"), ("全部文件", "*.*")])
        if selected:
            self.picture_source.set(selected)
            safe = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(selected).stem).strip("_")[:28] or "picture"
            self.picture_name.set(safe + ".jpg")
            self.show_preview(Path(selected))

    def converted_picture(self, source: Path) -> Path:
        image = ImageOps.exif_transpose(Image.open(source)).convert("RGB")
        image = ImageOps.fit(image, (240, 240), method=Image.Resampling.LANCZOS)
        target = Path(tempfile.gettempdir()) / "holocubic_picture_upload.jpg"
        image.save(target, "JPEG", quality=92, optimize=True, progressive=False)
        return target

    def show_preview(self, source: Path) -> None:
        image = ImageOps.fit(ImageOps.exif_transpose(Image.open(source)).convert("RGB"), (240, 240), method=Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(image)
        self.preview_label.configure(image=self.preview_photo)

    def read_picture(self) -> None:
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "picture.library@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持 Picture 工作台")
            settings, files = device.picture_settings(), device.list_pictures()
        seconds = settings.get("switch_interval_ms", 10000) / 1000
        self.after(0, self.picture_interval.set, str(seconds).rstrip("0").rstrip("."))
        self.after(0, self.picture_files.set, "\n".join(files) if files else "（图库为空）")
        self.set_status("Picture 信息已读取")

    def upload_picture(self) -> None:
        source, filename = Path(self.picture_source.get()), self.picture_name.get().strip()
        if not source.is_file():
            raise ValueError("请先选择图片")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}\.jpe?g", filename, re.I):
            raise ValueError("设备文件名仅支持英文、数字、下划线和短横线")
        interval_ms = int(float(self.picture_interval.get()) * 1000)
        if not 0 <= interval_ms <= 86400000:
            raise ValueError("切换间隔应在 0 到 86400 秒之间")
        converted = self.converted_picture(source)
        self.after(0, self.picture_progress.set, 0)
        with DeviceClient(self.selected_port()) as device:
            device.wait_ready()
            if "picture.library@1" not in device.capabilities():
                raise RuntimeError("当前固件不支持 Picture 上传接口")
            device.set_picture_settings(interval_ms)
            device.upload_picture(converted, filename, lambda done, total: self.after(0, self.picture_progress.set, done * 100 / total))
            files = device.list_pictures()
        self.after(0, self.picture_files.set, "\n".join(files))
        self.append_log(f"图片已写入 /image/{filename}，大小 {converted.stat().st_size} 字节")
        self.set_status("Picture 导入成功")
        self.after(0, lambda: messagebox.showinfo(APP_TITLE, "图片已导入。\n进入 Picture 即可显示。"))


if __name__ == "__main__":
    HoloCubicWorkbench().mainloop()

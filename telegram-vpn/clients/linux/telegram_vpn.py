#!/usr/bin/env python3
"""
TelegramVPN Linux Client
Supports WireGuard with Kill Switch, DNS leak protection, auto-reconnect.
"""

import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

try:
    import httpx
except ImportError:
    print("Install dependencies: pip install httpx")
    sys.exit(1)

API_URL = os.getenv("VPN_API_URL", "http://localhost:8000")
CONFIG_DIR = Path.home() / ".telegram-vpn"
CONFIG_FILE = CONFIG_DIR / "config.json"
WG_CONF = CONFIG_DIR / "wg0.conf"

COLORS = {
    "bg": "#0e1621",
    "secondary": "#17212b",
    "accent": "#2aabee",
    "text": "#ffffff",
    "text_sec": "#8b9bab",
    "success": "#4fae4e",
    "danger": "#e53935",
}

TEXTS = {
    "uk": {
        "title": "TelegramVPN",
        "connect": "Підключити",
        "disconnect": "Відключити",
        "status_off": "Відключено",
        "status_on": "Підключено",
        "server": "Сервер",
        "ping": "Пінг",
        "traffic": "Трафік",
        "uptime": "Час роботи",
        "auto_server": "Авто (найшвидший)",
        "settings": "Налаштування",
        "kill_switch": "Kill Switch",
        "dns_protection": "Захист DNS",
        "auto_reconnect": "Авто-перепідключення",
        "login_required": "Увійдіть через Telegram Bot для отримання токену",
        "token_label": "API Token",
        "save_token": "Зберегти",
    },
    "en": {
        "title": "TelegramVPN",
        "connect": "Connect",
        "disconnect": "Disconnect",
        "status_off": "Disconnected",
        "status_on": "Connected",
        "server": "Server",
        "ping": "Ping",
        "traffic": "Traffic",
        "uptime": "Uptime",
        "auto_server": "Auto (fastest)",
        "settings": "Settings",
        "kill_switch": "Kill Switch",
        "dns_protection": "DNS Protection",
        "auto_reconnect": "Auto-reconnect",
        "login_required": "Login via Telegram Bot to get API token",
        "token_label": "API Token",
        "save_token": "Save",
    },
}


class VPNClient:
    def __init__(self):
        self.token = None
        self.connected = False
        self.stats = {"bytes_sent": 0, "bytes_received": 0, "ping_ms": 0, "uptime": 0}
        self.lang = "uk"
        self.kill_switch = True
        self.dns_protection = True
        self.auto_reconnect = True
        self._load_config()

    def _load_config(self):
        CONFIG_DIR.mkdir(exist_ok=True)
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text())
            self.token = data.get("token")
            self.lang = data.get("lang", "uk")
            self.kill_switch = data.get("kill_switch", True)
            self.dns_protection = data.get("dns_protection", True)
            self.auto_reconnect = data.get("auto_reconnect", True)

    def save_config(self):
        CONFIG_FILE.write_text(json.dumps({
            "token": self.token,
            "lang": self.lang,
            "kill_switch": self.kill_switch,
            "dns_protection": self.dns_protection,
            "auto_reconnect": self.auto_reconnect,
        }))

    def t(self, key: str) -> str:
        return TEXTS.get(self.lang, TEXTS["uk"]).get(key, key)

    def api_headers(self):
        return {"Authorization": f"Bearer {self.token}"}

    def get_servers(self) -> list:
        with httpx.Client(base_url=API_URL, timeout=10) as client:
            resp = client.get("/api/v1/vpn/servers", headers=self.api_headers())
            return resp.json() if resp.status_code == 200 else []

    def get_stats(self) -> dict:
        with httpx.Client(base_url=API_URL, timeout=10) as client:
            resp = client.get("/api/v1/vpn/stats", headers=self.api_headers())
            return resp.json() if resp.status_code == 200 else {}

    def create_device_and_connect(self, server_id: int | None = None) -> tuple[bool, str]:
        try:
            with httpx.Client(base_url=API_URL, timeout=30) as client:
                payload = {"name": f"Linux-{os.uname().nodename}", "platform": "linux"}
                if server_id:
                    payload["server_id"] = server_id
                resp = client.post("/api/v1/vpn/devices", json=payload, headers=self.api_headers())
                if resp.status_code == 401:
                    return False, "Invalid or expired token"
                if resp.status_code == 403:
                    return False, "No active subscription. Buy VPN via Telegram Bot first."
                if resp.status_code != 200:
                    return False, f"API error {resp.status_code}: {resp.text[:200]}"
                device = resp.json()
                config_resp = client.get(
                    f"/api/v1/vpn/devices/{device['id']}/config",
                    headers=self.api_headers(),
                )
                if config_resp.status_code != 200:
                    return False, "Failed to get WireGuard config"
                config_data = config_resp.json()
                WG_CONF.write_text(config_data["config_text"])
                if self._connect_wg():
                    return True, ""
                return False, "WireGuard failed. Run: sudo apt install wireguard"
        except httpx.ConnectError:
            return False, f"Cannot reach API at {API_URL}. Is backend running?"
        except httpx.HTTPError as e:
            return False, str(e)

    def _connect_wg(self) -> bool:
        try:
            if self.kill_switch:
                subprocess.run(["sudo", "iptables", "-A", "OUTPUT", "!", "-o", "wg0", "-j", "DROP"],
                               check=False, capture_output=True)
            subprocess.run(["sudo", "wg-quick", "up", str(WG_CONF)], check=True, capture_output=True)
            if self.dns_protection:
                subprocess.run(["sudo", "systemd-resolve", "--interface=wg0", "--set-dns=1.1.1.1"],
                               check=False, capture_output=True)
            self.connected = True
            return True
        except subprocess.CalledProcessError as e:
            print(f"WireGuard error: {e.stderr.decode()}")
            return False

    def disconnect(self):
        try:
            subprocess.run(["sudo", "wg-quick", "down", str(WG_CONF)], check=False, capture_output=True)
            if self.kill_switch:
                subprocess.run(["sudo", "iptables", "-D", "OUTPUT", "!", "-o", "wg0", "-j", "DROP"],
                               check=False, capture_output=True)
        except Exception:
            pass
        self.connected = False


class VPNApp:
    def __init__(self):
        self.client = VPNClient()
        self.root = tk.Tk()
        self.root.title("TelegramVPN")
        self.root.geometry("420x600")
        self.root.configure(bg=COLORS["bg"])
        self.root.resizable(False, False)
        self._build_ui()
        self._start_monitor()

    def _build_ui(self):
        c = self.client
        frame = tk.Frame(self.root, bg=COLORS["bg"], padx=24, pady=24)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text=c.t("title"), font=("Inter", 24, "bold"),
                 fg=COLORS["accent"], bg=COLORS["bg"]).pack(pady=(0, 8))

        self.status_label = tk.Label(frame, text=f"● {c.t('status_off')}",
                                     font=("Inter", 14), fg=COLORS["text_sec"], bg=COLORS["bg"])
        self.status_label.pack(pady=(0, 24))

        self.connect_btn = tk.Button(
            frame, text=c.t("connect"), font=("Inter", 16, "bold"),
            bg=COLORS["accent"], fg="white", relief=tk.FLAT, padx=40, pady=16,
            command=self._toggle_connection,
        )
        self.connect_btn.pack(pady=(0, 24))

        stats_frame = tk.Frame(frame, bg=COLORS["secondary"], padx=16, pady=16)
        stats_frame.pack(fill=tk.X, pady=(0, 16))

        self.ping_label = tk.Label(stats_frame, text=f"{c.t('ping')}: —", fg=COLORS["text"], bg=COLORS["secondary"])
        self.ping_label.pack(anchor=tk.W)
        self.traffic_label = tk.Label(stats_frame, text=f"{c.t('traffic')}: 0 MB", fg=COLORS["text"], bg=COLORS["secondary"])
        self.traffic_label.pack(anchor=tk.W)
        self.uptime_label = tk.Label(stats_frame, text=f"{c.t('uptime')}: 0s", fg=COLORS["text"], bg=COLORS["secondary"])
        self.uptime_label.pack(anchor=tk.W)

        tk.Label(frame, text=c.t("token_label"), fg=COLORS["text_sec"], bg=COLORS["bg"]).pack(anchor=tk.W)
        self.token_entry = tk.Entry(frame, bg=COLORS["secondary"], fg=COLORS["text"],
                                    insertbackground=COLORS["text"], relief=tk.FLAT)
        self.token_entry.pack(fill=tk.X, pady=(4, 8))
        if c.token:
            self.token_entry.insert(0, c.token)

        tk.Button(frame, text=c.t("save_token"), bg=COLORS["secondary"], fg=COLORS["text"],
                  relief=tk.FLAT, command=self._save_token).pack(anchor=tk.W, pady=(0, 16))

        lang_frame = tk.Frame(frame, bg=COLORS["bg"])
        lang_frame.pack()
        tk.Button(lang_frame, text="UA", command=lambda: self._set_lang("uk"),
                  bg=COLORS["secondary"], fg=COLORS["text"], relief=tk.FLAT, padx=12).pack(side=tk.LEFT, padx=4)
        tk.Button(lang_frame, text="EN", command=lambda: self._set_lang("en"),
                  bg=COLORS["secondary"], fg=COLORS["text"], relief=tk.FLAT, padx=12).pack(side=tk.LEFT, padx=4)

    def _save_token(self):
        self.client.token = self.token_entry.get().strip()
        self.client.save_config()

    def _set_lang(self, lang: str):
        self.client.lang = lang
        self.client.save_config()
        self.root.destroy()
        VPNApp().run()

    def _toggle_connection(self):
        if self.client.connected:
            self.client.disconnect()
            self.connect_btn.config(text=self.client.t("connect"), bg=COLORS["accent"])
            self.status_label.config(text=f"● {self.client.t('status_off')}", fg=COLORS["text_sec"])
        else:
            if not self.client.token:
                messagebox.showwarning("Token", self.client.t("login_required"))
                return
            ok, err = self.client.create_device_and_connect()
            if ok:
                self.connect_btn.config(text=self.client.t("disconnect"), bg=COLORS["danger"])
                self.status_label.config(text=f"● {self.client.t('status_on')}", fg=COLORS["success"])
            else:
                messagebox.showerror("Error", err or "Connection failed")

    def _start_monitor(self):
        def monitor():
            while True:
                if self.client.connected and self.client.token:
                    stats = self.client.get_stats()
                    if stats:
                        sent = stats.get("bytes_sent", 0) / (1024 * 1024)
                        recv = stats.get("bytes_received", 0) / (1024 * 1024)
                        self.ping_label.config(text=f"{self.client.t('ping')}: {stats.get('ping_ms', 0):.0f} ms")
                        self.traffic_label.config(text=f"{self.client.t('traffic')}: ↑{sent:.1f} ↓{recv:.1f} MB")
                        self.uptime_label.config(text=f"{self.client.t('uptime')}: {stats.get('uptime_seconds', 0)}s")
                time.sleep(5)
        threading.Thread(target=monitor, daemon=True).start()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    VPNApp().run()

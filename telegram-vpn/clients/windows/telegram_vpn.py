#!/usr/bin/env python3
"""
TelegramVPN Windows Client
Requires WireGuard for Windows installed.
"""

import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

try:
    import httpx
except ImportError:
    print("pip install httpx")
    sys.exit(1)

API_URL = os.getenv("VPN_API_URL", "http://localhost:8000")
CONFIG_DIR = Path(os.environ.get("APPDATA", ".")) / "TelegramVPN"
CONFIG_FILE = CONFIG_DIR / "config.json"
WG_CONF = CONFIG_DIR / "wg0.conf"
WG_EXE = r"C:\Program Files\WireGuard\wireguard.exe"

COLORS = {"bg": "#0e1621", "secondary": "#17212b", "accent": "#2aabee", "text": "#ffffff",
          "text_sec": "#8b9bab", "success": "#4fae4e", "danger": "#e53935"}

TEXTS = {
    "uk": {"title": "TelegramVPN", "connect": "Підключити", "disconnect": "Відключити",
           "status_off": "Відключено", "status_on": "Підключено", "ping": "Пінг", "traffic": "Трафік",
           "uptime": "Час роботи", "token_label": "API Token", "save_token": "Зберегти",
           "login_required": "Отримайте токен через Telegram Bot"},
    "en": {"title": "TelegramVPN", "connect": "Connect", "disconnect": "Disconnect",
           "status_off": "Disconnected", "status_on": "Connected", "ping": "Ping", "traffic": "Traffic",
           "uptime": "Uptime", "token_label": "API Token", "save_token": "Save",
           "login_required": "Get token via Telegram Bot"},
}


class VPNClient:
    def __init__(self):
        self.token = None
        self.connected = False
        self.lang = "uk"
        CONFIG_DIR.mkdir(exist_ok=True)
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text())
            self.token = data.get("token")
            self.lang = data.get("lang", "uk")

    def t(self, k): return TEXTS.get(self.lang, TEXTS["uk"]).get(k, k)

    def save(self):
        CONFIG_FILE.write_text(json.dumps({"token": self.token, "lang": self.lang}))

    def connect(self) -> bool:
        with httpx.Client(base_url=API_URL, timeout=30) as c:
            headers = {"Authorization": f"Bearer {self.token}"}
            r = c.post("/api/v1/vpn/devices", json={"name": f"Windows-{os.environ.get('COMPUTERNAME','PC')}", "platform": "windows"}, headers=headers)
            if r.status_code != 200:
                return False
            dev = r.json()
            cfg = c.get(f"/api/v1/vpn/devices/{dev['id']}/config", headers=headers)
            if cfg.status_code != 200:
                return False
            WG_CONF.write_text(cfg.json()["config_text"])
        try:
            subprocess.run([WG_EXE, "/installtunnelservice", str(WG_CONF)], check=True, capture_output=True)
            self.connected = True
            return True
        except Exception as e:
            print(e)
            return False

    def disconnect(self):
        try:
            subprocess.run([WG_EXE, "/uninstalltunnelservice", "wg0"], capture_output=True)
        except Exception:
            pass
        self.connected = False

    def get_stats(self):
        with httpx.Client(base_url=API_URL, timeout=10) as c:
            r = c.get("/api/v1/vpn/stats", headers={"Authorization": f"Bearer {self.token}"})
            return r.json() if r.status_code == 200 else {}


class App:
    def __init__(self):
        self.client = VPNClient()
        self.root = tk.Tk()
        self.root.title("TelegramVPN")
        self.root.geometry("420x550")
        self.root.configure(bg=COLORS["bg"])
        self._ui()
        threading.Thread(target=self._monitor, daemon=True).start()

    def _ui(self):
        c = self.client
        f = tk.Frame(self.root, bg=COLORS["bg"], padx=24, pady=24)
        f.pack(fill=tk.BOTH, expand=True)
        tk.Label(f, text=c.t("title"), font=("Segoe UI", 24, "bold"), fg=COLORS["accent"], bg=COLORS["bg"]).pack()
        self.status = tk.Label(f, text=f"● {c.t('status_off')}", fg=COLORS["text_sec"], bg=COLORS["bg"])
        self.status.pack(pady=16)
        self.btn = tk.Button(f, text=c.t("connect"), font=("Segoe UI", 14, "bold"), bg=COLORS["accent"],
                             fg="white", relief=tk.FLAT, padx=40, pady=12, command=self._toggle)
        self.btn.pack(pady=16)
        sf = tk.Frame(f, bg=COLORS["secondary"], padx=16, pady=16)
        sf.pack(fill=tk.X)
        self.ping_l = tk.Label(sf, text=f"{c.t('ping')}: —", fg=COLORS["text"], bg=COLORS["secondary"])
        self.ping_l.pack(anchor=tk.W)
        self.traf_l = tk.Label(sf, text=f"{c.t('traffic')}: 0 MB", fg=COLORS["text"], bg=COLORS["secondary"])
        self.traf_l.pack(anchor=tk.W)
        self.up_l = tk.Label(sf, text=f"{c.t('uptime')}: 0s", fg=COLORS["text"], bg=COLORS["secondary"])
        self.up_l.pack(anchor=tk.W)
        tk.Label(f, text=c.t("token_label"), fg=COLORS["text_sec"], bg=COLORS["bg"]).pack(anchor=tk.W, pady=(16, 0))
        self.token_e = tk.Entry(f, bg=COLORS["secondary"], fg=COLORS["text"], insertbackground=COLORS["text"])
        self.token_e.pack(fill=tk.X, pady=4)
        if c.token:
            self.token_e.insert(0, c.token)
        tk.Button(f, text=c.t("save_token"), bg=COLORS["secondary"], fg=COLORS["text"],
                  relief=tk.FLAT, command=self._save).pack(anchor=tk.W)

    def _save(self):
        self.client.token = self.token_e.get().strip()
        self.client.save()

    def _toggle(self):
        if self.client.connected:
            self.client.disconnect()
            self.btn.config(text=self.client.t("connect"), bg=COLORS["accent"])
            self.status.config(text=f"● {self.client.t('status_off')}", fg=COLORS["text_sec"])
        else:
            if not self.client.token:
                messagebox.showwarning("Token", self.client.t("login_required"))
                return
            if self.client.connect():
                self.btn.config(text=self.client.t("disconnect"), bg=COLORS["danger"])
                self.status.config(text=f"● {self.client.t('status_on')}", fg=COLORS["success"])
            else:
                messagebox.showerror("Error", "Connection failed. Install WireGuard for Windows.")

    def _monitor(self):
        while True:
            if self.client.connected:
                s = self.client.get_stats()
                if s:
                    self.ping_l.config(text=f"{self.client.t('ping')}: {s.get('ping_ms', 0):.0f} ms")
                    sent = s.get("bytes_sent", 0) / 1048576
                    recv = s.get("bytes_received", 0) / 1048576
                    self.traf_l.config(text=f"{self.client.t('traffic')}: ↑{sent:.1f} ↓{recv:.1f} MB")
                    self.up_l.config(text=f"{self.client.t('uptime')}: {s.get('uptime_seconds', 0)}s")
            time.sleep(5)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()

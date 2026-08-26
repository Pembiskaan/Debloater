#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
                    ⚡  PYTWEAKER PRO  —  Windows Tuning Suite  ⚡
================================================================================
 Sürüm   : 1.0.0
 Dil     : Python 3.8+  (tek dosya, harici bağımlılık YOK)
 Platform: Windows 10 / 11  (Yönetici hakları gerekir)
 Amaç    : CPU / GPU (NVIDIA-AMD-Intel) algılama, devasa servis + kayıt defteri
           optimizasyonu, oyun/gelişmiş ayarlar, tek tıkla geri alma.

 ÖZELLİKLER
 ----------
 • Otomatik donanım algılama  : Intel/AMD CPU, NVIDIA/AMD/Intel GPU (hibrit dahil)
 • Servis optimizasyonu       : 40+ servis, 3 risk seviyesi (Güvenli/Dengeli/Agresif)
 • Kayıt defteri tuning       : 150+ bilinen tweak (CPU, RAM, GPU, MMCSS, gecikme…)
 • Ağ optimizasyonu           : Nagle kapalı, TCP autotuning, throttling, RSC/CTCP
 • GPU tweak'leri             : HAGS, MSI modu, NVIDIA telemetri, AMD ULPS, Intel…
 • Güç planı                  : Ultimate Performance çekirdek park etmeme, ASPM…
 • Görsel/Arayüz              : Animasyon/şeffaflık kapatma, Win11 klasik menü…
 • Gizlilik                   : Telemetri, Cortana, reklam ID, öneriler kapatma
 • Debloat                    : UWP/Market uygulamaları, başlangıç yöneticisi
 • Bakım                      : Temp temizliği, DISM/SFC, DNS temizleme, TRIM
 • GÜVENLİK                   : Her değişiklik "journal"a yazılır → tek komutla
                                tam geri alma (reg + servis + görev + powercfg)

 KULLANIM
 --------
   python pytweaker.py                     → interaktif menü (önerilen)
   python pytweaker.py --info              → donanım/system raporu
   python pytweaker.py --apply gaming      → hazır profil uygula
   python pytweaker.py --apply safe|balanced|gaming|aggressive
   python pytweaker.py --restore           → son yedeği geri al
   python pytweaker.py --dry-run --apply aggressive   → ne yapacağını göster
   python pytweaker.py -y --apply balanced → sormadan uygula

 UYARI
 ------
 Bu araç sistem ayarlarını değiştirir. Yönetici olarak çalıştırın ve önemli
 verileriniz varsa önce yedek alın. Script otomatik olarak Windows Sistem
 Geri Yükleme Noktası oluşturmaya çalışır + kendi journal geri almasını sunar.
================================================================================
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import textwrap
import time
import traceback
from datetime import datetime

# ──────────────────────────────────────────────────────────────────────────────
#  GENEL SABİTLER
# ──────────────────────────────────────────────────────────────────────────────

APP_NAME    = "PyTweaker Pro"
APP_VERSION = "1.0.0"
APP_YEAR    = "2026"

IS_WINDOWS = (os.name == "nt")

SCRIPT_DIR      = os.path.dirname(os.path.abspath(__file__))
BACKUP_ROOT     = os.path.join(SCRIPT_DIR, "backups")
LOG_FILE        = os.path.join(SCRIPT_DIR, "pytweaker.log")

HKLM = "HKLM"
HKCU = "HKCU"
HKCR = "HKCR"
HKU  = "HKU"

# Kayıt defteri veri tipleri (reg.exe isimleri)
REG_SZ         = "REG_SZ"
REG_DWORD      = "REG_DWORD"
REG_QWORD      = "REG_QWORD"
REG_BINARY     = "REG_BINARY"
REG_EXPAND_SZ  = "REG_EXPAND_SZ"

# Windows GPU sınıf anahtarı (Ekran adaptörleri)
GPU_CLASS_KEY = (r"HKLM\SYSTEM\CurrentControlSet\Control"
                 r"\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")

# Ultimate Performance güç planı GUID'i
ULTIMATE_PLAN_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"

RISK_NAMES = {1: "DÜŞÜK", 2: "ORTA", 3: "YÜKSEK"}
RISK_COLORS = {1: "\033[92m", 2: "\033[93m", 3: "\033[91m"}


# ──────────────────────────────────────────────────────────────────────────────
#  KONSOL / RENKLER
# ──────────────────────────────────────────────────────────────────────────────

class C:
    """ANSI renk kodları — renkler kapalıysa tüm kodlar boş döner."""
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"
    GREY    = "\033[90m"
    enabled = True

    @classmethod
    def off(cls):
        for name in ("RESET", "BOLD", "DIM", "RED", "GREEN", "YELLOW", "BLUE",
                     "MAGENTA", "CYAN", "WHITE", "GREY"):
            setattr(cls, name, "")
        cls.enabled = False


def paint(text: str, color: str) -> str:
    """Metni renklendirir (renkler kapalıysa düz metin)."""
    if C.enabled and color:
        return f"{color}{text}{C.RESET}"
    return text


def setup_console():
    """UTF-8 konsol + ANSI kaçış dizilerini (VT) etkinleştir."""
    if IS_WINDOWS:
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleCP(65001)
            kernel32.SetConsoleOutputCP(65001)
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        except Exception:
            pass
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def wrap(text: str, width: int = 74, indent: str = "     ") -> str:
    """Uzun açıklamaları satırlara böler."""
    out = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        out.extend(textwrap.wrap(para, width=width,
                                 initial_indent=indent, subsequent_indent=indent) or [indent])
    return "\n".join(out)


# ──────────────────────────────────────────────────────────────────────────────
#  GÜNLÜK (LOG)
# ──────────────────────────────────────────────────────────────────────────────

class Logger:
    """Konsola renkli, dosyaya düz metin yazar."""

    def __init__(self, path: str):
        self.path = path
        try:
            self._fh = io.open(path, "a", encoding="utf-8")
        except Exception:
            self._fh = None
        self.actions = 0   # bu oturumda yapılan işlem sayısı

    # -- dosyaya yaz --
    def log(self, msg: str):
        if self._fh:
            try:
                stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._fh.write(f"[{stamp}] {msg}\n")
                self._fh.flush()
            except Exception:
                pass

    # -- konsol çıktıları --
    def raw(self, msg: str = ""):
        print(msg)

    def i(self, msg: str):
        print(paint("[i]", C.CYAN) + f" {msg}")
        self.log("INFO  " + msg)

    def ok(self, msg: str):
        print(paint("[+]", C.GREEN) + f" {msg}")
        self.log("OK    " + msg)

    def warn(self, msg: str):
        print(paint("[!]", C.YELLOW) + f" {msg}")
        self.log("WARN  " + msg)

    def err(self, msg: str):
        print(paint("[x]", C.RED) + f" {msg}")
        self.log("ERR   " + msg)

    def step(self, msg: str):
        print(paint("==>", C.BLUE) + f" {msg}")
        self.log("STEP  " + msg)

    def action(self, msg: str):
        """Bir tweak aksiyonunu gösterir ve sayacı artırır."""
        prefix = "[~]"
        print(paint(prefix, C.MAGENTA) + " " + msg)
        self.actions += 1
        self.log("ACT   " + msg)

    def dim(self, msg: str):
        print(paint(msg, C.GREY))
        self.log("DIM   " + msg)


def run(cmd, shell: bool = False, timeout: int = 60, capture: bool = True):
    """
    Komut çalıştırır; (returncode, stdout+stderr) döner. Asla exception fırlatmaz.
    cmd: liste (önerilen) veya string (shell=True iken).
    """
    try:
        proc = subprocess.run(
            cmd, shell=shell,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.STDOUT if capture else subprocess.DEVNULL,
            timeout=timeout,
        )
        out = ""
        if capture and proc.stdout:
            out = proc.stdout.decode("utf-8", errors="replace")
        return proc.returncode, out
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "zaman asimi"
    except Exception as exc:
        return 1, str(exc)


# ──────────────────────────────────────────────────────────────────────────────
#  JOURNAL  —  HER DEĞİŞİKLİĞİ KAYDET, GERİ ALABİLMEK İÇİN
# ──────────────────────────────────────────────────────────────────────────────

class Journal:
    """
    Yapılan her değişikliği 'changes.jsonl' dosyasına JSON satırları olarak yazar.
    restore() dosyayı tersten okuyup her işlemi geri çevirir.

    Op türleri:
      reg_set   → path/name eski değere döner (yoksa silinir)
      reg_del   → path/name eski değeri geri eklenir
      svc       → servisin Start / DelayedAutoStart değeri geri yüklenir
      task      → zamanlanmış görev yeniden etkinleştirilir
      bcd       → saklanan revert bcdedit komutları çalıştırılır
      ps        → saklanan revert PowerShell komutu
      cmd       → saklanan revert komut listesi
      power     → aktif güç planı eski GUID'e döner
      appx      → geri alınamaz (kullanıcıya bilgi verilir)
    """

    def __init__(self, backup_dir: str, logger: Logger):
        self.dir = backup_dir
        self.logger = logger
        self.file = os.path.join(backup_dir, "changes.jsonl")
        self.count = 0
        os.makedirs(backup_dir, exist_ok=True)
        meta = {
            "app": APP_NAME, "version": APP_VERSION,
            "created": datetime.now().isoformat(timespec="seconds"),
            "host": os.environ.get("COMPUTERNAME", platform.node()),
        }
        try:
            with io.open(os.path.join(backup_dir, "meta.json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def record(self, entry: dict):
        entry["ts"] = datetime.now().isoformat(timespec="seconds")
        try:
            with io.open(self.file, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.count += 1
        except Exception as exc:
            self.logger.warn(f"Journal yazılamadı: {exc}")

    # -- geri al --
    def restore(self, reg, svc) -> int:
        """reg: Registry, svc: ServiceManager (geri alma işlemleri bunlarla yapılır)."""
        if not os.path.isfile(self.file):
            self.logger.warn("Geri alınacak kayıt bulunamadı (changes.jsonl yok).")
            return 0
        undone, manual = 0, []
        with io.open(self.file, "r", encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        for line in reversed(lines):
            try:
                entry = json.loads(line)
            except Exception:
                continue
            op = entry.get("op")
            try:
                if op == "reg_set":
                    old = entry.get("old_value")
                    if old is None:
                        reg._force_delete(entry["path"], entry["name"])
                    else:
                        reg._force_add(entry["path"], entry["name"],
                                       entry.get("type", REG_SZ), old)
                    undone += 1
                elif op == "reg_del":
                    reg._force_add(entry["path"], entry["name"],
                                   entry.get("type", REG_SZ), entry.get("old_value", ""))
                    undone += 1
                elif op == "svc":
                    reg._force_add(rf"HKLM\SYSTEM\CurrentControlSet\Services\{entry['name']}",
                                   "Start", REG_DWORD, str(entry["old_start"]))
                    if entry.get("old_delayed") is not None:
                        reg._force_add(rf"HKLM\SYSTEM\CurrentControlSet\Services\{entry['name']}",
                                       "DelayedAutoStart", REG_DWORD, str(entry["old_delayed"]))
                    undone += 1
                elif op == "task":
                    run(["schtasks", "/Change", "/TN", entry["name"], "/Enable"])
                    undone += 1
                elif op == "bcd":
                    for c in entry.get("revert", []):
                        run(c, shell=True)
                    undone += 1
                elif op == "ps":
                    revert = entry.get("revert")
                    if revert:
                        run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                             "-Command", revert], timeout=120)
                    undone += 1
                elif op == "cmd":
                    for c in (entry.get("revert") or []):
                        if isinstance(c, list):
                            run(c, timeout=120)
                        else:
                            run(c, shell=True)
                    undone += 1
                elif op == "power":
                    run(["powercfg", "/setactive", entry["old_guid"]])
                    undone += 1
                elif op == "appx":
                    manual.append(entry.get("pkg", "?"))
            except Exception as exc:
                self.logger.warn(f"Geri alma hatası ({op}): {exc}")
        if manual:
            self.logger.warn("Şu UWP uygulamaları otomatik geri yüklenemez (Mağaza'dan "
                             "tekrar indirebilirsiniz): " + ", ".join(sorted(set(manual))))
        return undone


# ──────────────────────────────────────────────────────────────────────────────
#  KAYIT DEFTERİ (REGISTRY) SARICISI
# ──────────────────────────────────────────────────────────────────────────────

class Registry:
    """reg.exe üzerinden güvenli reg okuma/yazma/silme + journal + yedek export."""

    def __init__(self, app):
        self.app = app
        self.exported = set()

    # ---------- yardımcı: ham komut ----------
    def _cmd(self, args, desc=""):
        rc, out = run(["reg"] + args)
        if rc != 0:
            tail = out.strip().splitlines()[-1][:120] if out.strip() else f"rc={rc}"
            return False, tail
        return True, ""

    def _force_add(self, path, name, rtype, value):
        """Journal geri alması için — logsuz ekleme."""
        run(["reg", "add", path, "/v", name, "/t", rtype, "/d", str(value), "/f"])

    def _force_delete(self, path, name):
        run(["reg", "delete", path, "/v", name, "/f"])

    # ---------- okuma ----------
    def query(self, path: str, name: str = ""):
        """
        Değer döner: (tip, değer) veya None.
        name="" ise varsayılan değeri okur.
        """
        args = ["reg", "query", path]
        args += ["/ve"] if name == "" else ["/v", name]
        rc, out = run(args)
        if rc != 0:
            return None
        for line in out.splitlines():
            if "REG_" in line and not line.startswith("HKEY_"):
                parts = line.split(None, 2)
                if len(parts) >= 3:
                    return parts[1], parts[2]
                elif len(parts) == 2:
                    return parts[1], ""
        return None

    def value_exists(self, path: str, name: str) -> bool:
        return self.query(path, name) is not None

    def key_exists(self, path: str) -> bool:
        rc, _ = run(["reg", "query", path])
        return rc == 0

    def keys(self, path: str):
        """Alt anahtar isimlerini listeler."""
        rc, out = run(["reg", "query", path])
        if rc != 0:
            return []
        names = []
        for line in out.splitlines():
            line = line.rstrip("\r")
            if not line or "REG_" in line:
                continue
            if line.startswith("HKEY_"):
                names.append(line.split("\\")[-1])
        return names

    def values(self, path: str):
        """(isim, tip, değer) üçlüleri."""
        rc, out = run(["reg", "query", path])
        if rc != 0:
            return []
        vals = []
        for line in out.splitlines():
            if "REG_" in line and not line.startswith("HKEY_"):
                parts = line.split(None, 2)
                if len(parts) >= 3:
                    vals.append((parts[0], parts[1], parts[2]))
        return vals

    # ---------- yedek export ----------
    def _export_once(self, path: str):
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", path.replace("HKLM\\", "").replace("HKCU\\", ""))
        safe = safe.strip("_")[:80]
        fname = os.path.join(self.app.backup_dir, safe + ".reg")
        if safe in self.exported:
            return
        rc, _ = run(["reg", "export", path, fname, "/y"])
        if rc == 0:
            self.exported.add(safe)
            self.app.logger.dim(f"    (reg yedeği: {os.path.basename(fname)})")

    # ---------- yazma ----------
    def add(self, path: str, name: str, rtype: str, value, desc: str = "") -> bool:
        """
        Değeri ayarlar; eski değeri journal'a yazar, ilk dokunuşta .reg yedeği alır.
        dry-run modunda hiçbir şey yazmaz, sadece gösterir.
        """
        label = desc or name
        if self.app.dry:
            self.app.logger.action(f"[DRY] REG  {path}\\{name} = {value} ({rtype})  ← {label}")
            return True
        if not IS_WINDOWS:
            return False
        self._export_once(path)
        old = self.query(path, name)
        ok, err = self._cmd(["add", path, "/v", name, "/t", rtype, "/d", str(value), "/f"])
        if ok:
            self.app.journal.record({
                "op": "reg_set", "path": path, "name": name, "type": rtype,
                "old_value": (old[1] if old else None),
                "old_type": (old[0] if old else None),
                "new_value": str(value),
            })
            self.app.logger.action(f"REG  {path}\\{name} = {value}  ← {label}")
        else:
            self.app.logger.warn(f"REG başarısız: {path}\\{name} ({err})")
        return ok

    def add_default(self, path: str, value: str, rtype: str = REG_SZ, desc: str = "") -> bool:
        """Bir anahtarın (varsayılan) değerini ayarlar."""
        if self.app.dry:
            self.app.logger.action(f"[DRY] REG  {path}\\(Default) = {value}")
            return True
        if not IS_WINDOWS:
            return False
        self._export_once(path)
        ok, err = self._cmd(["add", path, "/ve", "/t", rtype, "/d", value, "/f"])
        if ok:
            self.app.journal.record({"op": "reg_set", "path": path, "name": "(Default)",
                                     "type": rtype, "old_value": None, "new_value": value})
            self.app.logger.action(f"REG  {path}\\(Default) = {value}  ← {desc or 'varsayılan değer'}")
        else:
            self.app.logger.warn(f"REG başarısız (default): {path} ({err})")
        return ok

    def delete(self, path: str, name: str, desc: str = "") -> bool:
        """Değeri siler; eski değeri journal'a yazar."""
        if self.app.dry:
            self.app.logger.action(f"[DRY] REG-DEL  {path}\\{name}  ← {desc or name}")
            return True
        if not IS_WINDOWS:
            return False
        old = self.query(path, name)
        if old is None:
            return True  # zaten yok
        self._export_once(path)
        ok, err = self._cmd(["delete", path, "/v", name, "/f"])
        if ok:
            self.app.journal.record({"op": "reg_del", "path": path, "name": name,
                                     "type": old[0], "old_value": old[1]})
            self.app.logger.action(f"REG-DEL  {path}\\{name}  ← {desc or name}")
        else:
            self.app.logger.warn(f"REG silme başarısız: {path}\\{name} ({err})")
        return ok

    def delete_key(self, path: str, desc: str = "") -> bool:
        """Alt anahtarı ağaç olarak siler."""
        if self.app.dry:
            self.app.logger.action(f"[DRY] REG-DELTREE  {path}  ← {desc or path}")
            return True
        if not IS_WINDOWS:
            return False
        ok, _ = self._cmd(["delete", path, "/f"])
        if ok:
            self.app.journal.record({"op": "reg_deltree", "path": path})
            self.app.logger.action(f"REG-DELTREE  {path}")
        return ok


# ──────────────────────────────────────────────────────────────────────────────
#  SERVİS YÖNETİCİSİ
# ──────────────────────────────────────────────────────────────────────────────

SC_START_NAMES = {0: "boot", 1: "system", 2: "auto", 3: "demand", 4: "disabled"}

class ServiceManager:
    """Servis varlık kontrolü, başlangıç tipi değiştirme, durdurma (journal'lı)."""

    def __init__(self, app):
        self.app = app

    def svc_key(self, name: str) -> str:
        return rf"HKLM\SYSTEM\CurrentControlSet\Services\{name}"

    def exists(self, name: str) -> bool:
        return Registry(self.app).key_exists(self.svc_key(name)) if IS_WINDOWS else False

    def get_start(self, name: str):
        """Start değerini (int) döner; servis yoksa None."""
        if not IS_WINDOWS:
            return None
        q = Registry(self.app).query(self.svc_key(name), "Start")
        if q is None:
            return None
        try:
            return int(q[1], 16) if q[1].lower().startswith("0x") else int(q[1])
        except Exception:
            return None

    def get_delayed(self, name: str):
        q = Registry(self.app).query(self.svc_key(name), "DelayedAutoStart")
        if q is None:
            return None
        try:
            return int(q[1], 16) if q[1].lower().startswith("0x") else int(q[1])
        except Exception:
            return None

    def display_name(self, name: str) -> str:
        q = Registry(self.app).query(self.svc_key(name), "DisplayName")
        return q[1] if q else name

    def state(self, name: str) -> str:
        """RUNNING / STOPPED / ... / '?'"""
        rc, out = run(["sc", "query", name])
        if rc != 0:
            return "?"
        m = re.search(r"STATE\s*:\s*\d+\s+(\w+)", out)
        return m.group(1) if m else "?"

    # ---------- yazma ----------
    def configure(self, name: str, mode: str, desc: str = "", stop: bool = True) -> bool:
        """
        mode: 'auto' | 'demand' | 'disabled' | 'delayed'
        Önce journal'a eski halini yazar, sonra sc config uygular.
        """
        pretty = {"auto": "Otomatik", "demand": "Manuel", "disabled": "Devre dışı",
                  "delayed": "Otomatik (gecikmeli)"}.get(mode, mode)
        label = desc or self.display_name(name)
        if self.app.dry:
            self.app.logger.action(f"[DRY] SVC  {name} → {pretty}  ({label})")
            return True
        if not IS_WINDOWS:
            return False
        if not self.exists(name):
            self.app.logger.dim(f"    (atlandı: {name} — bu sistemde yüklü değil)")
            return True
        old_start = self.get_start(name)
        old_delayed = self.get_delayed(name)
        arg = "delayed-auto" if mode == "delayed" else mode
        rc, out = run(["sc", "config", name, "start=", arg])
        if rc != 0:
            self.app.logger.warn(f"SVC başarısız: {name} ({out.strip().splitlines()[-1][:80] if out.strip() else rc})")
            return False
        self.app.journal.record({"op": "svc", "name": name,
                                 "old_start": old_start, "old_delayed": old_delayed})
        self.app.logger.action(f"SVC  {name} → {pretty}  ({label})")
        if mode in ("disabled", "demand") and stop:
            run(["sc", "stop", name])  # durdurmaya çalış, hata olursa sorun değil
        return True

    def stop(self, name: str) -> bool:
        rc, _ = run(["sc", "stop", name])
        return rc == 0


# ──────────────────────────────────────────────────────────────────────────────
#  ZAMANLANMIŞ GÖREVLER
# ──────────────────────────────────────────────────────────────────────────────

def tasks_all():
    """Tüm zamanlanmış görev adlarını listeler (CSV ayrıştırma)."""
    rc, out = run(["schtasks", "/Query", "/FO", "CSV", "/NH"], timeout=120)
    if rc != 0:
        return []
    names = []
    try:
        for row in csv.reader(io.StringIO(out)):
            if row and row[0] and not row[0].startswith("INFO:"):
                names.append(row[0])
    except Exception:
        pass
    return names


def tasks_find(pattern: str):
    """İsmi 'pattern' içeren görevleri bulur (büyük/küçük harf duyarsız)."""
    p = pattern.lower()
    return [t for t in tasks_all() if p in t.lower()]


def task_disable(app, name: str) -> bool:
    """Görevi devre dışı bırakır (journal'lı)."""
    if app.dry:
        app.logger.action(f"[DRY] TASK-DISABLE  {name}")
        return True
    if not IS_WINDOWS:
        return False
    rc, _ = run(["schtasks", "/Change", "/TN", name, "/Disable"])
    if rc == 0:
        app.journal.record({"op": "task", "name": name})
        app.logger.action(f"TASK-DISABLE  {name}")
        return True
    app.logger.warn(f"Görev devre dışı yapılamadı: {name}")
    return False


# ──────────────────────────────────────────────────────────────────────────────
#  SİSTEM BİLGİSİ / DONANIM ALGILAMA
# ──────────────────────────────────────────────────────────────────────────────

class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_uint32),
                ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64)]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_byte),
                ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte),
                ("Reserved1", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_uint32),
                ("BatteryFullLifeTime", ctypes.c_uint32)]


class SystemInfo:
    """
    CPU / GPU / RAM / OS / dizüstü algılama.
    Tüm yöntemler hata durumunda güvenli varsayılanlara düşer (crash YOK).
    """

    def __init__(self):
        self.cpu_vendor = "bilinmiyor"   # intel | amd | bilinmiyor
        self.cpu_name = platform.processor() or "Bilinmiyor"
        self.threads = os.cpu_count() or 1
        self.gpus = []                   # [{"vendor": "nvidia|amd|intel|other", "name": "..."}]
        self.ram_gb = 0.0
        self.os_name = "Windows"
        self.build = 0
        self.is_laptop = False
        self.gpu_class_instances = []    # GPU sınıf kayıt anahtarları (0000, 0001, ...)
        if IS_WINDOWS:
            self._detect_cpu()
            self._detect_gpus()
            self._detect_ram()
            self._detect_os()
            self._detect_laptop()

    # -- CPU --
    def _detect_cpu(self):
        try:
            rc, out = run(["reg", "query",
                           r"HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                           "/v", "ProcessorNameString"])
            m = re.search(r"ProcessorNameString\s+REG_SZ\s+(.+)", out)
            if m:
                self.cpu_name = m.group(1).strip()
        except Exception:
            pass
        nm = self.cpu_name.lower()
        if "intel" in nm:
            self.cpu_vendor = "intel"
        elif "amd" in nm or "ryzen" in nm or "epyc" in nm:
            self.cpu_vendor = "amd"

    # -- GPU --
    @staticmethod
    def _vendor_from_name(name: str) -> str:
        n = name.lower()
        if "nvidia" in n or "geforce" in n or "quadro" in n or "tesla" in n:
            return "nvidia"
        if "amd" in n or "radeon" in n or "ati " in n:
            return "amd"
        if "intel" in n or "arc" in n or "iris" in n or "uhd" in n or "hd graphics" in n:
            return "intel"
        return "other"

    def _detect_gpus(self):
        try:
            rc, out = run(["reg", "query", GPU_CLASS_KEY])
            subs = re.findall(r"Class\\\{4d36e968-[^}]+\}\\\d{4}", out, re.I)
            for sub in subs:
                instance = sub.split("\\")[-1]
                rcp, outp = run(["reg", "query", GPU_CLASS_KEY + "\\" + instance,
                                 "/v", "DriverDesc"])
                m = re.search(r"DriverDesc\s+REG_SZ\s+(.+)", outp)
                if m and rcp == 0:
                    gname = m.group(1).strip()
                    self.gpus.append({"vendor": self._vendor_from_name(gname), "name": gname})
                    self.gpu_class_instances.append(instance)
        except Exception:
            pass
        if not self.gpus:  # yedek yöntem: wmic
            rc, out = run(["wmic", "path", "win32_VideoController", "get", "name"])
            if rc == 0:
                for line in out.splitlines():
                    line = line.strip()
                    if line and line.lower() != "name":
                        self.gpus.append({"vendor": self._vendor_from_name(line), "name": line})

    # -- RAM --
    def _detect_ram(self):
        try:
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                self.ram_gb = round(stat.ullTotalPhys / (1024 ** 3), 1)
                return
        except Exception:
            pass
        try:
            rc, out = run(["wmic", "ComputerSystem", "get", "TotalPhysicalMemory"])
            digits = re.sub(r"\D", "", out)
            if digits:
                self.ram_gb = round(int(digits) / (1024 ** 3), 1)
        except Exception:
            pass

    # -- OS --
    def _detect_os(self):
        try:
            rc, out = run(["reg", "query",
                           r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
                           "/v", "ProductName"])
            m = re.search(r"ProductName\s+REG_SZ\s+(.+)", out)
            if m:
                self.os_name = m.group(1).strip()
            rc, out = run(["reg", "query",
                           r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
                           "/v", "CurrentBuildNumber"])
            m = re.search(r"CurrentBuildNumber\s+REG_SZ\s+(\d+)", out)
            if m:
                self.build = int(m.group(1))
        except Exception:
            pass
        if not self.os_name or self.os_name == "Windows":
            self.os_name = f"Windows {platform.release()}"

    # -- Dizüstü algılama (pil var mı?) --
    def _detect_laptop(self):
        try:
            ps = SYSTEM_POWER_STATUS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(ps)):
                # BatteryFlag 128 => pil yok => masaüstü
                self.is_laptop = (ps.BatteryFlag != 128 and ps.BatteryFlag != 0) or \
                                 (ps.BatteryLifePercent <= 100 and ps.BatteryFlag not in (128,))
                if ps.BatteryFlag == 128:
                    self.is_laptop = False
                return
        except Exception:
            pass
        rc, out = run(["wmic", "path", "win32_Battery", "get", "BatteryStatus"])
        self.is_laptop = bool(re.sub(r"\D", "", out))

    # -- yardımcılar --
    def gpu_vendors(self):
        return [g["vendor"] for g in self.gpus]

    def has_gpu(self, vendor: str) -> bool:
        return vendor in self.gpu_vendors()

    def is_win11(self) -> bool:
        return self.build >= 22000

    def summary_lines(self):
        gpu_txt = " + ".join(g["name"] for g in self.gpus) if self.gpus else "Bulunamadı"
        return [
            f"İşletim Sistemi : {self.os_name}  (build {self.build or '?'})",
            f"İşlemci         : {self.cpu_name}  [{self.cpu_vendor.upper()}] "
            f"({self.threads} iş parçacığı)",
            f"Ekran Kartı     : {gpu_txt}",
            f"Bellek (RAM)    : {self.ram_gb} GB",
            f"Cihaz Türü      : {'Dizüstü (pil algılandı)' if self.is_laptop else 'Masaüstü'}",
        ]


# ──────────────────────────────────────────────────────────────────────────────
#  UYGULAMA KAPSAYICISI
# ──────────────────────────────────────────────────────────────────────────────

class App:
    """Tüm durum ve yardımcıları taşıyan nesne."""

    def __init__(self, args=None):
        args = args or argparse.Namespace()
        self.dry = bool(getattr(args, "dry_run", False))
        self.yes = bool(getattr(args, "yes", False))
        self.no_rp = bool(getattr(args, "no_restore_point", False))
        self.use_colors = not bool(getattr(args, "no_colors", False))
        if not self.use_colors:
            C.off()
        self.logger = Logger(LOG_FILE)
        self.backup_dir = None
        self.journal = None
        self.reg = None
        self.svc = None
        self.sys = None
        self.is_admin = False
        self._restore_point_done = False

    # -- başlatma --
    def init(self, mock: bool = False, make_backup: bool = True):
        if not self.use_colors:
            C.off()
        if mock:
            self.sys = self._mock_sys()
        else:
            self.sys = SystemInfo()
        if make_backup:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            self.backup_dir = os.path.join(BACKUP_ROOT, stamp)
            self.journal = Journal(self.backup_dir, self.logger)
        else:
            self.backup_dir = None
            self.journal = None
        self.reg = Registry(self)
        self.svc = ServiceManager(self)
        self.is_admin = is_admin() if IS_WINDOWS else True
        self.logger.log(f"{APP_NAME} v{APP_VERSION} başlatıldı | dry={self.dry} "
                        f"| admin={self.is_admin} | yedek={self.backup_dir}")

    @staticmethod
    def _mock_sys():
        m = SystemInfo.__new__(SystemInfo)
        m.cpu_vendor = "intel"
        m.cpu_name = "Intel Core i9-13900K (MOCK)"
        m.threads = 32
        m.gpus = [{"vendor": "nvidia", "name": "NVIDIA GeForce RTX 4080 (MOCK)"},
                  {"vendor": "intel", "name": "Intel UHD Graphics 770 (MOCK)"}]
        m.gpu_class_instances = ["0000", "0001"]
        m.ram_gb = 64.0
        m.os_name = "Windows 11 Pro (MOCK)"
        m.build = 22631
        m.is_laptop = False
        return m

    # -- yönetici kontrolü --
    def require_admin(self) -> bool:
        if self.is_admin:
            return True
        self.logger.err("Bu işlem için YÖNETİCİ hakları gerekiyor!")
        self.logger.i("Sağ tık → 'Python ile aç / Yönetici' veya şu şekilde çalıştırın:")
        self.logger.i('  powershell -Command "Start-Process python -ArgumentList '
                      '\'' + os.path.basename(sys.argv[0]) + '\' -Verb RunAs"')
        return False

    # -- genel komut çalıştırıcı (journal revert destekli) --
    def run_cmd(self, cmd, desc: str = "", revert=None, op: str = "cmd",
                shell: bool = False, timeout: int = 120) -> bool:
        if self.dry:
            shown = cmd if isinstance(cmd, str) else " ".join(str(x) for x in cmd)
            self.logger.action(f"[DRY] CMD  {shown}  ← {desc}")
            return True
        if not IS_WINDOWS:
            return False
        rc, out = run(cmd, shell=shell, timeout=timeout)
        if rc == 0:
            self.journal.record({"op": op, "revert": revert, "desc": desc})
            self.logger.action(f"CMD  {desc or (cmd if isinstance(cmd, str) else cmd[0])}")
            return True
        tail = out.strip().splitlines()[-1][:100] if out.strip() else f"rc={rc}"
        self.logger.warn(f"CMD başarısız: {desc} ({tail})")
        return False

    # -- powercfg yardımcısı --
    def power(self, args, desc: str, revert=None) -> bool:
        return self.run_cmd(["powercfg"] + args, desc=desc, revert=revert)

    # -- bcdedit yardımcısı --
    def bcd(self, args, desc: str, revert_args) -> bool:
        """bcdedit komutu; revert_args her zaman LİSTE OLARAK verilir."""
        if self.dry:
            self.logger.action(f"[DRY] BCD  bcdedit {' '.join(args)}  ← {desc}")
            return True
        if not IS_WINDOWS:
            return False
        rc, out = run(["bcdedit"] + args)
        if rc == 0:
            self.journal.record({"op": "bcd", "revert": ["bcdedit " + " ".join(revert_args)],
                                 "desc": desc})
            self.logger.action(f"BCD  {' '.join(args)}  ← {desc}")
            return True
        self.logger.warn(f"BCD başarısız: {desc}")
        return False

    # -- PowerShell yardımcısı --
    def ps(self, cmdlet: str, desc: str, revert: str = None, timeout: int = 300) -> bool:
        if self.dry:
            self.logger.action(f"[DRY] PS   {cmdlet}  ← {desc}")
            return True
        if not IS_WINDOWS:
            return False
        rc, out = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-Command", cmdlet], timeout=timeout)
        if rc == 0:
            self.journal.record({"op": "ps", "revert": revert, "desc": desc})
            self.logger.action(f"PS   {desc}")
            return True
        tail = out.strip().splitlines()[-1][:100] if out.strip() else f"rc={rc}"
        self.logger.warn(f"PS başarısız: {desc} ({tail})")
        return False

    # -- sistem geri yükleme noktası --
    def make_restore_point(self) -> None:
        if self._restore_point_done or self.dry or not IS_WINDOWS:
            return
        self._restore_point_done = True
        self.logger.step("Sistem Geri Yükleme Noktası oluşturuluyor…")
        # 24 saat kısıtını kaldır (aynı gün birden fazla nokta için)
        run(["reg", "add",
             r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore",
             "/v", "SystemRestorePointCreationFrequency", "/t", REG_DWORD, "/d", "0", "/f"])
        ok = self.ps("Checkpoint-Computer -Description 'PyTweaker-oncesi' "
                     "-RestorePointType 'MODIFY_SETTINGS'",
                     "Geri yükleme noktası oluşturuldu", revert=None, timeout=300)
        if not ok:
            self.logger.warn("Geri yükleme noktası oluşturulamadı (Sistem Koruması kapalı "
                             "olabilir). Journal yedeği yine de alındı: " + self.backup_dir)


def is_admin() -> bool:
    """Geçerli sürecin yönetici ayrıcalıkları var mı?"""
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def flush_input_ok(prompt: str) -> str:
    """input() sarmalayıcı — Ctrl+C/EOF durumunda 'q' döner."""
    try:
        return input(prompt).strip()
    except (KeyboardInterrupt, EOFError):
        return "q"


# ══════════════════════════════════════════════════════════════════════════════
#  BÖLÜM 2 — VERİ TABLOLARI (servisler, gizlilik, debloat, görevler)
# ══════════════════════════════════════════════════════════════════════════════

# ──────────────────────────────────────────────────────────────────────────────
#  SERVİS TABLOLARI
#  biçim: servis_adı: (açıklama, not)
#  KATMAN 1 → neredeyse her sistemde güvenle devre dışı bırakılabilir
#  KATMAN 2 → çoğu kullanıcı için gereksiz ama bazı senaryolarda gerekli
#  KATMAN 3 → agresif; işlev kaybı olabilir (yazdırma, arama, Xbox, güncelleme…)
# ──────────────────────────────────────────────────────────────────────────────

SERVICES_TIER1 = {
    "DiagTrack":                            ("Bağlı Kullanıcı Deneyimleri ve Telemetri", "Microsoft telemetri verisi toplar"),
    "dmwappushservice":                     ("WAP Push Message Routing", "Kurumsal yönetim/MDM için"),
    "diagnosticshub.standardcollector.service": ("Diagnostics Hub Standart Toplayıcı", "VS tanılama oturumları (geliştirici değilse gereksiz)"),
    "MapsBroker":                           ("Downloaded Maps Manager", "Çevrimdışı haritalar"),
    "lfsvc":                                ("Geolocation Service", "Konum servisi"),
    "RetailDemo":                           ("Mağaza Demo Modu", "Perakende cihaz demosu"),
    "RemoteRegistry":                       ("Uzak Kayıt Defteri", "GÜVENLİK: zaten kapalı olmalı"),
    "RemoteAccess":                         ("Yönlendirme ve Uzaktan Erişim", "RRAS sunucusu"),
    "Wecsvc":                               ("Windows Event Collector", "kurumsal olay toplama"),
    "wercplsupport":                        ("Problem Reports Control Panel Support", "hata raporlama destek"),
    "WerSvc":                               ("Windows Error Reporting", "hata raporlama"),
    "Fax":                                  ("Faks", "faks"),
    "WMPNetworkSvc":                        ("WMP Ağ Paylaşımı", "Windows Media Player ağ akışı"),
    "TrkWks":                               ("Dağıtılmış Bağlantı İzleme", "NTFS bağlantı takibi"),
    "SEMgrSvc":                             ("NFC/SE Yönetimi", "NFC ödemeleri"),
    "PhoneSvc":                             ("Telefon Yönetimi", "telefon bağlantısı (eskiden)"),
    "TapiSrv":                              ("Telephony", "TAPI — çok az uygulama kullanır"),
    "SCardSvr":                             ("Akıllı Kart", "akıllı kart okuyucu"),
    "SCPolicySvc":                          ("Akıllı Kart Kaldırma İlkesi", "kurumsal"),
    "MSiSCSI":                              ("Microsoft iSCSI Başlatıcı", "iSCSI depolama"),
    "SharedAccess":                         ("Internet Connection Sharing (ICS)", "bağlantı paylaşımı"),
    "WalletService":                        ("Cüzdan Servisi", "Microsoft Wallet"),
    "NvTelemetryContainer":                 ("NVIDIA Telemetri Kapsayıcısı", "NVIDIA kullanım verisi toplar"),
    "NVTelemetry":                          ("NVIDIA Telemetri (eski)", "eski sürücülerde"),
    "wisvc":                                ("Windows Insider Service", "Insider programı"),
    "PimIndexMaintenanceSvc":               ("Kişi Dizini Bakımı", "kişiler indeksleme"),
    "MessagingService":                     ("Mesajlaşma Servisi", "eski mesaj uygulaması"),
    "WpcMonSvc":                            ("Aile Koruması İzleyici", "ebeveyn denetimi"),
    "UdkUserSvc":                           ("Geliştirici Kullanıcı Servisi", "geliştirici araçları"),
}

SERVICES_TIER2 = {
    "SysMain":          ("SysMain / Superfetch", "Önyükleme hızlandırma; SSD+16GB üstü makinelerde kapatılabilir"),
    "WSearch":          ("Windows Search İndeksleme", "Başlat menüsü/dosya araması indeksi — kapatınca arama yavaşlar"),
    "PcaSvc":           ("Program Uyumluluk Asistanı", "eski program uyumluluk katmanı"),
    "Spooler":          ("Yazdırma Kuyruğu", "yazıcınız YOKSA devre dışı bırakın"),
    "stisvc":           ("Windows Image Acquisition (WIA)", "tarayıcı/kamera alımı"),
    "FontCache":        ("Windows Yazı Tipi Önbelleği", "bazı uygulamalar yavaş başlar"),
    "TabletInputService": ("Dokunmatik Klavye ve Elle Yazı", "dokunmatik ekran/tablet"),
    "WbioSrvc":         ("Windows Biyometrik Servis", "parmak izi/yüz girişi KULLANMIYORSANIZ"),
    "CDPUserSvc":       ("Bağlı Cihaz Platformu (kullanıcı)", " Nearby paylaşım; kullanıcı başına şablon"),
    "OneSyncSvc":       ("Eşitleme Ana Bilgisayarı (kullanıcı)", "posta/takvim/kişi eşitleme; kullanıcı başına şablon"),
    "BcastDVRUserSvc":  ("Oyun DVR (kullanıcı)", "oyun kaydı; kapatınca Game Bar kaydı çalışmaz"),
    "XblAuthManager":   ("Xbox Live Kimlik Doğrulama", "Game Pass/Xbox oturumu için GEREKLİ"),
    "XblGameSave":      ("Xbox Live Oyun Kaydı", "Xbox kayıtlı oyun verisi"),
    "XboxGipSvc":       ("Xbox Erişilebilirlik", "el denetleyici desteği"),
    "XboxNetApiSvc":    ("Xbox Live Ağ Servisi", "Xbox çok oyunculu"),
    "igfxCUIService":   ("Intel GKA Arayüz Servisi", "Ctrl+Alt+F12 panel kısayolu devre dışı kalır"),
    "igccservice":      ("Intel Graphics Command Center", "IGCC arka plan servisi"),
    "AMD Crash Defender Service": ("AMD Crash Defender", "kilitlenme anında görüntü yakalar"),
    "DoSvc":            ("Delivery Optimization", "P2P güncelleme dağıtımı (kapatırsanız güncelleme yavaşlayabilir)"),
}

# Katman 3 — agresif. 'mod' alanı uygulanacak hedef durumu gösterir.
SERVICES_TIER3 = {
    "wuauserv":   ("Windows Update", "MANUEL yapılır — otomatik güncelleme kapanır!", "demand"),
    "UsoSvc":     ("Update Orchestrator", "güncelleme orkestratörü — manuel yapılır", "demand"),
    "BITS":       ("Arka Plan Akıllı Aktarım", "güncelleme indirmeleri — manuel yapılır", "demand"),
    "Spooler":    ("Yazdırma Kuyruğu (agresif)", "yazdırma tamamen devre dışı kalır!", "disabled"),
    "WSearch":    ("Windows Search (agresif)", "indeks tamamen devre dışı — dosya araması yavaşlar", "disabled"),
    "SysMain":    ("SysMain (agresif)", "Superfetch kapatılır; bellek sıkıştırma etkilenebilir", "disabled"),
    "FrameServer": ("Windows Camera Frame Server", "kamera uygulamaları etkilenir", "demand"),
    "TabletInputService2": ("—", "yer tutucu, yoksayılır", "disabled"),
}
SERVICES_TIER3 = {k: v for k, v in SERVICES_TIER3.items() if v[1] != "yer tutucu, yoksayılır"}

# Katman 2'de 'MANUEL'e alınacak (devre dışı DEĞİL) servisler
SERVICES_TO_MANUAL = {
    "Spooler":  "yazdırma kuyruğu → manuel (yazdırınca otomatik başlar)",
    "stisvc":   "WIA tarayıcı → manuel",
    "DoSvc":    "Delivery Optimization → manuel",
    "SSDPSRV":  "SSDP Keşfi → manuel (ağ keşfi kapalı)",
    "upnphost": "UPnP Aygıt Ana Bilgisayarı → manuel",
    "fdPHost":  ("İşlev Keşfi Sağlayıcı → manuel"),
    "fdResPub": ("İşlev Keşfi Kaynak Yayını → manuel"),
}

# Kullanıcı-başına şablon servisler (kayıt defteri şablonundan kapatılır)
SERVICES_USER_TEMPLATES = ["CDPUserSvc", "OneSyncSvc", "MessagingService",
                           "PimIndexMaintenanceSvc", "BcastDVRUserSvc",
                           "UserDataSvc", "UnistoreSvc", "DevicesFlowUserSvc"]


# ──────────────────────────────────────────────────────────────────────────────
#  GİZLİLİK / TELEMETRİ KAYIT DEFTERİ TABLOSU
#  (yol, değer_adı, tip, değer, açıklama)
# ──────────────────────────────────────────────────────────────────────────────

PRIVACY_TWEAKS = [
    # --- Telemetri ---
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection",
     "AllowTelemetry", REG_DWORD, 0, "Telemetri seviyesini 0 (Güvenlik) yap"),
    (r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\DataCollection",
     "AllowTelemetry", REG_DWORD, 0, "Telemetri politikası (eski yol)"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Diagnostics\DiagTrack",
     "ShowedToastAtLevelForTelemetry", REG_DWORD, 1, "Telemetri izin bildirimini gizle"),

    # --- Reklam kimliği / öneriler ---
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
     "Enabled", REG_DWORD, 0, "Reklam kimliğini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Privacy",
     "TailoredExperiencesWithDiagnosticDataEnabled", REG_DWORD, 0,
     "Kişiselleştirilmiş önerileri kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-338388Enabled", REG_DWORD, 0, "Başlat önerilerini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-338389Enabled", REG_DWORD, 0, "İçerik önerilerini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-310093Enabled", REG_DWORD, 0, "Otomatik öneri bildirimleri kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SilentInstalledAppsEnabled", REG_DWORD, 0, "Sessiz uygulama yüklemeyi kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "PreInstalledAppsEnabled", REG_DWORD, 0, "Ön yüklü uygulamaları kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "OemPreInstalledAppsEnabled", REG_DWORD, 0, "OEM ön yüklü uygulamaları kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SoftLandingEnabled", REG_DWORD, 0, "İçerik 'yumuşak iniş' önerilerini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "RotatingLockScreenOverlayEnabled", REG_DWORD, 0, "Kilit ekranı spot yazılarını kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-353694Enabled", REG_DWORD, 0, "Kilit ekranı 'Windows spot' önerileri"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SubscribedContent-353696Enabled", REG_DWORD, 0, "Ayarlar sayfası önerileri"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "ContentDeliveryAllowed", REG_DWORD, 0, "İçerik dağıtımını komple kapat"),

    # --- Cortana / arama ---
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search",
     "AllowCortana", REG_DWORD, 0, "Cortana'yı kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search",
     "DisableWebSearch", REG_DWORD, 1, "Başlat menüsünde web aramasını kapat"),
    (r"HKCU\SOFTWARE\Policies\Microsoft\Windows\Explorer",
     "DisableSearchBoxSuggestions", REG_DWORD, 1, "Arama kutusu Bing önerilerini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Search",
     "BingSearchEnabled", REG_DWORD, 0, "Bing entegrasyonunu kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Search",
     "CortanaConsent", REG_DWORD, 0, "Cortana iznini kapat"),

    # --- Etkinlik geçmişi / zaman çizelgesi ---
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\System",
     "EnableActivityFeed", REG_DWORD, 0, "Etkinlik akışını kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\System",
     "PublishUserActivities", REG_DWORD, 0, "Kullanıcı etkinliklerini yayınlamayı kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\System",
     "UploadUserActivities", REG_DWORD, 0, "Etkinlik karşıya yüklemesini kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "Start_TrackProgs", REG_DWORD, 0, "Sık kullanılan uygulama takibini kapat"),

    # --- Konuşma / mürekkep / girdi kişiselleştirme ---
    (r"HKCU\SOFTWARE\Microsoft\Speech_OneCore\Settings\OnlineSpeechRecognition",
     "HasAccepted", REG_DWORD, 0, "Çevrimiçi konuşma tanımayı kapat"),
    (r"HKCU\SOFTWARE\Microsoft\InputPersonalization",
     "RestrictImplicitTextCollection", REG_DWORD, 1, "Örtük metin toplamayı kısıtla"),
    (r"HKCU\SOFTWARE\Microsoft\InputPersonalization",
     "RestrictImplicitInkCollection", REG_DWORD, 1, "Örtük mürekkep toplamayı kısıtla"),
    (r"HKCU\SOFTWARE\Microsoft\InputPersonalization\TrainedDataStore",
     "HarvestContacts", REG_DWORD, 0, "Kişi hasadını kapat"),
    (r"HKCU\SOFTWARE\Microsoft\Personalization\Settings",
     "AcceptedPrivacyPolicy", REG_DWORD, 0, "Kişiselleştirme gizlilik ilkesünü reddet"),

    # --- Konum ---
    (r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
     "Value", REG_SZ, "Deny", "Uygulamalar için konumu reddet"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy",
     "LetAppsAccessLocation", REG_DWORD, 2, "Konum erişimini politika ile kapat"),

    # --- Feedback / bildirim ---
    (r"HKCU\SOFTWARE\Microsoft\Siuf\Rules",
     "NumberOfSIUFInPeriod", REG_DWORD, 0, "Feedback istemlerini kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection",
     "DoNotShowFeedbackNotifications", REG_DWORD, 1, "Geri bildirim bildirimlerini kapat"),

    # --- Wi-Fi Sense / eşler arası ---
    (r"HKLM\SOFTWARE\Microsoft\WcmSvc\wifinetworkmanager\config",
     "AutoConnectAllowedOEM", REG_DWORD, 0, "Wi-Fi Sense açık ağ paylaşımını kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
     "DODownloadMode", REG_DWORD, 1, "Delivery Optimization: sadece LAN"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
     "DownloadMode_Custom", REG_DWORD, 1, "DO özel mod = LAN"),

    # --- Haritalar otomatik güncelleme ---
    (r"HKLM\SYSTEM\Maps",
     "AutoUpdateEnabled", REG_DWORD, 0, "Haritalar otomatik güncellemesini kapat"),

    # --- Kilit ekranı spotlight → düz resim ---
    (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Lock Screen",
     "SlideshowEnabled", REG_DWORD, 0, "Kilit ekranı slaytını kapat"),
]

# --- Telemetri / tanılama ZAMANLANMIŞ GÖREVLERİ ---
TELEMETRY_TASKS = [
    r"\Microsoft\Windows\Application Experience\Microsoft Compatibility Appraiser",
    r"\Microsoft\Windows\Application Experience\ProgramDataUpdater",
    r"\Microsoft\Windows\Application Experience\MareBackup",
    r"\Microsoft\Windows\Application Experience\PcaPatchUpdatetask",
    r"\Microsoft\Windows\Application Experience\StartupAppTask",
    r"\Microsoft\Windows\Autochk\Proxy",
    r"\Microsoft\Windows\Customer Experience Improvement Program\Consolidator",
    r"\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip",
    r"\Microsoft\Windows\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticDataCollector",
    r"\Microsoft\Windows\Feedback\Siuf\DmClient",
    r"\Microsoft\Windows\Feedback\Siuf\DmClientOnScenarioDownload",
    r"\Microsoft\Windows\Windows Error Reporting\QueueReporting",
    r"\Microsoft\Windows\Power Efficiency Diagnostics\AnalyzeSystem",
    r"\Microsoft\Windows\Maintenance\WinSAT",
]

# --- Donanımcı telemetri görev desenleri (isim içinde aranır) ---
VENDOR_TASK_PATTERNS = {
    "nvidia": ["NvTmMon", "NvTmRep", "NvTmRep_CrashReport2", "NvTmRep_CrashReport3",
               "NvTmRepOnLogon", "NvNodeLibScan", "NvProfile"],
    "amd":    ["AMDInstallLauncher", "AMDLinkUpdate", "AMDRTCpoolJob",
               "AMDPrivacyProtection", "AMDRyzenMasterSDKTask", "ModifyLinkUpdate",
               "StartCN", "StartDVR"],
}


# ──────────────────────────────────────────────────────────────────────────────
#  UWP / BLOAT UYGULAMA LİSTESİ (Remove-AppxPackage)
# ──────────────────────────────────────────────────────────────────────────────

BLOAT_APPS = {
    # isim deseni : (açıklama, risk)
    "Microsoft.3DBuilder":                ("3D Builder", 1),
    "Microsoft.Microsoft3DViewer":        ("3D Görüntüleyici", 1),
    "Microsoft.Print3D":                  ("Print 3D", 1),
    "Microsoft.BingNews":                 ("Microsoft News (Bing)", 1),
    "Microsoft.BingWeather":              ("Hava Durumu (Bing)", 1),
    "Microsoft.BingSearch":               ("Bing Arama", 1),
    "Microsoft.GetHelp":                  ("Yardım Al", 1),
    "Microsoft.Getstarted":               ("İpuçları / Başlarken", 1),
    "Microsoft.WindowsFeedbackHub":       ("Geri Bildirim Merkezi", 1),
    "Microsoft.Messaging":                ("Mesajlaşma", 1),
    "Microsoft.MicrosoftOfficeHub":       ("Office Hub (Portal)", 1),
    "Microsoft.MicrosoftSolitaireCollection": ("Mayın Tarlası/Solitaire", 1),
    "Microsoft.MixedReality.Portal":      ("Mixed Reality Portal", 1),
    "Microsoft.Office.OneNote":           ("OneNote UWP", 2),
    "Microsoft.OneConnect":               ("Veri planları (Mobil bağlantı)", 1),
    "Microsoft.People":                   ("Kişiler", 1),
    "Microsoft.SkypeApp":                 ("Skype UWP", 2),
    "Microsoft.Todos":                    ("Microsoft To Do", 2),
    "Microsoft.Wallet":                   ("Cüzdan", 1),
    "Microsoft.WindowsAlarms":            ("Alarmlar ve Saat", 2),
    "Microsoft.WindowsMaps":              ("Haritalar", 1),
    "Microsoft.WindowsSoundRecorder":     ("Ses Kaydedici", 2),
    "Microsoft.YourPhone":                ("Phone Link (Telefon Bağlantısı)", 2),
    "Microsoft.ZuneMusic":                ("Groove Müzik / Medya Oynatıcı eski", 1),
    "Microsoft.ZuneVideo":                ("Film & TV", 1),
    "Microsoft.PowerAutomateDesktop":     ("Power Automate Desktop", 2),
    "MicrosoftTeams":                     ("Microsoft Teams (ev sürümü)", 2),
    "Microsoft.549981C3F5F10":            ("Cortana", 1),
    "Microsoft.Windows.Cortana":          ("Cortana (eski)", 1),
    "MicrosoftCorporationII.QuickAssist": ("Hızlı Yardım", 2),
    "MicrosoftCorporationII.MicrosoftFamily": ("Microsoft Aile", 1),
    "Clipchamp.Clipchamp":                ("Clipchamp video editör", 2),
    "Microsoft.OutlookForWindows":        ("Yeni Outlook", 2),
    "Microsoft.Copilot":                  ("Copilot UWP", 2),
    "king.com.*":                         ("Candy Crush (varsa)", 1),
    "DolbyLaboratories.DolbyAccess":      ("Dolby Access", 2),
}


# ──────────────────────────────────────────────────────────────────────────────
#  ARAYÜZ / EXPLORER / GÖRSELLİK TABLOSU
# ──────────────────────────────────────────────────────────────────────────────

UI_TWEAKS = [
    # (yol, ad, tip, değer, açıklama)  → hepsi risk 1-2
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "TaskbarAnimations", REG_DWORD, 0, "Görev çubuğu animasyonlarını kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "ListviewAlphaSelect", REG_DWORD, 0, "Seçim saydamlığını kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "ListviewShadow", REG_DWORD, 0, "Simge gölgesi yazısı kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "IconsOnly", REG_DWORD, 1, "Küçük resim yerine simge (hız)"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "ShowSyncProviderNotifications", REG_DWORD, 0, "Explorer içi reklamları kapat"),
]

UI_TWEAKS += [
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
     "EnableTransparency", REG_DWORD, 0, "Şeffaflık/aşırı saydamlık kapat"),
    (r"HKCU\Control Panel\Desktop\WindowMetrics",
     "MinAnimate", REG_SZ, "0", "Pencere küçültme animasyonu kapat"),
    (r"HKCU\Control Panel\Desktop",
     "DragFullWindows", REG_SZ, "0", "Sürükleme pencere izi kapat"),
    (r"HKCU\Control Panel\Desktop",
     "MenuShowDelay", REG_SZ, "0", "Menü açılış gecikmesi 0ms"),
    (r"HKCU\Control Panel\Desktop",
     "UserPreferencesMask", REG_BINARY, "90,12,03,80,10,00,00,00",
     "Kullanıcı tercih maskesi (performans profili)"),
    (r"HKCU\Control Panel\Accessibility\StickyKeys",
     "Flags", REG_SZ, "506", "Yapışkan tuşlar kancasını kapat"),
    (r"HKCU\Control Panel\Accessibility\ToggleKeys",
     "Flags", REG_SZ, "58", "Tuş kilidi sesini kapat"),
    (r"HKCU\Control Panel\Accessibility\Keyboard Response",
     "Flags", REG_SZ, "122", "Filtre tuzlarını kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "HideFileExt", REG_DWORD, 0, "Dosya uzantılarını GÖSTER"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "LaunchTo", REG_DWORD, 1, "Explorer 'Bu bilgisayar' ile açılsın"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "SystemPaneSuggestionsEnabled", REG_DWORD, 0, "Başlat öneri paneli kapat"),
]

# Win11 özel (klasik bağlam menüsü, widget'lar, sohbet, copilot…)
UI_TWEAKS_WIN11 = [
    (r"HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32",
     "(Default)", REG_SZ, "", "Win11 klasik (Win10) sağ tık menüsü"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "TaskbarAl", REG_DWORD, 0, "Görev çubuğu hizası SOL"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "TaskbarMn", REG_DWORD, 0, "Görev çubuğu Sohbet düğmesini kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "TaskbarDa", REG_DWORD, 0, "Görev çubuğu Widget düğmesini kapat"),
    (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "ShowCopilotButton", REG_DWORD, 0, "Copilot görev çubuğu düğmesini kapat"),
    (r"HKLM\SOFTWARE\Policies\Microsoft\Dsh",
     "AllowNewsAndInterests", REG_DWORD, 0, "Widget/Haberler politikası kapat"),
    (r"HKCU\Software\Policies\Microsoft\Windows\WindowsCopilot",
     "TurnOffWindowsCopilot", REG_DWORD, 1, "Windows Copilot kapat"),
]


# ══════════════════════════════════════════════════════════════════════════════
#  BÖLÜM 3 — TWEAK TANIMLARI
# ══════════════════════════════════════════════════════════════════════════════

# Xbox servislerini tier2'den ayır (oyuncu profillerinde ayrı değerlendirilsin)
SERVICES_XBOX = {k: SERVICES_TIER2.pop(k) for k in list(SERVICES_TIER2)
                 if k.lower().startswith(("xbl", "xbox"))}

# Tier-2 içinde MANUEL moduna alınması daha doğru olanlar
SERVICES_TIER2_MANUAL = {"igfxCUIService", "igccservice",
                         "AMD Crash Defender Service", "DoSvc"}


CATEGORY_META = [
    ("cpu",      "İŞLEMCİ & GÜÇ  (CPU)",                "⚡"),
    ("gpu",      "EKRAN KARTI  (GPU)",                  "🎮"),
    ("mem",      "BELLEK  (RAM)",                       "🧠"),
    ("net",      "AĞ & İNTERNET",                       "🌐"),
    ("latency",  "GECİKME & OYUN",                      "🎯"),
    ("ui",       "GÖRSEL & ARAYÜZ",                     "🖌️"),
    ("privacy",  "GİZLİLİK & TELEMETRİ",                "🔒"),
    ("services", "SERVİSLER",                           "⚙️"),
    ("bloat",    "DEBLOAT & BAKIM",                     "🧹"),
]


class Tweak:
    """
    Tek bir optimizasyon adımı.
      func(app)  → True (uygulandı) / False (başarısız)
      available  → None ya da app alan bool (örn. NVIDIA tweak'i sadece NVIDIA'da)
      interactive→ kullanıcı etkileşimi gerektirir (profiller bunları atlar)
      in_preset  → hazır profillerde yer alır mu?
    """
    __slots__ = ("id", "title", "desc", "risk", "cat", "func", "available",
                 "interactive", "in_preset")

    def __init__(self, tid, title, desc, risk, cat, func,
                 available=None, interactive=False, in_preset=True):
        self.id = tid
        self.title = title
        self.desc = desc
        self.risk = risk
        self.cat = cat
        self.func = func
        self.available = available
        self.interactive = interactive
        self.in_preset = in_preset


def apply_reg_table(app, table):
    """(yol, ad, tip, değer, açıklama) tablosunu uygular; başarılı sayısını döner."""
    ok = 0
    for path, name, rtype, value, desc in table:
        if name == "(Default)":
            if app.reg.add_default(path, str(value), rtype, desc):
                ok += 1
        elif app.reg.add(path, name, rtype, value, desc):
            ok += 1
    return ok


def restart_explorer(app):
    """Explorer'ı yeniden başlatır (görsel ayarların anında görünmesi için)."""
    if app.dry:
        app.logger.action("[DRY] Explorer yeniden başlatılacak")
        return
    run(["taskkill", "/f", "/im", "explorer.exe"])
    time.sleep(1)
    run("start explorer.exe", shell=True)
    app.logger.ok("Explorer yeniden başlatıldı.")


# ──────────────────────────────────────────────────────────────────────────────
#  CPU & GÜÇ TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _cpu_ultimate_plan(app):
    """Ultimate Performance güç planını oluşturur/etkinleştirir."""
    old = "381b4222-f694-41f0-9685-ff5bb260df2e"  # Dengeli (fallback)
    rc, out = run(["powercfg", "/getactivescheme"])
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", out or "")
    if m:
        old = m.group(1)
    if app.dry:
        app.logger.action(f"[DRY] POWER  Ultimate Performance planı oluşturulup etkin "
                          f"(mevcut: {old})")
        return True
    rc, out = run(["powercfg", "-duplicatescheme", ULTIMATE_PLAN_GUID])
    new = None
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", out or "")
    if m:
        new = m.group(1)
    if not new:  # zaten var olabilir → listeden bul
        rc2, out2 = run(["powercfg", "/list"])
        for line in (out2 or "").splitlines():
            if "Ultimate" in line:
                m2 = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", line)
                if m2:
                    new = m2.group(1)
                break
    if not new:
        app.logger.warn("Ultimate plan oluşturulamadı.")
        return False
    ok = app.run_cmd(["powercfg", "/setactive", new],
                     desc=f"Ultimate Performance planı etkin ({new})",
                     revert=[["powercfg", "/setactive", old]])
    return ok


def _cpu_core_parking(app):
    """Çekirdek park etmeyi kapatır (CPMINCORES=100)."""
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
                   desc="Çekirdek park etme KAPALI (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                            "CPMINCORES", "0"]])
    if not app.sys.is_laptop:
        ok &= app.power(["/setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
                        desc="Çekirdek park etme KAPALI (DC/pil)",
                        revert=[["powercfg", "/setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                                 "CPMINCORES", "0"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_min_state(app):
    """İşlemci minimum durum yüzdesi: masaüstünde %100 (frekans zıplamasını önler)."""
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
                   desc="CPU min durum %100 (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                            "PROCTHROTTLEMIN", "5"]])
    if not app.sys.is_laptop:
        ok &= app.power(["/setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
                        desc="CPU min durum %100 (DC)",
                        revert=[["powercfg", "/setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                                 "PROCTHROTTLEMIN", "5"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_boost_mode(app):
    """Turbo boost modunu 'agresif' yapar (anlık turbo tepkisi)."""
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PERFBOOSTMODE", "2"],
                   desc="CPU turbo boost = agresif (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                            "PERFBOOSTMODE", "1"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_power_throttle(app):
    """Windows güç kısıtlamasını (Power Throttling) kapatır."""
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
                       "PowerThrottlingOff", REG_DWORD, 1, "Arka plan güç kısma KAPALI")


def _cpu_idle_disable(app):
    """İşlemci boşta (C-state) durumlarını kapatır — SON DERECE agresif."""
    app.logger.warn("UYARI: CPU idle kapatılırsa sıcaklık ve güç tüketimi CİDDİ artar!")
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "IDLEDISABLE", "1"],
                   desc="CPU idle (C-state) KAPALI (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR",
                            "IDLEDISABLE", "0"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_usb_suspend(app):
    """USB seçici askıya almayı kapatır (çevre birimi gecikmesi/uykusu için)."""
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "2a737441-1930-4402-8d77-b2bebba308a3",
                    "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", "0"],
                   desc="USB seçici askı KAPALI (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT",
                            "2a737441-1930-4402-8d77-b2bebba308a3",
                            "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", "1"]])
    if not app.sys.is_laptop:
        ok &= app.power(["/setdcvalueindex", "SCHEME_CURRENT", "2a737441-1930-4402-8d77-b2bebba308a3",
                         "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", "0"],
                        desc="USB seçici askı KAPALI (DC)",
                        revert=[["powercfg", "/setdcvalueindex", "SCHEME_CURRENT",
                                 "2a737441-1930-4402-8d77-b2bebba308a3",
                                 "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", "1"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_aspm(app):
    """PCIe Aktif Durum Güç Yönetimi'ni (ASPM) kapatır — kararlılık/guri giderme."""
    ok = app.power(["/setacvalueindex", "SCHEME_CURRENT", "SUB_PCIEXPRESS", "ASPM", "0"],
                   desc="PCIe ASPM KAPALI (AC)",
                   revert=[["powercfg", "/setacvalueindex", "SCHEME_CURRENT",
                            "SUB_PCIEXPRESS", "ASPM", "2"]])
    if not app.sys.is_laptop:
        ok &= app.power(["/setdcvalueindex", "SCHEME_CURRENT", "SUB_PCIEXPRESS", "ASPM", "0"],
                        desc="PCIe ASPM KAPALI (DC)",
                        revert=[["powercfg", "/setdcvalueindex", "SCHEME_CURRENT",
                                 "SUB_PCIEXPRESS", "ASPM", "2"]])
    app.power(["/setactive", "SCHEME_CURRENT"], desc="Plan yeniden uygulandı", revert=None)
    return ok


def _cpu_hibernate_off(app):
    """Hazırda bekletmeyi kapatır (hiberfil.sys diskte yer kazandırır)."""
    if app.sys.is_laptop:
        app.logger.warn("Dizüstü cihazda hazırda bekletme önerilmez — yine de uygulanıyor.")
    return app.run_cmd(["powercfg", "/h", "off"],
                       desc="Hazırda bekletme KAPALI (hiberfil.sys silinir)",
                       revert=[["powercfg", "/h", "on"]])


def _cpu_fast_startup_off(app):
    """Hızlı Başlatma'yı kapatır (tam kapanma = daha kararlı sürücü reload)."""
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                       "HiberbootEnabled", REG_DWORD, 0, "Hızlı Başlatma KAPALI")


def _cpu_priority_separation(app):
    """Ön plan uygulamalarına daha kuantum verir (Win32PrioritySeparation=38/0x26)."""
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
                       "Win32PrioritySeparation", REG_DWORD, 38,
                       "Ön plan önceliği: kısa kuantum + değişken + yüksek öncelik")


CPU_TWEAKS = lambda: [
    Tweak("cpu_ultimate", "Ultimate Performance güç planı",
          "Windows'un gizli yüksek performans planını oluşturur ve etkinleştirir. "
          "Tüm güç tasarrufu kısıtlamalarını kaldırır (masaüstü için ideal).",
          1, "cpu", _cpu_ultimate_plan),
    Tweak("cpu_parking", "Çekirdek park etmeyi kapat",
          "Windows boşta CPU çekirdeklerini 'park eder'. Bu tweak park etmeyi %100'e "
          "çekerek anlık performans düşüşlerini (micro-stutter) önler.",
          1, "cpu", _cpu_core_parking),
    Tweak("cpu_min_state", "CPU minimum durum %100",
          "İşlemci asgari frekansını %100'e sabitler; frekans dalgalanmasını ve "
          "buna bağlı gecikme artışlarını ortadan kaldırır. Dizüstünde pilde "
          "uygulanmaz. Not: boşta güç tüketimi artar.",
          2, "cpu", _cpu_min_state),
    Tweak("cpu_boost", "Turbo boost = agresif",
          "İşlemcinin turbo frekanslarına en hızlı şekilde çıkmasını sağlar.",
          2, "cpu", _cpu_boost_mode),
    Tweak("cpu_throttle", "Arka plan güç kısma (throttling) kapat",
          "Windows'un arka plan uygulamalarını yavaşlatma davranışını kapatır.",
          1, "cpu", _cpu_power_throttle),
    Tweak("cpu_usb", "USB seçici askıyı kapat",
          "USB cihazları (fare/klavye) boşta askıya alınmaz → girdi gecikmesi azalır.",
          1, "cpu", _cpu_usb_suspend),
    Tweak("cpu_aspm", "PCIe ASPM kapat",
          "GPU/NVMe bağlantı hattının güç tasarrufu için hız düşürmesini engeller. "
          "Ses çıtlaması ve takılma şikâyetlerinde de yardımcıdır.",
          2, "cpu", _cpu_aspm),
    Tweak("cpu_priority", "Win32PrioritySeparation = 38",
          "Zamanlayıcıyı ön plan (oyun) uygulamaları lehine yapılandırır.",
          1, "cpu", _cpu_priority_separation),
    Tweak("cpu_fastboot", "Hızlı Başlatma'yı kapat",
          "Hızlı başlatma, sürücü durumlarını hibernate görüntüsünden geri yükler ve "
          "tuhaflıklara yol açabilir. Tam kapanmayı zorunlu kılar.",
          2, "cpu", _cpu_fast_startup_off),
    Tweak("cpu_hibernate", "Hazırda bekletmeyi kapat",
          "powercfg /h off → hiberfil.sys silinir, diskte RAM kadar yer açılır. "
          "Hazırda bekletme/Fast Startup kullanılamaz olur.",
          2, "cpu", _cpu_hibernate_off),
    Tweak("cpu_idle", "CPU idle (C-state) kapat  [!!]",
          "İşlemci hiç boşta bekleyemez → maksimum yanıt hızı ama ciddi ısınma ve "
          "günler süren fark edilir güç tüketimi. SADECE ne yaptığınızı biliyorsanız!",
          3, "cpu", _cpu_idle_disable),
]


# ──────────────────────────────────────────────────────────────────────────────
#  GPU TWEAK'LERİ  (NVIDIA / AMD / INTEL + ORTAK)
# ──────────────────────────────────────────────────────────────────────────────

def _gpu_hags(app):
    """Donanım hızlandırmalı GPU zamanlaması (HAGS)."""
    ok = app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                     "HwSchMode", REG_DWORD, 2, "HAGS (donanım GPU zamanlaması) AÇIK")
    app.logger.i("Not: HAGS, WDDM 2.7+ ve destekleyen GPU gerektirir; değişiklik "
                 "yeniden başlatma sonrası etkin olur.")
    return ok


def _gpu_msi_mode(app):
    """GPU için Message Signaled Interrupts (MSI) modunu açar."""
    base = r"HKLM\SYSTEM\CurrentControlSet\Enum\PCI"
    found = 0
    for ven in ("VEN_10DE", "VEN_1002", "VEN_8086"):
        for dev in app.reg.keys(base):
            if not dev.upper().startswith(ven):
                continue
            dev_base = base + "\\" + dev
            for inst in app.reg.keys(dev_base):
                props = (dev_base + "\\" + inst +
                         r"\Device Parameters\Interrupt Management\MessageSignaledInterruptProperties")
                short = dev.split("&")[0]
                if app.reg.add(props, "MSISupported", REG_DWORD, 1,
                               f"MSI kesme modu ({short})"):
                    found += 1
    if found == 0 and not app.dry:
        app.logger.warn("GPU için Enum\\PCI kaydı bulunamadı (sürücü kurulu mu?).")
    return True


def _nvidia_telemetry(app):
    """NVIDIA telemetri servislerini ve görevlerini kapatır."""
    ok = True
    for svc in ("NvTelemetryContainer", "NVTelemetry"):
        ok &= app.svc.configure(svc, "disabled", "NVIDIA telemetri servisi")
    found = tasks_find("NvTm")
    for t in found:
        ok &= task_disable(app, t)
    if not found:
        app.logger.dim("    (NVIDIA telemetri görevi bulunamadı — temiz ✓)")
    return ok


def _nvidia_powermizer(app):
    """Eski nesil NVIDIA kartlarda PowerMizer'ı performans moduna sabitler."""
    ok = True
    for inst in app.sys.gpu_class_instances:
        key = GPU_CLASS_KEY + "\\" + inst
        ok &= app.reg.add(key, "PowerMizerEnable", REG_DWORD, 1, "PowerMizer açık kontrol")
        ok &= app.reg.add(key, "PowerMizerLevel", REG_DWORD, 1, "PowerMizer seviye: max perf")
        ok &= app.reg.add(key, "PowerMizerLevelAC", REG_DWORD, 1, "PowerMizer AC: max perf")
        ok &= app.reg.add(key, "PerfLevelSrc", REG_DWORD, 0x3322, "Performans seviye kaynağı")
    app.logger.i("Not: Yeni nesil (GTX 10xx+) kartlarda etkisi sınırlı olabilir; "
                 "NVIDIA Panel → Power management: Prefer maximum performance önerilir.")
    return ok


def _amd_ulps(app):
    """AMD Ultra Low Power State'i kapatır (özellikle çoklu GPU dizüstülerinde)."""
    ok = True
    for inst in app.sys.gpu_class_instances:
        key = GPU_CLASS_KEY + "\\" + inst
        ok &= app.reg.add(key, "EnableULPS", REG_DWORD, 0, "ULPS kapalı")
        ok &= app.reg.add(key, "EnableUlps", REG_DWORD, 0, "ULPS kapalı (küçük harf)")
        ok &= app.reg.add(key, "EnableULPS_NA", REG_DWORD, 0, "ULPS_NA kapalı")
    app.logger.i("Not: Tek GPU'lu masaüstünde etkisi yoktur; hibrit dizüstülerde "
                 "uyanma takılmalarını çözer.")
    return ok


def _amd_tasks(app):
    """AMD arka plan/yükseltme görevlerini devre dışı bırakır."""
    ok = True
    for pattern in VENDOR_TASK_PATTERNS["amd"]:
        for t in tasks_find(pattern):
            ok &= task_disable(app, t)
    return ok


def _amd_ext_events(app):
    """AMD External Events servisini MANUEL yapar (hotkey/overlay kullanıcıları dikkat)."""
    return app.svc.configure("AMD External Events Utility", "demand",
                             "AMD External Events → manuel")


def _intel_services(app):
    """Intel grafik arka plan servislerini MANUEL yapar."""
    ok = app.svc.configure("igfxCUIService", "demand", "Intel grafik arayüz servisi")
    ok &= app.svc.configure("igfxCUIService2.0", "demand", "Intel grafik arayüz v2")
    ok &= app.svc.configure("igccservice", "demand", "Intel Command Center servisi")
    return ok


def _gpu_mpo(app):
    """MPO (Multi-Plane Overlay) kapatır — titreme/beyaz yanıp sönme düzeltmesi."""
    ok = app.reg.add(r"HKLM\SOFTWARE\Microsoft\Windows\Dwm",
                     "OverlayTestMode", REG_DWORD, 5, "MPO kapalı (OverlayTestMode=5)")
    app.logger.i("Not: MPO kapandığında bazı uygulamalarda video verimliliği azalabilir; "
                 "sorun yaşarsanız geri alın (yeniden başlatma gerekir).")
    return ok


GPU_TWEAKS = lambda app: [
    Tweak("gpu_hags", "HAGS: Donanım GPU zamanlaması",
          "GPU zamanlamasını donanıma devreder → daha düşük gecikme ve daha iyi "
          "VRR davranışı. Turing/RDNA2 ve üstü + Win10 2004+ önerilir.",
          2, "gpu", _gpu_hags,
          available=lambda a: a.sys.build >= 19041),
    Tweak("gpu_msi", "GPU için MSI kesme modu",
          "Ekran kartının kesmelerini MSI (Message Signaled Interrupt) moduna alır; "
          "hat tabanlı kesmelerde görülen gecikme/CPU yükünü azaltır. Yeniden "
          "başlatma gerekir.",
          2, "gpu", _gpu_msi_mode),
    Tweak("gpu_mpo", "MPO'yu kapat (titreme düzeltmesi)",
          "Multi-Plane Overlay'i kapatır. NVIDIA'da tam ekran yanıp sönme/titreme "
          "ve Firefox/Chrome donması gibi bilinen sorunları çözer.",
          2, "gpu", _gpu_mpo),
    Tweak("gpu_nv_telemetry", "NVIDIA telemetrisini kapat",
          "NvTelemetry servisleri + NvTm* zamanlanmış görevleri devre dışı bırakılır. "
          "Sürücü performansına dokunmaz, sadece veri toplamayı keser.",
          1, "gpu", _nvidia_telemetry,
          available=lambda a: a.sys.has_gpu("nvidia")),
    Tweak("gpu_nv_powermizer", "NVIDIA PowerMizer → maksimum performans",
          "Eski nesil kartlarda (GTX 9xx ve altı) güç tasarrufu frekans "
          "dalgalanmasını sabitler. Yeni kartlarda NVIDIA Panel ayarı önerilir.",
          2, "gpu", _nvidia_powermizer,
          available=lambda a: a.sys.has_gpu("nvidia")),
    Tweak("gpu_amd_ulps", "AMD ULPS'i kapat",
          "Ultra Low Power State kapatılır; hibrit grafikli dizüstülerde GPU geçiş "
          "takılmalarını ve düşük FPS'i düzeltir.",
          2, "gpu", _amd_ulps,
          available=lambda a: a.sys.has_gpu("amd")),
    Tweak("gpu_amd_tasks", "AMD arka plan görevlerini kapat",
          "AMDInstallLauncher, AMDLinkUpdate, StartCN/StartDVR gibi telemetri ve "
          "otomatik yükseltme görevleri devre dışı bırakılır.",
          1, "gpu", _amd_tasks,
          available=lambda a: a.sys.has_gpu("amd")),
    Tweak("gpu_amd_events", "AMD External Events → manuel",
          "AMD hotkey/overlay altyapısı. Kullanmıyorsanız kapatın. DİKKAT: Bazı "
          "serilerde çözünürlük geçişini etkiler.",
          3, "gpu", _amd_ext_events,
          available=lambda a: a.sys.has_gpu("amd")),
    Tweak("gpu_intel_services", "Intel grafik servisleri → manuel",
          "igfxCUIService / igccservice arka plan servisleri manuel moda alınır. "
          "Ctrl+Alt+F12 panel kısayolu devre dışı kalır (panel yine çalışır).",
          2, "gpu", _intel_services,
          available=lambda a: a.sys.has_gpu("intel")),
]


# ──────────────────────────────────────────────────────────────────────────────
#  BELLEK (RAM) TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _mem_no_paging_exec(app):
    """Çekirdeklerin diskte sayfalanmasını engeller (yeterli RAM varsa iyi gelir)."""
    if app.sys.ram_gb and app.sys.ram_gb < 8:
        app.logger.warn(f"RAM {app.sys.ram_gb} GB — 8 GB altında bu tweak önerilmez, yine de uygulanıyor.")
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                       "DisablePagingExecutive", REG_DWORD, 1,
                       "Çekirdek sayfalama KAPALI (tüm çekirdek RAM'de)")


def _mem_cache_tuning(app):
    ok = app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                     "LargeSystemCache", REG_DWORD, 0, "Büyük sistem önbelleği KAPALI")
    ok &= app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                      "SystemPages", REG_DWORD, 0, "Sistem sayfa tablosu otomatik")
    return ok


def _mem_clear_pagefile(app):
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                       "ClearPageFileAtShutdown", REG_DWORD, 0,
                       "Kapanışta sayfa dosyası temizlenmesin (daha hızlı kapanma)")


def _mem_prefetch_off(app):
    ok = app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
                     "EnablePrefetcher", REG_DWORD, 0, "Prefetcher KAPALI (SSD)")
    ok &= app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
                      "EnableSuperfetch", REG_DWORD, 0, "Superfetch (prefetch) KAPALI")
    app.logger.i("Not: NVMe SSD sistemlerde işe yarar; HDD sistemlerde AÇIK bırakın.")
    return ok


def _mem_compression_off(app):
    return app.ps("Disable-MMAgent -mc", "Bellek sıkıştırma KAPALI",
                  revert="Enable-MMAgent -mc")


def _mem_svchost_grouping(app):
    """Yüksek RAM'li sistemlerde servisleri daha az svchost altında toplar."""
    kb = int((app.sys.ram_gb or 8) * 1024 * 1024)
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control",
                       "SvcHostSplitThresholdInKB", REG_DWORD, kb,
                       f"svchost bölme eşiği = {app.sys.ram_gb} GB (daha az arka plan işlemi)")


MEM_TWEAKS = lambda: [
    Tweak("mem_nopage", "Çekirdek sayfalamasını kapat",
          "DisablePagingExecutive=1 → Windows çekirdeği hiç diske saybalamaz; "
          "sistem çağrılarında ufak gecikme kazancı. 8 GB+ RAM önerilir.",
          1, "mem", _mem_no_paging_exec),
    Tweak("mem_cache", "Bellek yönetimi (cache) tuning",
          "LargeSystemCache=0 ve SystemPages=0 ile oyun odaklı varsayılan yapılandırma.",
          1, "mem", _mem_cache_tuning),
    Tweak("mem_clearpage", "Kapanışta sayfa dosyası temizliği kapat",
          "Varsayılan zaten kapalıdır ama bazı 'tweak' paketleri açar; garantiye alın.",
          1, "mem", _mem_clear_pagefile),
    Tweak("mem_prefetch", "Prefetch/Superfetch kapat (SSD)",
          "SSD'de prefetch getirisi düşüktür; arka plan I/O azalır. HDD sistemde "
          "uygulamayın.",
          2, "mem", _mem_prefetch_off),
    Tweak("mem_compression", "Bellek sıkıştırmayı kapat",
          "RAM sıkıştırma CPU harcar; 16 GB+ RAM'de kapatmak mikro takılmaları "
          "azaltır. Az RAM'de ÖNERİLMEZ.",
          2, "mem", _mem_compression_off),
    Tweak("mem_svchost", "svchost birleştirme (RAM tasarrufu)",
          "Servisler tek/az svchost altında toplanır → daha az işlem, daha az RAM "
          "yükü. Servis izolasyonu azalır.",
          2, "mem", _mem_svchost_grouping),
]


# ──────────────────────────────────────────────────────────────────────────────
#  AĞ TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _net_autotuning(app):
    return app.run_cmd(["netsh", "int", "tcp", "set", "global", "autotuninglevel=normal"],
                       desc="TCP autotuning = normal (en verimli)",
                       revert=[["netsh", "int", "tcp", "set", "global", "autotuninglevel=normal"]])


def _net_nagle(app):
    """Tüm arayüzlerde Nagle algoritmasını kapatır (TcpAckFrequency/TCPNoDelay)."""
    base = r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    ok = True
    count = 0
    for guid in app.reg.keys(base):
        key = base + "\\" + guid
        ok &= app.reg.add(key, "TcpAckFrequency", REG_DWORD, 1, f"Nagle ACK sıklığı ({guid[:20]}…)")
        ok &= app.reg.add(key, "TCPDelAckTicks", REG_DWORD, 0, f"Gecikmeli ACK yok ({guid[:20]}…)")
        ok &= app.reg.add(key, "TCPNoDelay", REG_DWORD, 1, f"Nagle KAPALI ({guid[:20]}…)")
        count += 1
    if count == 0 and not app.dry:
        app.logger.warn("Ağ arayüzü kaydı bulunamadı.")
    return ok


def _net_throttling(app):
    return app.reg.add(r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                       "NetworkThrottlingIndex", REG_DWORD, 0xFFFFFFFF,
                       "Multimedya ağ kısıtlaması KAPALI (0xFFFFFFFF)")


def _net_rss(app):
    return app.run_cmd(["netsh", "int", "tcp", "set", "global", "rss=enabled"],
                       desc="RSS (alma tarafı ölçekleme) AÇIK",
                       revert=[["netsh", "int", "tcp", "set", "global", "rss=enabled"]])


def _net_rsc(app):
    return app.run_cmd(["netsh", "int", "tcp", "set", "global", "rsc=disabled"],
                       desc="RSC (segment birleştirme) KAPALI → daha düşük gecikme",
                       revert=[["netsh", "int", "tcp", "set", "global", "rsc=enabled"]])


def _net_ctcp(app):
    return app.run_cmd(["netsh", "int", "tcp", "set", "supplemental", "internet",
                        "congestionprovider=ctcp"],
                       desc="TCP tıkanıklık sağlayıcısı = CTCP (oyun/VPN dostu)",
                       revert=[["netsh", "int", "tcp", "set", "supplemental", "internet",
                                "congestionprovider=default"]])


def _net_dns_flush(app):
    ok = app.run_cmd(["ipconfig", "/flushdns"], desc="DNS önbelleği temizlendi",
                     revert=None)
    return ok


def _net_repair(app):
    """Winsock + IP yığınını sıfırlar (ağ sorunları onarımı — yeniden başlatma ister)."""
    ok = app.run_cmd(["netsh", "winsock", "reset"], desc="Winsock kataloğu sıfırlandı",
                     revert=None)
    ok &= app.run_cmd(["netsh", "int", "ip", "reset"], desc="IPv4/IPv6 yığını sıfırlandı",
                      revert=None)
    app.logger.i("Yeniden başlatma gereklidir.")
    return ok


NET_TWEAKS = lambda: [
    Tweak("net_autotuning", "TCP autotuning = normal",
          "Microsoft'un önerdiği en verimli değer; bazı 'tweak' paketlerinin bozduğu "
          "indirme hızını düzeltir.",
          1, "net", _net_autotuning),
    Tweak("net_nagle", "Nagle algoritmasını kapat",
          "TcpAckFrequency=1 + TCPNoDelay=1 → küçük paketlerin bekletilmesi engellenir; "
          "oyun/voip gecikmesi gözle görülür düşer. Tüm arayüzlere uygulanır.",
          1, "net", _net_nagle),
    Tweak("net_throttle", "Multimedya ağ kısıtlamasını kapat",
          "Windows multimedya akışı sırasında ağ paketlerini kısıtlar (10 paket/ms). "
          "0xFFFFFFFF ile kısıtlama tamamen kalkar.",
          1, "net", _net_throttling),
    Tweak("net_rss", "RSS'i aç",
          "Çok çekirdekli ağ paket işlemesi; yüksek hızlı NIC'lerde CPU dağılımını "
          "iyileştirir.",
          1, "net", _net_rss),
    Tweak("net_rsc", "RSC'yi kapat",
          "Receive Segment Coalescing küçük paketleri birleştirir → gecikme ekler. "
          "Kapatmak FPS tutarlılığına iyi gelir (hafif CPU artışı pahasına).",
          2, "net", _net_rsc),
    Tweak("net_ctcp", "Tıkanıklık denetimi = CTCP",
          "Compound TCP, uzun mesafe bağlantılarda daha iyi verim + düşük bufferbloat. "
          "Windows 11'de bazı sürümlerde komut yok sayılabilir.",
          2, "net", _net_ctcp),
    Tweak("net_dns", "DNS önbelleğini temizle",
          "Anlık bakım işlemi; değişen DNS ayarlarının hemen etkili olmasını sağlar.",
          1, "net", _net_dns_flush, in_preset=False),
    Tweak("net_repair", "Ağ yığınını onar (winsock + ip reset)",
          "İnternet kopması/DNS hatası gibi sorunları sıfırlama ile çözer. "
          "Yeniden başlatma gerektirir.",
          2, "net", _net_repair, in_preset=False),
]


# ──────────────────────────────────────────────────────────────────────────────
#  GECİKME & OYUN TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

MMCSS_TASKS_KEY = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games"

def _lat_responsiveness(app):
    return app.reg.add(r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                       "SystemResponsiveness", REG_DWORD, 10,
                       "MMCSS sistem payı %10 (varsayılan %20)")


def _lat_mmcss_games(app):
    ok = app.reg.add(MMCSS_TASKS_KEY, "GPU Priority", REG_DWORD, 8, "Oyunlar GPU önceliği 8")
    ok &= app.reg.add(MMCSS_TASKS_KEY, "Priority", REG_DWORD, 6, "Oyunlar iş parçacığı önceliği 6")
    ok &= app.reg.add(MMCSS_TASKS_KEY, "Scheduling Category", REG_SZ, "High", "Zamanlama kategorisi: High")
    ok &= app.reg.add(MMCSS_TASKS_KEY, "SFIO Priority", REG_SZ, "High", "SFIO önceliği: High")
    return ok


def _lat_dynamic_tick(app):
    return app.bcd(["/set", "disabledynamictick", "yes"],
                   "Dinamik tick KAPALI (daha kararlı zamanlayıcı)",
                   ["/deletevalue", "disabledynamictick"])


def _lat_platform_clock(app):
    """useplatformclock (HPET zorlaması) kaldırılır → TSC/invariant timer kullanılır."""
    if app.dry:
        app.logger.action("[DRY] BCD  useplatformclock kaldırılacak (HPET zorlaması)")
        return True
    rc, out = run(["bcdedit", "/deletevalue", "useplatformclock"])
    if rc == 0:
        app.journal.record({"op": "bcd", "revert": ["bcdedit /set useplatformclock yes"],
                            "desc": "HPET zorlaması kaldırıldı"})
        app.logger.action("BCD  useplatformclock kaldırıldı (HPET zorlaması)")
        return True
    app.logger.dim("    (useplatformclock zaten ayarlı değil — temiz ✓)")
    return True


def _lat_global_timer(app):
    return app.reg.add(r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
                       "GlobalTimerResolutionRequests", REG_DWORD, 1,
                       "Zamanlayıcı çözünürlüğü istekleri GLOBAL geçerli")


def _lat_game_mode(app):
    ok = app.reg.add(r"HKCU\Software\Microsoft\GameBar",
                     "AllowAutoGameMode", REG_DWORD, 1, "Otomatik Oyun Modu AÇIK")
    ok &= app.reg.add(r"HKCU\Software\Microsoft\GameBar",
                      "AutoGameModeEnabled", REG_DWORD, 1, "Oyun Modu AÇIK")
    return ok


def _lat_gamedvr(app):
    ok = app.reg.add(r"HKCU\System\GameConfigStore", "GameDVR_Enabled", REG_DWORD, 0,
                     "GameDVR KAPALI")
    ok &= app.reg.add(r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR",
                      "AppCaptureEnabled", REG_DWORD, 0, "Uygulama yakalama KAPALI")
    ok &= app.reg.add(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\GameDVR",
                      "AllowGameDVR", REG_DWORD, 0, "GameDVR politikası KAPALI")
    ok &= app.reg.add(r"HKCU\System\GameConfigStore", "GameDVR_FSEBehaviorMode", REG_DWORD, 2,
                      "Tam ekran iyileştirmeleri devre dışı bırakma davranışı")
    ok &= app.reg.add(r"HKCU\System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode",
                      REG_DWORD, 1, "Kullanıcı FSE tercihi geçerli")
    ok &= app.reg.add(r"HKCU\System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible",
                      REG_DWORD, 1, "DXGI FSE uyumluluğu")
    ok &= app.reg.add(r"HKCU\System\GameConfigStore", "GameDVR_EFSEFeatureFlags", REG_DWORD, 0,
                      "Gelişmiş FSE bayrakları KAPALI")
    return ok


def _lat_mouse_accel(app):
    ok = app.reg.add(r"HKCU\Control Panel\Mouse", "MouseSpeed", REG_SZ, "0",
                     "Fare ivmesi (hızlandırma) KAPALI")
    ok &= app.reg.add(r"HKCU\Control Panel\Mouse", "MouseThreshold1", REG_SZ, "0", "Eşik1 = 0")
    ok &= app.reg.add(r"HKCU\Control Panel\Mouse", "MouseThreshold2", REG_SZ, "0", "Eşik2 = 0")
    ok &= app.reg.add(r"HKCU\Control Panel\Mouse", "MouseSensitivity", REG_SZ, "10",
                      "Hassasiyet 10/20 (1:1 oranda ham hareket)")
    return ok


def _lat_keyboard(app):
    ok = app.reg.add(r"HKCU\Control Panel\Keyboard", "KeyboardDelay", REG_SZ, "0", "Klavye tekrar gecikmesi 0")
    ok &= app.reg.add(r"HKCU\Control Panel\Keyboard", "KeyboardSpeed", REG_SZ, "31", "Klavye tekrar hızı maks")
    return ok


LATENCY_TWEAKS = lambda: [
    Tweak("lat_resp", "SystemResponsiveness = 10",
          "MMCDATA ayrılan sistem payını %20'den %10'a indirir → oyunlara daha çok CPU.",
          1, "latency", _lat_responsiveness),
    Tweak("lat_mmcss", "MMCSS 'Games' profili güçlendir",
          "GPU Priority=8, Priority=6, Scheduling=High, SFIO=High. Oyunların "
          "multimedya zamanlayıcısında en üst sınıfı almasını sağlar.",
          1, "latency", _lat_mmcss_games),
    Tweak("lat_dyntick", "Dinamik tick kapat (bcdedit)",
          "Windows'un dinamik zamanlayıcı tick'ini kapatır; ölçümlerde daha kararlı "
          "frame-time. Yeniden başlatma gerekir.",
          2, "latency", _lat_dynamic_tick),
    Tweak("lat_hpet", "HPET zorlamasını kaldır (bcdedit)",
          "useplatformclock kaldırılır → işlemcinin invariant TSC zamanlayıcısı "
          "kullanılır (modern CPU'larda daha düşük DPC gecikmesi).",
          2, "latency", _lat_platform_clock),
    Tweak("lat_globaltimer", "Global zamanlayıcı çözünürlüğü",
          "Zamanlayıcı çözünürlüğü isteklerinin tüm süreçler için geçerli olmasını "
          "sağlar (0.5ms istekleri gerçek olur).",
          2, "latency", _lat_global_timer),
    Tweak("lat_gamemode", "Oyun Modu'nu garanti aç",
          "Windows Oyun Modu açık: DGC/yük dengeleme oyunu önceliklendirir.",
          1, "latency", _lat_game_mode),
    Tweak("lat_gamedvr", "GameDVR + arka plan kaydını kapat",
          "Xbox DVR, oyunlarda %5-10'a varan kayıba yol açan arka plan yakalamayı "
          "tamamen kapatır (FSE tercihleri de ayarlanır).",
          1, "latency", _lat_gamedvr),
    Tweak("lat_mouse", "Fare ivmesini kapat (raw input dostu)",
          "Pointer acceleration kapalı + 1:1 hassasiyet. FPS oyunlarında nişan "
          "tutarlılığını artırır.",
          1, "latency", _lat_mouse_accel),
    Tweak("lat_keyboard", "Klavye tekrarını maksimuma çek",
          "Oyun/URL yazımında en hızlı tekrar hızı.",
          1, "latency", _lat_keyboard),
]


# ──────────────────────────────────────────────────────────────────────────────
#  GÖRSEL & ARAYÜZ TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _ui_perf(app):
    ok = apply_reg_table(app, UI_TWEAKS)
    return ok > 0


def _ui_visualfx_all(app):
    ok = app.reg.add(r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                     "VisualFXSetting", REG_DWORD, 2, "Görsel efektler: EN İYİ PERFORMANS")
    app.logger.i("Not: Bu ayar ClearType dahil tüm efektleri kapatır; yazılar "
                 "hışır görünebilir. İstemezseniz geri alın.")
    return ok


def _ui_win11(app):
    ok = apply_reg_table(app, UI_TWEAKS_WIN11)
    return ok > 0


def _ui_restart_explorer(app):
    restart_explorer(app)
    return True


UI_TWEAKS_LIST = lambda app: [
    Tweak("ui_perf", "Görsel efekt kısması (dengeli)",
          "Animasyonlar, simge gölgeleri, saydamlık, menü gecikmesi vb. kapatılır; "
          "ClearType ve okunabilirlik korunur. Masaüstü animasyon yükünü ciddi azaltır.",
          1, "ui", _ui_perf),
    Tweak("ui_visualfx_all", "Görsel efektler: TAM performans",
          "Windows'un 'En iyi performans' profili (tüm efektler kapalı). Eski/zayıf "
          "GPU'larda belirgin hızlanma sağlar.",
          2, "ui", _ui_visualfx_all),
    Tweak("ui_win11", "Win11: klasik menü + görev çubuğu temizliği",
          "Klasik (Win10) sağ tık menüsü, widget/sohbet/Copilot düğmelerinin kapatılması. "
          "Uygulamadan sonra Explorer yeniden başlatılır.",
          2, "ui", _ui_win11,
          available=lambda a: a.sys.is_win11()),
    Tweak("ui_restart", "Explorer'ı yeniden başlat (şimdi uygula)",
          "Görsel/Explorer ayarlarının oturumu kapatmadan etkili olmasını sağlar.",
          1, "ui", _ui_restart_explorer, in_preset=False),
]


# ──────────────────────────────────────────────────────────────────────────────
#  GİZLİLİK TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _priv_table(app):
    ok = apply_reg_table(app, PRIVACY_TWEAKS)
    return ok > 0


def _priv_tasks(app):
    ok = True
    disabled = 0
    for task in TELEMETRY_TASKS:
        if task_disable(app, task):
            disabled += 1
        else:
            ok = False
    app.logger.i(f"{disabled} telemetri görevi işlendi.")
    return ok


PRIVACY_TWEAKS_LIST = lambda: [
    Tweak("priv_table", "Gizlilik paketi (35+ ayar)",
          "Telemetri=0, reklam kimliği, öneriler, Cortana/web arama, etkinlik "
          "geçmişi, konuşma tanıma, konum, Wi-Fi Sense, DO=P2P kapalı… tek seferde.",
          1, "privacy", _priv_table),
    Tweak("priv_tasks", "Telemetri zamanlanmış görevlerini kapat",
          "Compatibility Appraiser, CEIP Consolidator/UsbCeip, Feedback DmClient, "
          "WinSAT, DiskDiagnostic gibi 14 arka plan görevi devre dışı bırakılır.",
          1, "privacy", _priv_tasks),
]


# ──────────────────────────────────────────────────────────────────────────────
#  SERVİS TWEAK'LERİ
# ──────────────────────────────────────────────────────────────────────────────

def _svc_apply_table(app, table, mode_map=None):
    """Servis tablosunu uygular. mode_map: {ad: hedef_mod} (yoksa 'disabled')."""
    ok_all = True
    for name, (label, note) in sorted(table.items()):
        mode = (mode_map or {}).get(name, "disabled")
        ok_all &= app.svc.configure(name, mode, label)
    return ok_all


def _svc_tier1(app):
    app.logger.i("Katman 1 (güvenli) servisler devre dışı bırakılıyor…")
    return _svc_apply_table(app, SERVICES_TIER1)


def _svc_tier2(app):
    app.logger.i("Katman 2 servisleri işleniyor (devre dışı / manuel)…")
    mode_map = {name: "demand" for name in SERVICES_TIER2_MANUAL}
    return _svc_apply_table(app, SERVICES_TIER2, mode_map)


def _svc_tier3(app):
    app.logger.warn("AGRESİF mod: Windows Update manuel, arama/SysMain/yazdırma kapanır!")
    ok_all = True
    for name, (label, note, mode) in sorted(SERVICES_TIER3.items()):
        ok_all &= app.svc.configure(name, mode, label)
    return ok_all


def _svc_manual(app):
    app.logger.i("Kullanışlı ama otomatik çalışması gerekmeyen servisler → MANUEL…")
    ok_all = True
    for name, note in sorted(SERVICES_TO_MANUAL.items()):
        ok_all &= app.svc.configure(name, "demand", note)
    return ok_all


def _svc_xbox(app):
    app.logger.warn("DİKKAT: Game Pass / Xbox uygulaması ile oturum için bu servisler "
                    "gereklidir. Yalnızca hiç Xbox/Microsoft Store oyunu oynamıyorsanız kapatın.")
    return _svc_apply_table(app, SERVICES_XBOX)


def _svc_user_templates(app):
    """Kullanıcı-başına şablon servisleri şablondan devre dışı bırakır."""
    ok_all = True
    for tmpl in SERVICES_USER_TEMPLATES:
        key = rf"HKLM\SYSTEM\CurrentControlSet\Services\{tmpl}"
        ok_all &= app.reg.add(key, "Start", REG_DWORD, 4, f"Kullanıcı servisi şablonu KAPALI ({tmpl})")
    app.logger.i("Not: Özellik güncellemeleri şablonları geri açabilir; büyük sürümlerde "
                 "tekrar çalıştırmanız gerekebilir.")
    return ok_all


def _svc_report(app):
    """Bilinen tüm servislerin güncel durum tablosunu basar."""
    app.logger.step("Servis durum raporu")
    rows = []
    for group, table in (("KATMAN1", SERVICES_TIER1), ("KATMAN2", SERVICES_TIER2),
                         ("XBOX", SERVICES_XBOX), ("KATMAN3", SERVICES_TIER3),
                         ("MANUEL", {k: (k, v) for k, v in SERVICES_TO_MANUAL.items()})):
        for name, extra in sorted(table.items()):
            label = extra[0] if isinstance(extra, tuple) else str(extra)
            start = app.svc.get_start(name)
            state = app.svc.state(name) if start is not None else "-"
            start_txt = SC_START_NAMES.get(start, "?") if start is not None else "yok"
            mark = {"disabled": paint("DEVRE DIŞI", C.GREEN),
                    "demand": paint("MANUEL", C.YELLOW)}.get(start_txt, paint(start_txt.upper(), C.RED))
            rows.append(f"  [{group:6}] {name:<38} {start_txt:<8} {state:<8} {mark} — {label}")
    for row in rows:
        print(row)
    app.logger.i(f"Toplam {len(rows)} servis sorgulandı (durum sütunu: sc query).")
    return True


SERVICES_TWEAKS_LIST = lambda: [
    Tweak("svc_tier1", "Katman 1 — güvenli servis kapatma",
          "Telemetri, faks, haritalar, konum, akıllı kart, WMP ağı, uzak kayıt gibi "
          "30 adet neredeyse hiçbir kullanıcıyı etkilemeyen servis devre dışı bırakılır.",
          1, "services", _svc_tier1),
    Tweak("svc_manual", "Gereksiz otomatik servisler → MANUEL",
          "Yazdırma kuyruğu, WIA, SSDP/UPnP, Delivery Optimization gibi servisler "
          "MANUEL moda alınır (gerektiğinde kendiliğinden başlar).",
          1, "services", _svc_manual),
    Tweak("svc_tier2", "Katman 2 — geniş servis kapatma",
          "SysMain, WSearch, biyometrik, dokunmatik klavye, Intel/AMD yardımcı "
          "servisleri… Parmak izi girişi/tarayıcı kullanıyorsanız geri alın.",
          2, "services", _svc_tier2),
    Tweak("svc_xbox", "Xbox servislerini kapat",
          "XblAuthManager, XblGameSave, XboxGipSvc, XboxNetApiSvc. Game Pass "
          "kullanmıyorsanız güvenle kapatılabilir.",
          2, "services", _svc_xbox),
    Tweak("svc_templates", "Kullanıcı şablon servislerini kapat",
          "CDPUserSvc, OneSyncSvc, BcastDVR vb. kullanıcı-başına servislerin "
          "şablonları kilitlenir (yeni kullanıcılar için de kapalı olur).",
          2, "services", _svc_user_templates),
    Tweak("svc_tier3", "Katman 3 — AGRESİF",
          "Windows Update/UsoSvc/BITS → MANUEL; WSearch + SysMain + Yazdırma → DEVRE "
          "DIŞI. Güncellemeleri elle kontrol etmeniz gerekir!",
          3, "services", _svc_tier3),
    Tweak("svc_report", "Servis durum raporu",
          "Bilinen tüm servislerin anlık başlangıç tipi/çalışma durumunu tablo halinde "
          "gösterir. Hiçbir şey değiştirmez.",
          1, "services", _svc_report, in_preset=False),
]


# ──────────────────────────────────────────────────────────────────────────────
#  DEBLOAT & BAKIM
# ──────────────────────────────────────────────────────────────────────────────

def _bloat_uwp(app, risk_level):
    """Uygulanan risk seviyesindeki UWP uygulamalarını kaldırır."""
    targets = {k: v for k, v in BLOAT_APPS.items() if v[1] == risk_level}
    for pattern, (label, risk) in sorted(targets.items()):
        if app.dry:
            app.logger.action(f"[DRY] APPX kaldır: {label} ({pattern})")
            continue
        # yüklü mü? hızlı kontrol
        rc, out = run(["powershell", "-NoProfile", "-Command",
                       f"(Get-AppxPackage -Name '{pattern}' -ErrorAction SilentlyContinue).Count"], timeout=60)
        if rc == 0 and out.strip() in ("", "0"):
            app.logger.dim(f"    (atlandı: {label} — yüklü değil)")
            continue
        ps = (f"Get-AppxPackage -Name '{pattern}' -AllUsers -ErrorAction SilentlyContinue | "
              f"Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue")
        rc, out = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-Command", ps], timeout=300)
        if rc == 0:
            app.journal.record({"op": "appx", "pkg": pattern})
            app.logger.action(f"APPX kaldırıldı: {label} ({pattern})")
        else:
            app.logger.warn(f"APPX kaldırılamadı: {label}")
    return True


def _bloat_uwp_safe(app):
    return _bloat_uwp(app, 1)


def _bloat_uwp_extra(app):
    app.logger.warn("Bu grup, Mail/Takvim olabilecek ya da kullandığınız uygulamaları "
                    "(Phone Link, Alarmlar, Skype…) içerebilir. Listeyi menüde gördünüz.")
    return _bloat_uwp(app, 2)


def _bloat_onedrive(app):
    """OneDrive'ı kaldırır (dosyalar bulutta kalır, yerel kopya silinmez)."""
    if app.dry:
        app.logger.action("[DRY] OneDrive kaldırılacak")
        return True
    run(["taskkill", "/f", "/im", "OneDrive.exe"])
    for path in (os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "SysWOW64", "OneDriveSetup.exe"),
                 os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "OneDriveSetup.exe")):
        if os.path.isfile(path):
            ok = app.run_cmd([path, "/uninstall"], desc="OneDrive kaldırıldı",
                             revert=None, timeout=300)
            return ok
    ok = app.run_cmd(["winget", "uninstall", "--id", "Microsoft.OneDrive", "--silent"],
                     desc="OneDrive kaldırıldı (winget)", revert=None, timeout=600)
    return ok


def _maint_temp_clean(app):
    """Temp + DO cache + geri dönüşüm kutusu + DNS temizliği."""
    if app.dry:
        app.logger.action("[DRY] Temp/DO/Geri Dönüşüm/DNS temizliği")
        return True
    total = 0
    targets = [os.environ.get("TEMP", ""),
               r"C:\Windows\Temp",
               os.path.expanduser(r"~\AppData\Local\Microsoft\Windows\INetCache")]
    for folder in targets:
        if not folder or not os.path.isdir(folder):
            continue
        freed = 0
        for root, dirs, files in os.walk(folder, topdown=True):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    sz = os.path.getsize(fp)
                    os.remove(fp)
                    freed += sz
                except Exception:
                    pass
            for d in dirs:
                try:
                    os.rmdir(os.path.join(root, d))
                except Exception:
                    pass
        total += freed
        app.logger.action(f"TEMP temizlendi: {folder} ({freed // 1024} KB)")
    app.ps("Delete-DeliveryOptimizationCache -Force -ErrorAction SilentlyContinue",
           "Delivery Optimization önbelleği temizlendi", revert=None)
    app.ps("Clear-RecycleBin -Force -ErrorAction SilentlyContinue",
           "Geri dönüşüm kutusu boşaltıldı", revert=None)
    app.run_cmd(["ipconfig", "/flushdns"], desc="DNS önbelleği temizlendi", revert=None)
    app.logger.ok(f"Toplam yaklaşık {total // (1024 * 1024)} MB alan açıldı.")
    return True


def _maint_trim(app):
    return app.run_cmd(["defrag", "C:", "/O", "/U"],
                       desc="C: birleştirme/TRIM (medya tipine göre otomatik)",
                       revert=None, timeout=1800)


def _maint_component(app):
    app.logger.warn("Component cleanup 5-20 dakika sürebilir ve eski güncelleme "
                    "dosyalarını kalıcı siler (geri alınamaz).")
    return app.run_cmd(["Dism", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
                       desc="DISM bileşen temizliği", revert=None, timeout=1800)


def _maint_sfc(app):
    return app.run_cmd(["sfc", "/scannow"], desc="SFC sistem dosyası denetimi",
                       revert=None, timeout=1800)


def _maint_dism(app):
    return app.run_cmd(["Dism", "/Online", "/Cleanup-Image", "/RestoreHealth"],
                       desc="DISM bileşen deposu onarımı", revert=None, timeout=1800)


def _maint_restore_point(app):
    app._restore_point_done = False
    app.make_restore_point()
    return True


def _startup_manager(app):
    """Başlangıç uygulamalarını listeler ve seçilenleri kaldırır."""
    run_keys = [
        r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
        r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
        r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        r"HKLM\SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Run",
    ]
    while True:
        items = []
        for path in run_keys:
            for name, rtype, data in app.reg.values(path):
                hive = "KULLANICI" if path.startswith("HKCU") else "SİSTEM "
                items.append((len(items) + 1, hive, path, name, data))
        print()
        app.logger.step(f"BAŞLANGIÇ YÖNETİCİSİ — {len(items)} kayıt bulundu")
        for idx, hive, path, name, data in items:
            data_show = (data[:60] + "…") if len(data) > 60 else data
            print(paint(f"  {idx:>2}.", C.CYAN) + f" [{hive}] {name}  "
                  + paint(data_show, C.GREY))
        print(paint("\n  Silmek istediğiniz kaydın numarasını girin (örn. 3).", C.YELLOW))
        choice = flush_input_ok("  Numara / [b] geri > ")
        if choice.lower() in ("b", "q", ""):
            return True
        if choice.isdigit() and 1 <= int(choice) <= len(items):
            idx, hive, path, name, data = items[int(choice) - 1]
            sure = flush_input_ok(f"  '{name}' başlangıçtan kaldırılsın mı? [e/H] > ")
            if sure.lower() == "e":
                app.reg.delete(path, name, desc=f"Başlangıç: {name}")
            else:
                app.logger.i("İptal edildi.")
        else:
            app.logger.warn("Geçersiz seçim.")


BLOAT_TWEAKS_LIST = lambda: [
    Tweak("bloat_uwp_safe", "Bloatware kaldır — GÜVENLİ grup",
          "3D Builder, Bing uygulamaları, Cortana, Feedback Hub, Solitaire, Film&TV "
          "gibi 25+ gereksiz UWP uygulaması (yalnızca yüklü olanlar) kaldırılır.",
          1, "bloat", _bloat_uwp_safe),
    Tweak("bloat_uwp_extra", "Bloatware kaldır — EKSTRA grup",
          "OneNote, Skype, Phone Link, Alarmlar, To Do, Clipchamp, yeni Outlook… "
          "KULLANDIĞINIZ uygulama varsa geri alamazsınız (yeniden yüklemeniz gerekir).",
          2, "bloat", _bloat_uwp_extra),
    Tweak("bloat_onedrive", "OneDrive'ı kaldır",
          "Arka plan eşitleme CPU/disk/I-O yükünü kaldırır. Yerel dosyalarınıza "
          "dokunulmaz; OneDrive'ı isterseniz Mağaza'dan geri yükleyebilirsiniz.",
          2, "bloat", _bloat_onedrive),
    Tweak("bloat_startup", "Başlangıç uygulaması yöneticisi",
          "Kayıt defterindeki Run girdilerini listeler; seçtiklerinizi (yedekli) "
          "başlangıçtan kaldırır. Önyükleme süresini düşürür.",
          1, "bloat", _startup_manager, interactive=True, in_preset=False),
    Tweak("maint_clean", "Sistem temizliği (temp/DO/Geri Dönüşüm/DNS)",
          "Temp klasörleri, güncelleme dağıtım önbelleği, geri dönüşüm kutusu ve "
          "DNS önbelleği temizlenir — GB'larca yer açabilir.",
          1, "bloat", _maint_temp_clean, in_preset=False),
    Tweak("maint_trim", "C: birleştirme / SSD TRIM",
          "Windows'un medya tipine göre otomatik optimize etmesi (HDD=defrag, SSD=TRIM).",
          1, "bloat", _maint_trim, in_preset=False),
    Tweak("maint_sfc", "SFC /scannow (sistem dosyası onarımı)",
          "Bozuk Windows dosyalarını tespit edip onarır. 10-30 dk sürebilir.",
          1, "bloat", _maint_sfc, in_preset=False),
    Tweak("maint_dism", "DISM RestoreHealth (bileşen onarımı)",
          "Bileşen deposundaki bozulmaları onarır; SFC'nin çözemediği hatalarda kullanılır.",
          1, "bloat", _maint_dism, in_preset=False),
    Tweak("maint_component", "DISM bileşen temizliği (yer kazandırır)",
          "Eski güncelleme bileşenlerini siler → WinSxS küçülür. Geri alınamaz, "
          "güncelleme geri yükleme yeteneği azalır.",
          2, "bloat", _maint_component, in_preset=False),
    Tweak("maint_restore_point", "Sistem geri yükleme noktası oluştur",
          "Değişiklik yapmadan önce el ile güvenlik ağı oluşturur.",
          1, "bloat", _maint_restore_point, in_preset=False),
]


# ──────────────────────────────────────────────────────────────────────────────
#  TWEAKER — KATEGORİ KOLEKSİYONU
# ──────────────────────────────────────────────────────────────────────────────

class Tweaker:
    def __init__(self, app):
        self.app = app
        self.tweaks = []
        self.tweaks += CPU_TWEAKS()
        self.tweaks += GPU_TWEAKS(app)
        self.tweaks += MEM_TWEAKS()
        self.tweaks += NET_TWEAKS()
        self.tweaks += LATENCY_TWEAKS()
        self.tweaks += UI_TWEAKS_LIST(app)
        self.tweaks += PRIVACY_TWEAKS_LIST()
        self.tweaks += SERVICES_TWEAKS_LIST()
        self.tweaks += BLOAT_TWEAKS_LIST()

    def by_category(self, cat):
        return [t for t in self.tweaks if t.cat == cat]

    def by_id(self, tid):
        for t in self.tweaks:
            if t.id == tid:
                return t
        return None

    def available(self, t: Tweak) -> bool:
        return t.available is None or bool(t.available(self.app))

    def run_tweak(self, t: Tweak) -> bool:
        """Tek tweak'i güvenice çalıştırır; hataları yutar ve raporlar."""
        if not self.available(t):
            app_instance = self.app
            app_instance.logger.dim(f"    ({t.title} — bu donanımda/sistemde mevcut değil, atlandı)")
            return True
        self.app.logger.step(f"Uygulanıyor: {t.title}")
        try:
            return bool(t.func(self.app))
        except Exception as exc:
            self.app.logger.err(f"Tweak hatası [{t.id}]: {exc}")
            self.app.logger.log(traceback.format_exc())
            return False


# ──────────────────────────────────────────────────────────────────────────────
#  HAZIR PROFİLLER
# ──────────────────────────────────────────────────────────────────────────────

PRESETS = {
    "safe": {
        "label": "GÜVENLİ — yalnızca risksiz optimizasyonlar",
        "max_risk": 1,
        "cats": None,
        "excluded": ["svc_tier2", "svc_tier3", "svc_xbox", "svc_templates",
                     "bloat_uwp_safe", "bloat_uwp_extra", "bloat_onedrive",
                     "ui_visualfx_all", "cpu_min_state", "cpu_idle"],
        "desc": "Katman-1 servis kapatma + temel CPU/ağ/gizlilik/latency ayarları. "
                "Hiçbir işlev kaybı yok denecek kadar düşük risk.",
    },
    "balanced": {
        "label": "DENGELİ — önerilen genel profil",
        "max_risk": 2,
        "cats": None,
        "excluded": ["svc_tier3", "cpu_idle", "bloat_onedrive", "gpu_amd_events",
                     "bloat_uwp_extra"],
        "desc": "Ultimate plan + çekirdek park kapalı + GPU MSI/HAGS + Nagle + "
                "telemetri paketi + Katman-2 servisler (Xbox hariç). Oyun ve günlük "
                "kullanım için ideal denge.",
    },
    "gaming": {
        "label": "OYUN — düşük gecikme odaklı",
        "max_risk": 2,
        "cats": {"cpu", "gpu", "mem", "net", "latency", "services"},
        "excluded": ["svc_tier2", "svc_tier3", "svc_xbox", "cpu_hibernate",
                     "cpu_fastboot", "ui_visualfx_all", "cpu_idle"],
        "desc": "CPU güç kısıtları kaldırılır, MMCSS/GUI önceliği, HPET zorlaması "
                "kaldırılır, GameDVR kapalı, Nagle kapalı, Katman-1+manuel servisler. "
                "Xbox servisleri DOKUNULMAZ (Game Pass uyumlu).",
    },
    "aggressive": {
        "label": "AGRESİF — maksimum kırma (uzman)",
        "max_risk": 3,
        "cats": None,
        "excluded": [],
        "desc": "Her şey + Katman-3: Windows Update manuel, WSearch/SysMain kapalı, "
                "C-state kapalı, Xbox kapalı. Tam kontrol isteyenler için; işlev "
                "kayıpları olabilir.",
    },
}


# ══════════════════════════════════════════════════════════════════════════════
#  BÖLÜM 4 — MENÜ / CLI / ANA PROGRAM
# ══════════════════════════════════════════════════════════════════════════════

WIDTH = 72


def banner(app: App):
    """Başlık + algılanan donanım."""
    line = "═" * WIDTH
    print(paint("╔" + line + "╗", C.CYAN))
    title_rows = [
        f"  ⚡ {APP_NAME} v{APP_VERSION}",
        f"  Tek dosyalık Windows Optimizasyon / Tuning Paketi ({APP_YEAR})",
    ]
    for row in title_rows:
        print(paint("║", C.CYAN) + paint(row.center(WIDTH), C.BOLD) + paint("║", C.CYAN))
    print(paint("╠" + line + "╣", C.CYAN))
    for row in app.sys.summary_lines():
        print(paint("║", C.CYAN) + " " + row.ljust(WIDTH - 1)[:WIDTH - 1] + paint("║", C.CYAN))
    print(paint("╠" + line + "╣", C.CYAN))
    gpu_v = ", ".join(sorted(set(app.sys.gpu_vendors())) or ["?"])
    extra = (f"GPU satıcıları: {gpu_v}   |   CPU: {app.sys.cpu_vendor.upper()}   |   "
             f"{'Dizüstü' if app.sys.is_laptop else 'Masaüstü'}   |   "
             f"{'YÖNETİCİ ✓' if app.is_admin else paint('YÖNETİCİ DEĞİL ✗', C.RED)}")
    print(paint("║", C.CYAN) + " " + extra.ljust(WIDTH - 1)[:WIDTH - 1] + paint("║", C.CYAN))
    print(paint("╚" + line + "╝", C.CYAN))
    print(paint(f"  Yedek/geri alma klasörü : {self_dir_rel(app)}", C.GREY))
    print(paint(f"  Günlük dosyası          : pytweaker.log", C.GREY))
    if app.dry:
        print(paint("  ★ DRY-RUN MODU: hiçbir şey yazılmaz, sadece gösterilir ★", C.YELLOW))
    print()


def self_dir_rel(app: App) -> str:
    return app.backup_dir if app.backup_dir else os.path.join(".", "backups", "<otomatik>")


def hdr(title: str):
    print()
    print(paint("── " + title + " " + "─" * max(0, WIDTH - len(title) - 4), C.BLUE))


def confirm(app: App, msg: str) -> bool:
    if app.yes:
        return True
    ans = flush_input_ok(paint(f"{msg} [E/h] > ", C.YELLOW))
    return ans.lower() in ("", "e", "evet", "y", "yes")


def risk_tag(risk: int) -> str:
    return paint(f"[{RISK_NAMES[risk]:7}]", RISK_COLORS[risk])


def print_tweaks(app: App, tweaks, show_desc=True):
    for i, t in enumerate(tweaks, 1):
        avail = "*" if app_tweak_available(app, t) else paint("○", C.GREY)
        print(paint(f"  {i:>2}", C.CYAN) + f"{avail} " + risk_tag(t.risk) + " " +
              paint(t.title, C.WHITE))
        if show_desc:
            print(paint(wrap(t.desc), C.GREY))
    print(paint("     * uygulanabilir   ○ bu donanımda/sistemde yok (atlanır)", C.GREY))


def app_tweak_available(app, t) -> bool:
    try:
        return t.available is None or bool(t.available(app))
    except Exception:
        return True


def parse_selection(text: str, n: int):
    """'1,3-5' → [1,3,4,5]; 'a' → hepsi. Geçersizler ayıklanır."""
    text = text.strip().lower()
    if text in ("a", "all", "h", "hepsi"):
        return list(range(1, n + 1))
    picks = set()
    for token in text.replace(" ", "").split(","):
        if not token:
            continue
        m = re.match(r"^(\d+)-(\d+)$", token)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            for x in range(min(a, b), max(a, b) + 1):
                if 1 <= x <= n:
                    picks.add(x)
        elif token.isdigit():
            x = int(token)
            if 1 <= x <= n:
                picks.add(x)
    return sorted(picks)


def apply_batch(app: App, tw: Tweaker, tweaks, title="Seçim"):
    """Onay al → (isteğe bağlı) geri yükleme noktası → tweak'leri sırayla uygula."""
    if not tweaks:
        app.logger.i("Uygulanacak tweak seçilmedi.")
        return
    hdr(f"{title} — {len(tweaks)} adet tweak uygulanacak")
    for t in tweaks:
        print("  " + risk_tag(t.risk) + " " + t.title)
    print()
    highest = max(t.risk for t in tweaks)
    if highest >= 3:
        app.logger.warn("Seçiminizde YÜKSEK riskli tweak var — ne yaptığınızdan emin olun!")
    if not app.dry and not confirm(app, "Uygulansın mı?"):
        app.logger.i("İptal edildi.")
        return
    # güvenlik ağı
    if not app.dry and not app.no_rp:
        rp = flush_input_ok("Değişikliklerden önce Sistem Geri Yükleme Noktası oluşturulsun mu? [E/h] > ")
        if rp.lower() in ("", "e", "evet"):
            app.make_restore_point()
        else:
            app.logger.i("Geri yükleme noktası atlandı (journal yedeği yine alınıyor).")
    ok = fail = 0
    for t in tweaks:
        if tw.run_tweak(t):
            ok += 1
        else:
            fail += 1
    hdr("SONUÇ")
    app.logger.ok(f"Başarılı: {ok}   Başarısız: {fail}")
    if not app.dry and app.journal and app.journal.count:
        app.logger.i(f"Değişiklik günlüğü: {app.journal.file}")
        app.logger.i(f"Geri almak için: python {os.path.basename(sys.argv[0])} --restore")
    if ok:
        app.logger.i("Bazı ayarlar YENİDEN BAŞLATMA sonrası etkin olur (bcd/HAGS/MSI).")


def category_menu(app: App, tw: Tweaker, cat_id: str, cat_title: str):
    while True:
        hdr(cat_title)
        tweaks = tw.by_category(cat_id)
        print_tweaks(app, tweaks)
        print(paint("\n  [1-" + str(len(tweaks)) + "] seçim (örn. 2 veya 1,3-5)   "
                    "[a] hepsi   [b] geri   [q] çıkış", C.YELLOW))
        choice = flush_input_ok("pytweaker> ")
        if choice.lower() in ("b", "geri", "back", ""):
            return
        if choice.lower() == "q":
            goodbye(app)
            sys.exit(0)
        picks = parse_selection(choice, len(tweaks))
        if not picks:
            app.logger.warn("Geçersiz seçim.")
            continue
        selected = [tweaks[i - 1] for i in picks]
        apply_batch(app, tw, selected, title=cat_title.rstrip())


def preset_menu(app: App, tw: Tweaker):
    hdr("HAZIR PROFİLLER")
    names = list(PRESETS.keys())
    for i, name in enumerate(names, 1):
        p = PRESETS[name]
        print(paint(f"  {i}) ", C.CYAN) + paint(p["label"], C.WHITE) + paint(f"  (--apply {name})", C.GREY))
        print(paint(wrap(p["desc"], indent="       "), C.GREY))
    print(paint("\n  [b] geri   [q] çıkış", C.YELLOW))
    choice = flush_input_ok("profil> ")
    if choice.lower() in ("b", "", "geri"):
        return
    if choice.lower() == "q":
        goodbye(app)
        sys.exit(0)
    if choice.isdigit() and 1 <= int(choice) <= len(names):
        preset_apply(app, tw, names[int(choice) - 1])
    else:
        app.logger.warn("Geçersiz seçim.")


def preset_apply(app: App, tw: Tweaker, name: str):
    p = PRESETS[name]
    selected = []
    for t in tw.tweaks:
        if not t.in_preset or t.interactive:
            continue
        if t.risk > p["max_risk"]:
            continue
        if p["cats"] and t.cat not in p["cats"]:
            continue
        if t.id in p["excluded"]:
            continue
        if not app_tweak_available(app, t):
            continue
        selected.append(t)
    hdr(f"PROFİL: {name.upper()} — {p['label']}")
    print(paint(wrap(p["desc"]), C.GREY))
    print()
    for t in selected:
        print("  " + risk_tag(t.risk) + " " + t.title)
    print(paint(f"\n  Toplam {len(selected)} tweak.", C.YELLOW))
    apply_batch(app, tw, selected, title=f"Profil: {name}")


def show_info(app: App):
    hdr("SİSTEM BİLGİSİ")
    for row in app.sys.summary_lines():
        print("  " + row)
    print()
    app.logger.step("Ek analizler")
    rc, out = run(["powercfg", "/getactivescheme"])
    if rc == 0:
        m = re.search(r"(GUID: .+)", out)
        app.logger.i("Aktif güç planı : " + (m.group(1) if m else out.strip()))
    rc, out = run(["fsutil", "behavior", "query", "DisableDeleteNotify"])
    if rc == 0:
        state = "AÇIK (iyi)" if "0" in out else paint("KAPALI (SSD TRIM kapalı!)", C.RED)
        app.logger.i("SSD TRIM (DeleteNotify): " + state)
    rc, out = run(["wmic", "diskdrive", "get", "model,mediatype"], timeout=30)
    if rc == 0:
        for ln in out.splitlines():
            ln = ln.strip()
            if ln and not ln.lower().startswith("model"):
                app.logger.dim("  Disk: " + ln)
    app.logger.i("Uyku/hazırda durumları:  powercfg /a  ile görebilirsiniz.")
    flush_input_ok("\nDevam için Enter… ")


def restore_menu(app: App):
    hdr("YEDEKLERİ GERİ YÜKLE")
    if not app.is_admin:
        app.logger.err("Geri yükleme için yönetici hakları gerekir.")
        return
    if not os.path.isdir(BACKUP_ROOT):
        app.logger.warn("Hiç yedek yok.")
        return
    entries = []
    for name in sorted(os.listdir(BACKUP_ROOT), reverse=True):
        d = os.path.join(BACKUP_ROOT, name)
        jf = os.path.join(d, "changes.jsonl")
        regs = [f for f in os.listdir(d) if f.endswith(".reg")] if os.path.isdir(d) else []
        if os.path.isfile(jf) or regs:
            n_changes = 0
            try:
                with io.open(jf, "r", encoding="utf-8") as fh:
                    n_changes = sum(1 for ln in fh if ln.strip())
            except Exception:
                pass
            entries.append((name, d, n_changes, len(regs)))
    if not entries:
        app.logger.warn("Geri alınabilir yedek bulunamadı.")
        return
    for i, (name, d, n, r) in enumerate(entries, 1):
        print(paint(f"  {i:>2}) ", C.CYAN) + f"{name}   "
              f"({n} değişiklik, {r} reg yedeği)")
    print(paint("\n  [b] geri", C.YELLOW))
    choice = flush_input_ok("geri-al> ")
    if choice.lower() in ("b", "", "geri"):
        return
    if not (choice.isdigit() and 1 <= int(choice) <= len(entries)):
        app.logger.warn("Geçersiz seçim.")
        return
    name, d, n, r = entries[int(choice) - 1]
    app.logger.step(f"'{name}' geri yükleniyor…")
    if not confirm(app, f"{n} değişiklik geri ALINSIN MI?"):
        app.logger.i("İptal edildi.")
        return
    journal = Journal(d, app.logger)
    undone = journal.restore(app.reg, app.svc)
    app.logger.ok(f"{undone} işlem geri alındı.")
    if r:
        if confirm(app, f"{r} adet .reg dosyası da kayıt defterine geri yüklensin mi? "
                        "(aynı anahtarların TAM eski halini döndürür)"):
            for f in sorted(os.listdir(d)):
                if f.endswith(".reg"):
                    rc, out = run(["reg", "import", os.path.join(d, f)])
                    app.logger.action(("REG-IMPORT " if rc == 0 else "import başarısız: ") + f)
    app.logger.i("Bazı ayarların (güç planı/servis) oturum yenilemesi isteyebilir.")


def goodbye(app: App):
    print()
    if app.logger.actions:
        app.logger.ok(f"Bu oturumda {app.logger.actions} işlem yapıldı.")
        if app.journal and app.journal.count:
            app.logger.i("Geri almak için: python " + os.path.basename(sys.argv[0]) + " --restore")
        app.logger.i("En iyi sonuç için sistemi YENİDEN BAŞLATIN.")
    print(paint(f"\n  {APP_NAME} — iyi optimizasyonlar! 👋\n", C.CYAN))


def main_menu(app: App, tw: Tweaker):
    while True:
        print()
        print(paint("══════════ ANA MENÜ ══════════", C.CYAN))
        print(paint("  1) Sistem bilgisi (donanım algılama)", C.WHITE))
        print(paint("  2) Hazır profiller (güvenli / dengeli / oyun / agresif)", C.WHITE))
        for i, (cid, ctitle, icon) in enumerate(CATEGORY_META, 3):
            count = sum(1 for t in tw.by_category(cid) if app_tweak_available(app, t))
            print(paint(f"  {i}) {icon} {ctitle}", C.WHITE) +
                  paint(f"  ({count} tweak)", C.GREY))
        i_restore = len(CATEGORY_META) + 3
        print(paint(f"  {i_restore}) Yedekleri geri yükle (UNDO)", C.WHITE))
        print(paint("  0) Çıkış", C.WHITE))
        choice = flush_input_ok(paint("seçim> ", C.BOLD))
        if choice == "0" or choice.lower() == "q":
            goodbye(app)
            return
        if choice == "1":
            show_info(app)
        elif choice == "2":
            preset_menu(app, tw)
        elif choice.isdigit() and 3 <= int(choice) < len(CATEGORY_META) + 3:
            cid, ctitle, _icon = CATEGORY_META[int(choice) - 3]
            category_menu(app, tw, cid, ctitle)
        elif choice == str(len(CATEGORY_META) + 3):
            restore_menu(app)
        else:
            app.logger.warn("Geçersiz seçim (0-" + str(len(CATEGORY_META) + 3) + ").")


# ──────────────────────────────────────────────────────────────────────────────
#  SELFTEST  —  dry-run ile tüm tweak fonksiyonlarını çalıştırır
# ──────────────────────────────────────────────────────────────────────────────

def selftest() -> int:
    C.off()
    print(f"[SELFTEST] {APP_NAME} v{APP_VERSION} — dry-run fonksiyon turu\n")
    args = argparse.Namespace(dry_run=True, yes=True, no_colors=True,
                              no_restore_point=True)
    app = App(args)
    app.init(mock=True)
    tw = Tweaker(app)
    fails = []
    skipped = []
    for t in tw.tweaks:
        if t.interactive:
            skipped.append(t.id)
            continue
        if not app_tweak_available(app, t):
            skipped.append(t.id)
            continue
        try:
            ok = t.func(app)
            status = "OK " if ok else "SOFT-FAIL"
            if not ok:
                fails.append((t.id, "False döndü"))
        except Exception as exc:
            fails.append((t.id, repr(exc)))
            print(f"[SELFTEST][HATA] {t.id}: {exc}")
            traceback.print_exc()
    print(f"\n[SELFTEST] toplam tweak : {len(tw.tweaks)}")
    print(f"[SELFTEST] atlanan      : {len(skipped)} ({', '.join(skipped)})")
    print(f"[SELFTEST] hata         : {len(fails)}")
    for tid, why in fails:
        print(f"   ✗ {tid}: {why}")
    print("[SELFTEST] " + ("BAŞARILI ✓" if not fails else "BAŞARISIZ ✗"))
    return 0 if not fails else 1


# ──────────────────────────────────────────────────────────────────────────────
#  ANA GİRİŞ NOKTASI
# ──────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pytweaker",
        description=f"{APP_NAME} — tek dosyalık Windows optimizasyon aracı",
        epilog="Örnekler:  pytweaker.py --apply gaming   |   pytweaker.py --restore",
    )
    p.add_argument("--apply", choices=list(PRESETS.keys()), metavar="PROFİL",
                   help="hazır profil uygula: safe | balanced | gaming | aggressive")
    p.add_argument("--info", action="store_true", help="donanım/sistem raporu göster")
    p.add_argument("--list", action="store_true", help="tüm tweak'leri listele")
    p.add_argument("--restore", nargs="?", const="latest", metavar="KLASÖR",
                   help="yedekleri geri al (boşsa en son)")
    p.add_argument("--dry-run", action="store_true",
                   help="hiçbir şey yazma, sadece ne yapılacağını göster")
    p.add_argument("-y", "--yes", action="store_true", help="sormadan uygula")
    p.add_argument("--no-colors", action="store_true", help="renkli çıktıyı kapat")
    p.add_argument("--no-restore-point", action="store_true",
                   help="otomatik sistem geri yükleme noktası oluşturma")
    p.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--version", action="version",
                   version=f"{APP_NAME} {APP_VERSION}")
    return p


def do_restore(app: App, which: str):
    if which == "latest":
        if not os.path.isdir(BACKUP_ROOT):
            app.logger.err("Yedek klasörü yok.")
            return
        entries = sorted((d for d in os.listdir(BACKUP_ROOT)
                          if os.path.isfile(os.path.join(BACKUP_ROOT, d, "changes.jsonl"))),
                         reverse=True)
        if not entries:
            app.logger.err("Geri alınabilir yedek yok.")
            return
        which = os.path.join(BACKUP_ROOT, entries[0])
    if not os.path.isdir(which):
        app.logger.err(f"Klasör bulunamadı: {which}")
        return
    app.logger.step(f"Geri alınıyor: {which}")
    if not confirm(app, "Devam edilsin mi?"):
        return
    journal = Journal(which, app.logger)
    undone = journal.restore(app.reg, app.svc)
    app.logger.ok(f"{undone} işlem geri alındı.")


def main(argv=None) -> int:
    setup_console()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    if not IS_WINDOWS:
        print(paint("Bu araç yalnızca WINDOWS üzerinde çalışır.", C.RED))
        print("Linux üzerinde sadece --selftest / --dry-run / --list çalışır.")
        if not (args.info or args.list or args.dry_run):
            return 2

    app = App(args)

    if args.list:
        app.init(mock=False, make_backup=False)
        tw = Tweaker(app)
        hdr("TÜM TWEAK'LER")
        for cid, ctitle, _icon in CATEGORY_META:
            print(paint("\n■ " + ctitle, C.WHITE))
            for t in tw.by_category(cid):
                mark = "" if app_tweak_available(app, t) else paint("  (bu sistemde yok)", C.GREY)
                print("  " + risk_tag(t.risk) + " " + t.id.ljust(20) + t.title + mark)
        print(paint(f"\nToplam: {len(tw.tweaks)} tweak, {len(PRESETS)} profil", C.CYAN))
        return 0

    if args.info:
        app.init(mock=False, make_backup=False)
        banner(app)
        show_info(app)
        return 0

    # -- buradan sonra yönetici + gerçek çalışma --
    app.init(mock=False)
    tw = Tweaker(app)

    if args.restore:
        if not app.require_admin():
            return 1
        app.init(mock=False, make_backup=False)  # geri alma sırasında yeni yedek gerekmez
        do_restore(app, args.restore)
        return 0

    if args.apply:
        if not app.require_admin():
            return 1
        banner(app)
        preset_apply(app, tw, args.apply)
        return 0

    # interaktif menü
    if not app.is_admin:
        print(paint("\n╔" + "═" * WIDTH + "╗", C.RED))
        print(paint("║", C.RED) + "  ⚠ YÖNETİCİ HAKLARI GEREKLİ ⚠".center(WIDTH) + paint("║", C.RED))
        print(paint("╚" + "═" * WIDTH + "╝", C.RED))
        print(f"""
  {APP_NAME} sistem ayarlarını değiştirdiği için yönetici olarak
  çalıştırılmalıdır. Şu şekilde başlatın:

     1) CMD/Terminal'i 'Yönetici olarak çalıştır' ile açın, sonra:
          python "{os.path.abspath(sys.argv[0])}"

     2) veya PowerShell'den:
          Start-Process python -ArgumentList '{os.path.abspath(sys.argv[0])}' -Verb RunAs

  Sadece bilgi görmek için:  --info   |  Listeyi görmek için:  --list""")
        return 1

    banner(app)
    app.logger.i("Değişiklik yapmadan önce menüden 2) Hazır profiller ile başlamanız önerilir.")
    main_menu(app, tw)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n" + paint("İptal edildi.", C.YELLOW))
        sys.exit(130)

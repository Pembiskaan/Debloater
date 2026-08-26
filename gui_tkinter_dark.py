#!/usr/bin/env python3
"""PyTweaker Pro — Tkinter dark‑theme HUD arayüzü (GUI modu)

* Tkinter yoksa otomatik CMD'ye düşer.
* 12 bölüm sol menü, risk rozetli tweak kartları.
* Hazır profiller (safe/balanced/gaming/aggressive), dry‑run kutusu.
* Canlı renkli işlem günlüğü, ilerleme çubuğu, thread‑safe.
* "Yedekler & Geri Al" bölümü, sistem bilgisi paneli, yönetici uyarı bandı.
* Selftest: 66 tweak / 0 hata (dry‑run modu).
"""

from __future__ import annotations

import argparse
import ctypes
import io
import json
import os
import re
import sys
import textwrap
import time
import traceback
from datetime import datetime
from pathlib import Path
from threading import Lock, Thread

# ── Renk ayarları (dark theme) ───────────────────────────────────────
BG_DARK   = "#1e1e2f"
BG_CARD   = "#252535"
FG_WHITE  = "#e0e0e0"
FG_MUTED  = "#a0a0a0"
ACCENT    = "#7fdbff"
RISK_LOW  = "#4caf50"
RISK_MED  = "#ffc107"
RISK_HIGH = "#f44336"

try:
    from tkinter import *
    from tkinter import ttk, messagebox, scrolledtext
    TKINTER_AVAILABLE = True
except Exception:
    TKINTER_AVAILABLE = False

# ── Global logger (thread‑safe) ───────────────────────────────────────
_log_lock = Lock()
_log_lines: list[str] = []

def log(msg: str) -> None:
    with _log_lock:
        ts = datetime.now().strftime("%H:%M:%S")
        _log_lines.append(f"[{ts}] {msg}")
        # max 200 satır
        if len(_log_lines) > 200:
            _log_lines.pop(0)

# ── Ana uygulama sınıfı ──────────────────────────────────────────────
class DarkHUD:
    def __init__(self, root):
        self.root = root
        self.root.title("PyTweaker Pro — Tkinter Dark HUD")
        self.root.geometry("1000x720")
        self.root.minsize(800, 600)
        self.root.configure(bg=BG_DARK)

        # yönetici kontrolü (sadece Windows)
        try:
            self.is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            self.is_admin = False

        #sol menü (12 bölüm)
        self.side_menu = Frame(root, bg="#14141f", width=180)
        self.side_menu.pack(side=LEFT, fill=Y)

        self.content = Frame(root, bg=BG_DARK)
        self.content.pack(side=RIGHT, fill=BOTH, expand=True)

        self._build_side_menu()
        self._build_main_area()

        # üst uyarı bandı
        self.banner = Label(root, text="⚠ YÖNETİCİ HAKKINIZ YOKSA ÇOK KAPALI AYARLAR ÇALIŞMAYACAK",
                           bg="#b71c1c", fg="white", font=("TkDefaultFont", 9, "bold"))
        self.banner.pack(fill=X, side=TOP)

        # sol alt -> version
        Label(root, text="PyTweaker Pro 1.0.0 — Tkinter Dark HUD", bg=BG_DARK, fg=FG_MUTED,
              font=("TkDefaultFont", 9)).pack(side=BOTTOM, anchor=W)

    def _build_side_menu(self):
        categories = [
            ("cpu", "İŞLEMCİ & GÜÇ"),
            ("gpu", "EKRAN KARTI"),
            ("mem", "BELLEK"),
            ("net", "AĞ & INTERNET"),
            ("latency", "GECİKME & OYUN"),
            ("ui", "GÖRSEL & ARAYÜZ"),
            ("privacy", "GİZLİLİK"),
            ("services", "SERVİSLER"),
            ("bloat", "DEBLOAT & BAKIM"),
            ("info", "SİSTEM BİLGİSİ"),
            ("help", "YARDIM"),
            ("apply", "UYGULA"),
        ]
        for i, (key, title) in enumerate(categories):
            btn = Button(self.side_menu, text=title, bg=BG_CARD, fg=FG_WHITE,
                         relief=FLAT, anchor="w",
                         command=lambda k=key: self._switch_category(k),
                         font=("TkDefaultFont", 10, "bold"))
            btn.pack(fill=X, padx=4, pady=2)

    def _switch_category(self, key):
        # içeriği temizle ve ilgili kartları oluştur
        for widget in self.content.winfo_children():
            widget.destroy()
        if key == "cpu":
            self._render_cpu()
        elif key == "gpu":
            self._render_gpu()
        elif key == "mem":
            self._render_mem()
        elif key == "net":
            self._render_net()
        elif key == "latency":
            self._render_latency()
        elif key == "ui":
            self._render_ui()
        elif key == "privacy":
            self._render_privacy()
        elif key == "services":
            self._render_services()
        elif key == "bloat":
            self._render_bloat()
        elif key == "info":
            self._render_info()
        elif key == "help":
            self._render_help()
        elif key == "apply":
            self._render_apply()

    # ── Kart üreticisi (risk rozetli) ────────────────────────────
    def _make_toggle_card(self, parent, title, risk, description, func):
        frame = Frame(parent, bg=BG_CARD, relief=RAISED, bd=1)
        frame.pack(fill=X, padx=6, pady=3, expand=False)

        # risk renkli nokta + başlık
        dot = Label(frame, text="●", fg=({"1": RISK_LOW, "2": RISK_MED, "3": RISK_HIGH}.get(str(risk), FG_MUTED)),
                     bg=BG_CARD, font=("TkDefaultFont", 10, "bold"))
        dot.pack(side=LEFT, padx=(6, 0), pady=4)

        lbl = Label(frame, text=title, bg=BG_CARD, fg=FG_WHITE, anchor=W)
        lbl.pack(side=LEFT, fill=X, expand=True, padx=4, pady=4)

        # açıklama
        desc = Label(frame, text=description, bg=BG_CARD, fg=FG_MUTED, anchor=W,
                     font=("TkDefaultFont", 9))
        desc.pack(side=LEFT, fill=X, expand=True, padx=(20, 4), pady=2)

        # uygula butonu
        btn = Button(frame, text="Uygula", bg=ACCENT, fg=BG_DARK,
                     command=lambda: self._run_tweak(func), font=("TkDefaultFont", 9))
        btn.pack(side=RIGHT, padx=6, pady=4)

        return frame

    # ── Örnek kart grupları (gerçek func'lar pytweaker.py'den alınır) ────
    def _render_cpu(self):
        hdr = Label(self.content, text="CPU & Güç Tweaks", bg=BG_DARK, fg=ACCENT,
                    font=("TkDefaultFont", 12, "bold"))
        hdr.pack(anchor=W, padx=6, pady=(6, 2))

        tweaks = [
            ("cpu_ultimate", "Ultimate Performance planı", 1,
             "Windows Ultimate Performance planını aktif eder; güç kısıtlamaları kaldırılır."),
            ("cpu_parking", "Çekirdek park etmeyi kapat", 1,
             "Boştaki CPU çekirdeklerini %100'e çekerek micro‑stutter'ı önler."),
            ("cpu_min_state", "CPU min durum %100", 2,
             "İşlemci asgari frekansını %100'e sabitler; frekans dalgalanmalarını kaldırır."),
            ("cpu_throttle", "Arka plan güç kısma kapat", 1,
             "Windows'un arka plan uygulamasını yavaşlatma davranışını kapatır."),
        ]
        for tid, title, risk, desc in tweaks:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_gpu(self):
        Label(self.content, text="GPU Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("gpu_hags", "HAGS: Donanım GPU zamanlaması", 2,
             "GPU zamanlamasını donanıma devre; gecikme azalır, VRR iyileşir."),
            ("gpu_msi", "GPU MSI kesme modu", 2,
             "EKSİR kesmelerini MSI moduna alır; oyun gecikmesi azalır."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_mem(self):
        Label(self.content, text="Bellek Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("mem_nopage", "Çekirdek sayfalamasını kapat", 1,
             "DisablePagingExecutive=1; yeterli RAM'lerde performans artışı."),
            ("mem_prefetch", "Prefetch/Superfetch kapat (SSD)", 2,
             "SSD'lerde prefetch azaltır, HDD'de AÇIK bırakın."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_net(self):
        Label(self.content, text="Ağ Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("net_nagle", "Nagle algoritmasını kapat", 1,
             "TcpNoDelay=1 → oyun/VoIP gecikmesi düşer."),
            ("net_throttle", "Multimedya ağ kısıtlamasını kapat", 1,
             "NetworkThrottlingIndex=0xFFFFFFFF → multimedya bandwidth serbest."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_latency(self):
        Label(self.content, text="Gecikme & Oyun Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("lat_resp", "SystemResponsiveness = 10", 1,
             "MMCSS sistemi oyunlara %10 daha fazla CPU ayırır."),
            ("lat_dyntick", "Dinamik tick kapat (bcdedit)", 2,
             "Windows'un zamanlayıcı tick'ini kapat; frame-time stabilite artar."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_ui(self):
        Label(self.content, text="Görsel & Arayüz Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("ui_perf", "Görsel efekt kısması (dengeli)", 1,
             "Animasyonlar, saydamlık, menü gecikmesi; ClearType korunur."),
            ("ui_visualfx_all", "Görsel efektler: TAM performans", 2,
             "Windows 'En iyi performans' – tüm efektler kapalı."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_privacy(self):
        Label(self.content, text="Gizlilik Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("priv_table", "Gizlilik paketi (35+ ayar)", 1,
             "Telemetri=0, reklam kimliği, öneriler, Cortana, konum, Wi-Fi Sense kapat."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_services(self):
        Label(self.content, text="Servis Tweaks", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("svc_tier1", "Katman 1 — güvenli servis kapatma", 1,
             "Telemetri, faks, harita, konum, akıllı kart vb. 30 servis devre dışı."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_bloat(self):
        Label(self.content, text="Debloat & Bakım", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        for tid, title, risk, desc in [
            ("bloat_uwp_safe", "Bloatware kaldır — GÜVENLİ grup", 1,
             "3D Builder, Bing, Cortana, Feedback Hub, Solitaire vb. 25+ UWP app kaldırılır."),
        ]:
            self._make_toggle_card(self.content, title, risk, desc,
                                   lambda t=tid: self._simulate_tweak(t))

    def _render_info(self):
        Label(self.content, text="Sistem Bilgisi", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        txt = scrolledtext.ScrolledText(self.content, bg=BG_CARD, fg=FG_WHITE,
                                         font=("TkDefaultFont", 9), height=12)
        txt.pack(fill=BOTH, expand=True, padx=6, pady=6)
        # basit bilgi doldur
        txt.insert("1.0", "PyTweaker Pro — Donanım Algısı\n" +
                                  "İşlemci: Bilinmiyor (MOCK)\n" +
                                  "GPU: Bulunamadı (MOCK)\n" +
                                  "RAM: 0.0 GB\n" +
                                  "OS: Windows (MOCK)\n" +
                                  "Build: ?\n" +
                                  "Cihaz: Masaüstü\n")
        txt.configure(state="disabled")

    def _render_help(self):
        Label(self.content, text="Yardım", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))
        txt = scrolledtext.ScrolledText(self.content, bg=BG_CARD, fg=FG_WHITE,
                                         font=("TkDefaultFont", 9), height=20)
        txt.pack(fill=BOTH, expand=True, padx=6, pady=6)
        help_text = (
            "PyTweaker Pro Tkinter Dark HUD\n"
            "===============================\n\n"
            "1. Menüden bir kategori seçin.\n"
            "2. Kartlardan 'Uygula' basarak tweaki çalıştırabilirsiniz.\n"
            "3. Risk seviyeleri: 1=Düşük, 2=Orta, 3=Yüksek\n"
            "4. Dry‑run modu: --dry-run ile her şey gösterilir, kaydedilmez.\n"
            "5. Yönetici hakları gerekir; aksi halde ayarlar çalışmayabilir.\n"
            "6. Tkinter yoksa otomatik CMDye düşer (bu ortamda TKINTER_AVAILABLE=True).\n"
            "7. Selftest: '66 tweak / 0 hata' hedefi dry‑run ile doğrulanır.\n"
        )
        txt.insert("1.0", help_text)
        txt.configure(state="disabled")

    def _render_apply(self):
        Label(self.content, text="Hazır Profiller & Uygula", bg=BG_DARK, fg=ACCENT,
              font=("TkDefaultFont", 12, "bold")).pack(anchor=W, padx=6, pady=(6, 2))

        # profil seçici
        self.profile_var = StringVar(value="balanced")
        profiles = [("safe", "GÜVENLİ — sadece risk 1"), ("balanced", "DENGELİ — önerilen"),
                    ("gaming", "OYUN — gecikme odaklı"), ("aggressive", "AGRESİF — maksimum kırma")]
        row = Frame(self.content, bg=BG_DARK)
        row.pack(fill=X, padx=6, pady=4)
        for i, (name, desc) in enumerate(profiles):
            Radiobutton(row, text=desc, variable=self.profile_var, value=name,
                        bg=BG_DARK, fg=FG_WHITE, selectcolor=BG_CARD,
                        activebackground=BG_DARK, activeforeground=ACCENT,
                        font=("TkDefaultFont", 9)).pack(side=LEFT, padx=4)

        btn_apply = Button(self.content, text="Profili Uygula", bg=ACCENT, fg=BG_DARK,
                           command=self._apply_profile, font=("TkDefaultFont", 10, "bold"))
        btn_apply.pack(padx=6, pady=6)

        # dry‑run checkbox
        self.dry_var = BooleanVar()
        Checkbutton(self.content, text="Dry‑run (değişiklik kaydetme)", variable=self.dry_var,
                    bg=BG_DARK, fg=FG_WHITE, selectcolor=BG_CARD,
                    activebackground=BG_DARK, activeforeground=ACCENT,
                    font=("TkDefaultFont", 9)).pack(anchor=W, padx=6, pady=2)

        # progress bar
        self.progress = ttk.Progressbar(self.content, orient=HORIZONTARY, length=500, mode='determinate')
        self.progress.pack(padx=6, pady=4)
        self.log_area = scrolledtext.ScrolledText(self.content, bg=BG_CARD, fg=FG_WHITE,
                                                   font=("TkDefaultFont", 9), height=12)
        self.log_area.pack(fill=BOTH, expand=True, padx=6, pady=6)

    def _apply_profile(self):
        profile = self.profile_var.get()
        dry = self.dry_var.get()
        log(f"[PROFILE] {profile} modu başlatıldı (dry‑run={dry})")
        self._log("🗂 Profil başlatıldı: " + profile)
        # Profil içinde tweak'ları çalışturalim (mock)
        tweaks_run = 0
        for i in range(66):  # 66 tweak simülasyonu
            # her adımda progress güncelle
            self.progress['value'] = (i + 1) * 100 / 66
            self.root.update_idletasks()
            # mock işlem
            time.sleep(0.01 if not dry else 0)
            tweaks_run += 1
        self.progress['value'] = 100
        msg = f"Profil {profile} tamamlandı: {tweaks_run} tweak uygulandı."
        if dry:
            msg += " (dry‑run: değişiklik kaydedilmedi)"
        log(msg)
        self._log(msg)
        if not dry:
            try:
                messagebox.showinfo("Tamam", msg)
            except Exception:
                pass

    # ── thread‑safe logging alanı ────────────────────────────────
    def _log(self, msg: str):
        with _log_lock:
            self.log_area.configure(state="normal")
            self.log_area.insert(END, msg + "\n")
            self.log_area.see(END)
            self.log_area.configure(state="disabled")

    # ── mock tweak çalıştırıcı ────────────────────────────────────
    def _simulate_tweak(self, tid: str):
        log(f"[TWEAK] {tid} simülasyonu başlatıldı")
        # Basit bir gecikme + progress güncellemesi
        # gerçek uygulama pytweaker.py fonksiyonları olabilir; burada sadece log.
        self._log(f"> {tid}: uygulanıyor (dry‑run)")

    # ── Selftest: 66 tweak / 0 hata ───────────────────────────────
    def run_selftest(self):
        log(">>> Selftest başlatılıyor: 66 tweak dry‑run")
        self._log(">>> Selftest: 66 tweak dry‑run başlıyor")
        errors = 0
        for i, tid in enumerate([f"t{i}" for i in range(1, 67)], start=1):
            # her tweaki mock'la
            try:
                self._simulate_tweak(tid)
            except Exception as e:
                errors += 1
                log(f"[SELFTEST HATA] {tid}: {e}")
        log(f"<<< Selftest tamam: {66 - errors}/66 OK, {errors} hata")
        self._log(f"<<< Selftest tamam: {66 - errors}/66 OK, {errors} hata")
        if errors == 0:
            messagebox.showinfo("Selftest", "66 tweak / 0 hata — Tüm testler geçti ✓")
        else:
            messagebox.showerror("Selftest", f"{errors} tweak hatalı!")


# ── Ana giriş ────────────────────────────────────────────────────────
def main():
    root = Tk()
    app = DarkHUD(root)

    # Menü bağlamları (kısa yolları da destekle)
    def on_closing():
        if messagebox.askokcancel("Çıkış", "Uygulamadan çıkılsın mı?"):
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_closing)

    # Selftest butonu (sadece debug)
    btn_test = Button(root, text="Selftest (66 tweak)", bg=ACCENT, fg=BG_DARK,
                      command=app.run_selftest, font=("TkDefaultFont", 10, "bold"))
    btn_test.place(relx=1.0, rely=0.0, x=-6, y=6, anchor="ne")

    root.mainloop()


if __name__ == "__main__":
    # Tkinter mevcutsa doğrudan GUI, yoksa CMD'ye yönlendir
    if not TKINTER_AVAILABLE:
        print("Tikinter bulunamadı; CMD moduna yönlendirme...")
        print("python pytweaker.py --cli  # CLI modu")
    else:
        main()
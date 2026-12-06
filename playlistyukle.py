import json
import math
import os
import re
import shutil
import threading
import webbrowser
from tkinter import filedialog
import customtkinter as ctk
import yt_dlp

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

GITHUB_PROFILE_URL = "https://github.com/rahmanislamzada"


def get_app_base_dir():
    """PyInstaller (.exe) veya normal Python skripti üçün əsas qovluq."""
    if getattr(sys := __import__("sys"), "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


SETTINGS_FILE = os.path.join(get_app_base_dir(), "velvetwave_settings.json")


class FileeStyleMP3App(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("VelvetWave — YouTube MP3 Studio")
        self.geometry("1140x800")
        self.minsize(980, 680)

        # Varsayılan parametrlər (yadda saxlanılan ayarlar varsa yüklənir)
        self.theme_style = "Filee Soft"
        self.appearance_mode = "System"
        self.accent_hex = "#7F77DD"
        self.pastel_mode = False
        self.bitrate = "320"
        self.embed_thumb = True
        self.default_folder = ""
        self.name_template_mode = "title"  # "title" və ya "artist_title"

        self.vibrant_swatches = [
            "#7F77DD",
            "#10B981",
            "#EA580C",
            "#2563EB",
            "#DB2777",
            "#D97706",
            "#65A30D",
            "#6B7280",
        ]

        self.pastel_presets = {
            "Monochrome": "#D4D4D8",
            "Lavender": "#C4B5FD",
            "Peach": "#FDBA74",
            "Mint": "#6EE7B7",
            "Rose": "#F9A8D4",
            "Sky": "#93C5FD",
            "Amber": "#FCD34D",
            "Sage": "#A7F3D0",
        }

        self.load_settings()

        # Tətbiq vəziyyətləri
        self.folder_path = ctk.StringVar(value=self.default_folder)
        self.url_var = ctk.StringVar()
        self.custom_hex_var = ctk.StringVar(value=self.accent_hex)
        self.bitrate_var = ctk.StringVar(value=f"{self.bitrate} kbps")
        self.name_fmt_var = ctk.StringVar(
            value="Artist - Title" if self.name_template_mode == "artist_title" else "Title Only"
        )
        self.thumb_var = ctk.BooleanVar(value=self.embed_thumb)
        self.status_text = ctk.StringVar(value="Hazırdır — Qovluq seçin və link yapışdırın")
        self.speed_text = ctk.StringVar(value="0.0 MB/s  •  0%")
        self.queue_count_text = ctk.StringVar(value="Queue: 0 links")
        self.current_mode = "single"
        self.active_page = "home"
        self.recent_items = []
        self.queue_items = []

        # Animasiya və proses vəziyyətləri
        self.is_downloading = False
        self.cancel_requested = False
        self.completion_flash = 0.0
        self.anim_phase = 0.0
        self.target_progress = 0.0
        self.current_progress = 0.0
        self.spinner_idx = 0
        self.spinner_frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

        self.palette = self.compute_palette()
        self.configure(fg_color=self.palette["app_bg"])

        self.build_shell()
        self.build_home_page()
        self.build_theme_page()
        self.build_about_page()
        self.switch_page("home")
        self.apply_palette_to_widgets()
        self.check_ffmpeg_startup()
        self.animate_loop()

    # --- AYARLARIN YADDA SAXLANILMASI ---
    def load_settings(self):
        if not os.path.exists(SETTINGS_FILE):
            return
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.theme_style = data.get("theme_style", self.theme_style)
            self.appearance_mode = data.get("appearance_mode", self.appearance_mode)
            self.accent_hex = data.get("accent_hex", self.accent_hex)
            self.pastel_mode = bool(data.get("pastel_mode", self.pastel_mode))
            self.bitrate = str(data.get("bitrate", self.bitrate))
            self.embed_thumb = bool(data.get("embed_thumb", self.embed_thumb))
            self.default_folder = data.get("default_folder", self.default_folder)
            self.name_template_mode = data.get("name_template_mode", self.name_template_mode)
        except Exception:
            pass

    def save_settings(self):
        data = {
            "theme_style": self.theme_style,
            "appearance_mode": self.appearance_mode,
            "accent_hex": self.accent_hex,
            "pastel_mode": self.pastel_mode,
            "bitrate": self.bitrate,
            "embed_thumb": self.embed_thumb,
            "default_folder": self.folder_path.get().strip(),
            "name_template_mode": self.name_template_mode,
        }
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def find_ffmpeg_location(self):
        """Sistemdə və ya proqram qovluğunda ffmpeg tapır."""
        in_path = shutil.which("ffmpeg")
        if in_path:
            return os.path.dirname(in_path)
        local_exe = os.path.join(get_app_base_dir(), "ffmpeg.exe")
        if os.path.exists(local_exe):
            return get_app_base_dir()
        return None

    def check_ffmpeg_startup(self):
        loc = self.find_ffmpeg_location()
        if not loc:
            self.log(
                "[!] FFmpeg tapılmadı: MP3 çevirmə və albom üz şəkli üçün FFmpeg-i sistem PATH-ə "
                "əlavə edin və ya ffmpeg.exe faylını proqram qovluğuna qoyun."
            )
        else:
            self.log(f"[i] FFmpeg hazır vəziyyətdədir: {loc}")

    def open_github_profile(self):
        webbrowser.open(GITHUB_PROFILE_URL)

    def open_output_folder(self):
        folder = self.folder_path.get().strip()
        if folder and os.path.isdir(folder):
            os.startfile(folder)

    # --- RƏNG PALİTRAYASI ---
    @staticmethod
    def hex_to_rgb(h):
        h = h.lstrip("#")
        if len(h) != 6:
            return (127, 119, 221)
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))

    @staticmethod
    def rgb_to_hex(rgb):
        r, g, b = [max(0, min(255, int(x))) for x in rgb]
        return f"#{r:02x}{g:02x}{b:02x}"

    def blend(self, hex_a, hex_b, t):
        r1, g1, b1 = self.hex_to_rgb(hex_a)
        r2, g2, b2 = self.hex_to_rgb(hex_b)
        return self.rgb_to_hex(
            (r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)
        )

    def is_effective_dark(self):
        if self.appearance_mode == "Dark":
            return True
        if self.appearance_mode == "Light":
            return False
        return ctk.get_appearance_mode().lower() == "dark"

    def compute_palette(self):
        dark = self.is_effective_dark()
        acc = self.accent_hex
        if self.pastel_mode:
            acc = self.blend(acc, "#FFFFFF" if not dark else "#E9D5FF", 0.35)

        if dark:
            app_bg = "#141416" if self.theme_style == "Filee Soft" else "#12101A"
            sidebar_bg = "#19191D" if self.theme_style == "Filee Soft" else "#181524"
            card_bg = "#202025" if self.theme_style == "Filee Soft" else "#211C33"
            card_hover = "#27272E" if self.theme_style == "Filee Soft" else "#2A2442"
            border = "#2E2E36" if self.theme_style == "Filee Soft" else "#362E54"
            input_bg = "#151519" if self.theme_style == "Filee Soft" else "#161224"
            text_main = "#F3F4F6"
            text_muted = "#9CA3AF"
            nav_active_bg = self.blend(card_bg, acc, 0.28)
            drop_bg = self.blend(card_bg, acc, 0.14)
        else:
            app_bg = "#F7F7F8" if self.theme_style == "Filee Soft" else "#F6F3FC"
            sidebar_bg = "#FFFFFF" if self.theme_style == "Filee Soft" else "#FBF9FF"
            card_bg = "#FFFFFF" if self.theme_style == "Filee Soft" else "#FDFCFF"
            card_hover = "#F3F4F6" if self.theme_style == "Filee Soft" else "#F1EBFA"
            border = "#E5E7EB" if self.theme_style == "Filee Soft" else "#E2D9F3"
            input_bg = "#F9FAFB" if self.theme_style == "Filee Soft" else "#F5F1FC"
            text_main = "#111827"
            text_muted = "#6B7280"
            nav_active_bg = self.blend("#FFFFFF", acc, 0.20)
            drop_bg = self.blend("#FFFFFF", acc, 0.12)

        return {
            "dark": dark,
            "app_bg": app_bg,
            "sidebar_bg": sidebar_bg,
            "card_bg": card_bg,
            "card_hover": card_hover,
            "border": border,
            "input_bg": input_bg,
            "text_main": text_main,
            "text_muted": text_muted,
            "accent": acc,
            "accent_hover": self.blend(acc, "#000000" if not dark else "#FFFFFF", 0.16),
            "nav_active_bg": nav_active_bg,
            "drop_bg": drop_bg,
            "console_bg": "#0F1014" if dark else "#18181B",
            "console_fg": "#E5E7EB",
        }

    # --- ƏSAS KARKAS (SIDEBAR + SƏHİFƏ SAHƏSİ) ---
    def build_shell(self):
        self.root_grid = ctk.CTkFrame(self, fg_color="transparent")
        self.root_grid.pack(fill="both", expand=True)

        self.sidebar = ctk.CTkFrame(self.root_grid, width=230, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_box.pack(fill="x", padx=16, pady=(20, 18))

        self.logo_canvas = ctk.CTkCanvas(
            brand_box, width=36, height=36, highlightthickness=0
        )
        self.logo_canvas.pack(side="left", padx=(0, 10))

        brand_texts = ctk.CTkFrame(brand_box, fg_color="transparent")
        brand_texts.pack(side="left")

        self.brand_title_lbl = ctk.CTkLabel(
            brand_texts,
            text="VelvetWave",
            font=ctk.CTkFont(family="Segoe UI Variable Display", size=17, weight="bold"),
        )
        self.brand_title_lbl.pack(anchor="w")

        self.brand_sub_lbl = ctk.CTkLabel(
            brand_texts,
            text="MP3, fast, converted.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.brand_sub_lbl.pack(anchor="w")

        self.nav_buttons = {}
        nav_items = [
            ("home", "⌂   Home"),
            ("theme", "◐   Theme"),
            ("about", "ⓘ   About"),
        ]

        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                height=38,
                corner_radius=10,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                command=lambda k=key: self.switch_page(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = btn

        bottom_side = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottom_side.pack(side="bottom", fill="x", padx=14, pady=16)

        self.gh_side_btn = ctk.CTkButton(
            bottom_side,
            text="★  GitHub (@rahmanislamzada)",
            height=32,
            corner_radius=8,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.open_github_profile,
        )
        self.gh_side_btn.pack(fill="x", pady=(0, 8))

        self.ver_lbl = ctk.CTkLabel(
            bottom_side,
            text="Version 2.6.0  •  MIT License",
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.ver_lbl.pack(anchor="w", padx=2)

        self.content_area = ctk.CTkFrame(self.root_grid, fg_color="transparent")
        self.content_area.pack(side="right", fill="both", expand=True)

        self.pages = {
            "home": ctk.CTkScrollableFrame(self.content_area, fg_color="transparent"),
            "theme": ctk.CTkScrollableFrame(self.content_area, fg_color="transparent"),
            "about": ctk.CTkScrollableFrame(self.content_area, fg_color="transparent"),
        }
        for page in self.pages.values():
            page.pack(fill="both", expand=True, padx=28, pady=22)

    def switch_page(self, key):
        self.active_page = key
        for k, page in self.pages.items():
            if k == key:
                page.pack(fill="both", expand=True, padx=28, pady=22)
            else:
                page.pack_forget()
        self.refresh_nav_styles()

    def refresh_nav_styles(self):
        p = self.palette
        for k, btn in self.nav_buttons.items():
            if k == self.active_page:
                btn.configure(
                    fg_color=p["nav_active_bg"],
                    hover_color=p["nav_active_bg"],
                    text_color=p["accent"] if p["dark"] else p["text_main"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=p["card_hover"],
                    text_color=p["text_main"],
                )

    # --- SƏHİFƏ 1: HOME ---
    def build_home_page(self):
        page = self.pages["home"]

        top_bar = ctk.CTkFrame(page, fg_color="transparent")
        top_bar.pack(fill="x", pady=(0, 14))

        self.home_title = ctk.CTkLabel(
            top_bar,
            text="Home",
            font=ctk.CTkFont(family="Segoe UI Variable Display", size=26, weight="bold"),
        )
        self.home_title.pack(side="left")

        right_top = ctk.CTkFrame(top_bar, fg_color="transparent")
        right_top.pack(side="right")

        self.wave_canvas = ctk.CTkCanvas(
            right_top, width=68, height=28, highlightthickness=0
        )
        self.wave_canvas.pack(side="left", padx=(0, 10))

        self.live_badge = ctk.CTkLabel(
            right_top,
            text="✦ READY",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            corner_radius=10,
            padx=12,
            pady=6,
        )
        self.live_badge.pack(side="left")

        # Hero kartı
        self.hero_card = ctk.CTkFrame(page, corner_radius=16, border_width=1)
        self.hero_card.pack(fill="x", pady=(0, 14))

        self.drop_zone = ctk.CTkFrame(self.hero_card, corner_radius=14)
        self.drop_zone.pack(fill="x", padx=16, pady=(14, 12))

        self.drop_icon_lbl = ctk.CTkLabel(
            self.drop_zone, text="♫", font=ctk.CTkFont(size=24, weight="bold")
        )
        self.drop_icon_lbl.pack(pady=(10, 2))

        self.drop_main_lbl = ctk.CTkLabel(
            self.drop_zone,
            text="Paste a YouTube link or queue multiple tracks to convert to MP3",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
        )
        self.drop_main_lbl.pack()

        self.drop_sub_lbl = ctk.CTkLabel(
            self.drop_zone,
            text="Single tracks, full playlists & batch queue • Selectable bitrate • Cover art & tags",
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.drop_sub_lbl.pack(pady=(2, 10))

        controls_wrap = ctk.CTkFrame(self.hero_card, fg_color="transparent")
        controls_wrap.pack(fill="x", padx=16, pady=(0, 16))

        opts_row = ctk.CTkFrame(controls_wrap, fg_color="transparent")
        opts_row.pack(fill="x", pady=(0, 10))

        self.mode_selector = ctk.CTkSegmentedButton(
            opts_row,
            values=["Single Video / Track", "Full Playlist"],
            command=self.on_mode_change,
            height=34,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.mode_selector.set("Single Video / Track")
        self.mode_selector.pack(side="left")

        self.bitrate_menu = ctk.CTkOptionMenu(
            opts_row,
            variable=self.bitrate_var,
            values=["320 kbps", "192 kbps", "128 kbps"],
            width=112,
            height=34,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_bitrate_change,
        )
        self.bitrate_menu.pack(side="right")

        self.name_fmt_menu = ctk.CTkOptionMenu(
            opts_row,
            variable=self.name_fmt_var,
            values=["Title Only", "Artist - Title"],
            width=128,
            height=34,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.on_name_fmt_change,
        )
        self.name_fmt_menu.pack(side="right", padx=(0, 10))

        self.thumb_switch = ctk.CTkSwitch(
            opts_row,
            text="Cover art & tags",
            variable=self.thumb_var,
            command=self.on_thumb_toggle,
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.thumb_switch.pack(side="right", padx=(0, 14))

        url_row = ctk.CTkFrame(controls_wrap, fg_color="transparent")
        url_row.pack(fill="x")

        self.url_entry = ctk.CTkEntry(
            url_row,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?v=...",
            height=42,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.paste_btn = ctk.CTkButton(
            url_row,
            text="Paste",
            width=70,
            height=42,
            corner_radius=10,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.paste_from_clipboard,
        )
        self.paste_btn.pack(side="left", padx=(0, 8))

        self.add_queue_btn = ctk.CTkButton(
            url_row,
            text="+ Queue",
            width=84,
            height=42,
            corner_radius=10,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.add_to_queue,
        )
        self.add_queue_btn.pack(side="left", padx=(0, 8))

        self.download_btn = ctk.CTkButton(
            url_row,
            text="Convert MP3",
            width=132,
            height=42,
            corner_radius=10,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.start_download_thread,
        )
        self.download_btn.pack(side="left", padx=(0, 8))

        self.cancel_btn = ctk.CTkButton(
            url_row,
            text="Stop",
            width=68,
            height=42,
            corner_radius=10,
            state="disabled",
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.request_cancel,
        )
        self.cancel_btn.pack(side="right")

        # Növbə (Batch Queue) göstəricisi - yalnız link əlavə olunanda və ya qısa sətrdə görünür
        self.queue_bar = ctk.CTkFrame(controls_wrap, fg_color="transparent")
        self.queue_bar.pack(fill="x", pady=(8, 0))

        self.queue_lbl = ctk.CTkLabel(
            self.queue_bar,
            textvariable=self.queue_count_text,
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
        )
        self.queue_lbl.pack(side="left")

        self.clear_queue_btn = ctk.CTkButton(
            self.queue_bar,
            text="Clear Queue",
            width=86,
            height=24,
            corner_radius=7,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.clear_queue,
        )
        self.clear_queue_btn.pack(side="right")

        # Qovluq kartı + Open Folder düyməsi
        self.folder_card = ctk.CTkFrame(page, corner_radius=14, border_width=1)
        self.folder_card.pack(fill="x", pady=(0, 14))

        folder_row = ctk.CTkFrame(self.folder_card, fg_color="transparent")
        folder_row.pack(fill="x", padx=16, pady=12)

        self.folder_entry = ctk.CTkEntry(
            folder_row,
            textvariable=self.folder_path,
            placeholder_text="Select destination folder...",
            height=38,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.folder_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.browse_btn = ctk.CTkButton(
            folder_row,
            text="Browse",
            width=96,
            height=38,
            corner_radius=10,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.browse_folder,
        )
        self.browse_btn.pack(side="left", padx=(0, 8))

        self.open_dir_btn = ctk.CTkButton(
            folder_row,
            text="Open Folder",
            width=112,
            height=38,
            corner_radius=10,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.open_output_folder,
        )
        self.open_dir_btn.pack(side="right")

        # Progress kartı
        self.prog_card = ctk.CTkFrame(page, corner_radius=14, border_width=1)
        self.prog_card.pack(fill="x", pady=(0, 14))

        p_top = ctk.CTkFrame(self.prog_card, fg_color="transparent")
        p_top.pack(fill="x", padx=16, pady=(12, 6))

        self.status_label = ctk.CTkLabel(
            p_top,
            textvariable=self.status_text,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.status_label.pack(side="left")

        self.speed_label = ctk.CTkLabel(
            p_top,
            textvariable=self.speed_text,
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
        )
        self.speed_label.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            self.prog_card, height=12, corner_radius=6
        )
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=16, pady=(0, 14))

        # Aşağı iki blok: Activity log + Recent conversions
        bottom_split = ctk.CTkFrame(page, fg_color="transparent")
        bottom_split.pack(fill="both", expand=True)

        self.log_card = ctk.CTkFrame(bottom_split, corner_radius=14, border_width=1)
        self.log_card.pack(side="left", fill="both", expand=True, padx=(0, 7))

        l_top = ctk.CTkFrame(self.log_card, fg_color="transparent")
        l_top.pack(fill="x", padx=14, pady=(10, 6))

        self.log_title_lbl = ctk.CTkLabel(
            l_top,
            text="Activity log",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.log_title_lbl.pack(side="left")

        self.clear_log_btn = ctk.CTkButton(
            l_top,
            text="Clear",
            width=60,
            height=26,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.clear_log,
        )
        self.clear_log_btn.pack(side="right")

        self.log_box = ctk.CTkTextbox(
            self.log_card,
            height=135,
            corner_radius=10,
            font=ctk.CTkFont(family="Consolas", size=11),
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.recent_card = ctk.CTkFrame(
            bottom_split, width=300, corner_radius=14, border_width=1
        )
        self.recent_card.pack(side="right", fill="both", padx=(7, 0))
        self.recent_card.pack_propagate(False)

        r_top = ctk.CTkFrame(self.recent_card, fg_color="transparent")
        r_top.pack(fill="x", padx=14, pady=(10, 6))

        self.recent_title_lbl = ctk.CTkLabel(
            r_top,
            text="Recent conversions",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.recent_title_lbl.pack(side="left")

        self.clear_recent_btn = ctk.CTkButton(
            r_top,
            text="Clear",
            width=60,
            height=26,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.clear_recent,
        )
        self.clear_recent_btn.pack(side="right")

        self.recent_list_frame = ctk.CTkScrollableFrame(
            self.recent_card, fg_color="transparent", height=130
        )
        self.recent_list_frame.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        self.recent_empty_lbl = ctk.CTkLabel(
            self.recent_list_frame,
            text="Converted MP3 files will appear here.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.recent_empty_lbl.pack(pady=24)

    # --- SƏHİFƏ 2: THEME ---
    def build_theme_page(self):
        page = self.pages["theme"]

        self.theme_page_title = ctk.CTkLabel(
            page,
            text="Theme",
            font=ctk.CTkFont(family="Segoe UI Variable Display", size=26, weight="bold"),
        )
        self.theme_page_title.pack(anchor="w", pady=(0, 16))

        grid = ctk.CTkFrame(page, fg_color="transparent")
        grid.pack(fill="both", expand=True)

        left_col = ctk.CTkFrame(grid, fg_color="transparent")
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 14))

        right_col = ctk.CTkFrame(grid, width=290, fg_color="transparent")
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)

        self.style_card = ctk.CTkFrame(left_col, corner_radius=14, border_width=1)
        self.style_card.pack(fill="x", pady=(0, 14))

        self.style_lbl = ctk.CTkLabel(
            self.style_card,
            text="Theme style",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.style_lbl.pack(anchor="w", padx=16, pady=(12, 8))

        style_row = ctk.CTkFrame(self.style_card, fg_color="transparent")
        style_row.pack(fill="x", padx=16, pady=(0, 14))

        self.style_soft_btn = ctk.CTkButton(
            style_row,
            text="Filee Soft\nClean & balanced surfaces",
            height=54,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.set_theme_style("Filee Soft"),
        )
        self.style_soft_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.style_m3_btn = ctk.CTkButton(
            style_row,
            text="Material You\nTonal & vibrant surfaces",
            height=54,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.set_theme_style("Material You"),
        )
        self.style_m3_btn.pack(side="right", fill="x", expand=True, padx=(8, 0))

        self.app_card = ctk.CTkFrame(left_col, corner_radius=14, border_width=1)
        self.app_card.pack(fill="x", pady=(0, 14))

        self.app_lbl = ctk.CTkLabel(
            self.app_card,
            text="Appearance",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.app_lbl.pack(anchor="w", padx=16, pady=(12, 6))

        self.app_menu = ctk.CTkOptionMenu(
            self.app_card,
            values=["System", "Dark", "Light"],
            height=36,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=self.set_appearance,
        )
        self.app_menu.set(self.appearance_mode)
        self.app_menu.pack(anchor="w", padx=16, pady=(0, 14))

        self.accent_card = ctk.CTkFrame(left_col, corner_radius=14, border_width=1)
        self.accent_card.pack(fill="x")

        self.acc_title_lbl = ctk.CTkLabel(
            self.accent_card,
            text="Accent colour",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.acc_title_lbl.pack(anchor="w", padx=16, pady=(12, 6))

        self.vib_lbl = ctk.CTkLabel(
            self.accent_card,
            text="Vibrant swatches",
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.vib_lbl.pack(anchor="w", padx=16)

        swatch_row = ctk.CTkFrame(self.accent_card, fg_color="transparent")
        swatch_row.pack(anchor="w", padx=16, pady=(6, 12))

        for col in self.vibrant_swatches:
            b = ctk.CTkButton(
                swatch_row,
                text="",
                width=28,
                height=28,
                corner_radius=14,
                fg_color=col,
                hover_color=col,
                command=lambda c=col: self.set_accent_color(c, pastel=False),
            )
            b.pack(side="left", padx=(0, 8))

        custom_row = ctk.CTkFrame(self.accent_card, fg_color="transparent")
        custom_row.pack(fill="x", padx=16, pady=(0, 12))

        self.cust_lbl = ctk.CTkLabel(
            custom_row, text="Custom HEX", font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.cust_lbl.pack(side="left", padx=(0, 8))

        self.hex_swatch_box = ctk.CTkFrame(
            custom_row, width=26, height=26, corner_radius=7, fg_color=self.accent_hex
        )
        self.hex_swatch_box.pack(side="left", padx=(0, 8))

        self.hex_entry = ctk.CTkEntry(
            custom_row,
            textvariable=self.custom_hex_var,
            width=115,
            height=32,
            corner_radius=8,
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.hex_entry.pack(side="left", padx=(0, 8))

        self.apply_hex_btn = ctk.CTkButton(
            custom_row,
            text="Apply",
            width=72,
            height=32,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.apply_custom_hex,
        )
        self.apply_hex_btn.pack(side="left")

        self.past_lbl = ctk.CTkLabel(
            self.accent_card,
            text="Pastel presets",
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.past_lbl.pack(anchor="w", padx=16)

        pastel_grid = ctk.CTkFrame(self.accent_card, fg_color="transparent")
        pastel_grid.pack(anchor="w", padx=16, pady=(6, 16))

        for idx, (pname, pcol) in enumerate(self.pastel_presets.items()):
            r = idx // 4
            c = idx % 4
            chip = ctk.CTkButton(
                pastel_grid,
                text=f"● {pname}",
                width=82,
                height=28,
                corner_radius=14,
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                command=lambda col=pcol: self.set_accent_color(col, pastel=True),
            )
            chip.grid(row=r, column=c, padx=(0, 6), pady=3)

        self.preview_card = ctk.CTkFrame(right_col, corner_radius=14, border_width=1)
        self.preview_card.pack(fill="both", expand=True)

        self.prev_title_lbl = ctk.CTkLabel(
            self.preview_card,
            text="Preview",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        )
        self.prev_title_lbl.pack(anchor="w", padx=16, pady=(12, 8))

        self.preview_canvas = ctk.CTkCanvas(
            self.preview_card, width=230, height=230, highlightthickness=0
        )
        self.preview_canvas.pack(padx=16, pady=6)

        self.prev_sample_btn = ctk.CTkButton(
            self.preview_card,
            text="Sample Action",
            height=34,
            corner_radius=10,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.switch_page("home"),
        )
        self.prev_sample_btn.pack(padx=16, pady=(12, 16))

    # --- SƏHİFƏ 3: ABOUT ---
    def build_about_page(self):
        page = self.pages["about"]
        self.about_muted_labels = []
        self.about_main_labels = []
        self.about_accent_labels = []

        self.about_title_lbl = ctk.CTkLabel(
            page,
            text="About",
            font=ctk.CTkFont(family="Segoe UI Variable Display", size=26, weight="bold"),
        )
        self.about_title_lbl.pack(anchor="w", pady=(0, 16))

        self.about_hero_card = ctk.CTkFrame(page, corner_radius=14, border_width=1)
        self.about_hero_card.pack(fill="x", pady=(0, 14))

        hero_inner = ctk.CTkFrame(self.about_hero_card, fg_color="transparent")
        hero_inner.pack(fill="x", padx=20, pady=18)

        self.about_app_lbl = ctk.CTkLabel(
            hero_inner,
            text="VelvetWave MP3 Studio",
            font=ctk.CTkFont(family="Segoe UI", size=21, weight="bold"),
        )
        self.about_app_lbl.pack(anchor="w")

        self.about_ver_lbl = ctk.CTkLabel(
            hero_inner,
            text="Version 2.6.0  •  Licensed under the MIT License  •  Created by Rahman Islamzada",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.about_ver_lbl.pack(anchor="w", pady=(4, 10))

        self.about_desc_lbl = ctk.CTkLabel(
            hero_inner,
            text=(
                "VelvetWave MP3 Studio is a fast, modern desktop utility designed for extracting high-quality "
                "MP3 audio from single YouTube tracks, batch queues, and full playlists without modal pop-up "
                "interruptions. It includes selectable MP3 bitrates, custom file naming, optional cover art and "
                "metadata embedding, persistent user settings, a live audio waveform indicator, recent conversions "
                "tracking, and Filee-inspired customizable themes."
            ),
            font=ctk.CTkFont(family="Segoe UI", size=12),
            wraplength=700,
            justify="left",
        )
        self.about_desc_lbl.pack(anchor="w", pady=(0, 14))

        btn_row = ctk.CTkFrame(hero_inner, fg_color="transparent")
        btn_row.pack(anchor="w")

        self.about_gh_btn = ctk.CTkButton(
            btn_row,
            text="Open GitHub (@rahmanislamzada)",
            height=34,
            corner_radius=9,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.open_github_profile,
        )
        self.about_gh_btn.pack(side="left", padx=(0, 10))

        self.about_home_btn = ctk.CTkButton(
            btn_row,
            text="Go to Downloader",
            height=34,
            corner_radius=9,
            cursor="hand2",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.switch_page("home"),
        )
        self.about_home_btn.pack(side="left")

        mid_row = ctk.CTkFrame(page, fg_color="transparent")
        mid_row.pack(fill="x", pady=(0, 14))

        self.about_feat_card = ctk.CTkFrame(mid_row, corner_radius=14, border_width=1)
        self.about_feat_card.pack(side="left", fill="both", expand=True, padx=(0, 7))

        f_title = ctk.CTkLabel(
            self.about_feat_card,
            text="Key Capabilities",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
        )
        f_title.pack(anchor="w", padx=18, pady=(14, 8))
        self.about_main_labels.append(f_title)

        features = [
            "Single track, playlist & batch queue MP3 conversion",
            "Selectable bitrate (128 / 192 / 320 kbps) & file templates",
            "Optional cover art & metadata tags + Stop button",
            "Persistent settings saved in velvetwave_settings.json",
            "Live waveform, recent conversions & custom themes",
        ]
        for item in features:
            lbl = ctk.CTkLabel(
                self.about_feat_card,
                text=f"✦  {item}",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                justify="left",
            )
            lbl.pack(anchor="w", padx=18, pady=2)
            self.about_muted_labels.append(lbl)

        ctk.CTkLabel(self.about_feat_card, text="").pack(pady=4)

        self.about_lic_card = ctk.CTkFrame(mid_row, corner_radius=14, border_width=1)
        self.about_lic_card.pack(side="right", fill="both", expand=True, padx=(7, 0))

        l_title = ctk.CTkLabel(
            self.about_lic_card,
            text="MIT License Notice",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
        )
        l_title.pack(anchor="w", padx=18, pady=(14, 8))
        self.about_main_labels.append(l_title)

        lic_text = (
            "Permission is hereby granted, free of charge, to any person obtaining a copy "
            "of this software and associated documentation files, to deal in the Software "
            "without restriction, including without limitation the rights to use, copy, modify, "
            "merge, publish, distribute, sublicense, and/or sell copies of the Software, subject "
            "to the inclusion of the copyright and permission notice."
        )
        lic_lbl = ctk.CTkLabel(
            self.about_lic_card,
            text=lic_text,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            wraplength=320,
            justify="left",
        )
        lic_lbl.pack(anchor="w", padx=18, pady=(0, 14))
        self.about_muted_labels.append(lic_lbl)

        self.about_deps_card = ctk.CTkFrame(page, corner_radius=14, border_width=1)
        self.about_deps_card.pack(fill="x")

        self.deps_title_lbl = ctk.CTkLabel(
            self.about_deps_card,
            text="Core Components & Third-Party Stack",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
        )
        self.deps_title_lbl.pack(anchor="w", padx=18, pady=(14, 8))

        deps = [
            ("Python 3 & tkinter", "Core runtime and native folder selection dialog"),
            ("CustomTkinter", "Rounded widgets, adaptive light/dark surfaces & theme controls"),
            ("yt-dlp", "Media extraction engine for single videos, queues & playlists"),
            ("FFmpeg", "MP3 transcoding, metadata & cover art embedding backend"),
        ]
        for name, desc in deps:
            row = ctk.CTkFrame(self.about_deps_card, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=3)

            n_lbl = ctk.CTkLabel(
                row,
                text=f"•  {name}",
                width=185,
                anchor="w",
                font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            )
            n_lbl.pack(side="left")
            self.about_accent_labels.append(n_lbl)

            d_lbl = ctk.CTkLabel(
                row, text=desc, anchor="w", font=ctk.CTkFont(family="Segoe UI", size=12)
            )
            d_lbl.pack(side="left", fill="x", expand=True)
            self.about_muted_labels.append(d_lbl)

        ctk.CTkLabel(self.about_deps_card, text="").pack(pady=4)

    # --- TEMA VƏ RƏNG TƏTBİQİ ---
    def set_theme_style(self, style_name):
        self.theme_style = style_name
        self.rebuild_palette_and_ui()
        self.save_settings()

    def set_appearance(self, mode_str):
        self.appearance_mode = mode_str
        ctk.set_appearance_mode(mode_str)
        self.rebuild_palette_and_ui()
        self.save_settings()

    def set_accent_color(self, hex_color, pastel=False):
        self.accent_hex = hex_color
        self.pastel_mode = pastel
        self.custom_hex_var.set(hex_color.upper())
        self.rebuild_palette_and_ui()
        self.save_settings()

    def apply_custom_hex(self):
        raw = self.custom_hex_var.get().strip()
        if not raw.startswith("#"):
            raw = "#" + raw
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", raw):
            self.set_accent_color(raw.upper(), pastel=False)

    def rebuild_palette_and_ui(self):
        self.palette = self.compute_palette()
        self.configure(fg_color=self.palette["app_bg"])
        self.apply_palette_to_widgets()
        self.render_recent_items()

    def apply_palette_to_widgets(self):
        p = self.palette
        self.sidebar.configure(fg_color=p["sidebar_bg"])
        self.logo_canvas.configure(bg=p["sidebar_bg"])
        self.brand_title_lbl.configure(text_color=p["text_main"])
        self.brand_sub_lbl.configure(text_color=p["text_muted"])
        self.ver_lbl.configure(text_color=p["text_muted"])

        self.gh_side_btn.configure(
            fg_color=p["card_bg"], hover_color=p["card_hover"], text_color=p["text_main"]
        )
        self.refresh_nav_styles()

        # Home
        self.home_title.configure(text_color=p["text_main"])
        self.wave_canvas.configure(bg=p["app_bg"])
        for card in (
            self.hero_card,
            self.folder_card,
            self.prog_card,
            self.log_card,
            self.recent_card,
        ):
            card.configure(fg_color=p["card_bg"], border_color=p["border"])

        self.drop_zone.configure(fg_color=p["drop_bg"])
        self.drop_icon_lbl.configure(text_color=p["accent"])
        self.drop_main_lbl.configure(text_color=p["text_main"])
        self.drop_sub_lbl.configure(text_color=p["text_muted"])

        self.mode_selector.configure(
            fg_color=p["input_bg"],
            selected_color=p["accent"],
            selected_hover_color=p["accent_hover"],
            unselected_color=p["input_bg"],
            unselected_hover_color=p["card_hover"],
            text_color=p["text_main"],
        )
        for opt_menu in (self.bitrate_menu, self.name_fmt_menu):
            opt_menu.configure(
                fg_color=p["input_bg"],
                button_color=p["card_hover"],
                button_hover_color=p["nav_active_bg"],
                text_color=p["text_main"],
            )
        self.thumb_switch.configure(
            progress_color=p["accent"], text_color=p["text_main"]
        )

        for entry in (self.url_entry, self.folder_entry, self.hex_entry):
            entry.configure(
                fg_color=p["input_bg"],
                border_color=p["border"],
                text_color=p["text_main"],
            )

        self.download_btn.configure(
            fg_color=p["accent"], hover_color=p["accent_hover"], text_color="#FFFFFF"
        )
        for sec_btn in (
            self.paste_btn,
            self.add_queue_btn,
            self.browse_btn,
            self.open_dir_btn,
            self.clear_queue_btn,
        ):
            sec_btn.configure(
                fg_color=p["card_hover"],
                hover_color=p["nav_active_bg"],
                text_color=p["text_main"],
            )
        self.cancel_btn.configure(
            fg_color="#3F1D2E" if p["dark"] else "#FEE2E2",
            hover_color="#5C243F" if p["dark"] else "#FECACA",
            text_color="#FDA4AF" if p["dark"] else "#B91C1C",
        )

        self.queue_lbl.configure(text_color=p["accent"])
        self.status_label.configure(text_color=p["text_main"])
        self.speed_label.configure(text_color=p["accent"])
        self.progress_bar.configure(fg_color=p["input_bg"], progress_color=p["accent"])

        self.log_title_lbl.configure(text_color=p["text_main"])
        self.recent_title_lbl.configure(text_color=p["text_main"])
        self.recent_empty_lbl.configure(text_color=p["text_muted"])
        for c_btn in (self.clear_log_btn, self.clear_recent_btn):
            c_btn.configure(
                fg_color=p["card_hover"],
                hover_color=p["nav_active_bg"],
                text_color=p["text_main"],
            )
        self.log_box.configure(fg_color=p["console_bg"], text_color=p["console_fg"])

        # Theme
        self.theme_page_title.configure(text_color=p["text_main"])
        for tcard in (self.style_card, self.app_card, self.accent_card, self.preview_card):
            tcard.configure(fg_color=p["card_bg"], border_color=p["border"])

        for lbl in (self.style_lbl, self.app_lbl, self.acc_title_lbl, self.prev_title_lbl):
            lbl.configure(text_color=p["text_main"])
        for slbl in (self.vib_lbl, self.cust_lbl, self.past_lbl):
            slbl.configure(text_color=p["text_muted"])

        soft_active = self.theme_style == "Filee Soft"
        self.style_soft_btn.configure(
            fg_color=p["nav_active_bg"] if soft_active else p["input_bg"],
            hover_color=p["card_hover"],
            text_color=p["accent"] if soft_active else p["text_main"],
            border_width=2 if soft_active else 1,
            border_color=p["accent"] if soft_active else p["border"],
        )
        self.style_m3_btn.configure(
            fg_color=p["nav_active_bg"] if not soft_active else p["input_bg"],
            hover_color=p["card_hover"],
            text_color=p["accent"] if not soft_active else p["text_main"],
            border_width=2 if not soft_active else 1,
            border_color=p["accent"] if not soft_active else p["border"],
        )

        self.app_menu.configure(
            fg_color=p["input_bg"],
            button_color=p["card_hover"],
            button_hover_color=p["nav_active_bg"],
            text_color=p["text_main"],
        )
        self.hex_swatch_box.configure(fg_color=p["accent"])
        self.apply_hex_btn.configure(
            fg_color=p["accent"], hover_color=p["accent_hover"], text_color="#FFFFFF"
        )
        self.prev_sample_btn.configure(
            fg_color=p["accent"], hover_color=p["accent_hover"], text_color="#FFFFFF"
        )
        self.preview_canvas.configure(bg=p["card_bg"])

        # About
        self.about_title_lbl.configure(text_color=p["text_main"])
        for acard in (
            self.about_hero_card,
            self.about_feat_card,
            self.about_lic_card,
            self.about_deps_card,
        ):
            acard.configure(fg_color=p["card_bg"], border_color=p["border"])

        self.about_app_lbl.configure(text_color=p["text_main"])
        self.about_ver_lbl.configure(text_color=p["accent"])
        self.about_desc_lbl.configure(text_color=p["text_muted"])
        self.deps_title_lbl.configure(text_color=p["text_main"])

        self.about_gh_btn.configure(
            fg_color=p["accent"], hover_color=p["accent_hover"], text_color="#FFFFFF"
        )
        self.about_home_btn.configure(
            fg_color=p["card_hover"],
            hover_color=p["nav_active_bg"],
            text_color=p["text_main"],
        )

        for m_lbl in self.about_main_labels:
            m_lbl.configure(text_color=p["text_main"])
        for mut_lbl in self.about_muted_labels:
            mut_lbl.configure(text_color=p["text_muted"])
        for acc_lbl in self.about_accent_labels:
            acc_lbl.configure(text_color=p["accent"])

    # --- CANLI ANİMAsİYALAR ---
    def animate_loop(self):
        p = self.palette
        speed = 0.16 if self.is_downloading else 0.05
        self.anim_phase = (self.anim_phase + speed) % (2 * math.pi)
        pulse = (math.sin(self.anim_phase) + 1.0) / 2.0

        # 1. Sol loqo nəbzi
        self.logo_canvas.delete("all")
        r = 9 + pulse * 4
        self.logo_canvas.create_oval(
            18 - r - 3, 18 - r - 3, 18 + r + 3, 18 + r + 3,
            fill=self.blend(p["sidebar_bg"], p["accent"], 0.35), outline=""
        )
        self.logo_canvas.create_oval(
            18 - r, 18 - r, 18 + r, 18 + r, fill=p["accent"], outline=""
        )

        # 2. Canlı səs dalğası barları
        self.wave_canvas.delete("all")
        bar_count = 7
        for i in range(bar_count):
            if self.is_downloading:
                amp = 0.35 + 0.65 * abs(math.sin(self.anim_phase * 1.4 + i * 0.75))
            else:
                amp = 0.25 + 0.15 * math.sin(self.anim_phase + i)
            h = max(4, int(amp * 22))
            x0 = 4 + i * 9
            y0 = 14 - h // 2
            y1 = 14 + h // 2
            col = p["accent"] if (self.is_downloading or i % 2 == 0) else p["text_muted"]
            self.wave_canvas.create_rectangle(x0, y0, x0 + 5, y1, fill=col, outline="")

        # 3. Progress bar rəvan sürüşməsi + tamamlama parıltısı
        diff = self.target_progress - self.current_progress
        if abs(diff) > 0.002:
            self.current_progress += diff * 0.22
        else:
            self.current_progress = self.target_progress
        self.progress_bar.set(max(0.0, min(1.0, self.current_progress)))

        if self.completion_flash > 0.01:
            self.completion_flash *= 0.90
            flash_col = self.blend(p["accent"], "#FFFFFF", self.completion_flash * 0.6)
            self.progress_bar.configure(progress_color=flash_col)
        else:
            self.progress_bar.configure(progress_color=p["accent"])

        # 4. Badge animasiyası
        if self.is_downloading:
            self.spinner_idx = (self.spinner_idx + 1) % len(self.spinner_frames)
            sp = self.spinner_frames[self.spinner_idx]
            self.live_badge.configure(
                text=f"{sp} CONVERTING",
                fg_color=p["nav_active_bg"],
                text_color=p["accent"],
            )
        else:
            self.live_badge.configure(
                text="✦ READY",
                fg_color=p["input_bg"],
                text_color=p["accent"],
            )

        if self.active_page == "theme":
            self.draw_preview_canvas(pulse)

        self.after(40, self.animate_loop)

    def draw_preview_canvas(self, pulse):
        p = self.palette
        c = self.preview_canvas
        c.delete("all")

        grad_col = self.blend(p["card_bg"], p["accent"], 0.25 + pulse * 0.12)
        c.create_rectangle(10, 10, 220, 220, fill=grad_col, outline=p["border"], width=1)

        cx, cy = 115, 115
        outer_r = 66 + pulse * 3
        inner_r = 28
        labels = ["MP3", f"{self.bitrate}K", "QUEUE", "FAST"]
        for i, txt in enumerate(labels):
            start_deg = i * 90 + (self.anim_phase * 18)
            seg_col = p["accent"] if i % 2 == 0 else self.blend(p["accent"], p["card_bg"], 0.35)
            c.create_arc(
                cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r,
                start=start_deg, extent=84, fill=seg_col, outline=grad_col, width=2
            )
            ang = math.radians(start_deg + 42)
            tx = cx + math.cos(ang) * 48
            ty = cy - math.sin(ang) * 48
            c.create_text(tx, ty, text=txt, fill="#FFFFFF", font=("Segoe UI", 8, "bold"))

        c.create_oval(
            cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
            fill=p["card_bg"], outline=p["accent"], width=2
        )
        c.create_text(cx, cy, text="LIVE", fill=p["text_main"], font=("Segoe UI", 9, "bold"))

    # --- QUEUE & RECENT CONVERSIONS ---
    def update_queue_label(self):
        self.queue_count_text.set(f"Queue: {len(self.queue_items)} links")

    def add_to_queue(self):
        raw = self.url_var.get().strip()
        if not raw:
            return
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        for u in lines:
            mode = "playlist" if "list=" in u else self.current_mode
            self.queue_items.append({"url": u, "mode": mode})
        self.url_var.set("")
        self.update_queue_label()
        self.log(f"[+] Added {len(lines)} link(s) to queue. Total: {len(self.queue_items)}")

    def clear_queue(self):
        self.queue_items.clear()
        self.update_queue_label()

    def add_recent_file(self, filepath):
        if not filepath or not os.path.exists(filepath):
            return
        name = os.path.basename(filepath)
        size_mb = os.path.getsize(filepath) / (1024 * 1024)
        self.recent_items.insert(0, {"name": name, "size": f"{size_mb:.1f} MB"})
        self.recent_items = self.recent_items[:15]
        self.after(0, self.render_recent_items)

    def clear_recent(self):
        self.recent_items.clear()
        self.render_recent_items()

    def render_recent_items(self):
        p = self.palette
        for child in self.recent_list_frame.winfo_children():
            child.destroy()

        if not self.recent_items:
            empty = ctk.CTkLabel(
                self.recent_list_frame,
                text="Converted MP3 files will appear here.",
                text_color=p["text_muted"],
                font=ctk.CTkFont(family="Segoe UI", size=11),
            )
            empty.pack(pady=24)
            return

        for item in self.recent_items:
            row = ctk.CTkFrame(
                self.recent_list_frame,
                fg_color=p["input_bg"],
                corner_radius=8,
            )
            row.pack(fill="x", pady=3)

            n_lbl = ctk.CTkLabel(
                row,
                text=f"♪  {item['name'][:27]}",
                text_color=p["text_main"],
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            )
            n_lbl.pack(side="left", padx=(8, 4), pady=6)

            s_lbl = ctk.CTkLabel(
                row,
                text=item["size"],
                text_color=p["accent"],
                font=ctk.CTkFont(family="Consolas", size=10),
            )
            s_lbl.pack(side="right", padx=(4, 8), pady=6)

    # --- YÜKLƏMƏ VƏ İDARƏETMƏ ---
    def on_mode_change(self, value):
        if "Single" in value:
            self.current_mode = "single"
            self.url_entry.configure(placeholder_text="https://www.youtube.com/watch?v=...")
        else:
            self.current_mode = "playlist"
            self.url_entry.configure(placeholder_text="https://www.youtube.com/playlist?list=...")

    def on_bitrate_change(self, choice):
        self.bitrate = choice.split()[0]
        self.save_settings()

    def on_name_fmt_change(self, choice):
        self.name_template_mode = "artist_title" if "Artist" in choice else "title"
        self.save_settings()

    def on_thumb_toggle(self):
        self.embed_thumb = bool(self.thumb_var.get())
        self.save_settings()

    def paste_from_clipboard(self):
        try:
            clip = self.clipboard_get().strip()
        except Exception:
            clip = ""
        if clip:
            self.url_var.set(clip)
            if "list=" in clip:
                self.current_mode = "playlist"
                self.mode_selector.set("Full Playlist")
            else:
                self.current_mode = "single"
                self.mode_selector.set("Single Video / Track")

    def browse_folder(self):
        selected = filedialog.askdirectory()
        if selected:
            self.folder_path.set(selected)
            self.status_text.set("Folder selected — Ready to download")
            self.status_label.configure(text_color=self.palette["text_main"])
            self.save_settings()

    def clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def log(self, message):
        self.after(0, self._append_log, message)

    def _append_log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    @staticmethod
    def clean_ansi(text):
        return re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])").sub("", text)

    def request_cancel(self):
        if self.is_downloading:
            self.cancel_requested = True
            self.log("[!] Stop requested — finishing current step...")
            self.after(0, lambda: self.status_text.set("Stopping download..."))

    def progress_hook(self, d):
        if self.cancel_requested:
            raise yt_dlp.utils.DownloadError("Cancelled by user.")

        if d["status"] == "downloading":
            percent_str = self.clean_ansi(d.get("_percent_str", "0%")).strip()
            speed_str = self.clean_ansi(d.get("_speed_str", "0 KB/s")).strip()
            filename = os.path.basename(d.get("filename", ""))
            try:
                val = float(percent_str.replace("%", "")) / 100.0
            except ValueError:
                val = 0.0
            self.target_progress = val
            self.after(0, lambda: self.status_text.set(f"Downloading: {filename[:38]}"))
            self.after(0, lambda: self.speed_text.set(f"{speed_str}  •  {percent_str}"))
        elif d["status"] == "finished":
            filename = os.path.basename(d["filename"])
            self.target_progress = 1.0
            self.after(0, lambda: self.status_text.set("Encoding MP3..."))
            self.log(f"[✓] Downloaded & converting to MP3: {filename}")

    def postprocessor_hook(self, d):
        if d.get("status") == "finished" and d.get("postprocessor") == "MoveFiles":
            filepath = d.get("info_dict", {}).get("filepath") or d.get("__files_to_move", {})
            if isinstance(filepath, str) and filepath.lower().endswith(".mp3"):
                self.add_recent_file(filepath)

    def start_download_thread(self):
        folder = self.folder_path.get().strip()
        direct_url = self.url_var.get().strip()

        if not folder:
            self.browse_folder()
            folder = self.folder_path.get().strip()
            if not folder:
                self.status_text.set("⚠ Please select a destination folder")
                self.status_label.configure(text_color="#FBBF24")
                return

        jobs = list(self.queue_items)
        if direct_url:
            for line in direct_url.splitlines():
                u = line.strip()
                if u:
                    m = "playlist" if "list=" in u else self.current_mode
                    jobs.append({"url": u, "mode": m})

        if not jobs:
            self.status_text.set("⚠ Please paste a YouTube link or add to queue")
            self.status_label.configure(text_color="#FBBF24")
            self.url_entry.focus()
            return

        self.queue_items.clear()
        self.update_queue_label()
        self.save_settings()

        self.is_downloading = True
        self.cancel_requested = False
        self.target_progress = 0.0
        self.current_progress = 0.0
        self.status_label.configure(text_color=self.palette["text_main"])
        self.download_btn.configure(state="disabled", text="Working...")
        self.cancel_btn.configure(state="normal")
        self.clear_log()

        threading.Thread(
            target=self.download_jobs,
            args=(jobs, folder),
            daemon=True,
        ).start()

    def build_output_template(self, folder, is_playlist):
        base_name = (
            "%(artist,uploader)s - %(title)s.%(ext)s"
            if self.name_template_mode == "artist_title"
            else "%(title)s.%(ext)s"
        )
        if is_playlist:
            return os.path.join(folder, f"%(playlist_index)s - {base_name}")
        return os.path.join(folder, base_name)

    def download_jobs(self, jobs, folder):
        if not os.path.exists(folder):
            os.makedirs(folder)

        ffmpeg_dir = self.find_ffmpeg_location()
        postprocessors = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": self.bitrate,
            }
        ]
        if self.embed_thumb:
            postprocessors.append({"key": "EmbedThumbnail"})
            postprocessors.append({"key": "FFmpegMetadata"})

        try:
            for idx, job in enumerate(jobs, start=1):
                if self.cancel_requested:
                    break

                url = job["url"]
                is_playlist = job["mode"] == "playlist"
                out_template = self.build_output_template(folder, is_playlist)

                self.log(f"▶ [{idx}/{len(jobs)}] Processing ({job['mode']}): {url}\n")

                ydl_opts = {
                    "format": "bestaudio/best",
                    "outtmpl": out_template,
                    "yesplaylist": is_playlist,
                    "noplaylist": not is_playlist,
                    "ignoreerrors": True,
                    "writethumbnail": self.embed_thumb,
                    "progress_hooks": [self.progress_hook],
                    "postprocessor_hooks": [self.postprocessor_hook],
                    "postprocessors": postprocessors,
                    "quiet": True,
                    "no_warnings": True,
                }
                if ffmpeg_dir:
                    ydl_opts["ffmpeg_location"] = ffmpeg_dir

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

            for fname in sorted(os.listdir(folder), reverse=True):
                if fname.lower().endswith(".mp3"):
                    full_p = os.path.join(folder, fname)
                    if not any(x["name"] == fname for x in self.recent_items):
                        self.add_recent_file(full_p)
                        break

            if self.cancel_requested:
                self.log("\n[!] Download stopped by user.")
                self.after(0, lambda: self.status_text.set("Stopped by user."))
                self.after(0, lambda: self.status_label.configure(text_color="#FBBF24"))
            else:
                self.target_progress = 1.0
                self.completion_flash = 1.0
                self.log("\n==========================================")
                self.log(f"✓ ALL DOWNLOADS COMPLETED ({self.bitrate} kbps)!")
                self.after(
                    0, lambda: self.status_text.set("✓ Completed! Ready for the next link.")
                )
                self.after(
                    0, lambda: self.status_label.configure(text_color=self.palette["accent"])
                )
                self.after(0, lambda: self.speed_text.set("100%  •  DONE"))
        except Exception as e:
            self.log(f"\n[ERROR]: {str(e)}")
            self.after(0, lambda: self.status_text.set("✕ Error occurred (check activity log)"))
            self.after(0, lambda: self.status_label.configure(text_color="#FB7185"))
        finally:
            self.is_downloading = False
            self.cancel_requested = False
            self.after(
                0,
                lambda: (
                    self.download_btn.configure(state="normal", text="Convert MP3"),
                    self.cancel_btn.configure(state="disabled"),
                ),
            )


if __name__ == "__main__":
    app = FileeStyleMP3App()
    app.mainloop()
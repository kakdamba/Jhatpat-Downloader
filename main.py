import ctypes
from ctypes import wintypes
import random
import customtkinter as ctk
import yt_dlp
import threading
import pyperclip
import time
import os
import re
import json
import sys
import ctypes
import socket
import requests
import subprocess
import math
import winreg
from io import BytesIO
from tkinter import filedialog, Canvas
import tkinter as tk
from PIL import Image, ImageTk, ImageDraw
import pystray
from pystray import MenuItem as item
from flask import Flask, request, jsonify
from flask_cors import CORS
from queue import Queue

# --- 1. THE BOUNCER (Single Instance Lock) ---
def check_single_instance():
    try:
        global lock_socket
        lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lock_socket.bind(('127.0.0.1', 45001))
    except socket.error:
        try: requests.post('http://127.0.0.1:5001/wake_up', timeout=1)
        except: pass
        sys.exit()

if os.name == 'nt':
    try: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("jhatpat.downloader.final")
    except: pass

APP_DATA_DIR = os.path.join(os.environ.get('LOCALAPPDATA', os.getcwd()), 'JhatpatDownloader')
if not os.path.exists(APP_DATA_DIR): os.makedirs(APP_DATA_DIR)
CONFIG_FILE = os.path.join(APP_DATA_DIR, 'settings.json')

TORRENT_STATE_FILE = os.path.join(APP_DATA_DIR, 'torrents_state.json')
def load_torrent_state():
    try:
        if os.path.exists(TORRENT_STATE_FILE):
            with open(TORRENT_STATE_FILE, "r") as f:
                return json.load(f)
    except: pass
    return {}

def save_torrent_state(state):
    try:
        with open(TORRENT_STATE_FILE, "w") as f:
            json.dump(state, f)
    except: pass

server = Flask(__name__)
CORS(server)
app_instance = None 

@server.route('/send_link', methods=['POST'])
def receive_link():
    data = request.json
    url = data.get('url')
    if url and app_instance:
        type_str = data.get('type', 'video')
        
        # Block rogue background downloads from old extension versions (e.g., blob: URLs or ad trackers)
        if type_str == 'generic':
            if url.startswith('blob:'):
                return jsonify({"status": "ignored"}), 200
            
            valid_exts = ['.zip', '.exe', '.pdf', '.iso', '.rar', '.7z', '.tar', '.gz', '.apk', '.msi', '.msix', '.bin', '.img', '.dmg', '.pkg', '.torrent']
            if not any(url.lower().split('?')[0].endswith(ext) for ext in valid_exts):
                return jsonify({"status": "ignored"}), 200
                
        ptitle = data.get('title', '')
        cookies = data.get('cookies', '')
        referrer = data.get('referrer', '')
        app_instance.after(0, lambda: app_instance.catch_from_chrome(url, type_str, ptitle, cookies, referrer))
        return jsonify({"status": "received"}), 200
    return jsonify({"status": "error"}), 400

@server.route('/support', methods=['GET', 'POST'])
def open_support():
    if app_instance:
        app_instance.after(0, lambda: app_instance.switch_page("Support"))
        app_instance.after(100, app_instance.show_window)
        return jsonify({"status": "ok"}), 200
    return jsonify({"status": "error"}), 400

@server.route('/wake_up', methods=['POST'])
def wake_up():
    if app_instance:
        app_instance.after(0, app_instance.show_window)
        return jsonify({"status": "awake"}), 200
    return jsonify({"status": "error"}), 400

def run_server():
    try: server.run(host='127.0.0.1', port=5001, debug=False, use_reloader=False)
    except: pass

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def get_app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(".")

def is_startup_enabled():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        val, _ = winreg.QueryValueEx(key, "JhatpatDownloader")
        winreg.CloseKey(key)
        return True
    except OSError:
        return False

def toggle_startup(enable):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
        if enable:
            exe_path = os.path.abspath(sys.argv[0])
            cmd = f'"{exe_path}" --startup' if exe_path.endswith('.exe') else f'"{sys.executable}" "{exe_path}" --startup'
            winreg.SetValueEx(key, "JhatpatDownloader", 0, winreg.REG_SZ, cmd)
        else:
            try: winreg.DeleteValue(key, "JhatpatDownloader")
            except FileNotFoundError: pass
        winreg.CloseKey(key)
    except Exception:
        pass

# --- THEME ENGINE ---
THEMES = {
    "BETA Dark": {
        "C_BG": "#0b0c10",
        "C_PANEL": "#11131c",
        "C_PANEL_SOLID": "#11131c",
        "C_CARD": "#1a1c29",
        "C_CARD_SOLID": "#1a1c29",
        "C_CARD_HOVER": "#22263a",
        "C_PURPLE": "#8b5cf6",
        "C_GREEN": "#10b981",
        "C_TEXT": "#f8f8f2",
        "C_MUTED": "#8b92a5",
        "C_RED": "#ef4444"
    },
    "Just Orange": {
        "C_BG": "#0E1116",
        "C_PANEL": "#161B22",
        "C_PANEL_SOLID": "#161B22",
        "C_CARD": "#1D232B",
        "C_CARD_SOLID": "#1D232B",
        "C_CARD_HOVER": "#2A3038",
        "C_PURPLE": "#FF9F1A",
        "C_GREEN": "#22C55E",
        "C_TEXT": "#F1F5F9",
        "C_MUTED": "#9CA3AF",
        "C_RED": "#EF4444",
        "C_BORDER": "#2A3038"
    }
}

CURRENT_THEME_NAME = "Just Orange"
try:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            _data = json.load(f)
            CURRENT_THEME_NAME = _data.get("theme", "Just Orange")
except: pass

if CURRENT_THEME_NAME not in THEMES: CURRENT_THEME_NAME = "Just Orange"
_t = THEMES[CURRENT_THEME_NAME]

C_BG = _t["C_BG"]
C_PANEL = _t["C_PANEL"]
C_PANEL_SOLID = _t.get("C_PANEL_SOLID", "#0c0822")
C_CARD = _t["C_CARD"]
C_CARD_SOLID = _t.get("C_CARD_SOLID", "#110b29")
C_CARD_HOVER = _t["C_CARD_HOVER"]
C_PURPLE = _t["C_PURPLE"]
C_GREEN = _t["C_GREEN"]
C_TEXT = _t["C_TEXT"]
C_MUTED = _t["C_MUTED"]
C_RED = _t["C_RED"]
C_BORDER = _t.get("C_BORDER", C_PANEL_SOLID)

ctk.set_appearance_mode("dark")


class ITaskbarList3Vtbl(ctypes.Structure):
    _fields_ = [
        ("QueryInterface", ctypes.c_void_p),
        ("AddRef", ctypes.c_void_p),
        ("Release", ctypes.c_void_p),
        ("HrInit", ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p)),
        ("AddTab", ctypes.c_void_p),
        ("DeleteTab", ctypes.c_void_p),
        ("ActivateTab", ctypes.c_void_p),
        ("SetActiveAlt", ctypes.c_void_p),
        ("MarkFullscreenWindow", ctypes.c_void_p),
        ("SetProgressValue", ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, wintypes.HWND, ctypes.c_uint64, ctypes.c_uint64)),
        ("SetProgressState", ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, wintypes.HWND, ctypes.c_uint32)),
    ]

class ITaskbarList3(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(ITaskbarList3Vtbl))]

class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_byte * 8)]

class TaskbarProgressManager:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.tbl = None
        CLSID_TaskbarList = GUID(0x56FDF344, 0xFD6D, 0x11d0, (ctypes.c_byte*8)(0x95, 0x8A, 0x00, 0x60, 0x97, 0xC9, 0xA0, 0x90))
        IID_ITaskbarList3 = GUID(0xea1afb91, 0x9e28, 0x4b86, (ctypes.c_byte*8)(0x90, 0xe9, 0x9e, 0x9f, 0x8a, 0x5e, 0xef, 0xaf))
        try:
            combase = ctypes.windll.ole32
            combase.CoInitialize(None)
            taskbar_ptr = ctypes.c_void_p()
            combase.CoCreateInstance(ctypes.byref(CLSID_TaskbarList), None, 1, ctypes.byref(IID_ITaskbarList3), ctypes.byref(taskbar_ptr))
            if taskbar_ptr:
                self.tbl = ctypes.cast(taskbar_ptr, ctypes.POINTER(ITaskbarList3))
        except: pass
            
    def set_progress(self, current, total, state=8):
        if not self.tbl: return
        try:
            self.tbl.contents.lpVtbl.contents.SetProgressState(self.tbl, self.hwnd, state)
            if state != 0:
                self.tbl.contents.lpVtbl.contents.SetProgressValue(self.tbl, self.hwnd, current, total)
        except: pass

class DownloadRow(ctk.CTkFrame):
    def __init__(self, master, title, file_type, url="", **kwargs):
        cookies = kwargs.pop('cookies', '')
        referrer = kwargs.pop('referrer', '')
        super().__init__(master, fg_color="transparent", **kwargs)
        self.stop_flag = False
        self.pause_flag = False
        self.url = url
        self.title = title
        self.file_type = file_type
        self.cookies = cookies
        self.referrer = referrer
        
        self.info_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.info_frame.pack(fill="x", padx=5, pady=(5,0))
        
        icon = "🧲" if file_type == "torrent" else ("🎬" if file_type == "video" else "🎵")
        self.title_lbl = ctk.CTkLabel(self.info_frame, text=f"{icon} {title[:30]}...", font=("Inter", 12), text_color=C_TEXT, anchor="w")
        self.title_lbl.pack(side="left")
        
        self.pct_lbl = ctk.CTkLabel(self.info_frame, text="0%", font=("Inter", 11, "bold"), text_color=C_PURPLE)
        self.pct_lbl.pack(side="right", padx=10)
        
        self.size_lbl = ctk.CTkLabel(self.info_frame, text="-- / --", font=("Inter", 11), text_color=C_MUTED)
        self.size_lbl.pack(side="right", padx=10)
        
        self.bar_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.bar_frame.pack(fill="x", padx=5, pady=(2,5))
        
        self.bar = ctk.CTkProgressBar(self.bar_frame, height=8, progress_color=C_GREEN, fg_color=C_CARD_SOLID)
        self.bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.bar.set(0)
        
        def open_dialog(e=None):
            if hasattr(self, 'dialog') and self.dialog.winfo_exists():
                self.dialog.focus()
                return
            fn = getattr(self, 'dl_filename', self.title)
            top = self.winfo_toplevel()
            self.dialog = DownloadDialog(top, self.url, fn, self)
            
        self.bind("<Double-Button-1>", open_dialog)
        self.info_frame.bind("<Double-Button-1>", open_dialog)
        self.title_lbl.bind("<Double-Button-1>", open_dialog)
        self.pct_lbl.bind("<Double-Button-1>", open_dialog)
        
        cmd = self.toggle_pause if file_type in ["torrent", "generic"] else self.cancel
        
        # Create buttons first
        self.cancel_btn = ctk.CTkButton(self.bar_frame, text="⏸", width=30, height=24, fg_color=C_CARD, hover_color=C_CARD_HOVER, text_color=C_TEXT, command=cmd)
        if file_type in ["torrent", "generic"]:
            self.stop_btn = ctk.CTkButton(self.bar_frame, text="✖", width=30, height=24, fg_color=C_CARD, hover_color="#7f1d1d", text_color=C_RED, command=self.cancel)
            # Pack Stop button first so it goes furthest right
            self.stop_btn.pack(side="right")
            # Then pack Pause button so it sits to the left of Stop
            self.cancel_btn.pack(side="right", padx=(0, 5))
        else:
            self.cancel_btn.pack(side="right")

    def resume(self):
        if self.pause_flag:
            self.toggle_pause()

    def toggle_pause(self):
        if self.pause_flag:
            self.pause_flag = False
            self.cancel_btn.configure(text="⏸")
            self.pct_lbl.configure(text="Resuming...", text_color=C_PURPLE)
            if app_instance:
                if self.file_type == "torrent":
                    app_instance.torrent_state[self.url] = {'title': self.title, 'status': 'downloading'}
                    save_torrent_state(app_instance.torrent_state)
                    threading.Thread(target=app_instance.run_torrent_dl, args=(self.url, self), daemon=True).start()
                elif self.file_type == "generic":
                    threading.Thread(target=app_instance.run_generic_dl, args=(self.url, self), daemon=True).start()
        else:
            self.pause_flag = True
            self.cancel_btn.configure(text="▶")
            self.pct_lbl.configure(text="Paused", text_color=C_MUTED)
            if self.file_type == "torrent" and app_instance:
                app_instance.torrent_state[self.url] = {'title': self.title, 'status': 'paused'}
                save_torrent_state(app_instance.torrent_state)

    def cancel(self):
        self.stop_flag = True
        self.title_lbl.configure(text=f"❌ {self.title_lbl.cget('text')[2:]}")
        self.pct_lbl.configure(text="Cancelled", text_color=C_RED)
        self.bar.configure(progress_color=C_RED)
        if app_instance and getattr(self, 'url', None) and self.url in getattr(app_instance, 'torrent_state', {}):
            del app_instance.torrent_state[self.url]
            save_torrent_state(app_instance.torrent_state)
            
        if getattr(self, 'pause_flag', False):
            dl_name = getattr(self, 'dl_name', None)
            if dl_name and app_instance:
                target_path = os.path.join(app_instance.save_path, "Torrents", dl_name)
                import shutil, time
                for _ in range(10):
                    try:
                        if os.path.isdir(target_path): shutil.rmtree(target_path)
                        elif os.path.exists(target_path): os.remove(target_path)
                        break
                    except: time.sleep(0.5)
                for _ in range(10):
                    try:
                        if os.path.exists(target_path + ".aria2"): os.remove(target_path + ".aria2")
                        break
                    except: time.sleep(0.5)
                for _ in range(10):
                    try:
                        if os.path.exists(target_path + ".torrent"): os.remove(target_path + ".torrent")
                        break
                    except: time.sleep(0.5)

        self.after(1000, self.remove_self)

    def complete(self):
        self.pct_lbl.configure(text="Completed", text_color=C_GREEN)
        self.bar.set(1)
        self.cancel_btn.configure(text="✅", state="disabled")
        self.after(1000, self.remove_self)
        
    def remove_self(self):
        try:
            self.pack_forget()
            self.destroy()
            if app_instance:
                rows = [w for w in app_instance.queue_container.winfo_children() if isinstance(w, DownloadRow)]
                if not rows:
                    app_instance.empty_q.pack(pady=20)
        except: pass

class JhatpatDownloader(ctk.CTk):
    def __init__(self):
        super().__init__()
        global app_instance
        app_instance = self

        self.title("Jhatpat Downloader")
        
        # Center Window on Screen
        app_width = 900
        app_height = 950
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = int((screen_width / 2) - (app_width / 2))
        y = int((screen_height / 2) - (app_height / 2))
        self.geometry(f"{app_width}x{app_height}+{x}+{y}")

        self.configure(fg_color=C_BG)
        self.protocol('WM_DELETE_WINDOW', self.minimize_to_tray)
        try: self.after(200, lambda: self.iconbitmap(resource_path("icon.ico")))
        except: pass

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.dl_queue = Queue()
        self.pending_list = []
        self.later_list = []
        self.pending_lock = threading.Lock()
        self.total_scouted = 0
        self.save_path = ""
        self.history_db = []
        self.log_messages = []
        self.load_settings()
        self.current_meta = None

        self.setup_sidebar()
        self.setup_main_area()

        self.radar_angle = 0
        self.update_radar()

        threading.Thread(target=self.update_engine, daemon=True).start()
        threading.Thread(target=self.listen_to_clipboard, daemon=True).start()
        threading.Thread(target=run_server, daemon=True).start()
        for _ in range(5):
            threading.Thread(target=self.download_worker, daemon=True).start()
        threading.Thread(target=self.create_tray, daemon=True).start()

        if "--startup" in sys.argv:
            self.withdraw()
            self.after(0, self.withdraw)
            self.after(100, self.withdraw)
            self.after(500, self.withdraw)

        self.torrent_state = load_torrent_state()
        self.after(500, self.restore_torrents)
        self.after(1000, self.cleanup_part_files)
        
        self.update()
        hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
        if hwnd == 0: hwnd = self.winfo_id()
        self.taskbar_manager = TaskbarProgressManager(hwnd)
        self.after(1000, self.taskbar_update_loop)

    def taskbar_update_loop(self):
        if not self.winfo_exists(): return
        try:
            total_pct = 0.0
            count = 0
            active_count = 0
            for child in self.queue_container.winfo_children():
                if isinstance(child, DownloadRow):
                    active_count += 1
            if hasattr(self, 'nav_badges') and "Downloads" in self.nav_badges:
                if active_count == 0:
                    self.nav_badges["Downloads"].place_forget()
                    try: self.speed_lbl.configure(text="0.0 MB/s\nDownload Speed")
                    except: pass
                else:
                    disp = "99+" if active_count > 99 else str(active_count)
                    self.nav_badges["Downloads"].configure(text=disp)
                    self.nav_badges["Downloads"].place(relx=0.90, rely=0.5, anchor="e")

            for child in self.queue_container.winfo_children():
                if isinstance(child, DownloadRow) and not getattr(child, 'stop_flag', False) and not getattr(child, 'pause_flag', False):
                    try:
                        p = child.bar.get()
                        if p >= 0 and p <= 1:
                            total_pct += p
                            count += 1
                    except: pass
            
            if count > 0:
                avg = total_pct / count
                self.taskbar_manager.set_progress(int(avg * 1000), 1000, 8)
            else:
                self.taskbar_manager.set_progress(0, 100, 0)
        except: pass
        self.after(500, self.taskbar_update_loop)

    def restore_torrents(self):
        for url, data in list(self.torrent_state.items()):
            if data.get('status') in ['paused', 'downloading']:
                title = data.get('title', 'Unknown Torrent')
                self.empty_q.pack_forget()
                r = DownloadRow(self.queue_container, title, 'torrent', url=url)
                r.pack(fill="x", padx=10, pady=5)
                r.pause_flag = True
                r.dl_name = data.get('dl_name')
                r.cancel_btn.configure(text="▶")
                r.pct_lbl.configure(text="Paused", text_color=C_MUTED)
                r.size_lbl.configure(text="--")
                self.torrent_state[url]['status'] = 'paused'
        save_torrent_state(self.torrent_state)

    def setup_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=220, fg_color=C_PANEL, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(9, weight=1)
        self.sidebar.grid_columnconfigure(0, weight=1)

        # Logo
        try:
            t_img = Image.open(resource_path("text_logo.png"))
            
            # Maintain aspect ratio while fitting into a reasonable width (e.g., 180px)
            w, h = t_img.size
            new_w = 180
            new_h = int(h * (new_w / w))
            t_img = t_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            
            t_ctk_img = ctk.CTkImage(t_img, size=(new_w, new_h))
            self.logo_img_lbl = ctk.CTkLabel(self.sidebar, image=t_ctk_img, text="")
            self.logo_img_lbl.grid(row=0, column=0, rowspan=2, pady=(20, 0))
        except Exception:
            self.logo_lbl = ctk.CTkLabel(self.sidebar, text="JHATPAT", font=("Inter", 20, "bold", "italic"), text_color=C_PURPLE)
            self.logo_lbl.grid(row=0, column=0, pady=(20, 0))
            self.logo_lbl2 = ctk.CTkLabel(self.sidebar, text="DOWNLOADER", font=("Inter", 14, "bold", "italic"), text_color=C_GREEN)
            self.logo_lbl2.grid(row=1, column=0, pady=(0, 10))

        # Main Orb Logo removed as per user request
        
        # Spacer to maintain gap between logo and menus
        ctk.CTkLabel(self.sidebar, text="", height=25).grid(row=2, column=0)

        # Navigation
        menus = [
            ("⌂", "Home", 3, ""), 
            ("⤓", "Downloads", 4, ""), 
            ("▤", "Queue", 5, ""), 
            ("⚙", "Settings", 6, ""), 
            ("ⓘ", "About", 7, "")
        ]
        self.nav_buttons = {}
        self.nav_badges = {}
        for icon, text, row, badge in menus:
            is_active = (text == "Home")
            btn_color = "#2e1065" if is_active else "transparent"
            txt_color = "#ffffff" if is_active else "#d1d5db"
            hover = "#4c1d95" if is_active else C_CARD_HOVER
            
            btn = ctk.CTkButton(self.sidebar, text=f"  {icon}    {text}", fg_color=btn_color, 
                                text_color=txt_color, hover_color=hover, font=("Inter", 13), 
                                anchor="w", height=42, corner_radius=10, command=lambda t=text: self.switch_page(t))
            btn.grid(row=row, column=0, sticky="ew", padx=15, pady=4)
            self.nav_buttons[text] = btn
            
            badge_lbl = ctk.CTkLabel(btn, text=badge, fg_color="#7c3aed", text_color="#ffffff", 
                                     width=28, height=22, corner_radius=11, font=("Inter", 10, "bold"))
            if badge:
                badge_lbl.place(relx=0.90, rely=0.5, anchor="e")
            badge_lbl.bind("<Button-1>", lambda e, t=text: self.switch_page(t))
            self.nav_badges[text] = badge_lbl

        # Buy me a Kheer
        self.kheer_frame = ctk.CTkFrame(self.sidebar, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        self.kheer_frame.grid(row=10, column=0, padx=15, pady=20, sticky="ew")
        
        try:
            kheer_img = Image.open(resource_path("support_logo.png")).resize((120, 120), Image.Resampling.LANCZOS)
            kheer_ctk_img = ctk.CTkImage(kheer_img, size=(120, 120))
            self.kheer_img_lbl = ctk.CTkLabel(self.kheer_frame, image=kheer_ctk_img, text="")
            self.kheer_img_lbl.pack(pady=(15, 5))
        except Exception:
            ctk.CTkLabel(self.kheer_frame, text="🍲", font=("Arial", 40)).pack(pady=(15, 5))

        ctk.CTkLabel(self.kheer_frame, text="Love Jhatpat?", font=("Inter", 14, "bold"), text_color=C_TEXT).pack()
        ctk.CTkLabel(self.kheer_frame, text="Support the project\nwith a bowl of happiness!", font=("Inter", 10), text_color=C_MUTED).pack(pady=(2, 10))
        ctk.CTkButton(self.kheer_frame, text="Buy me a Kheer! 🥣", fg_color=C_PURPLE, hover_color="#7c3aed", corner_radius=6, height=32, font=("Inter", 12, "bold"), command=lambda: self.switch_page("Support")).pack(pady=(0, 15), padx=15, fill="x")

    def setup_main_area(self):
        # HOME PAGE
        self.main_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.main_scroll.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        self.main_scroll.grid_columnconfigure(0, weight=1)
        
        try:
            self.main_scroll._scrollbar.configure(width=0)
            self.main_scroll._scrollbar.grid_forget()
        except: pass

        self.status_panel = ctk.CTkFrame(self.main_scroll, fg_color="transparent")
        self.status_panel.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        self.active_badge = ctk.CTkLabel(self.status_panel, text="🛡️ SCOUT ACTIVE", font=("Inter", 12, "bold"), text_color=C_GREEN)
        self.active_badge.pack(anchor="w")
        self.status_desc = ctk.CTkLabel(self.status_panel, text="Monitoring browser for videos...", font=("Inter", 11), text_color=C_MUTED)
        self.status_desc.pack(anchor="w", pady=(0, 10))

        stats_frame = ctk.CTkFrame(self.status_panel, fg_color="transparent")
        stats_frame.pack(fill="x")
        
        self.stat_box_1 = ctk.CTkFrame(stats_frame, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        self.stat_box_1.pack(side="left", padx=(0, 10), ipadx=10)
        ctk.CTkLabel(self.stat_box_1, text="Scouted\n0", font=("Inter", 10), justify="center", text_color=C_TEXT).pack(pady=4)
        self.scout_count_lbl = self.stat_box_1.winfo_children()[0]

        stat_box_2 = ctk.CTkFrame(stats_frame, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        stat_box_2.pack(side="left", padx=10, ipadx=10)
        ctk.CTkLabel(stat_box_2, text="Status\nAll Systems Go", font=("Inter", 10), justify="center", text_color=C_GREEN).pack(pady=4)

        stat_box_3 = ctk.CTkFrame(stats_frame, fg_color=C_CARD, corner_radius=12, border_width=1, border_color=C_BORDER)
        stat_box_3.pack(side="left", padx=10, ipadx=10)
        self.speed_lbl = ctk.CTkLabel(stat_box_3, text="0.0 MB/s\nDownload Speed", font=("Inter", 10), justify="center", text_color=C_PURPLE)
        self.speed_lbl.pack(pady=4)

        self.link_lbl = ctk.CTkLabel(self.main_scroll, text="🔗 LINK DETECTED", font=("Inter", 11, "bold"), text_color=C_GREEN)
        self.link_lbl.grid(row=1, column=0, sticky="w", pady=(5, 5))
        
        self.url_frame = ctk.CTkFrame(self.main_scroll, fg_color=C_CARD_SOLID, corner_radius=12, border_width=1, border_color=C_BORDER)
        self.url_frame.grid(row=2, column=0, sticky="ew")
        self.url_frame.grid_columnconfigure(0, weight=1)
        
        self.url_entry = ctk.CTkEntry(self.url_frame, fg_color="transparent", border_width=0, font=("Inter", 12), text_color=C_TEXT)
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=10, pady=8)
        self.url_entry.bind("<Return>", lambda e: self.fetch_metadata(self.url_entry.get()))
        
        btn_frame = ctk.CTkFrame(self.url_frame, fg_color="transparent")
        btn_frame.grid(row=0, column=1, padx=8)
        
        self.magnet_btn = ctk.CTkButton(btn_frame, text="🧲", width=30, height=28, font=("Inter", 14), fg_color=C_GREEN, hover_color=C_CARD_HOVER, border_width=1, border_color=C_BORDER, text_color="#000", command=self.handle_torrent_picker)
        self.magnet_btn.pack(side="left", padx=(0, 5))
        
        self.detect_btn = ctk.CTkButton(btn_frame, text="Detect Again", fg_color=C_PURPLE, hover_color=C_CARD_HOVER, border_width=1, border_color=C_BORDER, width=90, height=28, font=("Inter", 11, "bold"), text_color="#111", command=lambda: self.fetch_metadata(self.url_entry.get()))
        self.detect_btn.pack(side="left")

        self.thumb_frame = ctk.CTkFrame(self.main_scroll, fg_color=C_PANEL, corner_radius=12)
        self.thumb_frame.grid(row=3, column=0, sticky="ew", pady=15)
        self.thumb_frame.grid_columnconfigure(1, weight=1)

        self.thumb_lbl = ctk.CTkLabel(self.thumb_frame, text="Waiting...", font=("Inter", 11), fg_color=C_CARD, width=240, height=135, corner_radius=12)
        self.thumb_lbl.grid(row=0, column=0, rowspan=4, padx=15, pady=15)

        self.platform_lbl = ctk.CTkLabel(self.thumb_frame, text="📺 Platform", font=("Inter", 11, "bold"), text_color=C_MUTED)
        self.platform_lbl.grid(row=0, column=1, sticky="w", pady=(15, 0))
        
        self.video_title = ctk.CTkLabel(self.thumb_frame, text="Ready for scout detection.", font=("Inter", 15, "bold"), text_color=C_TEXT, wraplength=350, justify="left")
        self.video_title.grid(row=1, column=1, sticky="nw", pady=(5, 5))
        
        self.video_meta = ctk.CTkLabel(self.thumb_frame, text="-- • -- • --", font=("Inter", 11), text_color=C_MUTED)
        self.video_meta.grid(row=2, column=1, sticky="nw")

        self.opt_lbl = ctk.CTkLabel(self.main_scroll, text="CHOOSE DOWNLOAD OPTION", font=("Inter", 11, "bold"), text_color=C_PURPLE)
        self.opt_lbl.grid(row=4, column=0, sticky="w", pady=(5, 5))

        self.cards_frame = ctk.CTkFrame(self.main_scroll, fg_color="transparent")
        self.cards_frame.grid(row=5, column=0, sticky="ew")
        self.cards_frame.grid_columnconfigure(0, weight=1)
        self.cards_frame.grid_columnconfigure(1, weight=1)

        self.mp4_card = ctk.CTkFrame(self.cards_frame, fg_color=C_CARD_SOLID, corner_radius=12, border_width=1, border_color="#784b00")
        self.mp4_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.build_option_card(self.mp4_card, "MP4", "★ Best Quality", "#f59e0b", "video")

        self.mp3_card = ctk.CTkFrame(self.cards_frame, fg_color=C_CARD_SOLID, corner_radius=12, border_width=1, border_color="#064e3b")
        self.mp3_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.build_option_card(self.mp3_card, "MP3", "🎵 Extract Audio", "#10b981", "audio")

        # DOWNLOAD PROGRESS HEADER
        self.prog_header = ctk.CTkFrame(self.main_scroll, fg_color="transparent")
        self.prog_header.grid(row=6, column=0, sticky="ew", pady=(20, 5))
        self.prog_header.grid_columnconfigure(0, weight=1)
        
        self.prog_lbl = ctk.CTkLabel(self.prog_header, text="DOWNLOAD PROGRESS", font=("Inter", 11, "bold"), text_color=C_PURPLE)
        self.prog_lbl.grid(row=0, column=0, sticky="w")
        
        ctk.CTkButton(self.prog_header, text="📂 Open Folder", command=self.open_destination, height=24, width=100, font=("Inter", 11), fg_color="transparent", border_width=1, border_color=C_BORDER, text_color=C_GREEN, hover_color="#064e3b").grid(row=0, column=1, padx=(0, 10), sticky="e")
        ctk.CTkButton(self.prog_header, text="🛑 Stop All", command=self.cancel_all, height=24, width=80, font=("Inter", 11), fg_color="transparent", border_width=1, border_color=C_RED, text_color=C_RED, hover_color="#451a1a").grid(row=0, column=2, sticky="e")

        self.queue_container = ctk.CTkFrame(self.main_scroll, fg_color=C_PANEL, corner_radius=12)
        self.queue_container.grid(row=7, column=0, sticky="ew")
        self.queue_container.grid_columnconfigure(0, weight=1)
        
        self.empty_q = ctk.CTkLabel(self.queue_container, text="No active downloads", font=("Inter", 11), text_color=C_MUTED)
        self.empty_q.pack(pady=20)
        
        self.pending_lbl = ctk.CTkLabel(self.main_scroll, text="", font=("Inter", 11), text_color=C_MUTED, justify="left")
        self.pending_lbl.grid(row=8, column=0, sticky="w", pady=(0, 10), padx=5)

        # QUEUE PAGE
        self.page_queue = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.page_queue.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.page_queue, text="📜 UPCOMING QUEUE", font=("Inter", 16, "bold"), text_color=C_PURPLE).grid(row=0, column=0, sticky="w", pady=(10,20))
        self.queue_list_container = ctk.CTkFrame(self.page_queue, fg_color="transparent")
        self.queue_list_container.grid(row=1, column=0, sticky="nsew")
        self.queue_list_container.grid_columnconfigure(0, weight=1)
        try:
            self.page_queue._scrollbar.configure(width=0)
            self.page_queue._scrollbar.grid_forget()
        except: pass

        # SETTINGS PAGE
        self.page_settings = ctk.CTkFrame(self, fg_color="transparent")
        self.page_settings.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.page_settings, text="⚙️ SETTINGS", font=("Inter", 16, "bold"), text_color=C_PURPLE).grid(row=0, column=0, sticky="w", pady=(10,20))
        
        set_card = ctk.CTkFrame(self.page_settings, fg_color=C_PANEL, corner_radius=12)
        set_card.grid(row=1, column=0, sticky="ew")
        set_card.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(set_card, text="Download Destination", font=("Inter", 14, "bold"), text_color=C_TEXT).pack(anchor="w", padx=20, pady=(20, 5))
        self.path_lbl = ctk.CTkLabel(set_card, text=self.save_path, font=("Inter", 12), text_color=C_MUTED, wraplength=400, justify="left")
        self.path_lbl.pack(anchor="w", padx=20, pady=(0, 15))
        ctk.CTkButton(set_card, text="⚙️ Change Path", command=self.change_destination, height=35, font=("Inter", 12), fg_color=C_CARD, text_color=C_TEXT, hover_color=C_CARD_HOVER).pack(anchor="w", padx=20, pady=(0, 20))
        
        ctk.CTkLabel(set_card, text="Advanced Configuration", font=("Inter", 14, "bold"), text_color=C_TEXT).pack(anchor="w", padx=20, pady=(10, 5))
        
        self.startup_var = ctk.BooleanVar(value=is_startup_enabled())
        self.startup_switch = ctk.CTkSwitch(set_card, text="Run on Windows Startup (Minimized)", variable=self.startup_var, font=("Inter", 12), command=lambda: toggle_startup(self.startup_var.get()))
        self.startup_switch.pack(anchor="w", padx=20, pady=(0, 15))
        
        self.popup_var = ctk.BooleanVar(value=getattr(self, 'show_popups', False))
        self.popup_switch = ctk.CTkSwitch(set_card, text="Show Floating Download Popups", variable=self.popup_var, font=("Inter", 12), command=lambda: [setattr(self, 'show_popups', self.popup_var.get()), self.save_settings()])
        self.popup_switch.pack(anchor="w", padx=20, pady=(0, 15))

        ctk.CTkLabel(set_card, text="Appearance", font=("Inter", 14, "bold"), text_color=C_TEXT).pack(anchor="w", padx=20, pady=(10, 5))
        self.theme_var = ctk.StringVar(value=CURRENT_THEME_NAME)
        theme_menu = ctk.CTkOptionMenu(set_card, values=list(THEMES.keys()), variable=self.theme_var, font=("Inter", 12), fg_color=C_CARD_SOLID, button_color=C_CARD_HOVER, button_hover_color=C_PURPLE, command=self.handle_theme_change)
        theme_menu.pack(anchor="w", padx=20, pady=(0, 5))
        self.theme_warn_lbl = ctk.CTkLabel(set_card, text="", font=("Inter", 11, "italic"), text_color=C_RED)
        self.theme_warn_lbl.pack(anchor="w", padx=20, pady=(0, 15))

        ctk.CTkButton(set_card, text="🛠️ Black Box (Filter)", command=self.open_black_box, height=35, font=("Inter", 12), fg_color="transparent", border_width=1, border_color=C_BORDER, text_color=C_PURPLE, hover_color="#4c1d95").pack(anchor="w", padx=20, pady=(0, 20))

        # HISTORY PAGE
        self.page_history = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.page_history.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.page_history, text="🕒 DOWNLOAD HISTORY", font=("Inter", 16, "bold"), text_color=C_GREEN).grid(row=0, column=0, sticky="w", pady=(10,20))
        self.history_container = ctk.CTkFrame(self.page_history, fg_color="transparent")
        self.history_container.grid(row=1, column=0, sticky="nsew")
        self.history_container.grid_columnconfigure(0, weight=1)
        try:
            self.page_history._scrollbar.configure(width=0)
            self.page_history._scrollbar.grid_forget()
        except: pass

        # ABOUT PAGE
        self.page_about = ctk.CTkFrame(self, fg_color="transparent")
        self.page_about.grid_columnconfigure(0, weight=1)
        
        about_card = ctk.CTkFrame(self.page_about, fg_color=C_PANEL, corner_radius=15)
        about_card.pack(pady=50, padx=50, fill="both", expand=True)
        
        ctk.CTkLabel(about_card, text="JHATPAT", font=("Inter", 24, "bold", "italic"), text_color=C_PURPLE).pack(pady=(40, 0))
        ctk.CTkLabel(about_card, text="DOWNLOADER", font=("Inter", 16, "bold", "italic"), text_color=C_GREEN).pack()
        ctk.CTkLabel(about_card, text="Version 7.0 Premium", font=("Inter", 12), text_color=C_MUTED).pack(pady=(5, 20))
        
        ctk.CTkLabel(about_card, text="A lightning-fast, beautifully designed video & audio extractor.\nCreated to make downloading seamless and organized.", font=("Inter", 14), text_color=C_TEXT, justify="center").pack(pady=20)
        
        gh_btn = ctk.CTkButton(about_card, text="⭐ GitHub", fg_color="#333", hover_color="#555", font=("Inter", 13, "bold"), 
                               command=lambda: __import__('webbrowser').open("https://github.com/kakdamba"))
        gh_btn.pack(pady=(10, 10))

        bug_btn = ctk.CTkButton(about_card, text="🐛 BUG Report", fg_color="#b91c1c", hover_color="#991b1b", font=("Inter", 13, "bold"), 
                               command=lambda: __import__('webbrowser').open("https://mail.google.com/mail/?view=cm&fs=1&to=ombhatswaha@duck.com"))
        bug_btn.pack(pady=(0, 10))

        contact_btn = ctk.CTkButton(about_card, text="📫 Contact Developer", fg_color="#1d4ed8", hover_color="#1e40af", font=("Inter", 13, "bold"), 
                               command=lambda: __import__('webbrowser').open("https://mail.google.com/mail/?view=cm&fs=1&to=ombhatswaha@duck.com"))
        contact_btn.pack(pady=(0, 30))

        # SUPPORT PAGE
        self.page_support = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.page_support.grid_columnconfigure(0, weight=1)
        try:
            self.page_support._scrollbar.configure(width=0)
            self.page_support._scrollbar.grid_forget()
        except: pass
        
        sup_card = ctk.CTkFrame(self.page_support, fg_color=C_PANEL, corner_radius=15)
        sup_card.pack(pady=20, padx=20, fill="both", expand=True)
        
        ctk.CTkLabel(sup_card, text="Support", font=("Inter", 24, "bold"), text_color=C_TEXT).pack(pady=(30, 5))
        ctk.CTkLabel(sup_card, text="Thank you for using our software ❤️\nIf you'd like to support development, you can contribute below.", font=("Inter", 13), text_color=C_MUTED, justify="center").pack(pady=(0, 20))
        
        # UPI Section
        upi_frame = ctk.CTkFrame(sup_card, fg_color=C_CARD, corner_radius=12)
        upi_frame.pack(fill="x", padx=40, pady=10)
        ctk.CTkLabel(upi_frame, text="UPI Support", font=("Inter", 14, "bold"), text_color=C_PURPLE).pack(pady=(15, 5))
        
        try:
            qr_img = Image.open(resource_path("upi_qr.png")).resize((180, 180), Image.Resampling.LANCZOS)
            qr_ctk_img = ctk.CTkImage(qr_img, size=(180, 180))
            qr_lbl = ctk.CTkLabel(upi_frame, image=qr_ctk_img, text="")
            qr_lbl.pack(pady=(5, 5))
        except Exception as e:
            err_msg = f"[ QR Code Error ]\n{type(e).__name__}: {str(e)}"
            ctk.CTkLabel(upi_frame, text=err_msg, font=("Inter", 10), text_color=C_RED).pack(pady=(5, 5))

        ctk.CTkLabel(upi_frame, text="Scan to pay with any UPI app", font=("Inter", 12), text_color=C_MUTED).pack(pady=(0, 15))

        # Connect with us
        conn_frame = ctk.CTkFrame(sup_card, fg_color=C_CARD, corner_radius=12)
        conn_frame.pack(fill="x", padx=40, pady=10)
        ctk.CTkLabel(conn_frame, text="Connect With Us", font=("Inter", 14, "bold"), text_color=C_GREEN).pack(pady=(15, 10))
        
        yt_frame = ctk.CTkFrame(conn_frame, fg_color="transparent")
        yt_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(yt_frame, text="▶️ Subscribe its free", font=("Inter", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkButton(yt_frame, text="🎥 Alpesh Mac", fg_color="transparent", text_color=C_PURPLE, hover_color=C_CARD_HOVER, anchor="w", command=lambda: __import__('webbrowser').open("https://www.youtube.com/@AlpeshMac")).pack(fill="x", pady=2)

        ig_frame = ctk.CTkFrame(conn_frame, fg_color="transparent")
        ig_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(ig_frame, text="📸 Instagram", font=("Inter", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkButton(ig_frame, text="📸 @alpesh__mac", fg_color="transparent", text_color=C_PURPLE, hover_color=C_CARD_HOVER, anchor="w", command=lambda: __import__('webbrowser').open("https://instagram.com/alpesh__mac")).pack(fill="x", pady=2)
        
        # Tiny Footer
        footer_frame = ctk.CTkFrame(sup_card, fg_color="transparent")
        footer_frame.pack(fill="x", padx=40, pady=(20, 20))
        ctk.CTkLabel(footer_frame, text="Made with ❤️ by Kakdamba\n©2026 jhatpat downloader", font=("Inter", 10), text_color=C_MUTED, justify="center").pack()

    def switch_page(self, name):
        for txt, btn in self.nav_buttons.items():
            if txt == name:
                btn.configure(fg_color="#2e1065", text_color="#ffffff")
            else:
                btn.configure(fg_color="transparent", text_color="#d1d5db")
                
        self.main_scroll.grid_forget()
        self.page_history.grid_forget()
        self.page_about.grid_forget()
        self.page_queue.grid_forget()
        try: self.page_settings.grid_forget()
        except: pass
        try: self.page_support.grid_forget()
        except: pass
        
        if name == "Home":
            self.main_scroll.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        elif name == "Queue":
            self.refresh_queue()
            self.page_queue.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        elif name == "Downloads":
            self.refresh_history()
            self.page_history.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        elif name == "Settings":
            self.page_settings.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        elif name == "About":
            self.page_about.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        elif name == "Support":
            self.page_support.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)

    def refresh_history(self, limit=10):
        for widget in self.history_container.winfo_children():
            widget.destroy()
            
        top_frame = ctk.CTkFrame(self.history_container, fg_color="transparent")
        top_frame.pack(fill="x", pady=(0,10))
        ctk.CTkButton(top_frame, text="🗑️ Clear All History", width=120, fg_color=C_CARD, text_color=C_RED, hover_color="#451a1a", 
                      command=self.clear_all_history).pack(side="right", padx=15)
                      
        if not self.history_db:
            ctk.CTkLabel(self.history_container, text="No download history yet.", font=("Inter", 12), text_color=C_MUTED).pack(pady=20)
            return
            
        display_list = self.history_db[:limit]
        for item in display_list:
            row = ctk.CTkFrame(self.history_container, fg_color=C_PANEL, corner_radius=12)
            row.pack(fill="x", pady=5)
            
            import os
            ext = os.path.splitext(item.get("name", ""))[1].lower()
            if ext in ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a']:
                icon = "🎵"
            elif ext in ['.mp4', '.mkv', '.avi', '.webm', '.mov', '.flv']:
                icon = "🎬"
            elif ext in ['.zip', '.rar', '.7z', '.tar', '.gz']:
                icon = "📦"
            elif ext in ['.exe', '.msi', '.apk', '.bat', '.msix', '.dmg']:
                icon = "⚙️"
            elif ext in ['.pdf', '.doc', '.docx', '.txt']:
                icon = "📄"
            elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']:
                icon = "🖼️"
            elif ext in ['.torrent']:
                icon = "🧲"
            else:
                icon = "🗂️"
                
            thumb_lbl = ctk.CTkLabel(row, text=icon, font=("Inter", 18), width=60, height=40, fg_color=C_CARD, corner_radius=6)
            thumb_lbl.pack(side="left", padx=(10, 5), pady=10)
            
            thumb_url = item.get("thumb")
            if thumb_url:
                def load_thumb(lbl=thumb_lbl, url=thumb_url):
                    try:
                        res = requests.get(url, timeout=3)
                        img = Image.open(BytesIO(res.content)).resize((60, 40), Image.Resampling.LANCZOS)
                        ctk_img = ctk.CTkImage(img, size=(60, 40))
                        app_instance.after(0, lambda: lbl.configure(image=ctk_img, text=""))
                    except: pass
                threading.Thread(target=load_thumb, daemon=True).start()
                
            title_lbl = ctk.CTkLabel(row, text=item["name"][:45] + ("..." if len(item["name"])>45 else ""), font=("Inter", 12), text_color=C_TEXT)
            title_lbl.pack(side="left", padx=10, pady=12)
            
            ctk.CTkButton(row, text="Remove", width=60, fg_color="transparent", text_color=C_RED, hover_color="#451a1a", 
                          command=lambda i=item: self.remove_from_history(i)).pack(side="right", padx=(0, 15), pady=12)
            ctk.CTkButton(row, text="Open", width=60, fg_color=C_CARD, hover_color=C_GREEN, 
                          command=lambda p=item["path"]: self.open_file_safe(p)).pack(side="right", padx=10, pady=12)

            def show_context_menu(event, item_data=item):
                menu = tk.Menu(self, tearoff=0, bg=C_PANEL, fg=C_TEXT, font=("Inter", 10), activebackground=C_PURPLE, activeforeground="#ffffff")
                menu.add_command(label="Rename", command=lambda: self.rename_history_item(item_data))
                menu.add_command(label="Copy Link", command=lambda: self.copy_history_link(item_data))
                menu.add_command(label="Redownload", command=lambda: self.redownload_history_item(item_data))
                menu.add_separator()
                menu.add_command(label="Properties", command=lambda: self.show_properties(item_data))
                menu.post(event.x_root, event.y_root)

            row.bind("<Button-3>", show_context_menu)
            thumb_lbl.bind("<Button-3>", show_context_menu)
            title_lbl.bind("<Button-3>", show_context_menu)

        if len(self.history_db) > limit:
            ctk.CTkButton(self.history_container, text="See More", height=35, font=("Inter", 12), fg_color="transparent", border_width=1, border_color=C_BORDER, text_color=C_PURPLE, hover_color="#4c1d95", command=lambda: self.refresh_history(limit=limit+10)).pack(pady=(15, 30))

    def clear_all_history(self):
        self.history_db = []
        self.save_settings()
        self.refresh_history()
        
    def remove_from_history(self, item):
        if item in self.history_db:
            self.history_db.remove(item)
            self.save_settings()
            self.refresh_history()
            
    def open_file_safe(self, path):
        if os.path.exists(path):
            os.startfile(path)
        else:
            self.add_log(f"File not found: {path}")

    def rename_history_item(self, item):
        import tkinter.simpledialog
        import os
        old_path = item["path"]
        if not os.path.exists(old_path):
            self.add_log(f"File not found: {old_path}")
            return
        old_name = item["name"]
        new_name = tkinter.simpledialog.askstring("Rename", "Enter new name for the file:", initialvalue=old_name, parent=self)
        if new_name and new_name != old_name:
            new_path = os.path.join(os.path.dirname(old_path), new_name)
            try:
                os.rename(old_path, new_path)
                item["name"] = new_name
                item["path"] = new_path
                self.save_settings()
                self.refresh_history()
            except Exception as e:
                self.add_log(f"Rename error: {e}")

    def redownload_history_item(self, item):
        url = item.get("url")
        mtype = item.get("mtype", "generic")
        if url:
            self.add_to_logic(mtype, auto_url=url, ptitle=item.get("name"))
        else:
            self.add_log("No URL saved for this item.")

    def copy_history_link(self, item):
        url = item.get("url")
        if url:
            import pyperclip
            pyperclip.copy(url)
            self.add_log("Link copied to clipboard.")
        else:
            self.add_log("No URL saved for this item.")

    def show_properties(self, item):
        import os
        import math
        import datetime
        
        path = item.get("path", "")
        size_str = "Unknown"
        created_str = "Unknown"
        if os.path.exists(path):
            size_bytes = os.path.getsize(path)
            if size_bytes > 0:
                size_name = ("B", "KB", "MB", "GB", "TB")
                i = int(math.floor(math.log(size_bytes, 1024)))
                p = math.pow(1024, i)
                s = round(size_bytes / p, 2)
                size_str = f"{s} {size_name[i]}"
            else:
                size_str = "0 B"
            
            created_time = os.path.getctime(path)
            created_str = datetime.datetime.fromtimestamp(created_time).strftime('%Y-%m-%d %H:%M:%S')

        win = ctk.CTkToplevel(self)
        win.title("Properties")
        win.geometry("480x320")
        win.configure(fg_color=C_BG)
        win.attributes("-topmost", True)
        
        frame = ctk.CTkFrame(win, fg_color=C_PANEL, corner_radius=10)
        frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        ctk.CTkLabel(frame, text=item.get("name", "Unknown"), font=("Inter", 16, "bold"), text_color=C_TEXT).pack(pady=(10, 5))
        
        info_frame = ctk.CTkFrame(frame, fg_color="transparent")
        info_frame.pack(fill="x", padx=15, pady=10)
        
        def add_info_row(label, value):
            row = ctk.CTkFrame(info_frame, fg_color="transparent")
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=label, font=("Inter", 12, "bold"), text_color=C_MUTED, width=80, anchor="w").pack(side="left")
            
            val_lbl = ctk.CTkLabel(row, text=value, font=("Inter", 12), text_color=C_TEXT, anchor="w", justify="left", wraplength=280)
            val_lbl.pack(side="left", fill="x", expand=True)
            
            if label in ["URL:", "Location:"] and value != "Not available":
                def copy_val(v=value):
                    import pyperclip
                    pyperclip.copy(v)
                    self.add_log(f"Copied {label.strip(':')} to clipboard.")
                btn = ctk.CTkButton(row, text="📋", width=28, height=24, fg_color=C_CARD, hover_color=C_CARD_HOVER, text_color=C_TEXT, command=copy_val)
                btn.pack(side="right")
        
        add_info_row("URL:", item.get("url", "Not available"))
        add_info_row("Location:", path)
        add_info_row("Size:", size_str)
        add_info_row("Created:", created_str)
        
        ctk.CTkButton(frame, text="Close", width=100, fg_color=C_CARD, hover_color=C_CARD_HOVER, command=win.destroy).pack(pady=(15, 10))

    def add_to_history(self, filepath, thumb_url=None, url=None, mtype=None):
        for item in self.history_db:
            if item.get("path") == filepath:
                if url and not item.get("url"):
                    item["url"] = url
                    item["mtype"] = mtype
                    self.save_settings()
                return
        basename = os.path.basename(filepath)
        self.history_db.insert(0, {"name": basename, "path": filepath, "thumb": thumb_url, "url": url, "mtype": mtype})
        self.save_settings()

    def build_option_card(self, parent, title, subtitle, color, mode):
        top_frame = ctk.CTkFrame(parent, fg_color="transparent")
        top_frame.pack(fill="x", padx=15, pady=(15, 10))
        
        icon = "▶" if mode == "video" else "🎵"
        icon_lbl = ctk.CTkLabel(top_frame, text=icon, font=("Arial", 18, "bold"), width=36, height=36, fg_color=color, corner_radius=8, text_color="#fff")
        icon_lbl.pack(side="left")
        
        ctk.CTkLabel(top_frame, text=title, font=("Inter", 18, "bold"), text_color=C_TEXT).pack(side="left", padx=10)
        
        if subtitle == "🎵 Extract Audio":
            sub_btn = ctk.CTkButton(top_frame, text=subtitle, font=("Inter", 10, "bold"), fg_color="transparent", text_color=color, corner_radius=6, height=24, width=80, border_width=1, border_color=color, hover_color=C_CARD_HOVER, command=self.handle_local_audio_picker)
            sub_btn.pack(side="left", pady=(2,0))
        else:
            sub_lbl = ctk.CTkButton(top_frame, text=subtitle, font=("Inter", 10, "bold"), fg_color="transparent", text_color=color, text_color_disabled=color, corner_radius=6, height=24, width=80, border_width=1, border_color=color, state="disabled")
            sub_lbl.pack(side="left", pady=(2,0))

        bot_frame = ctk.CTkFrame(parent, fg_color="transparent")
        bot_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        bot_frame.grid_columnconfigure(0, weight=1)
        bot_frame.grid_columnconfigure(1, weight=1)
        bot_frame.grid_columnconfigure(2, weight=0)
        
        btn = ctk.CTkButton(bot_frame, text="Download", height=32, width=90, corner_radius=6, fg_color=color, hover_color=color, border_width=0, text_color="#fff", font=("Inter", 13, "bold"), command=lambda: self.add_to_logic(mode))
        btn.grid(row=0, column=2, sticky="e")
        
        om_fg = C_CARD_SOLID
        om_btn_c = C_CARD_SOLID
        om_border = "#404040"
        
        if mode == "video":
            self.res_var = ctk.StringVar(value="1080p")
            f1 = ctk.CTkFrame(bot_frame, fg_color="transparent", border_width=1, border_color=om_border, corner_radius=6)
            f1.grid(row=0, column=0, sticky="ew", padx=(0,5))
            ctk.CTkOptionMenu(f1, values=["4K", "1080p", "720p", "480p"], variable=self.res_var, font=("Inter", 12), fg_color=om_fg, button_color=om_btn_c, button_hover_color=C_CARD_HOVER, corner_radius=6, dropdown_fg_color=C_CARD_SOLID, height=30).pack(fill="both", expand=True)
            
            saved_vid_fmt = getattr(self, 'saved_video_fmt', 'MP4')
            self.vid_fmt_var = ctk.StringVar(value=saved_vid_fmt)
            f2 = ctk.CTkFrame(bot_frame, fg_color="transparent", border_width=1, border_color=om_border, corner_radius=6)
            f2.grid(row=0, column=1, sticky="ew", padx=(5,10))
            ctk.CTkOptionMenu(f2, values=["MP4", "MOV", "MKV"], variable=self.vid_fmt_var, font=("Inter", 12), fg_color=om_fg, button_color=om_btn_c, button_hover_color=C_CARD_HOVER, corner_radius=6, dropdown_fg_color=C_CARD_SOLID, height=30, command=lambda _: self.save_settings()).pack(fill="both", expand=True)
        else:
            self.aud_var = ctk.StringVar(value="320kbps")
            f1 = ctk.CTkFrame(bot_frame, fg_color="transparent", border_width=1, border_color=om_border, corner_radius=6)
            f1.grid(row=0, column=0, sticky="ew", padx=(0,5))
            self.aud_menu = ctk.CTkOptionMenu(f1, values=["320kbps", "256kbps", "128kbps"], variable=self.aud_var, font=("Inter", 12), fg_color=om_fg, button_color=om_btn_c, button_hover_color=C_CARD_HOVER, corner_radius=6, dropdown_fg_color=C_CARD_SOLID, height=30)
            self.aud_menu.pack(fill="both", expand=True)
            
            saved_fmt = getattr(self, 'saved_audio_fmt', 'MP3')
            self.fmt_var = ctk.StringVar(value=saved_fmt)
            
            def handle_aud_fmt(choice):
                if choice == "WAV":
                    self.aud_menu.configure(state="disabled")
                else:
                    self.aud_menu.configure(state="normal")
                self.save_settings()
                
            f2 = ctk.CTkFrame(bot_frame, fg_color="transparent", border_width=1, border_color=om_border, corner_radius=6)
            f2.grid(row=0, column=1, sticky="ew", padx=(5,10))
            om2 = ctk.CTkOptionMenu(f2, values=["MP3", "WAV"], variable=self.fmt_var, font=("Inter", 12), fg_color=om_fg, button_color=om_btn_c, button_hover_color=C_CARD_HOVER, corner_radius=6, dropdown_fg_color=C_CARD_SOLID, height=30, command=handle_aud_fmt)
            om2.pack(fill="both", expand=True)
            
            if saved_fmt == "WAV":
                self.aud_menu.configure(state="disabled")

    def update_radar(self):
        pass

    def update_engine(self):
        try: subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"], capture_output=True)
        except: pass

    def fetch_metadata(self, url):
        if not url: return
        if url.startswith("magnet:") or url.endswith(".torrent"):
            self.catch_from_chrome(url, mtype="torrent", ptitle="Torrent File")
            return
        if "http" not in url: return
        self.current_meta = None
        
        generic_exts = ['.zip', '.exe', '.pdf', '.iso', '.rar', '.7z', '.tar', '.gz', '.apk', '.msi', '.msix', '.bin', '.img', '.mp4', '.mkv', '.avi', '.webm', '.mp3', '.wav', '.flac', '.aac', '.ogg', '.mov', '.flv', '.dmg', '.pkg']
        if any(url.lower().split('?')[0].endswith(ext) for ext in generic_exts):
            filename = url.split('/')[-1].split('?')[0]
            self.catch_from_chrome(url, mtype="generic", ptitle=filename)
            return
            
        import urllib.request
        try:
            req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3) as res:
                disp = res.headers.get('Content-Disposition', '')
                c_type = res.headers.get('Content-Type', '').lower()
                if 'attachment' in disp or 'application/octet-stream' in c_type or 'application/x-msdownload' in c_type or 'application/zip' in c_type or 'application/x-apple-diskimage' in c_type:
                    filename = "downloaded_file"
                    if 'filename=' in disp:
                        import re
                        m = re.search(r'filename="?([^";]+)"?', disp)
                        if m: filename = m.group(1)
                    else:
                        filename = urllib.parse.unquote(res.url.split('?')[0].split('/')[-1])
                    if not filename: filename = "downloaded_file"
                    self.catch_from_chrome(url, mtype="generic", ptitle=filename)
                    return
        except: pass
            
        self.url_entry.delete(0, 'end'); self.url_entry.insert(0, url)
        self.active_badge.configure(text="🔍 SCANNING BROWSER", text_color=C_PURPLE)
        self.status_desc.configure(text="Extracting metadata...", text_color=C_PURPLE)
        self.video_title.configure(text="Loading metadata...")
        
        def worker():
            try:
                info = None
                try:
                    opts = {'quiet': True, 'noplaylist': True, 'cookiesfrombrowser': ('chrome',)}
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(url, download=False)
                except Exception as e:
                    self.add_log(f"Cookies failed in meta: {e}, trying without cookies...")
                    opts = {'quiet': True, 'noplaylist': True}
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(url, download=False)
                        
                self.current_meta = info
                title = info.get('title', 'Unknown Title')
                res = info.get('resolution', 'Unknown Res')
                ext = info.get('ext', 'mp4')
                dur = info.get('duration_string', '--:--')
                extractor = info.get('extractor_key', 'Unknown')
                thumb_url = info.get('thumbnail')

                self.after(0, lambda: self.update_thumb_ui(title, extractor, f"{res} • {dur} • {ext.upper()}", thumb_url))
            except Exception as e:
                self.add_log(f"Meta Error: {e}")
                self.after(0, lambda: self.reset_status())
                filename = url.split('/')[-1].split('?')[0] or "downloaded_file"
                self.after(0, lambda u=url, f=filename: self.catch_from_chrome(u, mtype="generic", ptitle=f))

        threading.Thread(target=worker, daemon=True).start()

    def update_thumb_ui(self, title, platform, meta, thumb_url):
        self.video_title.configure(text=title)
        self.platform_lbl.configure(text=f"📺 {platform}")
        self.video_meta.configure(text=meta)
        self.active_badge.configure(text="🎯 LINK CAPTURED", text_color=C_GREEN)
        self.status_desc.configure(text="Ready to download", text_color=C_MUTED)

        if thumb_url:
            def load_img():
                try:
                    res = requests.get(thumb_url, timeout=5)
                    img = Image.open(BytesIO(res.content))
                    img = img.resize((240, 135), Image.Resampling.LANCZOS)
                    ctk_img = ctk.CTkImage(img, size=(240, 135))
                    self.after(0, lambda: self.thumb_lbl.configure(image=ctk_img, text=""))
                except: pass
            threading.Thread(target=load_img, daemon=True).start()

    def reset_status(self):
        self.active_badge.configure(text="🛡️ SCOUT ACTIVE", text_color=C_GREEN)
        self.status_desc.configure(text="Monitoring browser for videos...", text_color=C_MUTED)

    def listen_to_clipboard(self):
        last = pyperclip.paste().strip()
        while True:
            c = pyperclip.paste().strip()
            if c != last and len(c) < 500:
                if "http" in c or c.startswith("magnet:"):
                    self.after(0, lambda u=c: self.fetch_metadata(u))
                    last = c
            time.sleep(1)

    def catch_from_chrome(self, url, mtype="video", ptitle="", cookies="", referrer=""): 
        self.show_window()
        
        # Deduplicate simultaneous identical requests (e.g. user manual click + extension background intercept)
        import time
        now = time.time()
        if not hasattr(self, 'recent_urls'): self.recent_urls = {}
        if url in self.recent_urls and now - self.recent_urls[url] < 3:
            self.add_log(f"Ignored duplicate request for: {url}")
            return
        self.recent_urls[url] = now

        if mtype in ["generic", "torrent"]:
            if not ptitle: ptitle = url.split('/')[-1].split('?')[0] or "downloaded_file"
            self.add_to_logic(mtype, auto_url=url, ptitle=ptitle, cookies=cookies, referrer=referrer)
            return
            
        generic_exts = ['.zip', '.exe', '.pdf', '.iso', '.rar', '.7z', '.tar', '.gz', '.apk', '.msi', '.msix', '.bin', '.img', '.mp4', '.mkv', '.avi', '.webm', '.mp3', '.wav', '.flac', '.aac', '.ogg', '.mov', '.flv', '.dmg', '.pkg']
        if any(url.lower().split('?')[0].endswith(ext) for ext in generic_exts):
            if not ptitle: ptitle = url.split('/')[-1].split('?')[0] or "downloaded_file"
            self.add_to_logic("generic", auto_url=url, ptitle=ptitle, cookies=cookies, referrer=referrer)
            return

        if mtype in ["video", "audio"]:
            self.fetch_metadata(url)
            self.add_to_logic(mtype, auto_url=url, ptitle=ptitle, cookies=cookies, referrer=referrer)

    def handle_local_audio_picker(self):
        filepath = filedialog.askopenfilename(title="Select Media File", filetypes=[("Media Files", "*.mp4 *.mkv *.webm *.avi *.mov *.flv *.mp3 *.wav *.aac *.ogg *.flac *.m4a"), ("All Files", "*.*")])
        if filepath:
            title = os.path.basename(filepath)
            self.add_to_queue(filepath, "local_audio", title)
            self.switch_page("Home")
            self.after(100, lambda: self.main_scroll._parent_canvas.yview_moveto(1.0))

    def handle_torrent_picker(self):
        filepath = filedialog.askopenfilename(title="Select Torrent File", filetypes=[("Torrent Files", "*.torrent"), ("All Files", "*.*")])
        if filepath:
            title = os.path.basename(filepath)
            self.add_to_queue(filepath, "torrent", title)
            self.switch_page("Home")
            self.after(100, lambda: self.main_scroll._parent_canvas.yview_moveto(1.0))

    def add_to_queue(self, url, file_type, title="", cookies="", referrer=""):
        self.dl_queue.put((title, url, file_type, "", cookies, referrer))
        with self.pending_lock:
            self.pending_list.append(title)
        self.update_pending_ui()

    def add_to_logic(self, mode, auto_url=None, ptitle=None, cookies="", referrer=""):
        url = auto_url or self.url_entry.get().strip()
        if not url: return
        
        if not auto_url or self.url_entry.get().strip() == auto_url:
            self.url_entry.delete(0, 'end')
            
        self.active_badge.configure(text="⚡ PREPARING...", text_color=C_PURPLE)
        self.status_desc.configure(text="Fetching queue details...", text_color=C_MUTED)
        
        self.switch_page("Home")
        self.after(100, lambda: self.main_scroll._parent_canvas.yview_moveto(1.0))
        
        threading.Thread(target=self._process_url_for_queue, args=(url, mode, ptitle, True, cookies, referrer), daemon=True).start()

    def cancel_all(self):
        with self.pending_lock:
            self.pending_list.clear()
            if hasattr(self, 'later_list'): self.later_list.clear()
        self.update_pending_ui()
        for widget in self.queue_container.winfo_children():
            if isinstance(widget, DownloadRow):
                widget.cancel()

    def _process_url_for_queue(self, url, mode, ptitle="", start_now=True, cookies="", referrer=""):
        if mode in ["image", "subtitle", "torrent", "generic"]:
            filename = ptitle if ptitle else (url.split('/')[-1].split('?')[0] or "downloaded_file")
            if mode == "torrent" and url.startswith("magnet:"):
                filename = "Magnet Link"
            with self.pending_lock:
                if start_now:
                    self.pending_list.append(filename)
                    self.dl_queue.put((filename, url, mode, ptitle, cookies, referrer))
                else:
                    if not hasattr(self, 'later_list'): self.later_list = []
                    self.later_list.append({"title": filename, "url": url, "mode": mode, "pt": ptitle, "cookies": cookies, "referrer": referrer})
            self.after(0, self.update_pending_ui)
            self.after(0, self.reset_status)
            return

        if mode in ["video", "audio"] and 'youtube' in url.lower() and 'list=' in url and 'watch' in url.lower():
            try:
                list_id = url.split('list=')[1].split('&')[0]
                if list_id and not list_id.startswith('RD'):
                    url = f"https://www.youtube.com/playlist?list={list_id}"
            except: pass

        try:
            info = None
            try:
                opts = {'quiet': True, 'extract_flat': True, 'cookiesfrombrowser': ('chrome',)}
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False)
            except Exception as e:
                self.add_log(f"Cookies failed in queue: {e}, trying without cookies...")
                opts = {'quiet': True, 'extract_flat': True}
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                
            if 'entries' in info:
                entries = list(info['entries'])
                playlist_title = info.get('title')
                if not playlist_title: playlist_title = "Playlist"
            else:
                entries = [info]
                # Force empty playlist_title so single files don't get put in their own subfolder
                playlist_title = ""
                
            with self.pending_lock:
                for entry in entries:
                    title = entry.get('title', 'Unknown File')
                    
                    if 'entries' not in info:
                        entry_url = url
                    else:
                        entry_url = entry.get('url', url)
                        if not entry_url.startswith('http'):
                            if 'youtube' in url.lower() or 'youtu.be' in url.lower():
                                entry_url = f"https://www.youtube.com/watch?v={entry_url}"
                            else:
                                entry_url = url
                                
                    if start_now:
                        self.pending_list.append(title)
                        self.dl_queue.put((title, entry_url, mode, playlist_title, cookies, referrer))
                    else:
                        if not hasattr(self, 'later_list'): self.later_list = []
                        self.later_list.append({"title": title, "url": entry_url, "mode": mode, "pt": playlist_title, "cookies": cookies, "referrer": referrer})
                    
            self.after(0, self.update_pending_ui)
            self.after(0, self.reset_status)
        except Exception as e:
            self.add_log(f"Queue Error: {e}")
            self.after(0, self.reset_status)



    def update_pending_ui(self):
        with self.pending_lock:
            count = len(getattr(self, 'pending_list', [])) + len(getattr(self, 'later_list', []))
            if count == 0:
                self.pending_lbl.configure(text="")
                if hasattr(self, 'nav_badges') and "Queue" in self.nav_badges:
                    self.nav_badges["Queue"].place_forget()
            else:
                self.pending_lbl.configure(text=f"⏳ {count} upcoming items waiting (Check Queue tab)")
                if hasattr(self, 'nav_badges') and "Queue" in self.nav_badges:
                    disp = "99+" if count > 99 else str(count)
                    self.nav_badges["Queue"].configure(text=disp)
                    self.nav_badges["Queue"].place(relx=0.90, rely=0.5, anchor="e")
                
        if self.page_queue.winfo_ismapped():
            self.refresh_queue()

    def refresh_queue(self):
        for widget in self.queue_list_container.winfo_children():
            widget.destroy()
            
        with self.pending_lock:
            combined = getattr(self, 'pending_list', []) + getattr(self, 'later_list', [])
            if not combined:
                ctk.CTkLabel(self.queue_list_container, text="No upcoming downloads.", font=("Inter", 12), text_color=C_MUTED).pack(pady=20)
                return
                
            display_list = combined[:10]
            for i, item in enumerate(display_list):
                row = ctk.CTkFrame(self.queue_list_container, fg_color=C_PANEL, corner_radius=12)
                row.pack(fill="x", pady=5)
                
                num_lbl = ctk.CTkLabel(row, text=str(i+1), font=("Inter", 12, "bold"), text_color=C_PURPLE, width=30)
                num_lbl.pack(side="left", padx=10, pady=12)
                
                is_later = isinstance(item, dict)
                title = item["title"] if is_later else item
                
                ctk.CTkLabel(row, text=title[:50] + ("..." if len(title)>50 else ""), font=("Inter", 12), text_color=C_TEXT).pack(side="left", padx=5, pady=12)
                
                btn_frame = ctk.CTkFrame(row, fg_color="transparent")
                btn_frame.pack(side="right", padx=15, pady=12)
                
                if is_later:
                    ctk.CTkButton(btn_frame, text="Start", width=60, fg_color=C_GREEN, hover_color="#059669", text_color="#fff",
                                  command=lambda it=item: self.start_later(it)).pack(side="left", padx=(0, 5))
                
                ctk.CTkButton(btn_frame, text="Cancel", width=60, fg_color="transparent", text_color=C_RED, hover_color="#451a1a", 
                              command=lambda it=item, isl=is_later: self.cancel_pending(it, isl)).pack(side="left")
                              
            remaining = len(combined) - 10
            if remaining > 0:
                ctk.CTkLabel(self.queue_list_container, text=f"...and {remaining} more items in queue.", font=("Inter", 12, "italic"), text_color=C_MUTED).pack(pady=20)

    def start_later(self, item):
        with self.pending_lock:
            if item in self.later_list:
                self.later_list.remove(item)
                self.pending_list.append(item["title"])
                self.dl_queue.put((item["title"], item["url"], item["mode"], item["pt"]))
        self.update_pending_ui()

    def cancel_pending(self, item, is_later=False):
        with self.pending_lock:
            if is_later:
                if item in self.later_list:
                    self.later_list.remove(item)
            else:
                if item in self.pending_list:
                    self.pending_list.remove(item)
        self.update_pending_ui()

    def download_worker(self):
        while True: 
            title, url, mode, pt, cookies, referrer = self.dl_queue.get()
            
            should_download = False
            with self.pending_lock:
                if title in self.pending_list:
                    self.pending_list.remove(title)
                    should_download = True
            
            if not should_download:
                self.dl_queue.task_done()
                continue
                
            self.after(0, self.update_pending_ui)
            
            row_ui = [None]
            def create_ui():
                self.empty_q.pack_forget()
                r = DownloadRow(self.queue_container, title, mode, url=url, cookies=cookies, referrer=referrer)
                r.pack(fill="x", padx=10, pady=5)
                row_ui[0] = r
                if mode == "torrent":
                    self.torrent_state[url] = {'title': title, 'status': 'downloading'}
                    save_torrent_state(self.torrent_state)
            
            self.after(0, create_ui)
            
            while row_ui[0] is None: time.sleep(0.1)
            self.run_dl(url, mode, row_ui[0], pt)
            self.dl_queue.task_done()

    def run_dl(self, url, mode, row_ui, playlist_title):
        if mode == "generic":
            self.run_generic_dl(url, row_ui)
            return
            
        if mode == "local_audio":
            self.run_local_ffmpeg(url, row_ui)
            return

        if mode == "torrent":
            self.run_torrent_dl(url, row_ui)
            return

        base_folders = {"video": "Videos", "audio": "Audio", "image": "Images", "subtitle": "Subtitles"}
        folder_name = base_folders.get(mode, "Downloads")
        
        target_dir = os.path.join(self.save_path, folder_name)
        if playlist_title:
            pt_clean = "".join([c for c in playlist_title if c.isalnum() or c in ' -_']).strip()
            if not pt_clean: pt_clean = "Playlist_Folder"
            target_dir = os.path.join(target_dir, pt_clean)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)
            
        if mode in ["image", "subtitle"]:
            self.run_direct_dl(url, mode, row_ui, target_dir)
            return

        ff_dir = os.path.join(get_app_dir(), "ffmpeg", "bin")
        q = {"4K":"2160","1080p":"1080","720p":"720","480p":"480"}.get(self.res_var.get(), "1080")
        
        def hook(d):
            if d.get('filename') and not hasattr(row_ui, 'dl_filename'):
                row_ui.dl_filename = os.path.basename(d['filename'])
            if row_ui.stop_flag: raise Exception("USER_STOP")
            if d['status'] == 'downloading':
                try:
                    p = d.get('_percent_str', '0%')
                    ansi = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
                    p_clean = float(ansi.sub('', p).strip().replace('%',''))
                    speed = ansi.sub('', d.get('_speed_str', '0MiB/s')).strip()
                    total = ansi.sub('', d.get('_total_bytes_str', d.get('_estimate_bytes_str', '--'))).strip()
                    eta = ansi.sub('', d.get('_eta_str', '--')).strip()
                    
                    self.after(0, lambda: row_ui.bar.set(p_clean/100))
                    self.after(0, lambda: row_ui.pct_lbl.configure(text=f"{p_clean}%"))
                    self.after(0, lambda: row_ui.size_lbl.configure(text=f"{speed}   {total}   ETA: {eta}"))
                    
                    row_ui.meta_speed = speed
                    row_ui.meta_current = p_clean
                    row_ui.meta_total = total
                    row_ui.meta_eta = eta
                    
                    filename = d.get('filename')
                    if filename:
                        basename = os.path.basename(filename)
                        row_ui.dl_filename = basename
                        if "Unknown" in row_ui.title_lbl.cget("text"):
                            name_no_ext = os.path.splitext(basename)[0]
                            icon = "🎥 " if mode == "video" else "🎵 "
                            self.after(0, lambda n=name_no_ext: row_ui.title_lbl.configure(text=f"{icon}{n[:30]}..."))
                    
                    self.after(0, lambda: self.speed_lbl.configure(text=f"{speed}\nDownload Speed"))
                except: pass
            elif d['status'] == 'finished':
                filename = d.get('filename')
                info = d.get('info_dict', {})
                thumb = info.get('thumbnail')
                if filename:
                    self.after(0, lambda f=filename, t=thumb, u=url, m=mode: self.add_to_history(f, t, u, m))

        outtmpl = os.path.join(target_dir, '%(title)s.%(ext)s')
            
        opts = {'ffmpeg_location': ff_dir, 'outtmpl': outtmpl, 'progress_hooks': [hook], 'quiet': True, 'noplaylist': True, 'cookiesfrombrowser': ('chrome',)}
        
        if mode == "video":
            v_fmt = self.vid_fmt_var.get().lower() if hasattr(self, 'vid_fmt_var') else 'mp4'
            opts.update({'format': f'bestvideo[height<={q}]+bestaudio/best[height<={q}]/best', 'merge_output_format': v_fmt})
        else:
            fmt = self.fmt_var.get().lower()
            opts.update({'format': 'bestaudio/best', 'postprocessors': [{'key': 'FFmpegExtractAudio','preferredcodec': fmt,'preferredquality': '320'}]})

        try:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
            except Exception as e:
                if "USER_STOP" in str(e): raise e
                self.add_log(f"Cookies failed in run_dl: {e}, trying without cookies...")
                opts.pop('cookiesfrombrowser', None)
                with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([url])
                
            self.total_scouted += 1
            self.after(0, lambda: self.scout_count_lbl.configure(text=f"Scouted\n{self.total_scouted}"))
            self.after(0, row_ui.complete)
        except Exception as e:
            if "USER_STOP" in str(e):
                self.add_log("Download cancelled by user.")
                try:
                    import time
                    if hasattr(row_ui, 'dl_filename') and row_ui.dl_filename:
                        base = os.path.splitext(row_ui.dl_filename)[0]
                        for f in os.listdir(target_dir):
                            if f.startswith(base) and (f.endswith('.part') or f.endswith('.ytdl') or f.endswith('.temp')):
                                fp = os.path.join(target_dir, f)
                                for _ in range(20):
                                    try:
                                        if os.path.exists(fp): os.remove(fp)
                                        break
                                    except: time.sleep(0.1)
                    if playlist_title:
                        for f in os.listdir(target_dir):
                            if f.endswith('.part') or f.endswith('.ytdl') or f.endswith('.temp'):
                                fp = os.path.join(target_dir, f)
                                for _ in range(20):
                                    try:
                                        if os.path.exists(fp): os.remove(fp)
                                        break
                                    except: time.sleep(0.1)
                        for _ in range(20):
                            try:
                                if os.path.exists(target_dir) and not os.listdir(target_dir): 
                                    os.rmdir(target_dir)
                                break
                            except: time.sleep(0.1)
                except: pass
            else:
                self.add_log(f"FFmpeg Error: {e}")
                self.after(0, lambda: row_ui.pct_lbl.configure(text="Error", text_color=C_RED))
                self.after(1000, row_ui.remove_self)

    def run_direct_dl(self, url, mode, row_ui, target_dir):
        try:
            self.after(0, lambda: row_ui.title_lbl.configure(text=f"⬇️ {row_ui.title_lbl.cget('text')}"))
            self.after(0, lambda: row_ui.bar.set(0.5))
            self.after(0, lambda: row_ui.pct_lbl.configure(text="Downloading..."))
            
            res = requests.get(url, stream=True, timeout=10)
            res.raise_for_status()
            
            filename = url.split('/')[-1].split('?')[0] or f"downloaded_{mode}"
            if '.' not in filename: filename += ".png" if mode == "image" else ".srt"
            
            out_path = os.path.join(target_dir, filename)
            with open(out_path, 'wb') as f:
                for chunk in res.iter_content(chunk_size=8192):
                    if row_ui.stop_flag: raise Exception("USER_STOP")
                    if chunk: f.write(chunk)
            
            self.after(0, lambda: row_ui.bar.set(1.0))
            self.after(0, lambda: row_ui.pct_lbl.configure(text="100%"))
            self.total_scouted += 1
            self.after(0, lambda: self.scout_count_lbl.configure(text=f"Scouted\n{self.total_scouted}"))
            self.after(0, row_ui.complete)
            self.after(0, lambda f=out_path, u=url, m=mode: self.add_to_history(f, None, u, m))
        except Exception as e:
            if "USER_STOP" not in str(e):
                self.add_log(f"Direct DL Error: {e}")
                self.after(0, lambda: row_ui.pct_lbl.configure(text="Error", text_color=C_RED))
                self.after(1000, row_ui.remove_self)

    def run_torrent_dl(self, url, row_ui):
        aria2 = os.path.join(get_app_dir(), "aria2", "aria2c.exe")
        if not os.path.exists(aria2): aria2 = "aria2c"
        
        target_dir = os.path.join(self.save_path, "Torrents")
        os.makedirs(target_dir, exist_ok=True)
        
        try:
            self.after(0, lambda: row_ui.pct_lbl.configure(text="Connecting..."))
            self.after(0, lambda: row_ui.bar.set(0))
            
            cmd = [aria2, "--dir", target_dir, "--summary-interval=1", "--file-allocation=none", 
                   "--bt-max-peers=100", "--enable-dht=true", "--bt-enable-lpd=true", "--seed-time=0", 
                   "--check-integrity=true", "--bt-save-metadata=true", url]
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=flags, text=True, bufsize=1)
            
            import re
            prog_re = re.compile(r'([\d.]+[a-zA-Z]+)/([\d.]+[a-zA-Z]+)\(([\d.]+)%\).*DL:([\d.]+[a-zA-Z]+)(?:.*?ETA:([a-zA-Z0-9:]+))?')
            
            dl_name = None
            for line in iter(proc.stdout.readline, ''):
                if row_ui.stop_flag:
                    proc.kill()
                    try: proc.wait(timeout=2)
                    except: pass
                    if dl_name:
                        import shutil, time
                        target_path = os.path.join(target_dir, dl_name)
                        for _ in range(10):
                            try:
                                if os.path.isdir(target_path): shutil.rmtree(target_path)
                                elif os.path.exists(target_path): os.remove(target_path)
                                break
                            except: time.sleep(0.5)
                        for _ in range(10):
                            try:
                                if os.path.exists(target_path + ".aria2"): os.remove(target_path + ".aria2")
                                break
                            except: time.sleep(0.5)
                        for _ in range(10):
                            try:
                                if os.path.exists(target_path + ".torrent"): os.remove(target_path + ".torrent")
                                break
                            except: time.sleep(0.5)
                    raise Exception("USER_STOP")
                if getattr(row_ui, 'pause_flag', False):
                    proc.terminate()
                    raise Exception("USER_PAUSE")
                
                if "[NOTICE]" in line or "[INFO]" in line:
                    parts = line.split("] ", 1)
                    if len(parts) > 1:
                        msg = parts[1].strip()
                        if msg and not msg.startswith("Download complete") and "CUID" not in msg:
                            disp_msg = (msg[:28] + "..") if len(msg) > 30 else msg
                            self.after(0, lambda m=disp_msg: row_ui.pct_lbl.configure(text=m))

                if "FILE:" in line or "Name:" in line:
                    raw = line.split("FILE:")[-1] if "FILE:" in line else line.split("Name:")[-1]
                    path = raw.strip()
                    if path:
                        try:
                            rel_path = os.path.relpath(path, target_dir)
                            extracted_name = rel_path.split(os.sep)[0]
                            
                            if extracted_name and extracted_name != dl_name and not extracted_name.endswith('.torrent') and not extracted_name.startswith('.'):
                                dl_name = extracted_name
                                row_ui.dl_name = dl_name
                                if url in self.torrent_state:
                                    self.torrent_state[url]['dl_name'] = dl_name
                                    save_torrent_state(self.torrent_state)
                                
                                disp_name = dl_name if len(dl_name) <= 35 else dl_name[:32] + "..."
                                self.after(0, lambda n=disp_name: row_ui.title_lbl.configure(text=f"🧲 {n}"))
                        except:
                            pass
                
                m = prog_re.search(line)
                if m:
                    current, total, pct, speed, eta = m.groups()
                    eta = eta if eta else "--:--"
                    row_ui.meta_current = current
                    row_ui.meta_total = total
                    row_ui.meta_speed = speed
                    row_ui.meta_eta = eta
                    try:
                        p_clean = float(pct)
                        self.after(0, lambda p=p_clean: row_ui.bar.set(p/100))
                        self.after(0, lambda p=p_clean: row_ui.pct_lbl.configure(text=f"{p}%"))
                        self.after(0, lambda s=speed, t=total, e=eta: row_ui.size_lbl.configure(text=f"{s}/s   {t}   ETA: {e}"))
                        self.after(0, lambda s=speed: self.speed_lbl.configure(text=f"{s}/s\nDownload Speed"))
                    except: pass

            proc.wait()
            if proc.returncode != 0:
                raise Exception(f"aria2c failed with code {proc.returncode}")
                
            self.after(0, lambda: row_ui.bar.set(1))
            self.after(0, row_ui.complete)
            self.after(0, lambda u=url: self.add_to_history(target_dir, None, u, "torrent"))
            
            if url in self.torrent_state:
                del self.torrent_state[url]
                save_torrent_state(self.torrent_state)
        except Exception as e:
            if "USER_PAUSE" in str(e):
                self.add_log("Torrent paused.")
            elif "USER_STOP" not in str(e):
                self.add_log(f"Torrent Error: {e}")
                self.after(0, lambda: row_ui.pct_lbl.configure(text="Error", text_color=C_RED))
                self.after(0, lambda: getattr(row_ui, 'cancel_btn', row_ui.cancel_btn).configure(text="✖", command=row_ui.remove_self))
                self.after(1000, row_ui.remove_self)
                if url in self.torrent_state:
                    del self.torrent_state[url]
                    save_torrent_state(self.torrent_state)
        finally:
            try:
                saved_dir = os.path.join(target_dir, "Saved Torrents")
                os.makedirs(saved_dir, exist_ok=True)
                import shutil
                if url.lower().endswith('.torrent') and os.path.exists(url):
                    safe_name = "".join(c for c in os.path.basename(url) if c.isalnum() or c in " -_.")
                    shutil.copy(url, os.path.join(saved_dir, safe_name))
                else:
                    import re
                    hash_match = re.search(r'urn:btih:([a-zA-Z0-9]+)', url, re.IGNORECASE)
                    if hash_match:
                        info_hash = hash_match.group(1).lower()
                        t_file = os.path.join(target_dir, f"{info_hash}.torrent")
                        if os.path.exists(t_file):
                            safe_name = "".join(c for c in (dl_name or info_hash) if c.isalnum() or c in " -_") + ".torrent"
                            shutil.copy(t_file, os.path.join(saved_dir, safe_name))
            except: pass

    def run_generic_dl(self, url, row_ui):
        aria2 = os.path.join(get_app_dir(), "aria2", "aria2c.exe")
        if not os.path.exists(aria2): aria2 = "aria2c"
        
        base_dir = self.save_path
        ext = os.path.splitext(url.split('?')[0])[1].lower()
        if hasattr(row_ui, 'filename') and row_ui.filename and row_ui.filename != "downloaded_file":
            ext = os.path.splitext(row_ui.filename)[1].lower()
            
        subfolder = "Others"
        if ext in ['.exe', '.msi', '.apk', '.bat']: subfolder = "Programs"
        elif ext in ['.zip', '.rar', '.7z', '.tar', '.gz']: subfolder = "Archives"
        elif ext in ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.csv']: subfolder = "Documents"
        elif ext in ['.iso', '.img', '.bin']: subfolder = "Disk Images"
        elif ext in ['.mp4', '.mkv', '.avi', '.webm', '.mov', '.flv']: subfolder = "Videos"
        elif ext in ['.mp3', '.wav', '.flac', '.aac', '.ogg']: subfolder = "Audio"
        elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg']: subfolder = "Images"
        
        target_dir = os.path.join(base_dir, subfolder)
        os.makedirs(target_dir, exist_ok=True)
        
        filename = getattr(row_ui, 'filename', None)
        
        import urllib.request
        try:
            req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as res:
                url = res.url
                disp = res.headers.get('Content-Disposition', '')
                if 'filename=' in disp:
                    import re
                    m = re.search(r'filename="?([^";]+)"?', disp)
                    if m: filename = m.group(1)
                else:
                    filename = urllib.parse.unquote(url.split('?')[0].split('/')[-1])
        except: pass

        if not filename or filename == "downloaded_file" or len(filename) > 50:
            filename = url.split('/')[-1].split('?')[0] or "downloaded_file"
            
        row_ui.filename = filename
        row_ui.url = url
        icon = "🎬" if row_ui.file_type == "video" else ("🎵" if row_ui.file_type == "audio" else "🗂️")
        self.after(0, lambda: row_ui.title_lbl.configure(text=f"{icon} {filename[:30]}..."))
        
        target_path = os.path.join(target_dir, filename)
        is_resuming = getattr(row_ui, 'dialog_spawned', False)
        
        if os.path.exists(target_path) and not is_resuming:
            ans = self.ask_overwrite(filename)
            if not ans:
                self.after(0, row_ui.remove_self)
                return
            else:
                try: os.remove(target_path)
                except: pass
                try: os.remove(target_path + ".aria2")
                except: pass

        if not getattr(row_ui, 'dialog_spawned', False) and getattr(self, 'show_popups', False):
            self.after(0, lambda: DownloadDialog(self, url, filename, row_ui))
            row_ui.dialog_spawned = True

        try:
            self.after(0, lambda: row_ui.pct_lbl.configure(text="Connecting..."))
            self.after(0, lambda: row_ui.bar.set(0))
            
            cmd = [aria2, "--dir", target_dir, "--summary-interval=1", "--file-allocation=none", 
                   "--max-connection-per-server=16", "--split=16", "--min-split-size=1M",
                   "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
                   "--header=Accept: */*", "--check-certificate=false"]
                   
            cookies = getattr(row_ui, 'cookies', '')
            referrer = getattr(row_ui, 'referrer', '')
            if cookies: cmd.append(f"--header=Cookie: {cookies}")
            if referrer: cmd.append(f"--header=Referer: {referrer}")
            
            cmd.append(url)
                   
            if filename and filename != "downloaded_file":
                cmd.extend(["--out", filename])
                
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=flags, text=True, bufsize=1)
            
            import re
            prog_re = re.compile(r'([\d.]+[a-zA-Z]+)/([\d.]+[a-zA-Z]+)\(([\d.]+)%\).*DL:([\d.]+[a-zA-Z]+)(?:.*?ETA:([a-zA-Z0-9:]+))?')
            
            dl_name = filename
            for line in iter(proc.stdout.readline, ''):
                if row_ui.stop_flag:
                    proc.kill()
                    try: proc.wait(timeout=2)
                    except: pass
                    import shutil, time
                    target_path = os.path.join(target_dir, dl_name)
                    for _ in range(5):
                        try:
                            if os.path.isdir(target_path): shutil.rmtree(target_path)
                            elif os.path.exists(target_path): os.remove(target_path)
                            break
                        except: time.sleep(0.5)
                    for _ in range(5):
                        try:
                            if os.path.exists(target_path + ".aria2"): os.remove(target_path + ".aria2")
                            break
                        except: time.sleep(0.5)
                    raise Exception("USER_STOP")
                if getattr(row_ui, 'pause_flag', False):
                    proc.terminate()
                    raise Exception("USER_PAUSE")
                
                if "[NOTICE]" in line or "[INFO]" in line:
                    parts = line.split("] ", 1)
                    if len(parts) > 1:
                        msg = parts[1].strip()
                        if msg and not msg.startswith("Download complete") and "CUID" not in msg:
                            disp_msg = (msg[:28] + "..") if len(msg) > 30 else msg
                            self.after(0, lambda m=disp_msg: row_ui.pct_lbl.configure(text=m))
                
                m = prog_re.search(line)
                if m:
                    current, total, pct, speed, eta = m.groups()
                    row_ui.meta_current = current
                    row_ui.meta_total = total
                    row_ui.meta_speed = speed
                    row_ui.meta_eta = eta if eta else "--:--"
                    try:
                        p_clean = float(pct)
                        self.after(0, lambda p=p_clean: row_ui.bar.set(p/100))
                        self.after(0, lambda p=p_clean: row_ui.pct_lbl.configure(text=f"{p}%"))
                        self.after(0, lambda s=speed, t=total, e=eta: row_ui.size_lbl.configure(text=f"{s}/s   {t}   ETA: {e if e else '--:--'}"))
                        self.after(0, lambda s=speed: self.speed_lbl.configure(text=f"{s}/s\nDownload Speed"))
                    except: pass

            proc.wait()
            if proc.returncode != 0:
                raise Exception("aria2c failed")
                
            self.after(0, lambda: row_ui.bar.set(1))
            self.after(0, row_ui.complete)
            self.after(0, lambda f=os.path.join(target_dir, dl_name), u=url: self.add_to_history(f, None, u, "generic"))
            row_ui.meta_done = True
            
        except Exception as e:
            if getattr(row_ui, 'stop_flag', False):
                self.add_log("Generic DL stopped by user.")
                self.after(0, row_ui.remove_self)
            elif "USER_PAUSE" in str(e):
                self.add_log("Generic paused.")
            else:
                self.add_log(f"Generic DL Error: {e}")
                self.after(0, lambda: row_ui.pct_lbl.configure(text="Error", text_color=C_RED))
                self.after(0, lambda: getattr(row_ui, 'cancel_btn', row_ui.cancel_btn).configure(text="✖", command=row_ui.remove_self))
                row_ui.meta_error = True

    def run_local_ffmpeg(self, filepath, row_ui):
        ff = os.path.join(get_app_dir(), "ffmpeg", "bin", "ffmpeg.exe" if os.name == 'nt' else "ffmpeg")
        if not os.path.exists(ff): ff = "ffmpeg"
        
        name_no_ext = os.path.splitext(os.path.basename(filepath))[0]
        fmt = self.fmt_var.get().lower()
        out_path = os.path.join(self.save_path, f"{name_no_ext}.{fmt}")
        
        q = self.aud_var.get()
        kbps = q.replace("kbps", "k") if q else "320k"
        
        try:
            self.after(0, lambda: row_ui.pct_lbl.configure(text="Converting..."))
            self.after(0, lambda: row_ui.bar.configure(mode="indeterminate"))
            self.after(0, lambda: row_ui.bar.start())
            
            if fmt == "wav":
                cmd = [ff, "-y", "-i", filepath, "-vn", out_path]
            else:
                cmd = [ff, "-y", "-i", filepath, "-vn", "-b:a", kbps, out_path]
                
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            
            while proc.poll() is None:
                if row_ui.stop_flag:
                    proc.kill()
                    raise Exception("USER_STOP")
                time.sleep(0.1)
                
            if proc.returncode != 0:
                raise Exception("Conversion Failed")
                
            self.after(0, lambda: row_ui.bar.stop())
            self.after(0, lambda: row_ui.bar.configure(mode="determinate"))
            self.after(0, row_ui.complete)
            self.after(0, lambda f=out_path, u=filepath: self.add_to_history(f, None, u, "local_audio"))
        except Exception as e:
            if "USER_STOP" not in str(e):
                self.add_log(f"FFmpeg Error: {e}")
                self.after(0, lambda: row_ui.pct_lbl.configure(text="Error", text_color=C_RED))
                self.after(0, lambda: row_ui.cancel_btn.configure(text="✖", command=row_ui.remove_self))
                self.after(1000, row_ui.remove_self)

    def cleanup_part_files(self):
        try:
            for root, dirs, files in os.walk(self.save_path):
                for f in files:
                    if f.endswith((".part", ".ytdl")):
                        try: os.remove(os.path.join(root, f))
                        except: pass
        except: pass

    def add_log(self, msg): self.log_messages.append(f"[{time.strftime('%H:%M:%S')}] {msg}")

    def ask_overwrite(self, filename):
        import tkinter.messagebox
        import threading
        ans = [False]
        done = threading.Event()
        def show_dialog():
            ans[0] = tkinter.messagebox.askyesno("File Exists", f"The file '{filename}' already exists.\nDo you want to overwrite it?", parent=self)
            done.set()
        self.after(0, show_dialog)
        done.wait()
        return ans[0]
    def open_black_box(self):
        log_win = ctk.CTkToplevel(self)
        log_win.title("Diagnostics")
        log_win.geometry("600x400")
        box = ctk.CTkTextbox(log_win, width=580, height=380, font=("Consolas", 12))
        box.pack(padx=10, pady=10)
        box.insert("0.0", "\n".join(self.log_messages) if self.log_messages else "No logs recorded.")

    def create_tray(self):
        try:
            image = Image.open(resource_path("icon.ico"))
            self.tray_icon = pystray.Icon("Jhatpat", image, "Jhatpat", (item('Show', self.show_window, default=True), item('Exit', self.quit_app)))
            self.tray_icon.run()
        except: pass
    def quit_app(self, icon=None):
        if icon: icon.stop()
        self.quit(); sys.exit()
    def minimize_to_tray(self): self.withdraw()

    def show_window(self, icon=None, item=None):
        self.after(0, self._show_window_internal)
        
    def _show_window_internal(self):
        self.deiconify()
        self.state('normal')
        self.lift()
        self.focus_force()
    
    def load_settings(self):
        self.save_path = os.path.join(os.path.expanduser("~"), "Downloads")
        self.history_db = []
        if os.path.exists(CONFIG_FILE):
            try:
                data = json.load(open(CONFIG_FILE, "r"))
                self.save_path = data.get("path", self.save_path)
                self.history_db = data.get("history", [])
                self.saved_audio_fmt = data.get("audio_fmt", "MP3")
                self.saved_video_fmt = data.get("video_fmt", "MP4")
                self.show_popups = data.get("show_popups", False)
            except: pass
            
    def handle_theme_change(self, choice):
        self.save_settings()
        self.theme_warn_lbl.configure(text="Restart app to apply theme changes.")

    def save_settings(self):
        a_fmt = self.fmt_var.get() if hasattr(self, 'fmt_var') else getattr(self, 'saved_audio_fmt', 'MP3')
        v_fmt = self.vid_fmt_var.get() if hasattr(self, 'vid_fmt_var') else getattr(self, 'saved_video_fmt', 'MP4')
        t_name = self.theme_var.get() if hasattr(self, 'theme_var') else CURRENT_THEME_NAME
        popup_val = self.popup_var.get() if hasattr(self, 'popup_var') else getattr(self, 'show_popups', False)
        with open(CONFIG_FILE, "w") as f: json.dump({"path": self.save_path, "history": self.history_db, "audio_fmt": a_fmt, "video_fmt": v_fmt, "theme": t_name, "show_popups": popup_val}, f)
        
    def open_destination(self): os.startfile(self.save_path)
    def change_destination(self):
        f = filedialog.askdirectory(initialdir=self.save_path)
        if f:
            self.save_path = f
            self.save_settings()
            try: self.path_lbl.configure(text=self.save_path)
            except: pass
            self.add_log(f"Download path changed to: {self.save_path}")


class LightningProgressBar(Canvas):
    def __init__(self, master, width=550, height=60, **kwargs):
        super().__init__(master, width=width, height=height, bg="#161B22", highlightthickness=0, **kwargs)
        self.width = width
        self.height = height
        self.bolt_x = -50
        self.animating = True
        self.status_messages = ["Preparing Downloader...", "Initializing Download Engine...", "Connecting Scout...", "Loading Components..."]
        self.msg_idx = 0
        self.msg_alpha = 255
        self.fade_dir = -2
        self.is_downloading = False
        self.stop_animation = False
        self.progress_pct = 0.0
        
        track_points = []
        for x in range(20, self.width - 19, 2):
            track_points.append(x)
            track_points.append(self.get_y(x))
        self.create_line(*track_points, fill="#2A3038", width=4, capstyle="round", joinstyle="round")
        
        self.trail = []
        self.num_trail_segs = 60
        for i in range(self.num_trail_segs):
            l = self.create_line(-10, -10, -10, -10, fill="#FF9F1A", width=4, capstyle="round", joinstyle="round")
            self.trail.append(l)
            
        self.bolt_text = self.create_text(-10, 25, text="⚡", font=("Segoe UI Emoji", 14), fill="#FF9F1A")
        self.status_text = self.create_text(width//2, 50, text=self.status_messages[0], font=("Inter", 11), fill="#a1a1aa")
        self.pulse_x = 20
        self.pulse_segs = []
        pulse_colors = ["#FFFFFF", "#FFFF99", "#FFCC00", "#FF9900"]
        for c in pulse_colors:
            l = self.create_line(-10, -10, -10, -10, fill=c, width=3, capstyle="round")
            self.pulse_segs.append(l)
        
        self.animate()

    def get_y(self, x):
        return 25
        
    def set(self, value):
        self.progress_pct = max(0.0, min(1.0, value))

    def set_downloading(self, state):
        self.is_downloading = state
        if state:
            self.itemconfig(self.status_text, text="Downloading in progress...")
            self.itemconfig(self.status_text, fill="#10b981")
            self.bolt_x = 20

    def animate(self):
        if self.stop_animation: return
        
        if not self.is_downloading:
            speed = 10
            self.bolt_x += speed
            if self.bolt_x > self.width + 100:
                self.bolt_x = 0
            
            trail_len = 100
            for l in self.trail: self.coords(l, -10, -10, -10, -10)
            
            active_segs = 10
            seg_len = trail_len / active_segs
            colors = ["#FF9F1A", "#E68F17", "#CC7E14", "#B36E12", "#995F0F", "#804F0D", "#663F0A", "#4D2F08", "#331F05", "#1A1003"]
            
            for i in range(active_segs):
                x1 = self.bolt_x - (i * seg_len)
                x2 = self.bolt_x - ((i+1) * seg_len)
                if x1 < 20: continue
                cx1 = max(20, min(self.width-20, x1))
                cx2 = max(20, min(self.width-20, x2))
                self.coords(self.trail[i], cx2, self.get_y(cx2), cx1, self.get_y(cx1))
                self.itemconfig(self.trail[i], fill=colors[i % len(colors)])
                
        else:
            target_x = 20 + (self.width - 40) * self.progress_pct
            diff = target_x - self.bolt_x
            self.bolt_x += diff * 0.1
            if abs(self.bolt_x - target_x) < 0.5:
                self.bolt_x = target_x
                
            dist = self.bolt_x - 20
            if dist <= 0:
                for l in self.trail: self.coords(l, -10, -10, -10, -10)
            else:
                active_segs = self.num_trail_segs
                seg_len = dist / active_segs
                for i in range(active_segs):
                    x1 = self.bolt_x - (i * seg_len)
                    x2 = self.bolt_x - ((i+1) * seg_len)
                    cx1 = max(20, min(self.width-20, x1))
                    cx2 = max(20, min(self.width-20, x2))
                    self.coords(self.trail[i], cx2, self.get_y(cx2), cx1, self.get_y(cx1))
                    
                    ratio = i / (active_segs - 1) if active_segs > 1 else 0
                    r = int(255 - (255 - 128) * ratio)
                    g = int(159 - (159 - 79) * ratio)
                    b = int(26 - (26 - 13) * ratio)
                    hex_col = f"#{r:02x}{g:02x}{b:02x}"
                    self.itemconfig(self.trail[i], fill=hex_col)
                    
            if self.progress_pct > 0:
                self.pulse_x += 16
                if self.pulse_x > self.bolt_x:
                    self.pulse_x = 20 - random.randint(50, 600)
                
                if self.pulse_x > 20:
                    pulse_len = 12
                    for i, l in enumerate(self.pulse_segs):
                        x1 = self.pulse_x - (i * pulse_len)
                        x2 = self.pulse_x - ((i+1) * pulse_len)
                        cx1 = max(20, min(self.bolt_x, x1))
                        cx2 = max(20, min(self.bolt_x, x2))
                        if cx1 > cx2 and cx1 > 20:
                            self.coords(l, cx2, 25, cx1, 25)
                        else:
                            self.coords(l, -10, -10, -10, -10)
                else:
                    for l in self.pulse_segs:
                        self.coords(l, -10, -10, -10, -10)

        bx = max(20, min(self.width-20, self.bolt_x))
        if self.bolt_x < 20 or self.bolt_x > self.width-20:
            self.coords(self.bolt_text, -50, -50)
        else:
            self.coords(self.bolt_text, bx, self.get_y(bx))
        
        if not self.is_downloading:
            self.msg_alpha += self.fade_dir
            if self.msg_alpha <= 70:
                self.fade_dir = 2
                self.msg_idx = (self.msg_idx + 1) % len(self.status_messages)
                self.itemconfig(self.status_text, text=self.status_messages[self.msg_idx])
            elif self.msg_alpha >= 255:
                self.fade_dir = -2
                
            val = int(self.msg_alpha)
            hex_val = f"#{val:02x}{val:02x}{val:02x}"
            self.itemconfig(self.status_text, fill=hex_val)
        
        self.after(16, self.animate)
        
    def stop(self):
        self.stop_animation = True

class DownloadDialog(ctk.CTkToplevel):
    def __init__(self, parent, url, filename, row_ui):
        super().__init__()
        self.parent = parent
        self.url = url
        self.filename = filename
        self.row_ui = row_ui
        
        self.title("Jhatpat Downloader")
        self.geometry("600x360")
        self.configure(fg_color="#18181b")
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", self.hide_window)
        try: self.after(200, lambda: self.iconbitmap(resource_path("icon.ico")))
        except: pass
        
        self.setup_ui()
        self.update_loop()

    def hide_window(self):
        self.withdraw()

    def setup_ui(self):
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=25, pady=20)
        
        info_frame = ctk.CTkFrame(top_frame, fg_color="transparent")
        info_frame.pack(side="left", fill="both", expand=True)
        
        display_title = self.filename if len(self.filename) <= 35 else self.filename[:35] + "..."
        self.title_lbl = ctk.CTkLabel(info_frame, text=display_title, font=("Inter", 18, "bold"), text_color="#ffffff", anchor="w")
        self.title_lbl.pack(fill="x", pady=(5, 5))
        
        self.size_lbl = ctk.CTkLabel(info_frame, text="0 MB / 0 MB (0%)", font=("Inter", 12), text_color="#a1a1aa", anchor="w")
        self.size_lbl.pack(fill="x")
        
        self.url_lbl = ctk.CTkLabel(info_frame, text=self.url[:60] + "...", font=("Inter", 11), text_color="#52525b", anchor="w")
        self.url_lbl.pack(fill="x", pady=(4, 0))

        self.big_pct_lbl = ctk.CTkLabel(top_frame, text="0%", font=("Inter", 32, "bold"), text_color="#10b981", justify="center")
        self.big_pct_lbl.pack(side="right", padx=15)
        
        self.bar = LightningProgressBar(self, width=550, height=60)
        self.bar.pack(fill="x", padx=25, pady=(0, 15))
        
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=20, pady=(0, 20))
        stats_frame.grid_columnconfigure((0,1,2,3), weight=1)
        
        self.time_lbl = self.create_stat_card(stats_frame, "⏱ Time left", "--:--", 0)
        self.dl_lbl = self.create_stat_card(stats_frame, "⬇ Downloaded", "0 MB", 1)
        self.tot_lbl = self.create_stat_card(stats_frame, "📁 Total size", "0 MB", 2)
        self.speed_card = self.create_stat_card(stats_frame, "🚀 Speed", "0 MB/s", 3)
        
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=25, pady=(0, 10))
        
        self.later_btn = ctk.CTkButton(btn_frame, text="Download Later", fg_color="#27272a", hover_color="#3f3f46", command=self.send_to_later)
        self.later_btn.pack(side="left", padx=(0, 10))
        
        self.pause_btn = ctk.CTkButton(btn_frame, text="II Pause", fg_color="#27272a", hover_color="#3f3f46", command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=(0, 10))
        
        ctk.CTkButton(btn_frame, text="⏹ Stop", fg_color="#27272a", hover_color="#dc2626", command=self.stop_dl).pack(side="left")

    def create_stat_card(self, parent, title, val, col):
        f = ctk.CTkFrame(parent, fg_color="#27272a", corner_radius=12)
        f.grid(row=0, column=col, sticky="ew", padx=5)
        ctk.CTkLabel(f, text=title, font=("Inter", 11), text_color="#a1a1aa").pack(pady=(10, 0))
        val_lbl = ctk.CTkLabel(f, text=val, font=("Inter", 14, "bold"), text_color="#f59e0b")
        val_lbl.pack(pady=(2, 10))
        return val_lbl

    def send_to_later(self):
        self.row_ui.cancel()
        if app_instance:
            if not hasattr(app_instance, 'later_list'): app_instance.later_list = []
            pt = getattr(self.row_ui, 'playlist_title', "")
            app_instance.later_list.append({
                "title": self.row_ui.title,
                "url": self.row_ui.url,
                "mode": self.row_ui.file_type,
                "pt": pt
            })
            app_instance.update_pending_ui()
        self.hide_window()

    def toggle_pause(self):
        if getattr(self.row_ui, 'pause_flag', False):
            self.row_ui.resume()
            self.pause_btn.configure(text="II Pause")
        else:
            self.row_ui.toggle_pause()
            self.pause_btn.configure(text="▶ Resume")

    def stop_dl(self):
        self.row_ui.cancel()
        self.destroy()

    def update_loop(self):
        if not self.winfo_exists(): return
        
        try:
            p = self.row_ui.bar.get()
            
            c = getattr(self.row_ui, 'meta_current', '0 MB')
            t = getattr(self.row_ui, 'meta_total', '0 MB')
            pct = self.row_ui.pct_lbl.cget("text")
            spd = getattr(self.row_ui, 'meta_speed', '0 MB')
            eta = getattr(self.row_ui, 'meta_eta', '--:--')
            
            if p == 0:
                c = "0 MB"
                spd = "0 MB"
                eta = "--:--"
            
            if not self.bar.is_downloading:
                if p > 0:
                    self.bar.set_downloading(True)
                    
            self.bar.set(p)
            
            self.size_lbl.configure(text=f"{c} / {t} ({pct})")
            if pct == "Completed":
                self.big_pct_lbl.configure(text="100%")
            elif "%" in pct or pct == "Error":
                self.big_pct_lbl.configure(text=pct)
            else:
                self.big_pct_lbl.configure(text="...")
            
            if spd != '0 MB' and not spd.endswith('/s'): spd = f"{spd}/s"
            self.speed_card.configure(text=spd)
            
            self.dl_lbl.configure(text=c)
            self.tot_lbl.configure(text=t)
            self.time_lbl.configure(text=eta)
            
            if getattr(self.row_ui, 'meta_done', False):
                self.speed_card.configure(text="Done", text_color="#22C55E")
                self.bar.set(1.0)
                self.bar.itemconfig(self.bar.status_text, text="Download Complete", fill="#22C55E")
                self.after(2000, lambda: [self.bar.stop(), self.destroy()])
                return
            elif getattr(self.row_ui, 'meta_error', False):
                self.speed_card.configure(text="Error", text_color="#EF4444")
                self.time_lbl.configure(text="Failed")
                self.bar.stop()
        except: pass
        
        self.after(250, self.update_loop)

if __name__ == "__main__":
    check_single_instance()
    app = JhatpatDownloader()
    app.mainloop()

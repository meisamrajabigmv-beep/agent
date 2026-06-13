"""
ui/main_window.py

پنجره اصلی برنامه با استفاده از CustomTkinter.
نسخه 4.0 - Enterprise Grade با اعمال فوری تنظیمات و معماری MVC

این کلاس مسئول:
- ایجاد پنجره اصلی با منوها و تب‌ها
- مدیریت پنل چت با Dual-AI
- نمایش وضعیت برنامه با چراغ‌های سبز/زرد/قرمز
- اعمال فوری تنظیمات بدون دکمه Save
- کپی متن (آخرین پاسخ، کل چت، متن انتخابی)
- لاگ کامل در تب اختصاصی
- زمان پاسخگویی و متریک‌ها
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
import threading
import os
import sys
import subprocess
import json
import time
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass
from enum import Enum
from collections import deque

# اضافه کردن مسیر پروژه به sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.event_bus import StandardEvents
from core.plugin_base import PluginType


# ========== مدل‌های داده (Data Models) ==========

class AppState(Enum):
    """وضعیت‌های برنامه"""
    IDLE = "idle"
    PROCESSING = "processing"
    ERROR = "error"
    LOADING = "loading"


class AIStatus(Enum):
    """وضعیت AI"""
    IDLE = "idle"
    THINKING = "thinking"
    ERROR = "error"
    OFFLINE = "offline"


@dataclass
class Message:
    """مدل پیام"""
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime
    intent: Optional[str] = None
    latency: Optional[float] = None


@dataclass
class AIConfig:
    """مدل تنظیمات AI"""
    provider: str = "ollama"
    model: str = "qwen3.5:latest"


# ========== کلاس اصلی ==========

class MainWindow:
    """
    پنجره اصلی برنامه با معماری بهبود یافته.
    
    ویژگی‌های نسخه 4.0:
    - اعمال فوری تنظیمات بدون دکمه Save
    - پنل وضعیت AI با چراغ‌های وضعیت
    - زمان پاسخگویی
    - جلوگیری از پاسخ تکراری
    - لاگ کامل در تب اختصاصی
    - بارگذاری خودکار مدل‌های Ollama
    """
    
    # ========== Singleton Pattern ==========
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def get_instance(cls):
        return cls._instance
    
    def __init__(self, core):
        """
        مقداردهی اولیه پنجره اصلی.
        
        Args:
            core: نمونه از کلاس Application (هسته اصلی)
        """
        # جلوگیری از مقداردهی مجدد در Singleton
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        
        self.core = core
        self.event_bus = core.event_bus
        self.settings_manager = core.settings_manager
        
        # وضعیت برنامه
        self._state = AppState.IDLE
        self._state_listeners = []
        
        # تنظیمات ظاهری
        self._load_ui_settings()
        
        # ایجاد پنجره اصلی
        self.root = ctk.CTk()
        self.root.title(f"{core.name} v{core.version}")
        self.root.geometry("1280x800")
        self.root.minsize(900, 600)
        
        # ========== متغیرهای وضعیت ==========
        self.current_tab_id = "chat"
        self.is_processing = False
        self.conversation_history: List[Message] = []
        self.current_chat_id = None
        self.last_response = ""
        
        # متغیرهای جلوگیری از تکرار
        self._last_response_text = None
        self._last_user_message = None
        self._last_response_hash = None
        
        # متریک‌ها
        self._metrics = {
            "total_messages": 0,
            "total_latency": 0.0,
            "avg_latency": 0.0,
            "last_latency": 0.0
        }
        
        # کش برای مدل‌های Ollama
        self._cached_models = []
        self._cache_time = 0
        self._cache_ttl = 30  # ثانیه
        
        # دیکشنری تب‌های اضافی (برای پلاگین‌ها)
        self.extra_tabs: Dict[str, Dict[str, Any]] = {}
        
        # ========== راه‌اندازی UI ==========
        self._setup_ui()
        self._setup_event_handlers()
        self._setup_state_manager()
        
        # پیام خوش‌آمدگویی
        self._add_system_message("به AI Agent Platform خوش آمدید! 🚀\n\nتنظیمات Dual-AI به صورت خودکار ذخیره و اعمال می‌شوند.")
        
        # بارگذاری اولیه مدل‌ها
        self._refresh_ollama_models()
        
        self._log("Main window initialized (v4.0)", "INFO")
    
    # ========== State Management ==========
    
    def _setup_state_manager(self):
        """راه‌اندازی مدیریت وضعیت"""
        self._state_listeners = []
    
    def set_state(self, new_state: AppState):
        """تغییر وضعیت برنامه"""
        old_state = self._state
        self._state = new_state
        
        # به‌روزرسانی نوار وضعیت
        status_text = {
            AppState.IDLE: "آماده",
            AppState.PROCESSING: "در حال پردازش...",
            AppState.ERROR: "خطا",
            AppState.LOADING: "در حال بارگذاری..."
        }.get(new_state, "آماده")
        
        status_color = {
            AppState.IDLE: "🟢",
            AppState.PROCESSING: "🟡",
            AppState.ERROR: "🔴",
            AppState.LOADING: "🟡"
        }.get(new_state, "🟢")
        
        self.status_indicator.configure(text=status_color)
        self.status_label.configure(text=status_text)
        
        # اطلاع به listenerها
        for listener in self._state_listeners:
            listener(old_state, new_state)
    
    def add_state_listener(self, callback):
        """اضافه کردن listener برای تغییر وضعیت"""
        self._state_listeners.append(callback)
    
    # ========== UI Settings ==========
    
    def _load_ui_settings(self):
        """بارگذاری تنظیمات UI از settings_manager"""
        theme = self.settings_manager.get("ui.theme", "dark")
        ctk.set_appearance_mode(theme)
        
        color_theme = self.settings_manager.get("ui.color_theme", "blue")
        ctk.set_default_color_theme(color_theme)
        
        self.font_family = self.settings_manager.get("ui.font_family", "Segoe UI")
        self.font_size = self.settings_manager.get("ui.font_size", 12)
        self.line_spacing = self.settings_manager.get("ui.line_spacing", 5)
        
        # بارگذاری تنظیمات AI از فایل (در صورت نیاز)
        self._ensure_ai_settings_loaded()
    
    def _ensure_ai_settings_loaded(self):
        """اطمینان از بارگذاری تنظیمات AI"""
        chat_model = self.settings_manager.get("ai.chat_model")
        if chat_model is None:
            try:
                settings_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "settings.json")
                if os.path.exists(settings_path):
                    with open(settings_path, 'r', encoding='utf-8') as f:
                        raw_settings = json.load(f)
                    chat_model = raw_settings.get("ai", {}).get("chat_model", "qwen3.5:latest")
                    coding_model = raw_settings.get("ai", {}).get("coding_model", "qwen2.5-coder:1.5b")
                    self.settings_manager.set("ai.chat_model", chat_model)
                    self.settings_manager.set("ai.coding_model", coding_model)
                    print(f"✅ AI settings loaded: chat={chat_model}, coding={coding_model}")
            except Exception as e:
                print(f"⚠️ Error loading AI settings: {e}")
    
    # ========== UI Setup ==========
    
    def _setup_ui(self):
        """طراحی کامل رابط کاربری"""
        
        self._setup_menu()
        
        self.main_frame = ctk.CTkFrame(self.root)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # پنل سمت چپ
        self.left_panel = ctk.CTkFrame(self.main_frame, width=280, corner_radius=10)
        self.left_panel.pack(side="left", fill="y", padx=(0, 10))
        self.left_panel.pack_propagate(False)
        
        # پنل وضعیت AI
        self._setup_ai_status_panel()
        
        # منوی اصلی
        ctk.CTkLabel(
            self.left_panel, 
            text="📂 منوی اصلی", 
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(pady=10)
        
        self._create_tab_button("💬 چت", "chat")
        self._create_tab_button("📜 تاریخچه", "history")
        self._create_tab_button("⚙️ تنظیمات", "settings")
        
        ctk.CTkFrame(self.left_panel, height=2, fg_color="#333333").pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(
            self.left_panel, 
            text="🔌 افزونه‌ها", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=15, pady=(0, 5))
        
        self.plugins_buttons_frame = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        self.plugins_buttons_frame.pack(fill="x", padx=10, pady=5)
        
        self._setup_status_bar()
        
        # پنل سمت راست
        self.right_panel = ctk.CTkFrame(self.main_frame, corner_radius=10)
        self.right_panel.pack(side="right", fill="both", expand=True)
        
        self.tab_header = ctk.CTkFrame(self.right_panel, height=45, corner_radius=0, fg_color="#1a1a2e")
        self.tab_header.pack(fill="x", padx=0, pady=0)
        self.tab_title_label = ctk.CTkLabel(
            self.tab_header, 
            text="💬 گفتگوی هوشمند", 
            font=ctk.CTkFont(size=16, weight="bold")
        )
        self.tab_title_label.pack(side="left", padx=15)
        
        self.content_stack = ctk.CTkFrame(self.right_panel, corner_radius=8)
        self.content_stack.pack(fill="both", expand=True, padx=10, pady=10)
        
        self._setup_chat_tab()
        self._setup_history_tab()
        self._setup_settings_tab()
        
        self._show_tab("chat")
    
    def _setup_menu(self):
        """ساخت منوی اصلی"""
        self.menu_bar = tk.Menu(self.root)
        self.root.config(menu=self.menu_bar)
        
        file_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="🔄 New Chat", command=self.new_chat)
        file_menu.add_command(label="📁 Open Workspace", command=self.open_workspace)
        file_menu.add_separator()
        file_menu.add_command(label="⚙️ Settings", command=self.show_settings_tab)
        file_menu.add_separator()
        file_menu.add_command(label="💾 Save Conversation", command=self.save_conversation_to_file)
        file_menu.add_separator()
        file_menu.add_command(label="🧠 Show Memory Stats", command=self.show_memory_stats)
        file_menu.add_separator()
        file_menu.add_command(label="▶️ Run Last Code", command=self.run_last_code)
        file_menu.add_separator()
        file_menu.add_command(label="🚪 Exit", command=self.on_closing)
        
        edit_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Edit", menu=edit_menu)
        edit_menu.add_command(label="📋 Copy Last Response", command=self.copy_last_response)
        edit_menu.add_command(label="📋 Copy All Chat", command=self.copy_all_chat)
        edit_menu.add_separator()
        edit_menu.add_command(label="🗑️ Clear Chat", command=self.clear_chat_display)
        
        view_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="View", menu=view_menu)
        view_menu.add_command(label="🎨 Toggle Theme", command=self.toggle_theme)
        view_menu.add_command(label="📏 Increase Font", command=self.increase_font)
        view_menu.add_command(label="📏 Decrease Font", command=self.decrease_font)
        
        help_menu = tk.Menu(self.menu_bar, tearoff=0)
        self.menu_bar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="📖 Documentation", command=self.show_documentation)
        help_menu.add_command(label="ℹ️ About", command=self.show_about)
    
    def _create_tab_button(self, text: str, tab_id: str):
        """ساخت دکمه برای هر تب"""
        btn = ctk.CTkButton(
            self.left_panel,
            text=text,
            command=lambda: self._show_tab(tab_id),
            height=40,
            font=ctk.CTkFont(size=13),
            fg_color="transparent",
            hover_color="#2d2d3d",
            anchor="w"
        )
        btn.pack(fill="x", padx=10, pady=2)
        
        if not hasattr(self, '_tab_buttons'):
            self._tab_buttons = {}
        self._tab_buttons[tab_id] = btn
    
    def _setup_status_bar(self):
        """ساخت نوار وضعیت پایین صفحه"""
        self.status_frame = ctk.CTkFrame(self.left_panel, corner_radius=8, fg_color="#1a1a2e")
        self.status_frame.pack(fill="x", padx=10, pady=10, side="bottom")
        
        self.status_indicator = ctk.CTkLabel(self.status_frame, text="🟢", font=ctk.CTkFont(size=12))
        self.status_indicator.pack(side="left", padx=5)
        
        self.status_label = ctk.CTkLabel(
            self.status_frame, 
            text="آماده", 
            font=ctk.CTkFont(size=11),
            anchor="w"
        )
        self.status_label.pack(side="left", padx=5, fill="x", expand=True)
        
        # دریافت مدل‌ها از تنظیمات
        chat_model = self.settings_manager.get("ai.chat_model", "qwen3.5:latest")
        coding_model = self.settings_manager.get("ai.coding_model", "qwen2.5-coder:1.5b")
        
        self.model_label = ctk.CTkLabel(
            self.status_frame, 
            text=f"💬 {chat_model[:12]} | 💻 {coding_model[:12]}", 
            font=ctk.CTkFont(size=10),
            text_color="#888888"
        )
        self.model_label.pack(side="right", padx=5)
    
    # ========== AI Status Panel ==========
    
    def _setup_ai_status_panel(self):
        """ساخت پنل نمایش وضعیت AI در سمت چپ"""
        
        self.ai_status_frame = ctk.CTkFrame(self.left_panel, corner_radius=10, fg_color="#1a1a2e")
        self.ai_status_frame.pack(fill="x", padx=10, pady=(5, 10))
        
        ctk.CTkLabel(
            self.ai_status_frame, 
            text="🤖 وضعیت AI", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=10, pady=(10, 5))
        
        # AI مکالمه
        self.chat_status_frame = ctk.CTkFrame(self.ai_status_frame, fg_color="transparent")
        self.chat_status_frame.pack(fill="x", padx=10, pady=3)
        
        self.chat_status_led = ctk.CTkLabel(
            self.chat_status_frame, 
            text="🟢", 
            font=ctk.CTkFont(size=14)
        )
        self.chat_status_led.pack(side="left", padx=5)
        
        self.chat_status_label = ctk.CTkLabel(
            self.chat_status_frame, 
            text="💬 AI مکالمه", 
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w"
        )
        self.chat_status_label.pack(side="left", fill="x", expand=True)
        
        self.chat_provider_label = ctk.CTkLabel(
            self.ai_status_frame, 
            text="", 
            font=ctk.CTkFont(size=10),
            text_color="#888888",
            anchor="w"
        )
        self.chat_provider_label.pack(fill="x", padx=(45, 10), pady=2)
        
        # AI کدنویسی
        self.coding_status_frame = ctk.CTkFrame(self.ai_status_frame, fg_color="transparent")
        self.coding_status_frame.pack(fill="x", padx=10, pady=3)
        
        self.coding_status_led = ctk.CTkLabel(
            self.coding_status_frame, 
            text="🟢", 
            font=ctk.CTkFont(size=14)
        )
        self.coding_status_led.pack(side="left", padx=5)
        
        self.coding_status_label = ctk.CTkLabel(
            self.coding_status_frame, 
            text="💻 AI کدنویسی", 
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w"
        )
        self.coding_status_label.pack(side="left", fill="x", expand=True)
        
        self.coding_provider_label = ctk.CTkLabel(
            self.ai_status_frame, 
            text="", 
            font=ctk.CTkFont(size=10),
            text_color="#888888",
            anchor="w"
        )
        self.coding_provider_label.pack(fill="x", padx=(45, 10), pady=2)
        
        self._update_ai_status_display()
    
    def _update_ai_status_display(self):
        """به‌روزرسانی نمایش وضعیت AI در پنل چپ"""
        chat_provider = self.settings_manager.get("ai.chat_provider", "ollama")
        chat_model = self.settings_manager.get("ai.chat_model", "qwen3.5:latest")
        coding_provider = self.settings_manager.get("ai.coding_provider", "ollama")
        coding_model = self.settings_manager.get("ai.coding_model", "qwen2.5-coder:1.5b")
        
        self.chat_provider_label.configure(text=f"{chat_provider} / {chat_model}")
        self.coding_provider_label.configure(text=f"{coding_provider} / {coding_model}")

    def set_chat_status(self, status: str, message: str = ""):
        """تنظیم وضعیت AI مکالمه"""
        led_map = {"idle": "🟢", "thinking": "🟡", "error": "🔴", "offline": "⚪"}
        self.chat_status_led.configure(text=led_map.get(status, "🟢"))
        if message:
            self.chat_status_label.configure(text=f"💬 {message}")
        else:
            self.chat_status_label.configure(text="💬 AI مکالمه")

    def set_coding_status(self, status: str, message: str = ""):
        """تنظیم وضعیت AI کدنویسی"""
        led_map = {"idle": "🟢", "thinking": "🟡", "error": "🔴", "offline": "⚪"}
        self.coding_status_led.configure(text=led_map.get(status, "🟢"))
        if message:
            self.coding_status_label.configure(text=f"💻 {message}")
        else:
            self.coding_status_label.configure(text="💻 AI کدنویسی")
    
    # ========== Chat Tab ==========
    
    def _setup_chat_tab(self):
        """ساخت تب چت"""
        self.chat_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        self.chat_display = tk.Text(
            self.chat_frame,
            wrap="word",
            bg="#0d1117",
            fg="#e6edf3",
            font=(self.font_family, self.font_size),
            insertbackground="white",
            relief="flat",
            borderwidth=0,
            padx=20,
            pady=15,
            spacing1=5,
            spacing2=5,
            spacing3=8
        )
        self.chat_display.pack(fill="both", expand=True)
        
        scrollbar = tk.Scrollbar(self.chat_display, command=self.chat_display.yview)
        self.chat_display.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        
        self.chat_display.tag_configure("user", foreground="#3fb950", font=(self.font_family, self.font_size, "bold"), justify="right", lmargin1=100, lmargin2=100, rmargin=20)
        self.chat_display.tag_configure("assistant", foreground="#58a6ff", font=(self.font_family, self.font_size), justify="left", lmargin1=20, lmargin2=20, rmargin=100)
        self.chat_display.tag_configure("system", foreground="#d29922", font=(self.font_family, self.font_size-2, "italic"), justify="center")
        
        input_frame = ctk.CTkFrame(self.chat_frame, height=100, corner_radius=8)
        input_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.input_text = ctk.CTkTextbox(input_frame, height=80, font=ctk.CTkFont(size=13, family="Segoe UI"), wrap="word")
        
        self.input_text._textbox.bind("<Control-v>", self._paste_with_encoding)
        self.input_text._textbox.bind("<Control-V>", self._paste_with_encoding)
        self.input_text._textbox.bind("<Return>", self._on_enter_key)
        self.input_text._textbox.bind("<KP_Enter>", self._on_enter_key)
        self.input_text._textbox.bind("<Shift-Return>", self._on_shift_enter)
        self.input_text._textbox.bind("<Shift-KP_Enter>", self._on_shift_enter)
        
        def show_paste_menu(event):
            menu = tk.Menu(self.input_text._textbox, tearoff=False)
            menu.add_command(label="چسباندن (Paste)", command=self._force_paste)
            menu.add_separator()
            menu.add_command(label="برش (Cut)", command=lambda: self.input_text._textbox.event_generate("<<Cut>>"))
            menu.add_command(label="کپی (Copy)", command=lambda: self.input_text._textbox.event_generate("<<Copy>>"))
            menu.post(event.x_root, event.y_root)
        
        self.input_text._textbox.bind("<Button-3>", show_paste_menu)
        self.input_text.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        button_frame = ctk.CTkFrame(input_frame, width=140, fg_color="transparent")
        button_frame.pack(side="right", fill="y", padx=(0, 10), pady=10)
        
        self.send_btn = ctk.CTkButton(
            button_frame, text="📤 ارسال", command=self.send_message,
            height=40, font=ctk.CTkFont(size=12, weight="bold"), fg_color="#1f6feb", hover_color="#0d4ea8"
        )
        self.send_btn.pack(fill="x", pady=2)
        
        self.clear_input_btn = ctk.CTkButton(
            button_frame, text="🗑️ پاک کردن", command=self.clear_input,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.clear_input_btn.pack(fill="x", pady=2)
        
        ctk.CTkFrame(button_frame, height=1, fg_color="#555555").pack(fill="x", pady=5)
        
        self.copy_btn = ctk.CTkButton(
            button_frame, text="📋 کپی آخرین", command=self.copy_last_response,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.copy_btn.pack(fill="x", pady=2)
        
        self.copy_all_btn = ctk.CTkButton(
            button_frame, text="📋 کپی همه", command=self.copy_all_chat,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.copy_all_btn.pack(fill="x", pady=2)
        
        self.clear_btn = ctk.CTkButton(
            button_frame, text="🗑️ پاک کردن چت", command=self.clear_chat_display,
            height=35, fg_color="#444444", hover_color="#333333"
        )
        self.clear_btn.pack(fill="x", pady=2)
        
        self._setup_copy_context_menu()
    
    def _setup_copy_context_menu(self):
        """ایجاد منوی راست کلیک برای کپی متن انتخابی"""
        
        def show_context_menu(event):
            menu = tk.Menu(self.chat_display, tearoff=False)
            menu.add_command(label="📋 کپی متن انتخاب شده", command=self.copy_selected_text)
            menu.add_command(label="📋 کپی آخرین پاسخ", command=self.copy_last_response)
            menu.add_command(label="📋 کپی کل چت", command=self.copy_all_chat)
            menu.add_separator()
            menu.add_command(label="🗑️ پاک کردن چت", command=self.clear_chat_display)
            menu.post(event.x_root, event.y_root)
        
        self.chat_display.bind("<Button-3>", show_context_menu)
        self.chat_display.bind("<Control-c>", lambda e: self.copy_selected_text())
        self.chat_display.bind("<Control-a>", lambda e: self.select_all_text())
    
    # ========== Settings Tab with Live Apply ==========
    
    def _setup_settings_tab(self):
        """ساخت تب تنظیمات پیشرفته با اعمال فوری"""
        self.settings_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        ctk.CTkLabel(
            self.settings_frame, 
            text="⚙️ تنظیمات پیشرفته NEXUS", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=15)
        
        # هشدار: تنظیمات به صورت خودکار ذخیره می‌شوند
        ctk.CTkLabel(
            self.settings_frame, 
            text="💡 تغییرات به صورت خودکار ذخیره و اعمال می‌شوند", 
            font=ctk.CTkFont(size=11),
            text_color="#3fb950"
        ).pack(pady=(0, 10))
        
        tabview = ctk.CTkTabview(self.settings_frame)
        tabview.pack(fill="both", expand=True, padx=15, pady=10)
        
        tabview.add("🤖 Dual-AI")
        tabview.add("🎨 ظاهر")
        tabview.add("🔒 امنیت")
        tabview.add("📊 آمار")
        tabview.add("💾 پشتیبان")
        tabview.add("🧪 توسعه")
        
        # ========== تب 1: Dual-AI (با اعمال فوری) ==========
        dual_tab = tabview.tab("🤖 Dual-AI")
        
        ctk.CTkLabel(
            dual_tab, 
            text="🎯 تنظیمات Dual-AI (اعمال فوری)", 
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=15, pady=10)
        
        # AI مکالمه
        chat_frame = ctk.CTkFrame(dual_tab, fg_color="#1a1a2e", corner_radius=8)
        chat_frame.pack(fill="x", padx=15, pady=10)
        
        ctk.CTkLabel(chat_frame, text="💬 AI مکالمه (Chat)", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=5)
        
        chat_model_frame = ctk.CTkFrame(chat_frame, fg_color="transparent")
        chat_model_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(chat_model_frame, text="Provider:").pack(side="left", padx=5)
        self.chat_provider_combo = ctk.CTkComboBox(
            chat_model_frame, 
            values=["ollama", "gapapi"], 
            width=100,
            command=self._on_chat_provider_changed
        )
        self.chat_provider_combo.pack(side="left", padx=5)
        self.chat_provider_combo.set(self.settings_manager.get("ai.chat_provider", "ollama"))
        
        ctk.CTkLabel(chat_model_frame, text="مدل:").pack(side="left", padx=5)
        self.chat_model_combo = ctk.CTkComboBox(
            chat_model_frame, 
            values=[],  # خالی، بعداً پر می‌شود
            width=250,
            command=self._on_chat_model_changed  # اعمال فوری
        )
        self.chat_model_combo.pack(side="left", padx=5)
        
        # AI کدنویسی
        coding_frame = ctk.CTkFrame(dual_tab, fg_color="#1a1a2e", corner_radius=8)
        coding_frame.pack(fill="x", padx=15, pady=10)
        
        ctk.CTkLabel(coding_frame, text="💻 AI کدنویسی (Coding)", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=5)
        
        coding_model_frame = ctk.CTkFrame(coding_frame, fg_color="transparent")
        coding_model_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(coding_model_frame, text="Provider:").pack(side="left", padx=5)
        self.coding_provider_combo = ctk.CTkComboBox(
            coding_model_frame, 
            values=["ollama", "gapapi"], 
            width=100,
            command=self._on_coding_provider_changed
        )
        self.coding_provider_combo.pack(side="left", padx=5)
        self.coding_provider_combo.set(self.settings_manager.get("ai.coding_provider", "ollama"))
        
        ctk.CTkLabel(coding_model_frame, text="مدل:").pack(side="left", padx=5)
        self.coding_model_combo = ctk.CTkComboBox(
            coding_model_frame, 
            values=[],  # خالی، بعداً پر می‌شود
            width=250,
            command=self._on_coding_model_changed  # اعمال فوری
        )
        self.coding_model_combo.pack(side="left", padx=5)
        
        # System Prompt
        system_prompt_frame = ctk.CTkFrame(dual_tab)
        system_prompt_frame.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(
            system_prompt_frame, 
            text="📝 System Prompt (شخصیت هوش مصنوعی)", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", pady=5)
        
        self.system_prompt_text = ctk.CTkTextbox(system_prompt_frame, height=120, font=ctk.CTkFont(size=12))
        self.system_prompt_text.pack(fill="x", pady=5)
        
        default_prompt = "تو یک دستیار هوش مصنوعی حرفه‌ای هستی..."
        current_prompt = self.settings_manager.get("ai.system_prompt", default_prompt)
        self.system_prompt_text.insert("1.0", current_prompt)
        
        self._setup_textbox_context_menu(self.system_prompt_text)
        
        save_prompt_btn = ctk.CTkButton(
            system_prompt_frame, 
            text="💾 ذخیره System Prompt", 
            command=self._save_system_prompt,
            width=150,
            fg_color="#2d6a4f"
        )
        save_prompt_btn.pack(anchor="w", pady=5)
        
        # ========== تب 2: ظاهر ==========
        appearance_tab = tabview.tab("🎨 ظاهر")
        
        ctk.CTkLabel(appearance_tab, text="🎨 تنظیمات ظاهری", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        ctk.CTkLabel(appearance_tab, text="تم برنامه:").pack(anchor="w", padx=15)
        self.theme_var = ctk.StringVar(value=self.settings_manager.get("ui.theme", "dark"))
        theme_combo = ctk.CTkComboBox(appearance_tab, values=["dark", "light"], variable=self.theme_var, command=self._on_theme_changed, width=150)
        theme_combo.pack(anchor="w", padx=15, pady=5)
        
        ctk.CTkLabel(appearance_tab, text="سایز فونت:").pack(anchor="w", padx=15, pady=(10, 0))
        self.font_size_var = tk.IntVar(value=self.settings_manager.get("ui.font_size", 12))
        font_slider = ctk.CTkSlider(appearance_tab, from_=8, to=20, variable=self.font_size_var, command=self._on_font_size_changed, width=300)
        font_slider.pack(anchor="w", padx=15, pady=5)
        self.font_size_label = ctk.CTkLabel(appearance_tab, text=f"سایز فعلی: {self.font_size_var.get()}")
        self.font_size_label.pack(anchor="w", padx=15)
        
        # ========== تب 3: امنیت ==========
        security_tab = tabview.tab("🔒 امنیت")
        
        ctk.CTkLabel(security_tab, text="🔒 تنظیمات امنیتی", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.encrypt_keys_var = tk.BooleanVar(value=self.settings_manager.get("security.encrypt_keys", True))
        encrypt_check = ctk.CTkCheckBox(security_tab, text="🔐 رمزگذاری کلیدهای API", variable=self.encrypt_keys_var, command=self._on_security_changed)
        encrypt_check.pack(anchor="w", padx=15, pady=5)
        
        self.lock_app_var = tk.BooleanVar(value=self.settings_manager.get("security.lock_app", False))
        lock_check = ctk.CTkCheckBox(security_tab, text="🔒 قفل برنامه با رمز عبور", variable=self.lock_app_var, command=self._on_security_changed)
        lock_check.pack(anchor="w", padx=15, pady=5)
        
        self.guest_mode_var = tk.BooleanVar(value=self.settings_manager.get("security.guest_mode", False))
        guest_check = ctk.CTkCheckBox(security_tab, text="👤 حالت مهمان (عدم ذخیره تاریخچه)", variable=self.guest_mode_var, command=self._on_security_changed)
        guest_check.pack(anchor="w", padx=15, pady=5)
        
        # ========== تب 4: آمار ==========
        stats_tab = tabview.tab("📊 آمار")
        
        ctk.CTkLabel(stats_tab, text="📊 آمار و عملکرد", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.stats_text = ctk.CTkTextbox(stats_tab, height=200, font=ctk.CTkFont(size=12))
        self.stats_text.pack(fill="both", expand=True, padx=15, pady=10)
        
        ctk.CTkButton(stats_tab, text="🔄 به‌روزرسانی آمار", command=self._update_stats_display, width=200).pack(pady=10)
        
        # ========== تب 5: پشتیبان ==========
        backup_tab = tabview.tab("💾 پشتیبان")
        
        ctk.CTkLabel(backup_tab, text="💾 پشتیبان‌گیری و بازیابی", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        ctk.CTkButton(backup_tab, text="💾 ایجاد پشتیبان", command=self._create_backup, width=200).pack(pady=5)
        ctk.CTkButton(backup_tab, text="🔄 بازیابی از پشتیبان", command=self._restore_backup, width=200).pack(pady=5)
        
        # ========== تب 6: توسعه ==========
        dev_tab = tabview.tab("🧪 توسعه")
        
        ctk.CTkLabel(dev_tab, text="🧪 حالت توسعه‌دهنده", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=15, pady=10)
        
        self.dev_log_text = ctk.CTkTextbox(dev_tab, height=150, font=ctk.CTkFont(size=10))
        self.dev_log_text.pack(fill="x", padx=15, pady=10)
        
        ctk.CTkButton(dev_tab, text="🧪 اجرای تست‌های خودکار", command=self._run_auto_tests, width=200).pack(pady=5)
        ctk.CTkButton(dev_tab, text="📋 نمایش درخواست‌های API", command=self._show_api_logs, width=200).pack(pady=5)
        
        # بارگذاری اولیه مدل‌ها
        self.root.after(500, self._refresh_ollama_models)
        self.root.after(2000, self._update_stats_display)
    
    # ========== Live Apply Handlers ==========
    
    def _on_chat_provider_changed(self, choice=None):
        """تغییر provider مکالمه - اعمال فوری"""
        provider = self.chat_provider_combo.get()
        self.settings_manager.set("ai.chat_provider", provider)
        self._add_system_message(f"📡 Provider مکالمه به {provider} تغییر کرد")
        
        if provider == "ollama":
            self._refresh_ollama_models()
        
        # اعمال فوری provider به core
        self._apply_chat_provider_settings()
    
    def _on_chat_model_changed(self, choice=None):
        """تغییر مدل مکالمه - اعمال فوری"""
        model = self.chat_model_combo.get()
        if not model:
            return
        
        self.settings_manager.set("ai.chat_model", model)
        self._add_system_message(f"📡 مدل مکالمه به {model} تغییر کرد")
        
        # اعمال فوری
        self._apply_chat_provider_settings()
        self._update_ai_status_display()
        self._update_status_bar_models()
    
    def _on_coding_provider_changed(self, choice=None):
        """تغییر provider کدنویسی - اعمال فوری"""
        provider = self.coding_provider_combo.get()
        self.settings_manager.set("ai.coding_provider", provider)
        self._add_system_message(f"📡 Provider کدنویسی به {provider} تغییر کرد")
        
        if provider == "ollama":
            self._refresh_ollama_models()
        
        self._apply_coding_provider_settings()
    
    def _on_coding_model_changed(self, choice=None):
        """تغییر مدل کدنویسی - اعمال فوری"""
        model = self.coding_model_combo.get()
        if not model:
            return
        
        self.settings_manager.set("ai.coding_model", model)
        self._add_system_message(f"📡 مدل کدنویسی به {model} تغییر کرد")
        
        self._apply_coding_provider_settings()
        self._update_ai_status_display()
        self._update_status_bar_models()
    
    def _apply_chat_provider_settings(self):
        """اعمال تنظیمات provider مکالمه به core"""
        provider_name = self.chat_provider_combo.get()
        model = self.chat_model_combo.get()
        
        for plugin in self.core.plugins.values():
            if hasattr(plugin, 'plugin_type') and plugin.plugin_type == PluginType.AI_PROVIDER:
                plugin_name_lower = plugin.name.lower()
                if provider_name == "ollama" and "ollama" in plugin_name_lower:
                    self.core.chat_provider = plugin
                    if hasattr(plugin, 'model'):
                        plugin.model = model
                    self._log(f"Chat provider applied: {plugin.name} with model {model}", "INFO")
                    break
                elif provider_name == "gapapi" and ("gapapi" in plugin_name_lower or "gpt" in plugin_name_lower):
                    self.core.chat_provider = plugin
                    if hasattr(plugin, 'model'):
                        plugin.model = model
                    self._log(f"Chat provider applied: {plugin.name} with model {model}", "INFO")
                    break
    
    def _apply_coding_provider_settings(self):
        """اعمال تنظیمات provider کدنویسی به core"""
        provider_name = self.coding_provider_combo.get()
        model = self.coding_model_combo.get()
        
        for plugin in self.core.plugins.values():
            if hasattr(plugin, 'plugin_type') and plugin.plugin_type == PluginType.AI_PROVIDER:
                plugin_name_lower = plugin.name.lower()
                if provider_name == "ollama" and "ollama" in plugin_name_lower:
                    self.core.code_provider = plugin
                    if hasattr(plugin, 'model'):
                        plugin.model = model
                    self._log(f"Coding provider applied: {plugin.name} with model {model}", "INFO")
                    break
                elif provider_name == "gapapi" and ("gapapi" in plugin_name_lower or "gpt" in plugin_name_lower):
                    self.core.code_provider = plugin
                    if hasattr(plugin, 'model'):
                        plugin.model = model
                    self._log(f"Coding provider applied: {plugin.name} with model {model}", "INFO")
                    break
    
    def _update_status_bar_models(self):
        """به‌روزرسانی نوار وضعیت"""
        chat_model = self.settings_manager.get("ai.chat_model", "qwen3.5:latest")
        coding_model = self.settings_manager.get("ai.coding_model", "qwen2.5-coder:1.5b")
        self.model_label.configure(text=f"💬 {chat_model[:12]} | 💻 {coding_model[:12]}")
    
    def _on_security_changed(self):
        """تغییر تنظیمات امنیت"""
        self.settings_manager.set("security.encrypt_keys", self.encrypt_keys_var.get())
        self.settings_manager.set("security.lock_app", self.lock_app_var.get())
        self.settings_manager.set("security.guest_mode", self.guest_mode_var.get())
        self.settings_manager.save()
        self._add_system_message("✅ تنظیمات امنیت ذخیره شد")
    
    # ========== Ollama Models Management ==========
    
    def _refresh_ollama_models(self):
        """بررسی و به‌روزرسانی لیست مدل‌های نصب شده Ollama (با cache)"""
        
        # بررسی کش
        current_time = time.time()
        if self._cached_models and (current_time - self._cache_time) < self._cache_ttl:
            models = self._cached_models
            self._log(f"Using cached models ({len(models)} models)", "DEBUG")
        else:
            try:
                result = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=30)
                lines = result.stdout.strip().split('\n')
                
                models = []
                for line in lines[1:]:
                    if line.strip():
                        parts = line.split()
                        if parts:
                            models.append(parts[0])
                
                self._cached_models = models
                self._cache_time = current_time
                self._log(f"✅ {len(models)} مدل Ollama پیدا شد", "INFO")
                
            except subprocess.TimeoutExpired:
                self._log("⏰ زمان بررسی مدل‌ها به پایان رسید", "WARNING")
                return
            except FileNotFoundError:
                self._log("❌ Ollama پیدا نشد", "WARNING")
                return
            except Exception as e:
                self._log(f"❌ خطا: {e}", "ERROR")
                return
        
        if models:
            # به‌روزرسانی کومبوباکس مکالمه
            if hasattr(self, 'chat_model_combo'):
                current_chat = self.chat_model_combo.get()
                self.chat_model_combo.configure(values=models)
                if current_chat in models:
                    self.chat_model_combo.set(current_chat)
                elif models:
                    self.chat_model_combo.set(models[0])
            
            # به‌روزرسانی کومبوباکس کدنویسی
            if hasattr(self, 'coding_model_combo'):
                current_coding = self.coding_model_combo.get()
                self.coding_model_combo.configure(values=models)
                if current_coding in models:
                    self.coding_model_combo.set(current_coding)
                elif models:
                    # اولویت: مدل‌های coder
                    coder_models = [m for m in models if "coder" in m.lower()]
                    if coder_models:
                        self.coding_model_combo.set(coder_models[0])
                    else:
                        self.coding_model_combo.set(models[0])
        else:
            self._log("⚠️ هیچ مدلی در Ollama یافت نشد", "WARNING")
    
    # ========== Event Handlers ==========
    
    def _setup_event_handlers(self):
        self.event_bus.on("ai.response", self._on_ai_response)
        self.event_bus.on("ai.error", self._on_ai_error)
        self.event_bus.on("plugin.loaded", self._on_plugin_loaded)
    
    def _on_ai_response(self, data):
        response_text = data.get("response", "").strip()
        
        if "```python" in response_text or "```" in response_text:
            if hasattr(self.core, 'record_code_written'):
                self.core.record_code_written(
                    code=response_text,
                    task=self._last_user_message if hasattr(self, '_last_user_message') else "unknown",
                    success=True
                )
        
        # جلوگیری از دوبار اضافه شدن با استفاده از hash
        response_hash = hash(response_text)
        if hasattr(self, '_last_response_hash') and self._last_response_hash == response_hash:
            self._log("Duplicate response blocked (hash match)", "DEBUG")
            return
        
        self._last_response_hash = response_hash
        self._last_response_text = response_text
        
        self.root.after(0, lambda: self._add_message("دستیار", response_text, "assistant"))
        
        self.is_processing = False
        self.set_state(AppState.IDLE)
        self.set_chat_status("idle", "آماده")
        self.send_btn.configure(state="normal", text="📤 ارسال")
        
        # نمایش زمان پاسخ
        if hasattr(self, '_request_start_time'):
            latency = (datetime.now() - self._request_start_time).total_seconds()
            self._metrics["last_latency"] = latency
            self._metrics["total_latency"] += latency
            self._metrics["total_messages"] += 1
            self._metrics["avg_latency"] = self._metrics["total_latency"] / self._metrics["total_messages"]
            self._add_system_message(f"⏱️ زمان پاسخ: {latency:.1f} ثانیه")
            delattr(self, '_request_start_time')
    
    def _on_ai_error(self, data):
        if hasattr(self.core, 'memory') and self.core.memory:
            self.core.memory.episodic.remember_error(
                error_type="ai_error",
                error_message=data.get("error", "Unknown error"),
                context={"chat_id": self.current_chat_id}
            )
        
        self.root.after(0, lambda: self._add_system_message(f"❌ خطا: {data['error']}"))
        self.is_processing = False
        self.set_state(AppState.ERROR)
        self.set_chat_status("error", "خطا")
        self.send_btn.configure(state="normal", text="📤 ارسال")
    
    def _on_plugin_loaded(self, data):
        plugin_id = data.get("plugin_id")
        self._log(f"Plugin loaded event received: {plugin_id}", "DEBUG")
    
    # ========== Chat Functions ==========
    
    def send_message(self):
        if self.is_processing:
            self._add_system_message("⏳ لطفاً صبر کنید، درخواست قبلی در حال پردازش است...")
            return
        
        user_message = self.input_text.get("1.0", "end-1c").strip()
        if not user_message:
            self._add_system_message("⚠️ لطفاً متنی وارد کنید.")
            return
        
        if hasattr(self, '_last_user_message') and self._last_user_message == user_message:
            self._add_system_message("⚠️ این پیام قبلاً ارسال شده است.")
            return
        
        self._last_user_message = user_message
        self._last_response_hash = None
        self._request_start_time = datetime.now()
        
        # تشخیص intent
        intent = "chat"
        if hasattr(self.core, 'orchestrator') and hasattr(self.core.orchestrator, 'detect_intent'):
            intent = self.core.orchestrator.detect_intent(user_message)
        
        # دریافت تنظیمات (از settings_manager که به‌روز است)
        if intent == "coding":
            provider_name = self.settings_manager.get("ai.coding_provider", "ollama")
            model = self.settings_manager.get("ai.coding_model", "qwen2.5-coder:1.5b")
        else:
            provider_name = self.settings_manager.get("ai.chat_provider", "ollama")
            model = self.settings_manager.get("ai.chat_model", "qwen3.5:latest")
        
        # فقط بررسی GapAPI
        if provider_name == "gapapi":
            api_key = self.settings_manager.get_secret("gapapi_key")
            if not api_key:
                self._add_system_message("⚠️ لطفاً ابتدا کلید GapAPI را در تنظیمات وارد کنید.")
                self._show_tab("settings")
                return
        
        self._add_message("شما", user_message, "user")
        self.input_text.delete("1.0", "end")
        
        # نمایش AI فعال
        ai_type = "AI کدنویسی" if intent == "coding" else "AI مکالمه"
        self._add_system_message(f"🤖 **{ai_type}** با {provider_name} + {model} در حال پاسخگویی...")
        
        self.is_processing = True
        self.set_state(AppState.PROCESSING)
        
        if intent == "coding":
            self.set_coding_status("thinking", "در حال کدنویسی...")
        else:
            self.set_chat_status("thinking", "در حال فکر کردن...")
        
        self.send_btn.configure(state="disabled", text="🔄 در حال ارسال...")
        
        # استفاده از Orchestrator
        if hasattr(self.core, 'orchestrator') and hasattr(self.core.orchestrator, 'process_with_ai'):
            def process():
                try:
                    result = self.core.orchestrator.process_with_ai(user_message, self._get_conversation_history_for_api())
                    if result.get("success"):
                        self.root.after(0, lambda: self._on_ai_response({"response": result.get("response", "")}))
                    else:
                        self.root.after(0, lambda: self._on_ai_error({"error": result.get("response", "خطا در پردازش")}))
                except Exception as e:
                    self.root.after(0, lambda: self._on_ai_error({"error": str(e)}))
            
            threading.Thread(target=process, daemon=True).start()
        else:
            self.event_bus.emit("user.message", {
                "text": user_message,
                "history": self._get_conversation_history_for_api()
            })
    
    def _get_conversation_history_for_api(self) -> List[Dict]:
        """تبدیل تاریخچه به فرمت API"""
        result = []
        for msg in self.conversation_history[-20:]:  # آخرین 20 پیام
            if hasattr(msg, 'role') and hasattr(msg, 'content'):
                result.append({msg.role: msg.content})
            elif isinstance(msg, dict):
                result.append(msg)
        return result
    
    def _add_message(self, sender: str, message: str, msg_type: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        if msg_type == "user":
            self.chat_display.insert("end", f"[{timestamp}] 👤 {sender}:\n", msg_type)
            self.chat_display.insert("end", f"{message}\n\n", msg_type)
            self.conversation_history.append({
                "user": message,
                "assistant": "",
                "timestamp": datetime.now().isoformat()
            })
        elif msg_type == "assistant":
            self.chat_display.insert("end", f"[{timestamp}] 🤖 {sender}:\n", msg_type)
            self.chat_display.insert("end", f"{message}\n\n", msg_type)
            if self.conversation_history and isinstance(self.conversation_history[-1], dict):
                self.conversation_history[-1]["assistant"] = message
            self.last_response = message
        else:
            self.chat_display.insert("end", f"[{timestamp}] {message}\n\n", msg_type)
        
        self.chat_display.see("end")
    
    def _add_system_message(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.insert("end", f"[{timestamp}] 💡 {message}\n\n", "system")
        self.chat_display.see("end")
    
    def _log(self, message: str, level: str = "INFO"):
        if self.core:
            self.core.log(message, level)
        else:
            print(f"[{level}] {message}")
        
        # ارسال به event_bus برای تب لاگ
        if hasattr(self, 'event_bus') and self.event_bus:
            self.event_bus.emit(f"log.{level.lower()}", {
                "message": message,
                "level": level,
                "source": "MainWindow"
            }, async_mode=True)
    
    # ========== Helper Functions ==========
    
    def _on_enter_key(self, event):
        self.send_message()
        return "break"
    
    def _on_shift_enter(self, event):
        return None
    
    def clear_input(self):
        self.input_text.delete("1.0", "end")
    
    def copy_selected_text(self):
        try:
            selected = self.chat_display.get("sel.first", "sel.last")
            if selected and selected.strip():
                self.root.clipboard_clear()
                self.root.clipboard_append(selected)
                self._add_system_message(f"✅ {len(selected)} کاراکتر کپی شد!")
            else:
                self._add_system_message("⚠️ متنی انتخاب نشده است.")
        except tk.TclError:
            self._add_system_message("⚠️ لطفاً ابتدا متن مورد نظر را انتخاب کنید.")
    
    def select_all_text(self):
        self.chat_display.tag_add("sel", "1.0", "end-1c")
        return "break"
    
    def copy_all_chat(self):
        all_text = self.chat_display.get("1.0", "end-1c")
        if all_text and all_text.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(all_text)
            line_count = len(all_text.splitlines())
            self._add_system_message(f"✅ تمام متن چت کپی شد! ({line_count} خط)")
    
    def copy_last_response(self):
        if self.last_response and self.last_response.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(self.last_response)
            self._add_system_message(f"✅ آخرین پاسخ کپی شد! ({len(self.last_response)} کاراکتر)")
        else:
            self._add_system_message("⚠️ آخرین پاسخی برای کپی وجود ندارد.")
    
    def clear_chat_display(self):
        self.chat_display.delete("1.0", "end")
        self.conversation_history = []
        self.last_response = ""
        self._last_response_text = None
        self._last_user_message = None
        self._last_response_hash = None
        self._add_system_message("🗑️ تاریخچه چت پاک شد.")
    
    def new_chat(self):
        self.clear_chat_display()
        self._add_system_message("✨ گفتگوی جدید شروع شد. سوال خود را بپرسید! 🚀")
    
    def save_conversation_to_file(self):
        all_text = self.chat_display.get("1.0", "end-1c")
        if not all_text or not all_text.strip():
            self._add_system_message("⚠️ چت خالی است، چیزی برای ذخیره وجود ندارد.")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"conversation_{timestamp}.txt"
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("Markdown files", "*.md"), ("All files", "*.*")],
            initialfile=default_filename,
            title="ذخیره مکالمه"
        )
        
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(f"AI Agent Platform - Conversation\n")
                    f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("="*50 + "\n\n")
                    f.write(all_text)
                
                self._add_system_message(f"✅ مکالمه در {os.path.basename(file_path)} ذخیره شد!")
            except Exception as e:
                self._add_system_message(f"❌ خطا در ذخیره: {str(e)}")
    
    def show_memory_stats(self):
        if hasattr(self.core, 'memory') and self.core.memory:
            stats = self.core.memory.get_statistics()
            stats_text = f"""
📊 **آمار حافظه AI:**

┌─────────────────────────────────────┐
│  **حافظه اپیزودیک (تجربیات):**      
│  • کل تجربیات: {stats['episodic']['total_episodes']}
│
│  **حافظه معنایی (دانش):**           
│  • کل دانش: {stats['semantic']['total_knowledge']}
│  • میانگین اعتماد: {stats['semantic']['avg_confidence']:.2f}
└─────────────────────────────────────┘
"""
            self._add_system_message(stats_text)
        else:
            self._add_system_message("⚠️ سیستم حافظه فعال نیست.")
    
    def run_last_code(self):
        if not hasattr(self, '_last_response_text') or not self._last_response_text:
            self._add_system_message("⚠️ هیچ کدی برای اجرا وجود ندارد.")
            return
        
        import re
        pattern = r"```python\n(.*?)```"
        matches = re.findall(pattern, self._last_response_text, re.DOTALL)
        
        code = None
        if matches:
            code = matches[0].strip()
        
        if hasattr(self.core, 'orchestrator'):
            self._add_system_message("🚀 شروع چرخه توسعه با Agentها...")
            
            if hasattr(self.core.orchestrator, 'set_ai_response'):
                self.core.orchestrator.set_ai_response(self._last_response_text)
            
            def run_with_agents():
                result = self.core.orchestrator.execute_development_cycle(
                    request=self._last_user_message if hasattr(self, '_last_user_message') else "کدنویسی",
                    code=code,
                    ai_response=self._last_response_text
                )
                self.root.after(0, lambda: self._show_agent_result(result))
            
            threading.Thread(target=run_with_agents, daemon=True).start()
        
        elif hasattr(self.core, 'code_executor'):
            if not code:
                self._add_system_message("⚠️ کدی برای اجرا یافت نشد.")
                return
            
            self._add_system_message("⏳ در حال اجرای کد...")
            
            def run():
                result = self.core.code_executor.execute_code(code)
                self.root.after(0, lambda: self._show_execution_result(result))
            
            threading.Thread(target=run, daemon=True).start()
        else:
            self._add_system_message("⚠️ سیستم اجرای کد فعال نیست.")
    
    def _show_execution_result(self, result: dict):
        if result["success"]:
            output = result["output"].strip()
            if output:
                self._add_system_message(f"✅ **خروجی اجرا:**\n```\n{output}\n```")
            else:
                self._add_system_message("✅ کد با موفقیت اجرا شد (بدون خروجی)")
            
            if result.get("file_saved"):
                self._add_system_message(f"📁 فایل ذخیره شد: `{result['file_saved']}`")
        else:
            error = result["error"].strip()
            self._add_system_message(f"❌ **خطا در اجرا:**\n```\n{error}\n```")
        
        self._add_system_message(f"⏱️ زمان اجرا: {result['execution_time']:.2f} ثانیه")
    
    def _show_agent_result(self, result: dict):
        if result.get("success", False):
            self._add_system_message(f"✅ **چرخه توسعه با موفقیت کامل شد!**")
            self._add_system_message(f"📊 تعداد تکرار: {result.get('iterations', 1)}")
            
            final_code = result.get("final_code")
            if final_code:
                try:
                    workspace_dir = "workspace"
                    os.makedirs(workspace_dir, exist_ok=True)
                    
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"generated_code_{timestamp}.py"
                    filepath = os.path.join(workspace_dir, filename)
                    
                    with open(filepath, "w", encoding="utf-8") as f:
                        f.write(final_code)
                    
                    self._add_system_message(f"📁 کد نهایی ذخیره شد: `{filepath}`")
                except Exception as e:
                    self._add_system_message(f"⚠️ خطا در ذخیره فایل: {e}")
            
            if result.get("review"):
                review = result["review"]
                self._add_system_message(f"⭐ امتیاز بازبینی: {review.get('score', 0)}/100")
                
                if review.get("strengths"):
                    strengths_text = "\n".join([f"  • {s}" for s in review["strengths"]])
                    self._add_system_message(f"💪 **نقاط قوت:**\n{strengths_text}")
                
                if review.get("suggestions"):
                    suggestions_text = "\n".join([f"  • {s}" for s in review["suggestions"][:3]])
                    self._add_system_message(f"📌 **پیشنهادات:**\n{suggestions_text}")
        else:
            self._add_system_message(f"❌ چرخه توسعه با خطا مواجه شد")
            
            if result.get("errors"):
                errors_text = "\n".join([f"  • {e}" for e in result["errors"][:3]])
                self._add_system_message(f"📋 خطاها:\n{errors_text}")
    
    def _setup_history_tab(self):
        self.history_frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        ctk.CTkLabel(
            self.history_frame, 
            text="📜 تاریخچه گفتگوها", 
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=20)
        
        ctk.CTkLabel(
            self.history_frame, 
            text="در حال توسعه...", 
            font=ctk.CTkFont(size=12),
            text_color="#888888"
        ).pack()
    
    def _setup_textbox_context_menu(self, textbox):
        """اضافه کردن منوی راست کلیک برای کپی/پیست به Textbox"""
        def show_menu(event):
            menu = tk.Menu(textbox, tearoff=False)
            menu.add_command(label="✂️ برش", command=lambda: textbox.event_generate("<<Cut>>"))
            menu.add_command(label="📋 کپی", command=lambda: textbox.event_generate("<<Copy>>"))
            menu.add_command(label="📌 چسباندن", command=lambda: textbox.event_generate("<<Paste>>"))
            menu.add_separator()
            menu.add_command(label="🗑️ پاک کردن", command=lambda: textbox.delete("1.0", "end"))
            menu.post(event.x_root, event.y_root)
        
        textbox.bind("<Button-3>", show_menu)
        textbox.bind("<Control-c>", lambda e: textbox.event_generate("<<Copy>>"))
        textbox.bind("<Control-v>", lambda e: textbox.event_generate("<<Paste>>"))
        textbox.bind("<Control-x>", lambda e: textbox.event_generate("<<Cut>>"))
    
    def _save_system_prompt(self):
        prompt = self.system_prompt_text.get("1.0", "end-1c").strip()
        if prompt:
            self.settings_manager.set("ai.system_prompt", prompt)
            self.settings_manager.save()
            self._add_system_message("✅ System Prompt ذخیره و اعمال شد!")
        else:
            self._add_system_message("⚠️ System Prompt نمی‌تواند خالی باشد.")
    
    def _install_new_model(self):
        model_name = simpledialog.askstring("نصب مدل جدید", "نام مدل را وارد کنید:\nمثال: gemma4:latest, qwen2.5:14b, llama3.2:3b")
        
        if model_name:
            self._add_system_message(f"📥 در حال دانلود مدل {model_name}... (این فرآیند ممکن است چند دقیقه طول بکشد)")
            
            def install():
                try:
                    process = subprocess.run(["ollama", "pull", model_name], capture_output=True, text=True, timeout=600)
                    if process.returncode == 0:
                        self.root.after(0, lambda: self._add_system_message(f"✅ مدل {model_name} با موفقیت نصب شد!"))
                        self.root.after(0, self._refresh_ollama_models)
                    else:
                        self.root.after(0, lambda: self._add_system_message(f"❌ خطا در نصب مدل: {process.stderr[:200]}"))
                except subprocess.TimeoutExpired:
                    self.root.after(0, lambda: self._add_system_message(f"⏰ زمان نصب مدل به پایان رسید"))
                except Exception as e:
                    self.root.after(0, lambda: self._add_system_message(f"❌ خطا: {str(e)}"))
            
            threading.Thread(target=install, daemon=True).start()
    
    # ========== Settings Handlers ==========
    
    def _on_theme_changed(self, choice):
        ctk.set_appearance_mode(choice)
        self.settings_manager.set("ui.theme", choice)
        self.settings_manager.save()
    
    def _on_font_size_changed(self, value):
        self.font_size = int(value)
        self.font_size_label.configure(text=f"سایز فعلی: {self.font_size}")
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self.settings_manager.set("ui.font_size", self.font_size)
        self.settings_manager.save()
    
    def _update_stats_display(self):
        stats = self.core.get_status() if hasattr(self.core, 'get_status') else {}
        
        stats_text = f"""
📊 آمار سیستم NEXUS:

┌─────────────────────────────────────────────────────────────┐
│  🚀 زمان اجرا: {stats.get('uptime', 'نامشخص')}
│  🧠 حافظه مصرفی: {self.core.stats.get('peak_memory_mb', 0):.1f} MB
│  💬 کل درخواست‌ها: {self._metrics['total_messages']}
│  ⏱️ میانگین زمان پاسخ: {self._metrics['avg_latency']:.1f} ثانیه
│  🔌 پلاگین‌های فعال: {stats.get('plugins', 0)}
└─────────────────────────────────────────────────────────────┘
"""
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("1.0", stats_text)
    
    def _create_backup(self):
        import zipfile
        from datetime import datetime
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"nexus_backup_{timestamp}.zip"
        
        try:
            with zipfile.ZipFile(backup_name, 'w') as backup:
                if os.path.exists("config/settings.json"):
                    backup.write("config/settings.json")
                if os.path.exists("data/memories"):
                    for root, dirs, files in os.walk("data/memories"):
                        for file in files:
                            backup.write(os.path.join(root, file))
            
            self._add_system_message(f"✅ پشتیبان با موفقیت ایجاد شد: {backup_name}")
        except Exception as e:
            self._add_system_message(f"❌ خطا در ایجاد پشتیبان: {e}")
    
    def _restore_backup(self):
        file_path = filedialog.askopenfilename(
            title="انتخاب فایل پشتیبان",
            filetypes=[("Zip files", "*.zip")]
        )
        if file_path:
            self._add_system_message("🔄 قابلیت بازیابی در حال توسعه است")
    
    def _run_auto_tests(self):
        self._add_system_message("🧪 اجرای تست‌های خودکار...")
    
    def _show_api_logs(self):
        self._add_system_message("📋 نمایش لاگ‌های API در حال توسعه است")
    
    # ========== Tab Management ==========
    
    def _show_tab(self, tab_id: str):
        self.current_tab_id = tab_id
        
        for tid, btn in getattr(self, '_tab_buttons', {}).items():
            if tid == tab_id:
                btn.configure(fg_color="#2d2d3d")
            else:
                btn.configure(fg_color="transparent")
        
        for widget in self.content_stack.winfo_children():
            widget.pack_forget()
        
        if tab_id == "chat":
            self.chat_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="💬 گفتگوی هوشمند")
        elif tab_id == "history":
            self.history_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="📜 تاریخچه گفتگوها")
        elif tab_id == "settings":
            self.settings_frame.pack(fill="both", expand=True)
            self.tab_title_label.configure(text="⚙️ تنظیمات برنامه")
        elif tab_id in self.extra_tabs:
            self.extra_tabs[tab_id]["frame"].pack(fill="both", expand=True)
            self.tab_title_label.configure(text=self.extra_tabs[tab_id]["title"])
    
    def add_tab(self, tab_id: str, tab_title: str, widget_factory: Callable):
        if tab_id in self.extra_tabs:
            self._log(f"Tab {tab_id} already exists", "WARNING")
            return
        
        btn = ctk.CTkButton(
            self.plugins_buttons_frame,
            text=tab_title,
            command=lambda: self._show_tab(tab_id),
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color="#2d2d3d",
            anchor="w"
        )
        btn.pack(fill="x", pady=2)
        
        frame = ctk.CTkFrame(self.content_stack, corner_radius=8)
        
        if widget_factory:
            widget_factory(frame)
        
        self.extra_tabs[tab_id] = {
            "button": btn,
            "frame": frame,
            "title": tab_title
        }
        
        if not hasattr(self, '_tab_buttons'):
            self._tab_buttons = {}
        self._tab_buttons[tab_id] = btn
        
        self._log(f"Added tab: {tab_title} ({tab_id})", "INFO")
    
    def remove_tab(self, tab_id: str):
        if tab_id not in self.extra_tabs:
            return
        
        tab = self.extra_tabs[tab_id]
        tab["button"].destroy()
        tab["frame"].destroy()
        del self.extra_tabs[tab_id]
        
        if tab_id in self._tab_buttons:
            del self._tab_buttons[tab_id]
        
        self._log(f"Removed tab: {tab_id}", "INFO")
    
    # ========== UI Helpers ==========
    
    def _paste_with_encoding(self, event):
        try:
            text = self.root.clipboard_get()
            if text:
                text = text.replace('\r\n', '\n').replace('\r', '\n')
                try:
                    text = text.encode('latin1').decode('utf-8')
                except:
                    try:
                        text = text.encode('cp1252').decode('utf-8')
                    except:
                        pass
                self.input_text.insert("insert", text)
            return "break"
        except Exception as e:
            self._log(f"Paste error: {e}", "DEBUG")
            return None
    
    def _force_paste(self):
        try:
            text = self.root.clipboard_get()
            if text:
                text = text.encode('utf-8', errors='ignore').decode('utf-8')
                self.input_text.insert("insert", text)
        except:
            pass
    
    # ========== Public Methods ==========
    
    def show_settings_tab(self):
        self._show_tab("settings")
    
    def open_workspace(self):
        workspace_path = self.settings_manager.get("workspace.default_path", "")
        if os.path.exists(workspace_path):
            os.startfile(workspace_path)
        else:
            self._add_system_message(f"⚠️ پوشه workspace پیدا نشد: {workspace_path}")
    
    def show_documentation(self):
        self._add_system_message("📖 مستندات در حال توسعه...")
    
    def show_about(self):
        about_text = f"""AI Agent Platform
نسخه {self.core.version} (v4.0 Enterprise)

یک پلتفرم هوشمند برای ساخت و مدیریت Agentهای هوش مصنوعی.

✨ ویژگی‌های نسخه 4.0:
• اعمال فوری تنظیمات بدون دکمه Save
• پنل وضعیت AI با چراغ‌های سبز/زرد/قرمز
• زمان پاسخگویی و متریک‌ها
• جلوگیری از پاسخ تکراری
• لاگ کامل سیستم

🎯 Dual-AI:
• 💬 AI مکالمه: {self.settings_manager.get('ai.chat_model', 'qwen3.5:latest')}
• 💻 AI کدنویسی: {self.settings_manager.get('ai.coding_model', 'qwen2.5-coder:1.5b')}

توسعه یافته با ❤️
"""
        messagebox.showinfo("درباره برنامه", about_text)
    
    def toggle_theme(self):
        current = ctk.get_appearance_mode()
        new_theme = "Light" if current == "Dark" else "Dark"
        ctk.set_appearance_mode(new_theme)
        self.settings_manager.set("ui.theme", new_theme.lower())
        self.settings_manager.save()
        self._add_system_message(f"🎨 تم به {new_theme} تغییر کرد.")
    
    def increase_font(self):
        self.font_size = min(self.font_size + 1, 20)
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self._update_chat_tags()
        self.settings_manager.set("ui.font_size", self.font_size)
        self._add_system_message(f"🔠 سایز فونت: {self.font_size}")
    
    def decrease_font(self):
        self.font_size = max(self.font_size - 1, 8)
        self.chat_display.configure(font=(self.font_family, self.font_size))
        self._update_chat_tags()
        self.settings_manager.set("ui.font_size", self.font_size)
        self._add_system_message(f"🔠 سایز فونت: {self.font_size}")
    
    def _update_chat_tags(self):
        self.chat_display.tag_config("user", font=(self.font_family, self.font_size, "bold"))
        self.chat_display.tag_config("assistant", font=(self.font_family, self.font_size))
        self.chat_display.tag_config("system", font=(self.font_family, self.font_size-2, "italic"))
    
    # ========== Window Management ==========
    
    def on_closing(self):
        if messagebox.askokcancel("خروج", "آیا از خروج از برنامه مطمئن هستید?"):
            try:
                if hasattr(self.core, 'daily_reflection'):
                    try:
                        self.core.daily_reflection()
                    except Exception as e:
                        self._log(f"Error in daily reflection: {e}", "WARNING")
            except Exception as e:
                self._log(f"Error during shutdown: {e}", "WARNING")
            
            try:
                self.core.shutdown()
            except Exception as e:
                self._log(f"Error in core shutdown: {e}", "WARNING")
            
            try:
                self.root.destroy()
            except:
                pass
    
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
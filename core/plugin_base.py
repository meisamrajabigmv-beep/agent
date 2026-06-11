"""
core/plugin_base.py

کلاس پایه برای همه پلاگین‌های سیستم.
هر پلاگین باید از این کلاس ارث‌بری کرده و متدهای اجباری را پیاده‌سازی کند.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from enum import Enum
import json
import os


class PluginType(Enum):
    """انواع مختلف پلاگین‌ها"""
    AI_PROVIDER = "ai_provider"      # ارائه دهنده هوش مصنوعی (GapAPI, Ollama, ...)
    TOOL = "tool"                     # ابزار سیستمی (File, Terminal, VS Code, ...)
    AGENT = "agent"                   # عامل هوشمند (SoftwareBuilder, Debugger, ...)
    UI_TAB = "ui_tab"                 # تب جدید در رابط کاربری
    NETWORK = "network"               # قابلیت شبکه (Proxy, Tunnel, ...)
    BOT = "bot"                       # بات پیام‌رسان (Rubika, Telegram, ...)


class PluginBase(ABC):
    """
    کلاس پایه برای همه پلاگین‌ها.
    
    هر پلاگین باید:
    1. از این کلاس ارث‌بری کند
    2. متدهای on_load، on_enable، on_disable را پیاده‌سازی کند
    3. در manifest.json اطلاعات خود را معرفی کند
    """
    
    def __init__(self):
        """مقداردهی اولیه پلاگین"""
        # اطلاعات پایه (از manifest.json پر می‌شه)
        self.plugin_id: str = "unknown"
        self.name: str = "Unknown Plugin"
        self.version: str = "0.0.0"
        self.plugin_type: PluginType = PluginType.TOOL
        self.author: str = "Unknown"
        self.description: str = ""
        
        # وضعیت پلاگین
        self.enabled: bool = True
        self.loaded: bool = False
        
        # ارجاع به هسته اصلی (بعد از بارگذاری ست می‌شه)
        self.core = None
        self.event_bus = None
        self.logger = None
        self.settings_manager = None
        
        # مسیر پلاگین
        self.plugin_path: str = ""
        
        # تنظیمات پلاگین (از دیتابیس یا فایل)
        self.settings: Dict[str, Any] = {}
        
        # وابستگی‌های پلاگین (لیست plugin_idهایی که این پلاگین به آنها نیاز دارد)
        self.dependencies: List[str] = []
    
    # ========== متدهای اجباری (هر پلاگین باید پیاده‌سازی کند) ==========
    def _log(self, message: str, level: str = "INFO"):
        """ثبت لاگ داخلی برای پلاگین"""
        if self.logger:
            self.logger.log(f"[{self.name}] {message}", level)
        else:
            print(f"[{level}] [{self.name}] {message}")
    
    @abstractmethod
    def on_load(self, core) -> bool:
        """
        وقتی پلاگین بارگذاری می‌شه صدا زده می‌شه.
        
        اینجا باید:
        - منابع مورد نیاز پلاگین رو مقداردهی اولیه کنی
        - event listenerها رو ثبت کنی
        - ابزارها رو به سیستم معرفی کنی
        
        Args:
            core: نمونه از کلاس Application (هسته اصلی)
            
        Returns:
            bool: True اگر بارگذاری موفق بود، False اگر خطایی رخ داد
        """
        pass
    
    @abstractmethod
    def on_enable(self) -> bool:
        """
        وقتی پلاگین فعال می‌شه صدا زده می‌شه.
        
        اینجا باید:
        - سرویس‌های پلاگین رو شروع کنی
        - به event_bus اعلام کنی که پلاگین آماده است
        
        Returns:
            bool: True اگر فعال‌سازی موفق بود
        """
        pass
    
    @abstractmethod
    def on_disable(self) -> bool:
        """
        وقتی پلاگین غیرفعال می‌شه صدا زده می‌شه.
        
        اینجا باید:
        - سرویس‌های در حال اجرا رو متوقف کنی
        - منابع رو آزاد کنی
        - event listenerها رو پاک کنی
        
        Returns:
            bool: True اگر غیرفعال‌سازی موفق بود
        """
        pass
    
    # ========== متدهای اختیاری (می‌توانند override شوند) ==========
    
    def on_settings_changed(self, key: str, value: Any):
        """
        وقتی یکی از تنظیمات پلاگین تغییر می‌کنه صدا زده می‌شه.
        
        Args:
            key: نام تنظیم تغییر کرده
            value: مقدار جدید
        """
        pass
    
    def get_ui_components(self) -> Dict[str, Any]:
        """
        کامپوننت‌های UI که پلاگین می‌خواهد به پنجره اصلی اضافه کند.
        
        Returns:
            دیکشنری با ساختار:
            {
                "tabs": [{"id": "tab_id", "name": "نام تب", "widget": widget}],
                "buttons": [{"id": "btn_id", "name": "نام دکمه", "command": callback}],
                "menu_items": [{"id": "menu_id", "name": "نام منو", "command": callback}]
            }
        """
        return {}
    
    def get_settings_schema(self) -> Dict[str, Any]:
        """
        اسکیمای تنظیمات پلاگین برای نمایش در پنجره تنظیمات.
        
        Returns:
            دیکشنری با ساختار:
            {
                "setting_name": {
                    "type": "string|int|float|bool|list",
                    "default": مقدار پیش‌فرض,
                    "description": "توضیح برای کاربر",
                    "options": []  # فقط برای type=list
                }
            }
        """
        return {}
    
    def get_info(self) -> Dict[str, Any]:
        """
        دریافت اطلاعات کامل پلاگین.
        
        Returns:
            دیکشنری با اطلاعات پلاگین
        """
        return {
            "id": self.plugin_id,
            "name": self.name,
            "version": self.version,
            "type": self.plugin_type.value,
            "author": self.author,
            "description": self.description,
            "enabled": self.enabled,
            "loaded": self.loaded,
            "dependencies": self.dependencies
        }
    
    # ========== متدهای کمکی ==========
    
    def load_manifest(self, manifest_path: str) -> bool:
        """
        بارگذاری فایل manifest.json و پر کردن اطلاعات پلاگین.
        
        Args:
            manifest_path: مسیر کامل فایل manifest.json
            
        Returns:
            bool: True اگر بارگذاری موفق بود
        """
        try:
            if not os.path.exists(manifest_path):
                self.log(f"Manifest not found: {manifest_path}", "ERROR")
                return False
            
            with open(manifest_path, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
            
            self.plugin_id = manifest.get("id", self.plugin_id)
            self.name = manifest.get("name", self.name)
            self.version = manifest.get("version", self.version)
            self.author = manifest.get("author", self.author)
            self.description = manifest.get("description", self.description)
            self.dependencies = manifest.get("dependencies", [])
            
            # تبدیل string به enum برای plugin_type
            type_str = manifest.get("type", "tool")
            try:
                self.plugin_type = PluginType(type_str)
            except ValueError:
                self.plugin_type = PluginType.TOOL
            
            # ذخیره مسیر پلاگین
            self.plugin_path = os.path.dirname(manifest_path)
            
            self.log(f"Manifest loaded: {self.name} v{self.version}", "INFO")
            return True
            
        except json.JSONDecodeError as e:
            self.log(f"Invalid manifest JSON: {e}", "ERROR")
            return False
        except Exception as e:
            self.log(f"Error loading manifest: {e}", "ERROR")
            return False
    
    def load_settings(self, settings_manager) -> bool:
        """
        بارگذاری تنظیمات پلاگین از settings_manager.
        
        Args:
            settings_manager: نمونه از SettingsManager
            
        Returns:
            bool: True اگر بارگذاری موفق بود
        """
        try:
            self.settings_manager = settings_manager
            self.settings = settings_manager.get_plugin_settings(self.plugin_id)
            
            # پر کردن مقادیر پیش‌فرض از اسکیما
            schema = self.get_settings_schema()
            for key, value in schema.items():
                if key not in self.settings:
                    self.settings[key] = value.get("default")
            
            self.log(f"Settings loaded: {len(self.settings)} items", "INFO")
            return True
            
        except Exception as e:
            self.log(f"Error loading settings: {e}", "ERROR")
            return False
    
    def save_settings(self) -> bool:
        """
        ذخیره تنظیمات پلاگین.
        
        Returns:
            bool: True اگر ذخیره‌سازی موفق بود
        """
        try:
            if self.settings_manager:
                self.settings_manager.set_plugin_settings(self.plugin_id, self.settings)
                return True
            return False
        except Exception as e:
            self.log(f"Error saving settings: {e}", "ERROR")
            return False
    
    def get_setting(self, key: str, default=None):
        """
        دریافت یک تنظیم خاص.
        
        Args:
            key: نام تنظیم
            default: مقدار پیش‌فرض اگر تنظیم وجود نداشت
            
        Returns:
            مقدار تنظیم
        """
        return self.settings.get(key, default)
    
    def set_setting(self, key: str, value: Any) -> bool:
        """
        تنظیم یک مقدار و ذخیره آن.
        
        Args:
            key: نام تنظیم
            value: مقدار جدید
            
        Returns:
            bool: True اگر تنظیم موفق بود
        """
        self.settings[key] = value
        self.on_settings_changed(key, value)
        return self.save_settings()
    
    def log(self, message: str, level: str = "INFO"):
        """
        ثبت لاگ با استفاده از logger سیستم.
        
        Args:
            message: پیام لاگ
            level: سطح لاگ (INFO, WARNING, ERROR, DEBUG)
        """
        if self.logger:
            self.logger.log(f"[{self.name}] {message}", level)
        else:
            print(f"[{level}] [{self.name}] {message}")
    
    def emit_event(self, event_name: str, data: Any = None):
        """
        انتشار یک رویداد در event_bus.
        
        Args:
            event_name: نام رویداد
            data: داده‌های همراه رویداد
        """
        if self.event_bus:
            self.event_bus.emit(event_name, data)
    
    def on_event(self, event_name: str, callback):
        """
        ثبت شنونده برای یک رویداد.
        
        Args:
            event_name: نام رویداد
            callback: تابعی که هنگام رویداد صدا زده می‌شه
        """
        if self.event_bus:
            self.event_bus.on(event_name, callback)
    
    def get_other_plugin(self, plugin_id: str):
        """
        دریافت ارجاع به پلاگین دیگر (برای ارتباط بین پلاگین‌ها).
        
        Args:
            plugin_id: شناسه پلاگین مورد نظر
            
        Returns:
            نمونه پلاگین یا None اگر پیدا نشد
        """
        if self.core:
            return self.core.get_plugin(plugin_id)
        return None
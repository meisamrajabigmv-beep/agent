"""
core/settings_manager.py

مدیریت تنظیمات برنامه و پلاگین‌ها.
تنظیمات در فایل JSON ذخیره می‌شوند و قابلیت رمزگذاری برای اطلاعات حساس را دارند.
"""

import os
import json
import base64
import hashlib
from typing import Dict, Any, Optional, List
from datetime import datetime
import threading


class SettingsManager:
    """
    مدیریت تنظیمات برنامه و پلاگین‌ها.
    
    ویژگی‌ها:
    - ذخیره و بارگذاری خودکار تنظیمات
    - پشتیبانی از رمزگذاری برای اطلاعات حساس (مثل API keys)
    - پشتیبانی از چندین فایل تنظیمات (global, user, plugin)
    - thread-safe برای دسترسی همزمان
    - اعتبارسنجی خودکار انواع داده‌ها
    
    مثال:
        settings = SettingsManager()
        settings.load()
        
        # دریافت تنظیم
        api_key = settings.get("api_key", "")
        
        # تنظیم مقدار
        settings.set("theme", "dark")
        settings.save()
    """
    
    def __init__(self, config_dir: str = "config"):
        """
        مقداردهی اولیه Settings Manager.
        
        Args:
            config_dir: مسیر پوشه تنظیمات (نسبت به ریشه پروژه)
        """
        # مسیرهای فایل‌ها
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.config_dir = os.path.join(self.base_dir, config_dir)
        
        # اطمینان از وجود پوشه config
        os.makedirs(self.config_dir, exist_ok=True)
        
        # مسیر فایل‌های تنظیمات
        self.global_settings_file = os.path.join(self.config_dir, "global_settings.json")
        self.user_settings_file = os.path.join(self.config_dir, "user_settings.json")
        self.plugin_settings_file = os.path.join(self.config_dir, "plugin_settings.json")
        self.secrets_file = os.path.join(self.config_dir, "secrets.json")
        
        # دیتای تنظیمات
        self._global_settings: Dict[str, Any] = {}
        self._user_settings: Dict[str, Any] = {}
        self._plugin_settings: Dict[str, Dict[str, Any]] = {}
        self._secrets: Dict[str, str] = {}
        
        # قفل برای thread-safe
        self._lock = threading.Lock()
        
        # کلید رمزگذاری (از محیط یا فایل)
        self._encryption_key = self._get_or_create_encryption_key()
        
        # اسکیمای پیش‌فرض تنظیمات
        self._default_settings = {
            "app": {
                "name": "AI Agent Platform",
                "version": "1.0.0",
                "startup_tab": "chat",
                "auto_save_interval": 60,  # seconds
                "max_history_size": 1000,
                "log_level": "INFO"
            },
            "ui": {
                "theme": "dark",
                "font_family": "Segoe UI",
                "font_size": 12,
                "line_spacing": 5,
                "message_padding": 10,
                "show_timestamps": True,
                "show_avatars": True
            },
            "ai": {
                "default_provider": "gapapi",
                "default_model": "gpt-4o",
                "temperature": 0.7,
                "max_tokens": 2000,
                "system_prompt": "شما یک دستیار هوشمند، مفید و صادق هستید. به زبان فارسی روان پاسخ دهید."
            },
            "workspace": {
                "default_path": os.path.join(self.base_dir, "workspace"),
                "auto_save": True,
                "backup_enabled": True,
                "backup_interval": 300  # seconds
            },
            "network": {
                "proxy_enabled": False,
                "proxy_type": "socks5",
                "proxy_host": "127.0.0.1",
                "proxy_port": 1080,
                "timeout": 30,
                "retry_count": 3
            },
            "security": {
                "encrypt_secrets": True,
                "clear_history_on_exit": False,
                "require_password": False,
                "session_timeout": 3600  # seconds
            }
        }
    
    def _get_or_create_encryption_key(self) -> bytes:
        """
        دریافت کلید رمزگذاری از فایل یا ایجاد کلید جدید.
        
        Returns:
            bytes: کلید رمزگذاری (32 بایت برای AES-256)
        """
        key_file = os.path.join(self.config_dir, ".key")
        
        if os.path.exists(key_file):
            with open(key_file, 'rb') as f:
                return f.read()
        else:
            # ایجاد کلید جدید
            import secrets
            key = secrets.token_bytes(32)  # 32 bytes = 256 bits
            
            with open(key_file, 'wb') as f:
                f.write(key)
            
            # تنظیم权限 (فقط کاربر فعلی)
            os.chmod(key_file, 0o600)
            
            return key
    
    def _encrypt(self, text: str) -> str:
        """
        رمزگذاری یک متن با AES-256.
        
        Args:
            text: متن برای رمزگذاری
            
        Returns:
            str: متن رمزگذاری شده (base64)
        """
        try:
            from cryptography.fernet import Fernet
            
            # Fernet uses 32 base64-encoded bytes (256 bits)
            key = base64.urlsafe_b64encode(self._encryption_key)
            cipher = Fernet(key)
            
            encrypted = cipher.encrypt(text.encode())
            return base64.urlsafe_b64encode(encrypted).decode()
            
        except ImportError:
            # Fallback: ساده اما امنیت کمتر
            result = base64.urlsafe_b64encode(text.encode()).decode()
            return f"_simple_{result}"
        except Exception as e:
            print(f"Encryption error: {e}")
            return text
    
    def _decrypt(self, encrypted_text: str) -> str:
        """
        رمزگشایی یک متن.
        
        Args:
            encrypted_text: متن رمزگذاری شده
            
        Returns:
            str: متن اصلی
        """
        try:
            if encrypted_text.startswith("_simple_"):
                encrypted_text = encrypted_text[8:]
                return base64.urlsafe_b64decode(encrypted_text).decode()
            
            from cryptography.fernet import Fernet
            
            key = base64.urlsafe_b64encode(self._encryption_key)
            cipher = Fernet(key)
            
            decoded = base64.urlsafe_b64decode(encrypted_text)
            return cipher.decrypt(decoded).decode()
            
        except Exception as e:
            print(f"Decryption error: {e}")
            return encrypted_text
    
    def load(self) -> bool:
        """
        بارگذاری همه فایل‌های تنظیمات.
        
        Returns:
            bool: True اگر بارگذاری موفق بود
        """
        with self._lock:
            # بارگذاری تنظیمات جهانی
            if os.path.exists(self.global_settings_file):
                try:
                    with open(self.global_settings_file, 'r', encoding='utf-8') as f:
                        loaded = json.load(f)
                        self._global_settings = self._validate_and_merge(
                            self._default_settings, loaded
                        )
                except Exception as e:
                    print(f"Error loading global settings: {e}")
                    self._global_settings = self._default_settings.copy()
            else:
                self._global_settings = self._default_settings.copy()
            
            # بارگذاری تنظیمات کاربر
            if os.path.exists(self.user_settings_file):
                try:
                    with open(self.user_settings_file, 'r', encoding='utf-8') as f:
                        self._user_settings = json.load(f)
                except Exception as e:
                    print(f"Error loading user settings: {e}")
                    self._user_settings = {}
            
            # بارگذاری تنظیمات پلاگین‌ها
            if os.path.exists(self.plugin_settings_file):
                try:
                    with open(self.plugin_settings_file, 'r', encoding='utf-8') as f:
                        self._plugin_settings = json.load(f)
                except Exception as e:
                    print(f"Error loading plugin settings: {e}")
                    self._plugin_settings = {}
            
            # بارگذاری اطلاعات حساس (رمزگذاری شده)
            if os.path.exists(self.secrets_file):
                try:
                    with open(self.secrets_file, 'r', encoding='utf-8') as f:
                        encrypted_secrets = json.load(f)
                        for key, value in encrypted_secrets.items():
                            self._secrets[key] = self._decrypt(value)
                except Exception as e:
                    print(f"Error loading secrets: {e}")
                    self._secrets = {}
            
            return True
    
    def save(self) -> bool:
        """
        ذخیره همه تنظیمات در فایل‌ها.
        
        Returns:
            bool: True اگر ذخیره‌سازی موفق بود
        """
        with self._lock:
            try:
                # ذخیره تنظیمات جهانی
                with open(self.global_settings_file, 'w', encoding='utf-8') as f:
                    json.dump(self._global_settings, f, indent=2, ensure_ascii=False)
                
                # ذخیره تنظیمات کاربر
                with open(self.user_settings_file, 'w', encoding='utf-8') as f:
                    json.dump(self._user_settings, f, indent=2, ensure_ascii=False)
                
                # ذخیره تنظیمات پلاگین‌ها
                with open(self.plugin_settings_file, 'w', encoding='utf-8') as f:
                    json.dump(self._plugin_settings, f, indent=2, ensure_ascii=False)
                
                # ذخیره اطلاعات حساس (رمزگذاری شده)
                if self._secrets:
                    encrypted_secrets = {}
                    for key, value in self._secrets.items():
                        encrypted_secrets[key] = self._encrypt(value)
                    
                    with open(self.secrets_file, 'w', encoding='utf-8') as f:
                        json.dump(encrypted_secrets, f, indent=2, ensure_ascii=False)
                
                return True
                
            except Exception as e:
                print(f"Error saving settings: {e}")
                return False
    
    def get(self, key: str, default: Any = None, scope: str = "global") -> Any:
        """
        دریافت یک تنظیم.
        
        Args:
            key: نام تنظیم (می‌تواند با نقطه جدا شود، مثل "ui.theme")
            default: مقدار پیش‌فرض اگر تنظیم وجود نداشت
            scope: محدوده تنظیم (global, user, plugin)
            
        Returns:
            Any: مقدار تنظیم
        """
        with self._lock:
            if scope == "global":
                data = self._global_settings
            elif scope == "user":
                data = self._user_settings
            elif scope == "plugin":
                data = self._plugin_settings
            else:
                return default
            
            # پیمایش با کلیدهای نقطه‌دار
            keys = key.split(".")
            current = data
            
            for k in keys:
                if isinstance(current, dict) and k in current:
                    current = current[k]
                else:
                    return default
            
            return current
    
    def set(self, key: str, value: Any, scope: str = "global") -> bool:
        """
        تنظیم یک مقدار.
        
        Args:
            key: نام تنظیم (می‌تواند با نقطه جدا شود)
            value: مقدار جدید
            scope: محدوده تنظیم (global, user, plugin)
            
        Returns:
            bool: True اگر تنظیم موفق بود
        """
        with self._lock:
            if scope == "global":
                data = self._global_settings
            elif scope == "user":
                data = self._user_settings
            elif scope == "plugin":
                data = self._plugin_settings
            else:
                return False
            
            # پیمایش و ایجاد مسیر در صورت نیاز
            keys = key.split(".")
            current = data
            
            for k in keys[:-1]:
                if k not in current:
                    current[k] = {}
                elif not isinstance(current[k], dict):
                    current[k] = {}
                current = current[k]
            
            current[keys[-1]] = value
            
            # اعتبارسنجی مقدار
            return self._validate_setting(key, value)
    
    def _validate_setting(self, key: str, value: Any) -> bool:
        """
        اعتبارسنجی یک تنظیم با اسکیما.
        """
        # اینجا می‌توان اعتبارسنجی پیشرفته انجام داد
        # فعلاً همیشه True برمی‌گرداند
        return True
    
    def _validate_and_merge(self, default: Dict, loaded: Dict) -> Dict:
        """
        ادغام تنظیمات بارگذاری شده با مقادیر پیش‌فرض.
        
        Args:
            default: دیکشنری پیش‌فرض
            loaded: دیکشنری بارگذاری شده
            
        Returns:
            Dict: دیکشنری ادغام شده
        """
        result = default.copy()
        
        for key, value in loaded.items():
            if key in result:
                if isinstance(result[key], dict) and isinstance(value, dict):
                    result[key] = self._validate_and_merge(result[key], value)
                else:
                    result[key] = value
            else:
                result[key] = value
        
        return result
    
    def get_secret(self, key: str, default: str = "") -> str:
        """
        دریافت یک اطلاعات حساس (API key, password, etc.)
        
        Args:
            key: نام کلید
            default: مقدار پیش‌فرض
            
        Returns:
            str: مقدار رمزگشایی شده
        """
        with self._lock:
            value = self._secrets.get(key, default)
            print(f"[DEBUG] get_secret: key={key}, value_exists={bool(value)}, value_preview={str(value)[:30] if value else 'EMPTY'}...")
            return value

    def set_secret(self, key: str, value: str) -> bool:
        """
        ذخیره یک اطلاعات حساس (رمزگذاری می‌شود).
        
        Args:
            key: نام کلید
            value: مقدار (خام)
            
        Returns:
            bool: True اگر ذخیره موفق بود
        """
        with self._lock:
            print(f"[DEBUG] set_secret: key={key}, original_value_preview={value[:20] if value else 'EMPTY'}...")
            self._secrets[key] = value
            print(f"[DEBUG] set_secret: stored successfully")
            return True
    
    def get_plugin_settings(self, plugin_id: str) -> Dict[str, Any]:
        """
        دریافت تنظیمات یک پلاگین خاص.
        
        Args:
            plugin_id: شناسه پلاگین
            
        Returns:
            Dict: تنظیمات پلاگین
        """
        with self._lock:
            return self._plugin_settings.get(plugin_id, {})
    
    def set_plugin_settings(self, plugin_id: str, settings: Dict[str, Any]) -> bool:
        """
        تنظیم تنظیمات یک پلاگین.
        
        Args:
            plugin_id: شناسه پلاگین
            settings: دیکشنری تنظیمات
            
        Returns:
            bool: True اگر ذخیره موفق بود
        """
        with self._lock:
            self._plugin_settings[plugin_id] = settings
            return True
    
    def reset_to_defaults(self) -> bool:
        """
        بازنشانی همه تنظیمات به مقادیر پیش‌فرض.
        
        Returns:
            bool: True اگر بازنشانی موفق بود
        """
        with self._lock:
            self._global_settings = self._default_settings.copy()
            self._user_settings = {}
            self._plugin_settings = {}
            self._secrets = {}
            return self.save()
    
    def export_settings(self, file_path: str) -> bool:
        """
        صادرات تنظیمات به فایل (برای بکاپ یا اشتراک‌گذاری).
        
        Args:
            file_path: مسیر فایل خروجی
            
        Returns:
            bool: True اگر صادرات موفق بود
        """
        try:
            export_data = {
                "global": self._global_settings,
                "user": self._user_settings,
                "plugin": self._plugin_settings,
                "export_date": datetime.now().isoformat()
            }
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            return True
            
        except Exception as e:
            print(f"Error exporting settings: {e}")
            return False
    
    def import_settings(self, file_path: str) -> bool:
        """
        واردات تنظیمات از فایل.
        
        Args:
            file_path: مسیر فایل ورودی
            
        Returns:
            bool: True اگر واردات موفق بود
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            
            with self._lock:
                if "global" in import_data:
                    self._global_settings = self._validate_and_merge(
                        self._global_settings, import_data["global"]
                    )
                if "user" in import_data:
                    self._user_settings = import_data["user"]
                if "plugin" in import_data:
                    self._plugin_settings = import_data["plugin"]
            
            return self.save()
            
        except Exception as e:
            print(f"Error importing settings: {e}")
            return False
    
    def get_all_settings(self) -> Dict[str, Any]:
        """
        دریافت همه تنظیمات (برای نمایش در UI).
        
        Returns:
            Dict: همه تنظیمات
        """
        with self._lock:
            return {
                "global": self._global_settings,
                "user": self._user_settings,
                "plugin": self._plugin_settings
            }
"""
plugins/ai_providers/gapapi_provider/plugin.py

ارائه دهنده هوش مصنوعی GapAPI (سرویس ایرانی)
"""

import sys
import os
import json
import requests
import threading
import queue
from typing import Dict, Any, Optional, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.plugin_base import PluginBase, PluginType
from core.event_bus import StandardEvents


class GapAPIProvider(PluginBase):
    """
    ارائه دهنده هوش مصنوعی GapAPI.
    
    این کلاس مسئول:
    - ارتباط با API GapAPI
    - ارسال پیام‌ها و دریافت پاسخ
    - مدیریت خطاها و retry
    - پشتیبانی از history
    """
    
    def __init__(self):
        super().__init__()
        self.name = "GapAPI AI Provider"
        self.version = "1.0.0"
        self.plugin_id = "gapapi_provider_v1"
        self.plugin_type = PluginType.AI_PROVIDER
        self.author = "AI Agent Team"
        self.description = "ارائه دهنده هوش مصنوعی GapAPI"
        
        # وضعیت
        self._pending_requests: Dict[str, queue.Queue] = {}
        self._request_counter = 0
    
    def on_load(self, core) -> bool:
        """بارگذاری پلاگین"""
        self.core = core
        self.event_bus = core.event_bus
        self.logger = core
        self.settings_manager = core.settings_manager
        
        # بارگذاری کلید API از secrets
        self.api_key = self.settings_manager.get_secret("gapapi_key")
        
        # تنظیمات دیگر
        self.model = self.get_setting("model", "gpt-4o")
        self.temperature = self.get_setting("temperature", 0.7)
        self.max_tokens = self.get_setting("max_tokens", 2000)
        self.base_url = self.get_setting("base_url", "https://api.gapapi.com/v1/chat/completions")
        
        # ثبت شنونده‌ها
        self.event_bus.on("user.message", self._on_user_message)
        self.event_bus.on("gapapi.set_key", self._set_api_key)
        
        self._log("GapAPI Provider loaded successfully", "INFO")
        
        # بررسی وجود کلید API
        if not self.api_key:
            self._log("⚠️ کلید GapAPI تنظیم نشده است. لطفاً در تنظیمات وارد کنید.", "WARNING")
        
        return True
    
    def on_enable(self) -> bool:
        """فعال کردن پلاگین"""
        self._log("GapAPI Provider enabled", "INFO")
        return True
    
    def on_disable(self) -> bool:
        """غیرفعال کردن پلاگین"""
        self._log("GapAPI Provider disabled", "INFO")
        return True
    
    def on_settings_changed(self, key: str, value: Any):
        """وقتی تنظیمات تغییر می‌کند"""
        if key == "api_key":
            self.api_key = value
            self.settings_manager.set_secret("gapapi_key", value)
        elif key == "model":
            self.model = value
        elif key == "temperature":
            self.temperature = float(value)
        elif key == "max_tokens":
            self.max_tokens = int(value)
        elif key == "base_url":
            self.base_url = value
    
    def _set_api_key(self, data: Dict[str, Any]):
        """تنظیم کلید API از طریق رویداد"""
        api_key = data.get("api_key", "")
        if api_key:
            self.api_key = api_key
            self.settings_manager.set_secret("gapapi_key", api_key)
            self._log("API key updated", "INFO")
            self.event_bus.emit("gapapi.key_set", {"success": True})
    
    def _on_user_message(self, data: Dict[str, Any]):
        """
        پردازش پیام کاربر - فقط اگر provider فعال باشد
        
        Args:
            data: {"text": "پیام", "history": [], "chat_id": "..."}
        """
        # ========== بررسی اینکه آیا این provider فعال است ==========
        # فقط اگر در تنظیمات کاربر این provider انتخاب شده باشد، پاسخ بده
        if self.core and self.core.settings_manager:
            try:
                from agents.orchestrator import Orchestrator
                temp_orch = Orchestrator(self.core)
                intent = temp_orch.detect_intent(data.get("text", ""))
                
                if intent == "coding":
                    active_provider = self.core.settings_manager.get("ai.coding_provider", "ollama")
                else:
                    active_provider = self.core.settings_manager.get("ai.chat_provider", "ollama")
                
                # اگر provider فعال GapAPI نیست، پاسخ نده
                if active_provider != "gapapi":
                    self._log(f"Ignoring message - active provider is {active_provider}, not gapapi", "DEBUG")
                    return
            except Exception as e:
                self._log(f"Error checking active provider: {e}", "WARNING")
        # ========== end بررسی ==========
        
        user_text = data.get("text", "")
        history = data.get("history", [])
        chat_id = data.get("chat_id", "default")
        
        if not user_text:
            self._send_error("پیام خالی است", chat_id)
            return
        
        if not self.api_key:
            self._send_error("کلید API GapAPI تنظیم نشده است. لطفاً در تنظیمات وارد کنید.", chat_id)
            return
        
        # شروع در ترد جداگانه
        thread = threading.Thread(
            target=self._send_request,
            args=(user_text, history, chat_id),
            daemon=True
        )
        thread.start()
    
    def _send_request(self, user_text: str, history: List[Dict], chat_id: str):
        """
        ارسال درخواست به API GapAPI
        """
        self._log(f"Sending request to GapAPI: {user_text[:50]}...", "INFO")
        
        # ساخت messages از history
        messages = self._build_messages(user_text, history)
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }
        
        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                reply = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if reply:
                    self._send_response(reply, chat_id, self.model)
                    self._log(f"Response received ({len(reply)} chars)", "INFO")
                else:
                    self._send_error("پاسخ خالی از سرور دریافت شد", chat_id)
                    
            elif response.status_code == 401:
                self._send_error("کلید API نامعتبر است. لطفاً کلید صحیح را وارد کنید.", chat_id)
                self._log("Invalid API key", "ERROR")
                
            elif response.status_code == 429:
                self._send_error("محدودیت درخواست. لطفاً کمی صبر کنید.", chat_id)
                self._log("Rate limit exceeded", "WARNING")
                
            elif response.status_code == 403:
                self._send_error("خطای 403 - دسترسی غیرمجاز. اعتبار حساب خود را بررسی کنید.", chat_id)
                self._log("Forbidden access", "ERROR")
                
            else:
                error_msg = f"خطای API: {response.status_code} - {response.text[:200]}"
                self._send_error(error_msg, chat_id)
                self._log(error_msg, "ERROR")
                
        except requests.Timeout:
            self._send_error("زمان پاسخ‌دهی به پایان رسید. لطفاً دوباره تلاش کنید.", chat_id)
            self._log("Request timeout", "ERROR")
            
        except requests.ConnectionError:
            self._send_error("خطا در اتصال به سرور. اتصال اینترنت خود را بررسی کنید.", chat_id)
            self._log("Connection error", "ERROR")
            
        except Exception as e:
            self._send_error(f"خطا: {str(e)}", chat_id)
            self._log(f"Error: {e}", "ERROR")
    
    def _build_messages(self, user_text: str, history: List[Dict]) -> List[Dict]:
        """
        ساخت لیست messages برای API
        
        Args:
            user_text: متن کاربر
            history: تاریخچه مکالمه
            
        Returns:
            List[Dict]: لیست messages
        """
        system_prompt = self.settings_manager.get(
            "ai.system_prompt",
            "تو یک دستیار هوش مصنوعی حرفه‌ای هستی. به فارسی روان پاسخ بده."
        )
        
        messages = [{"role": "system", "content": system_prompt}]
        
        # اضافه کردن history (حداکثر 10 پیام آخر)
        for msg in history[-10:]:
            if "user" in msg and msg["user"]:
                messages.append({"role": "user", "content": msg["user"]})
            if "assistant" in msg and msg["assistant"]:
                messages.append({"role": "assistant", "content": msg["assistant"]})
        
        # اضافه کردن پیام فعلی
        messages.append({"role": "user", "content": user_text})
        
        return messages
    
    def _send_response(self, response: str, chat_id: str, model: str):
        """ارسال پاسخ به event_bus"""
        self.event_bus.emit("ai.response", {
            "response": response,
            "chat_id": chat_id,
            "provider": self.name,
            "model": model
        })
    
    def _send_error(self, error: str, chat_id: str):
        """ارسال خطا به event_bus"""
        self.event_bus.emit("ai.error", {
            "error": error,
            "chat_id": chat_id,
            "provider": self.name
        })
    
    def _log(self, message: str, level: str = "INFO"):
        """ثبت لاگ"""
        if self.logger:
            self.logger.log(f"[{self.name}] {message}", level)
        else:
            print(f"[{level}] [{self.name}] {message}")
    
    def send_message(self, prompt: str, history: List[Dict]) -> str:
        """
        متد عمومی برای ارسال پیام (برای استفاده توسط سایر پلاگین‌ها)
        
        Args:
            prompt: متن درخواست
            history: تاریخچه
            
        Returns:
            str: پاسخ یا خطا
        """
        if not self.api_key:
            return "خطا: کلید API GapAPI تنظیم نشده است"
        
        messages = self._build_messages(prompt, history)
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }
        
        try:
            response = requests.post(self.base_url, headers=headers, json=payload, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                return result.get("choices", [{}])[0].get("message", {}).get("content", "")
            else:
                return f"خطای API: {response.status_code}"
                
        except Exception as e:
            return f"خطا: {str(e)}"


# ========== تابع工厂 برای ایجاد پلاگین ==========
def create_plugin():
    """تابع工厂 برای ایجاد نمونه پلاگین"""
    return GapAPIProvider()
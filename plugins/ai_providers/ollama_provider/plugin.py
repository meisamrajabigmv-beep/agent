"""
plugins/ai_providers/ollama_provider/plugin.py

ارائه دهنده هوش مصنوعی Ollama - مدل‌های محلی آفلاین
"""

import sys
import os
import json
import requests
import threading
from typing import Dict, Any, Optional, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.plugin_base import PluginBase, PluginType
from core.event_bus import StandardEvents


class OllamaProvider(PluginBase):
    """
    ارائه دهنده هوش مصنوعی Ollama.
    
    این کلاس مسئول:
    - ارتباط با سرور محلی Ollama
    - ارسال پیام‌ها و دریافت پاسخ
    - مدیریت خطاها و اتصال
    - پشتیبانی از استریم (اختیاری)
    """
    
    def __init__(self):
        super().__init__()
        self.name = "Ollama AI Provider"
        self.version = "1.0.0"
        self.plugin_id = "ollama_provider_v1"
        self.plugin_type = PluginType.AI_PROVIDER
        self.author = "AI Agent Team"
        self.description = "ارائه دهنده هوش مصنوعی Ollama - مدل‌های محلی"
        
        # وضعیت
        self._connected = False
    
    def on_load(self, core) -> bool:
        """بارگذاری پلاگین"""
        self.core = core
        self.event_bus = core.event_bus
        self.logger = core
        self.settings_manager = core.settings_manager
        
        # تنظیمات
        self.ollama_url = self.get_setting("ollama_url", "http://localhost:11434")
        self.model = self.get_setting("model", "qwen2.5-coder:1.5b")
        self.temperature = self.get_setting("temperature", 0.7)
        self.num_predict = self.get_setting("num_predict", 2000)
        
        # ثبت شنونده‌ها
        self.event_bus.on("user.message", self._on_user_message)
        self.event_bus.on("ollama.check_connection", self._check_connection)
        self.event_bus.on("ollama.set_model", self._set_model)
        
        # بررسی اتصال
        self._check_connection(None)
        
        self._log("Ollama Provider loaded successfully", "INFO")
        return True
    
    def on_enable(self) -> bool:
        """فعال کردن پلاگین"""
        self._log("Ollama Provider enabled", "INFO")
        return True
    
    def on_disable(self) -> bool:
        """غیرفعال کردن پلاگین"""
        self._log("Ollama Provider disabled", "INFO")
        return True
    
    def on_settings_changed(self, key: str, value: Any):
        """وقتی تنظیمات تغییر می‌کند"""
        if key == "ollama_url":
            self.ollama_url = value
            self._check_connection(None)
        elif key == "model":
            self.model = value
        elif key == "temperature":
            self.temperature = float(value)
        elif key == "num_predict":
            self.num_predict = int(value)
    
    def _check_connection(self, data):
        """بررسی اتصال به سرور Ollama"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                self._connected = True
                self._log("Connected to Ollama server", "INFO")
                self.event_bus.emit("ollama.connected", {"status": True})
            else:
                self._connected = False
                self._log(f"Ollama server returned {response.status_code}", "WARNING")
        except requests.ConnectionError:
            self._connected = False
            self._log("Could not connect to Ollama server. Make sure it's running.", "WARNING")
            self.event_bus.emit("ollama.connected", {"status": False, "error": "Connection refused"})
        except Exception as e:
            self._connected = False
            self._log(f"Connection check error: {e}", "ERROR")
    
    def _set_model(self, data: Dict[str, Any]):
        """تغییر مدل فعال"""
        model = data.get("model", "")
        if model:
            self.model = model
            self.set_setting("model", model)
            self._log(f"Model changed to: {model}", "INFO")
            self.event_bus.emit("ollama.model_changed", {"model": model})
    
    def _on_user_message(self, data: Dict[str, Any]):
        """
        پردازش پیام کاربر - فقط اگر provider فعال باشد
        
        Args:
            data: {"text": "پیام", "history": [], "chat_id": "..."}
        """
        # ========== بررسی اینکه آیا این provider فعال است ==========
        if self.core and self.core.settings_manager:
            try:
                from agents.orchestrator import Orchestrator
                temp_orch = Orchestrator(self.core)
                intent = temp_orch.detect_intent(data.get("text", ""))
                
                if intent == "coding":
                    active_provider = self.core.settings_manager.get("ai.coding_provider", "ollama")
                else:
                    active_provider = self.core.settings_manager.get("ai.chat_provider", "ollama")
                
                # اگر provider فعال Ollama نیست، پاسخ نده
                if active_provider != "ollama":
                    self._log(f"Ignoring message - active provider is {active_provider}, not ollama", "DEBUG")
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
        
        if not self._connected:
            self._send_error("اتصال به سرور Ollama برقرار نیست. لطفاً مطمئن شوید Ollama در حال اجراست.", chat_id)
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
        ارسال درخواست به سرور Ollama
        """
        self._log(f"Sending request to Ollama: {user_text[:50]}...", "INFO")
        
        # ساخت پرامپت از history
        prompt = self._build_prompt(user_text, history)
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.num_predict
            }
        }
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json=payload,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                reply = result.get("response", "")
                
                if reply:
                    self._send_response(reply, chat_id, self.model)
                    self._log(f"Response received ({len(reply)} chars)", "INFO")
                else:
                    self._send_error("پاسخ خالی از مدل دریافت شد", chat_id)
                    
            elif response.status_code == 404:
                error_msg = f"مدل '{self.model}' یافت نشد. لطفاً ابتدا مدل را نصب کنید: ollama pull {self.model}"
                self._send_error(error_msg, chat_id)
                self._log(error_msg, "ERROR")
                
            else:
                error_msg = f"خطای Ollama: {response.status_code} - {response.text[:200]}"
                self._send_error(error_msg, chat_id)
                self._log(error_msg, "ERROR")
                
        except requests.Timeout:
            self._send_error("زمان پاسخ‌دهی به پایان رسید. مدل ممکن است سنگین باشد یا مشکل داشته باشد.", chat_id)
            self._log("Request timeout", "ERROR")
            
        except requests.ConnectionError:
            self._send_error("اتصال به سرور Ollama قطع شد. مطمئن شوید Ollama در حال اجراست.", chat_id)
            self._log("Connection error", "ERROR")
            
        except Exception as e:
            self._send_error(f"خطا: {str(e)}", chat_id)
            self._log(f"Error: {e}", "ERROR")
    
    def _build_prompt(self, user_text: str, history: List[Dict]) -> str:
        """
        ساخت پرامپت از تاریخچه
        
        Args:
            user_text: متن کاربر
            history: تاریخچه مکالمه
            
        Returns:
            str: پرامپت کامل
        """
        system_prompt = self.settings_manager.get(
            "ai.system_prompt",
            "تو یک دستیار هوش مصنوعی حرفه‌ای هستی. به فارسی روان پاسخ بده."
        )
        
        prompt_parts = [f"System: {system_prompt}"]
        
        # اضافه کردن history (حداکثر 10 پیام آخر)
        for msg in history[-10:]:
            if "user" in msg and msg["user"]:
                prompt_parts.append(f"User: {msg['user']}")
            if "assistant" in msg and msg["assistant"]:
                prompt_parts.append(f"Assistant: {msg['assistant']}")
        
        # اضافه کردن پیام فعلی
        prompt_parts.append(f"User: {user_text}")
        prompt_parts.append("Assistant:")
        
        return "\n".join(prompt_parts)
    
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
        if not self._connected:
            return "خطا: اتصال به سرور Ollama برقرار نیست"
        
        full_prompt = self._build_prompt(prompt, history)
        
        payload = {
            "model": self.model,
            "prompt": full_prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.num_predict
            }
        }
        
        try:
            response = requests.post(f"{self.ollama_url}/api/generate", json=payload, timeout=120)
            
            if response.status_code == 200:
                return response.json().get("response", "")
            else:
                return f"خطای Ollama: {response.status_code}"
                
        except Exception as e:
            return f"خطا: {str(e)}"
    
    def list_models(self) -> List[str]:
        """
        دریافت لیست مدل‌های نصب شده
        
        Returns:
            List[str]: لیست نام مدل‌ها
        """
        if not self._connected:
            return []
        
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=10)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m.get("name", "") for m in models]
        except:
            pass
        
        return []
    
    def pull_model(self, model_name: str, callback=None) -> bool:
        """
        دانلود یک مدل جدید
        
        Args:
            model_name: نام مدل
            callback: تابع callback برای پیشرفت
            
        Returns:
            bool: موفقیت
        """
        self._log(f"Pulling model: {model_name}", "INFO")
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/pull",
                json={"name": model_name},
                stream=True,
                timeout=600
            )
            
            if response.status_code == 200:
                for line in response.iter_lines():
                    if line:
                        try:
                            data = json.loads(line)
                            if callback and "completed" in data:
                                total = data.get("total", 1)
                                completed = data.get("completed", 0)
                                percent = (completed / total) * 100 if total > 0 else 0
                                callback(percent, data.get("status", ""))
                        except:
                            pass
                return True
            else:
                self._log(f"Pull failed: {response.status_code}", "ERROR")
                return False
                
        except Exception as e:
            self._log(f"Pull error: {e}", "ERROR")
            return False


# ========== تابع工厂 برای ایجاد پلاگین ==========
def create_plugin():
    """تابع工厂 برای ایجاد نمونه پلاگین"""
    return OllamaProvider()
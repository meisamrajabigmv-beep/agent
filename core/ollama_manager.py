"""
core/ollama_manager.py

مدیریت Ollama - نسخه God Mode Enterprise (اصلاح شده)
"""

import os
import subprocess
import time
import requests
from typing import Dict, List, Optional, Callable


class OllamaManager:
    """
    مدیریت پیشرفته Ollama (Portable Mode)
    """

    def __init__(self, base_path: str = None, callback: Callable = None):
        self.base_path = base_path or os.path.dirname(os.path.dirname(__file__))
        self.portable_dir = os.path.join(self.base_path, "portable_ollama")
        self.ollama_path = os.path.join(self.portable_dir, "ollama.exe")
        self.models_path = os.path.join(self.portable_dir, "models")
        self.ollama_port = 11434
        self._process = None
        self._callback = callback

        os.environ["OLLAMA_MODELS"] = self.models_path
        os.makedirs(self.portable_dir, exist_ok=True)
        os.makedirs(self.models_path, exist_ok=True)

    def _log(self, msg: str, level: str = "INFO"):
        """لاگینگ هوشمند"""
        if self._callback:
            self._callback(msg, level)
        elif level in ["ERROR", "WARNING", "CRITICAL"]:
            print(f"[OllamaManager] [{level}] {msg}")

    # ====================== وضعیت ======================

    def is_installed(self) -> bool:
        return os.path.exists(self.ollama_path)

    def is_running(self) -> bool:
        try:
            r = requests.get(f"http://localhost:{self.ollama_port}/api/tags", timeout=2)
            return r.status_code == 200
        except:
            return False

    def get_installed_models(self) -> List[str]:
        if not self.is_running():
            return []
        try:
            r = requests.get(f"http://localhost:{self.ollama_port}/api/tags", timeout=5)
            if r.status_code == 200:
                return [m.get("name") for m in r.json().get("models", [])]
        except:
            pass
        return []

    def is_model_installed(self, model_name: str = "qwen2.5-coder:1.5b") -> bool:
        return model_name in self.get_installed_models() or os.path.exists(
            os.path.join(self.models_path, model_name.replace(":", "_"))
        )

    def get_status(self) -> Dict:
        installed = self.is_installed()
        running = self.is_running() if installed else False
        models = self.get_installed_models() if running else []

        return {
            "installed": installed,
            "running": running,
            "models": models,
            "models_count": len(models),
            "has_default_model": self.is_model_installed(),
            "models_path": self.models_path,
        }

    # ====================== کنترل سرور ======================

    def start_server(self) -> bool:
        if self.is_running():
            return True
        if not self.is_installed():
            self._log("Ollama.exe پیدا نشد", "WARNING")
            return False

        try:
            self._process = subprocess.Popen(
                [self.ollama_path, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            for _ in range(12):
                time.sleep(1)
                if self.is_running():
                    self._log("✅ Ollama server started", "SUCCESS")
                    return True
            return False
        except Exception as e:
            self._log(f"خطا در شروع سرور: {e}", "ERROR")
            return False

    # ====================== دانلود و مدیریت ======================

    def _download_ollama(self) -> bool:
        """
        دانلود فایل نصب Ollama
        """
        url = "https://github.com/ollama/ollama/releases/download/v0.6.0/OllamaSetup.exe"
        self._log(f"در حال دانلود Ollama...", "INFO")
        
        try:
            response = requests.get(url, stream=True)
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(self.ollama_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        percent = (downloaded / total_size) * 100
                        self._log(f"پیشرفت: {percent:.1f}%", "DEBUG")
            
            self._log("✅ Ollama دانلود شد", "SUCCESS")
            return True
        except Exception as e:
            self._log(f"❌ خطا: {e}", "ERROR")
            return False

    def _pull_model(self, model_name: str = "qwen2.5-coder:1.5b") -> bool:
        """
        دانلود مدل (متد خصوصی که UI از آن استفاده می‌کند)
        """
        if not self.is_installed():
            self._log("Ollama نصب نشده است", "ERROR")
            return False

        self._log(f"در حال دانلود مدل {model_name} ...", "INFO")

        try:
            process = subprocess.Popen(
                [self.ollama_path, "pull", model_name],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            for line in process.stdout:
                line = line.strip()
                if line:
                    self._log(line[:120], "DEBUG")

            process.wait(timeout=900)  # 15 دقیقه

            if process.returncode == 0:
                self._log(f"✅ مدل {model_name} با موفقیت دانلود شد", "SUCCESS")
                return True
            else:
                self._log(f"❌ خطا در دانلود مدل {model_name}", "ERROR")
                return False

        except subprocess.TimeoutExpired:
            process.kill()
            self._log("⏰ زمان دانلود مدل تمام شد", "ERROR")
            return False
        except Exception as e:
            self._log(f"خطا در دانلود مدل: {e}", "ERROR")
            return False

    def download_model_with_progress(self, model_name: str, progress_callback: Callable = None) -> bool:
        """
        دانلود مدل با نمایش پیشرفت (برای UI)
        
        Args:
            model_name: نام مدل
            progress_callback: تابع(percent, message) برای به‌روزرسانی UI
        
        Returns:
            bool: موفقیت
        """
        if not self.is_installed():
            if progress_callback:
                progress_callback(0, "Ollama نصب نشده است")
            return False

        if progress_callback:
            progress_callback(0, f"در حال دانلود {model_name}...")

        try:
            process = subprocess.Popen(
                [self.ollama_path, "pull", model_name],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            current_percent = 0
            for line in process.stdout:
                line = line.strip()
                if "pulling" in line and "%" in line:
                    import re
                    match = re.search(r'(\d+)%', line)
                    if match:
                        percent = int(match.group(1))
                        if percent > current_percent:
                            current_percent = percent
                            if progress_callback:
                                progress_callback(percent, f"دانلود {model_name}: {percent}%")
                elif "writing" in line:
                    if progress_callback:
                        progress_callback(current_percent, f"نهایی‌سازی {model_name}...")

            process.wait(timeout=900)

            if process.returncode == 0:
                if progress_callback:
                    progress_callback(100, f"✅ {model_name} دانلود شد")
                self._log(f"مدل {model_name} دانلود شد", "SUCCESS")
                return True
            else:
                if progress_callback:
                    progress_callback(0, f"❌ خطا در دانلود {model_name}")
                return False

        except subprocess.TimeoutExpired:
            process.kill()
            if progress_callback:
                progress_callback(0, "⏰ زمان دانلود تمام شد")
            return False
        except Exception as e:
            if progress_callback:
                progress_callback(0, f"❌ خطا: {e}")
            return False

    def set_active_model(self, model_name: str) -> bool:
        """تنظیم مدل فعال در settings.json"""
        try:
            import json
            settings_path = os.path.join(self.base_path, "config", "settings.json")
            if os.path.exists(settings_path):
                with open(settings_path, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                
                if "ai" not in settings:
                    settings["ai"] = {}
                settings["ai"]["default_model"] = model_name
                settings["ai"]["provider"] = "ollama"
                
                with open(settings_path, 'w', encoding='utf-8') as f:
                    json.dump(settings, f, indent=2, ensure_ascii=False)
                
                self._log(f"مدل فعال به {model_name} تغییر کرد", "SUCCESS")
                return True
        except Exception as e:
            self._log(f"خطا در تنظیم مدل: {e}", "ERROR")
        return False

    def list_available_models(self) -> List[Dict]:
        """دریافت لیست مدل‌های موجود برای دانلود"""
        return [
            {"name": "llama3.2:3b", "size_gb": 2.0, "description": "مناسب برای مکالمه فارسی", "quality": "⭐⭐⭐"},
            {"name": "gemma4:9b", "size_gb": 5.0, "description": "مدل جدید گوگل - چندزبانه", "quality": "⭐⭐⭐⭐"},
            {"name": "qwen2.5:7b", "size_gb": 4.0, "description": "چندزبانه قوی - مناسب فارسی", "quality": "⭐⭐⭐⭐"},
            {"name": "mistral:7b", "size_gb": 4.1, "description": "سریع و کارآمد", "quality": "⭐⭐⭐"},
            {"name": "phi4-mini:3.8b", "size_gb": 2.5, "description": "سبک برای سخت‌افزار ضعیف", "quality": "⭐⭐⭐"},
            {"name": "qwen3-coder:14b", "size_gb": 18.0, "description": "عالی برای کدنویسی", "quality": "⭐⭐⭐⭐"},
        ]

    def cleanup(self):
        if self._process:
            self._process.terminate()
            self._process = None
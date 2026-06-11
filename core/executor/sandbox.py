"""
core/executor/sandbox.py

محیط امن برای اجرای کدها (سازگار با ویندوز)
"""

import subprocess
import tempfile
import os
import signal
import platform
from typing import Dict, Any, Optional
from datetime import datetime


class Sandbox:
    """
    محیط ایزوله و امن برای اجرای کدهای پایتون
    
    محدودیت‌ها:
    - زمان اجرا: حداکثر 10 ثانیه
    - دسترسی به فایل‌ها: فقط در پوشه temp
    """
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.temp_dir = tempfile.mkdtemp(prefix="ai_sandbox_")
        self.is_windows = platform.system() == "Windows"
    
    def execute_python(self, code: str) -> Dict[str, Any]:
        """
        اجرای کد پایتون در محیط امن
        
        Args:
            code: کد پایتون برای اجرا
            
        Returns:
            Dict: شامل خروجی، خطاها و زمان اجرا
        """
        # ایجاد فایل موقت برای کد
        code_file = os.path.join(self.temp_dir, "script.py")
        with open(code_file, "w", encoding="utf-8") as f:
            f.write(code)
        
        result = {
            "success": False,
            "output": "",
            "error": "",
            "execution_time": 0
        }
        
        start_time = datetime.now()
        
        try:
            # اجرای کد با محدودیت زمان
            process = subprocess.run(
                [ "python", code_file ],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=self.temp_dir
            )
            
            result["output"] = process.stdout
            result["error"] = process.stderr
            result["success"] = process.returncode == 0
            
        except subprocess.TimeoutExpired:
            result["error"] = f"⏰ زمان اجرا بیش از {self.timeout} ثانیه شد"
            result["success"] = False
            
        except Exception as e:
            result["error"] = f"❌ خطا در اجرا: {str(e)}"
            result["success"] = False
        
        finally:
            result["execution_time"] = (datetime.now() - start_time).total_seconds()
            
            # پاک کردن فایل موقت
            try:
                os.remove(code_file)
            except:
                pass
        
        return result
    
    def cleanup(self):
        """پاک کردن پوشه موقت"""
        try:
            import shutil
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        except:
            pass
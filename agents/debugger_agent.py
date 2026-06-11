"""
agents/debugger_agent.py

Agent رفع خطا - مسئول پیدا کردن و رفع خطاهای کد
"""

from typing import Dict, Any, List, Optional
import re
from .base_agent import BaseAgent


class DebuggerAgent(BaseAgent):
    """
    Agent رفع خطا
    
    وظایف:
    - تحلیل خطاهای اجرا
    - پیشنهاد راه‌حل برای رفع خطا
    - اصلاح خودکار کد (در آینده)
    """
    
    def __init__(self):
        super().__init__("Debugger Agent", "1.0.0")
        
        # الگوهای خطای رایج
        self.error_patterns = {
            "ZeroDivisionError": "تقسیم بر صفر - مقدار مخرج را بررسی کنید",
            "TypeError": "نوع داده اشتباه - نوع متغیرها را بررسی کنید",
            "NameError": "متغیر تعریف نشده - متغیر را تعریف کنید",
            "IndexError": "خارج از محدوده لیست - اندیس را بررسی کنید",
            "KeyError": "کلید وجود ندارد - کلید را بررسی کنید",
            "ValueError": "مقدار نامعتبر - ورودی را بررسی کنید",
            "FileNotFoundError": "فایل پیدا نشد - مسیر فایل را بررسی کنید",
            "ImportError": "ماژول پیدا نشد - کتابخانه را نصب کنید",
            "IndentationError": "خطای فاصله گذاری - indent را بررسی کنید",
            "SyntaxError": "خطای نحوی - سینتکس کد را بررسی کنید"
        }
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        تحلیل و رفع خطا
        
        Args:
            task: شامل "code", "error", "context"
            
        Returns:
            Dict: شامل "analysis", "suggestions", "fixed_code"
        """
        code = task.get("code", "")
        error = task.get("error", "")
        context = task.get("context", {})
        
        self.log(f"Analyzing error: {error[:100]}...", "INFO")
        
        result = {
            "success": False,
            "analysis": "",
            "suggestions": [],
            "fixed_code": None,
            "error_type": None
        }
        
        # تشخیص نوع خطا
        for err_type, suggestion in self.error_patterns.items():
            if err_type in error:
                result["error_type"] = err_type
                result["suggestions"].append(suggestion)
                break
        
        # تحلیل خطا
        if "ZeroDivisionError" in error:
            result["analysis"] = "خطای تقسیم بر صفر. قبل از تقسیم، مقدار مخرج را بررسی کنید."
            result["suggestions"].append("اضافه کردن شرط if b == 0")
            
        elif "NameError" in error:
            import re
            var_match = re.search(r"name '(.+?)' is not defined", error)
            if var_match:
                var_name = var_match.group(1)
                result["analysis"] = f"متغیر '{var_name}' تعریف نشده است."
                result["suggestions"].append(f"متغیر '{var_name}' را قبل از استفاده تعریف کنید")
        
        elif "TypeError" in error:
            result["analysis"] = "خطای نوع داده. عملیات روی نوع داده نامناسب انجام شده است."
            result["suggestions"].append("از Type Hints برای مشخص کردن نوع داده استفاده کنید")
            result["suggestions"].append("قبل از عملیات، نوع داده را بررسی کنید")
        
        elif "IndentationError" in error:
            result["analysis"] = "خطای فاصله گذاری. فاصله‌ها (indent) در کد نامنظم هستند."
            result["suggestions"].append("از 4 فاصله (یا Tab) به صورت یکسان استفاده کنید")
        
        else:
            result["analysis"] = f"خطای ناشناخته: {error[:200]}"
            result["suggestions"].append("کد را خط به خط بررسی کنید")
            result["suggestions"].append("از print برای دیباگ استفاده کنید")
        
        result["success"] = len(result["suggestions"]) > 0
        
        self.add_to_history(task, result)
        
        return result
    
    def suggest_fix(self, code: str, error: str) -> Optional[str]:
        """
        پیشنهاد کد اصلاح شده
        
        Returns:
            str or None: کد اصلاح شده
        """
        if "ZeroDivisionError" in error:
            # اضافه کردن شرط بررسی تقسیم بر صفر
            lines = code.split('\n')
            for i, line in enumerate(lines):
                if '/' in line and '=' in line:
                    indent = len(line) - len(line.lstrip())
                    lines.insert(i, ' ' * indent + 'if b != 0:')
                    lines[i+1] = ' ' * (indent + 4) + line
                    return '\n'.join(lines)
        
        return None
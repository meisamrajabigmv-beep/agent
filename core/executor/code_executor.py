"""
core/executor/code_executor.py

مدیریت اجرای کدها
"""

from typing import Dict, Any, Optional
from .sandbox import Sandbox
from .file_saver import FileSaver


class CodeExecutor:
    """
    کلاس اصلی برای اجرای کدها
    
    قابلیت‌ها:
    - اجرای کد در محیط امن
    - ذخیره خودکار کدها
    - استخراج کد از پاسخ AI
    """
    
    def __init__(self, workspace_path: str = "workspace"):
        self.sandbox = Sandbox()
        self.file_saver = FileSaver(workspace_path)
        self.execution_history = []
    
    def execute_code(self, code: str, save: bool = True) -> Dict[str, Any]:
        """
        اجرای کد
        
        Args:
            code: کد برای اجرا
            save: آیا در فایل ذخیره شود؟
            
        Returns:
            Dict: نتیجه اجرا
        """
        result = {
            "success": False,
            "output": "",
            "error": "",
            "file_saved": None,
            "execution_time": 0
        }
        
        # ذخیره کد در فایل
        if save:
            filepath = self.file_saver.save_code(code)
            result["file_saved"] = filepath
        
        # اجرای کد
        exec_result = self.sandbox.execute_python(code)
        
        result["success"] = exec_result["success"]
        result["output"] = exec_result["output"]
        result["error"] = exec_result["error"]
        result["execution_time"] = exec_result["execution_time"]
        
        # ذخیره در تاریخچه
        self.execution_history.append({
            "timestamp": result.get("execution_time"),
            "success": result["success"],
            "output": result["output"][:200] if result["output"] else "",
            "error": result["error"][:200] if result["error"] else ""
        })
        
        # محدود کردن تاریخچه
        if len(self.execution_history) > 50:
            self.execution_history = self.execution_history[-50:]
        
        return result
    
    def extract_and_execute(self, response: str, save: bool = True) -> Dict[str, Any]:
        """
        استخراج کد از پاسخ AI و اجرای آن
        
        Args:
            response: پاسخ AI
            save: آیا ذخیره شود؟
            
        Returns:
            Dict: نتیجه اجرا
        """
        code = self.file_saver.extract_code_from_response(response)
        
        if not code:
            return {
                "success": False,
                "error": "❌ هیچ کدی در پاسخ یافت نشد",
                "output": "",
                "file_saved": None
            }
        
        return self.execute_code(code, save)
    
    def get_history(self) -> list:
        """دریافت تاریخچه اجراها"""
        return self.execution_history
    
    def cleanup(self):
        """پاکسازی محیط"""
        self.sandbox.cleanup()
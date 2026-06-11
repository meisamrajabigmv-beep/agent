"""
core/executor/file_saver.py

ذخیره خودکار کدهای تولید شده در فایل
"""

import os
from datetime import datetime
from typing import Optional


class FileSaver:
    """
    ذخیره‌سازی خودکار کدها در پوشه workspace
    """
    
    def __init__(self, workspace_path: str = "workspace"):
        self.workspace_path = workspace_path
        self._ensure_workspace()
    
    def _ensure_workspace(self):
        """اطمینان از وجود پوشه workspace"""
        os.makedirs(self.workspace_path, exist_ok=True)
    
    def save_code(self, code: str, filename: Optional[str] = None) -> str:
        """
        ذخیره کد در فایل
        
        Args:
            code: محتوای کد
            filename: نام فایل (اختیاری)
            
        Returns:
            str: مسیر کامل فایل ذخیره شده
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"generated_code_{timestamp}.py"
        
        # اگر پسوند نداشت، اضافه کن
        if not filename.endswith(".py"):
            filename += ".py"
        
        filepath = os.path.join(self.workspace_path, filename)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(code)
        
        return filepath
    
    def extract_code_from_response(self, response: str) -> Optional[str]:
        """
        استخراج کد پایتون از پاسخ AI
        
        Args:
            response: پاسخ AI
            
        Returns:
            str or None: کد استخراج شده
        """
        import re
        
        # الگوی ```python ... ```
        pattern = r"```python\n(.*?)```"
        matches = re.findall(pattern, response, re.DOTALL)
        
        if matches:
            return matches[0].strip()
        
        # الگوی ``` ... ```
        pattern2 = r"```\n(.*?)```"
        matches2 = re.findall(pattern2, response, re.DOTALL)
        
        if matches2:
            return matches2[0].strip()
        
        return None
    
    def get_workspace_files(self) -> list:
        """دریافت لیست فایل‌های workspace"""
        try:
            return [f for f in os.listdir(self.workspace_path) if f.endswith(".py")]
        except:
            return []
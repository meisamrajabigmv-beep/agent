"""
planner.py

برنامه‌ریزی گام‌های ساخت پروژه
"""

from typing import Dict, Any, List, Optional
import json
import re


class ProjectPlanner:
    """
    برنامه‌ریزی مراحل ساخت پروژه.
    
    این کلاس مسئول:
    - تجزیه درخواست کاربر به مراحل کوچک
    - تشخیص نوع پروژه (وب، CLI، API، ...)
    - تعیین وابستگی‌های مورد نیاز
    - برنامه‌ریزی ساختار پوشه‌ها
    """
    
    def __init__(self, ai_provider):
        """
        Args:
            ai_provider: نمونه از GapAPIProvider برای تولید کد
        """
        self.ai_provider = ai_provider
        self.project_types = {
            "python_cli": {
                "extensions": [".py"],
                "entry_point": "main.py",
                "dependencies_file": "requirements.txt",
                "run_command": "python {entry_point}"
            },
            "python_flask": {
                "extensions": [".py", ".html", ".css"],
                "entry_point": "app.py",
                "dependencies_file": "requirements.txt",
                "run_command": "python {entry_point}"
            },
            "javascript": {
                "extensions": [".js", ".json"],
                "entry_point": "index.js",
                "dependencies_file": "package.json",
                "run_command": "node {entry_point}"
            },
            "html_css": {
                "extensions": [".html", ".css", ".js"],
                "entry_point": "index.html",
                "dependencies_file": None,
                "run_command": "start {entry_point}"
            },
            "react": {
                "extensions": [".jsx", ".js", ".css"],
                "entry_point": "src/App.js",
                "dependencies_file": "package.json",
                "run_command": "npm start"
            }
        }
    
    def parse_request(self, user_request: str) -> Dict[str, Any]:
        """
        تجزیه درخواست کاربر و استخراج اطلاعات پروژه
        
        Args:
            user_request: متن درخواست کاربر
            
        Returns:
            دیکشنری شامل نوع پروژه، نام، توضیحات و ویژگی‌ها
        """
        request_lower = user_request.lower()
        
        # تشخیص نوع پروژه
        project_type = self._detect_project_type(request_lower)
        
        # استخراج نام پروژه
        project_name = self._extract_project_name(user_request)
        
        # استخراج توضیحات
        description = self._extract_description(user_request)
        
        # استخراج ویژگی‌های خاص
        features = self._extract_features(user_request)
        
        return {
            "type": project_type,
            "name": project_name,
            "description": description,
            "features": features,
            "raw_request": user_request
        }
    
    def _detect_project_type(self, text: str) -> str:
        """تشخیص نوع پروژه از متن درخواست"""
        
        if "flask" in text or "وب" in text or "web" in text and "python" in text:
            return "python_flask"
        elif "react" in text or "frontend" in text:
            return "react"
        elif "javascript" in text or "js" in text and "node" in text:
            return "javascript"
        elif "html" in text or "css" in text and "صفحه" in text:
            return "html_css"
        else:
            return "python_cli"
    
    def _extract_project_name(self, text: str) -> str:
        """استخراج نام پروژه از متن درخواست"""
        
        patterns = [
            r'اسم پروژه ([\w\-]+)',
            r'نام پروژه ([\w\-]+)',
            r'پروژه ([\w\-]+)',
            r'project ([\w\-]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        
        # نام پیش‌فرض
        return "my_project"
    
    def _extract_description(self, text: str) -> str:
        """استخراج توضیحات پروژه"""
        
        # حذف کلمات کلیدی اضافی
        clean_text = re.sub(r'(یه|یک|بساز|درست کن|بگو)', '', text)
        clean_text = re.sub(r'(پروژه.*با نام.*\w+\s*)', '', clean_text)
        
        return clean_text.strip()[:200]
    
    def _extract_features(self, text: str) -> List[str]:
        """استخراج ویژگی‌های درخواستی"""
        
        features = []
        
        feature_keywords = {
            "دکمه": "button",
            "فرم": "form",
            "دیتابیس": "database",
            "api": "api",
            "لاگین": "login",
            "ثبت نام": "register",
            "پروفایل": "profile",
            "آپلود": "upload",
            "دانلود": "download"
        }
        
        for keyword, feature in feature_keywords.items():
            if keyword in text.lower():
                features.append(feature)
        
        return features
    
    def create_plan(self, project_info: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        ایجاد برنامه گام‌های ساخت پروژه
        
        Args:
            project_info: اطلاعات پروژه از parse_request
            
        Returns:
            لیست گام‌های اجرایی
        """
        project_type = project_info["type"]
        project_name = project_info["name"]
        description = project_info["description"]
        features = project_info["features"]
        
        type_config = self.project_types.get(project_type, self.project_types["python_cli"])
        
        plan = [
            {
                "step": 1,
                "action": "create_folder",
                "description": f"ساخت پوشه پروژه {project_name}",
                "params": {"path": project_name}
            },
            {
                "step": 2,
                "action": "generate_code",
                "description": "تولید کد اصلی پروژه",
                "params": {
                    "project_type": project_type,
                    "project_name": project_name,
                    "description": description,
                    "features": features,
                    "entry_point": type_config["entry_point"]
                }
            },
            {
                "step": 3,
                "action": "generate_dependencies",
                "description": "تولید فایل وابستگی‌ها",
                "params": {
                    "project_type": project_type,
                    "dependencies_file": type_config["dependencies_file"]
                }
            },
            {
                "step": 4,
                "action": "install_dependencies",
                "description": "نصب وابستگی‌های مورد نیاز",
                "params": {
                    "project_type": project_type,
                    "dependencies_file": type_config["dependencies_file"]
                }
            },
            {
                "step": 5,
                "action": "run_project",
                "description": "اجرای پروژه",
                "params": {
                    "project_type": project_type,
                    "project_name": project_name,
                    "entry_point": type_config["entry_point"],
                    "run_command": type_config["run_command"]
                }
            },
            {
                "step": 6,
                "action": "open_in_vscode",
                "description": "باز کردن پروژه در VS Code",
                "params": {"path": project_name}
            }
        ]
        
        return plan
    
    def get_project_structure(self, project_type: str, project_name: str) -> Dict[str, str]:
        """
        تعیین ساختار پوشه‌ها و فایل‌های پروژه
        
        Returns:
            دیکشنری {مسیر_نسبی: نوع_فایل}
        """
        structures = {
            "python_cli": {
                f"{project_name}/main.py": "code",
                f"{project_name}/requirements.txt": "dependencies"
            },
            "python_flask": {
                f"{project_name}/app.py": "code",
                f"{project_name}/requirements.txt": "dependencies",
                f"{project_name}/templates/index.html": "html",
                f"{project_name}/static/style.css": "css"
            },
            "javascript": {
                f"{project_name}/index.js": "code",
                f"{project_name}/package.json": "dependencies"
            },
            "html_css": {
                f"{project_name}/index.html": "html",
                f"{project_name}/style.css": "css",
                f"{project_name}/script.js": "js"
            },
            "react": {
                f"{project_name}/src/App.js": "code",
                f"{project_name}/package.json": "dependencies",
                f"{project_name}/public/index.html": "html"
            }
        }
        
        return structures.get(project_type, structures["python_cli"])
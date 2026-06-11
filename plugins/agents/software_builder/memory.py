"""
memory.py

حافظه پروژه - ذخیره وضعیت و تاریخچه
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import os


class ProjectMemory:
    """
    حافظه پروژه برای ذخیره وضعیت و تاریخچه.
    
    این کلاس مسئول:
    - ذخیره وضعیت فعلی پروژه
    - نگهداری تاریخچه تغییرات
    - ذخیره خطاها و راه‌حل‌ها
    """
    
    def __init__(self, core):
        self.core = core
        self.memory_file = None
        self.current_project: Optional[Dict] = None
        self.history: List[Dict] = []
        self.errors: List[Dict] = []
    
    def init_project_memory(self, project_name: str, workspace_path: str):
        """ایجاد فایل حافظه برای پروژه جدید"""
        
        self.memory_file = os.path.join(workspace_path, project_name, ".agent_memory.json")
        self.current_project = {
            "name": project_name,
            "created_at": datetime.now().isoformat(),
            "status": "initializing",
            "steps_completed": [],
            "files_created": []
        }
        self._save()
    
    def _save(self):
        """ذخیره حافظه در فایل"""
        if not self.memory_file:
            return
        
        data = {
            "project": self.current_project,
            "history": self.history,
            "errors": self.errors
        }
        
        try:
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving memory: {e}")
    
    def load(self, project_path: str) -> bool:
        """بارگذاری حافظه از فایل"""
        
        memory_path = os.path.join(project_path, ".agent_memory.json")
        
        if not os.path.exists(memory_path):
            return False
        
        try:
            with open(memory_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.current_project = data.get("project")
            self.history = data.get("history", [])
            self.errors = data.get("errors", [])
            self.memory_file = memory_path
            
            return True
        except Exception as e:
            return False
    
    def update_status(self, status: str):
        """به‌روزرسانی وضعیت پروژه"""
        if self.current_project:
            self.current_project["status"] = status
            self._save()
    
    def add_completed_step(self, step: Dict):
        """ثبت گام تکمیل شده"""
        if self.current_project:
            self.current_project["steps_completed"].append({
                "step": step,
                "completed_at": datetime.now().isoformat()
            })
            self._save()
    
    def add_file(self, file_path: str):
        """ثبت فایل ایجاد شده"""
        if self.current_project:
            self.current_project["files_created"].append({
                "path": file_path,
                "created_at": datetime.now().isoformat()
            })
            self._save()
    
    def add_to_history(self, action: str, details: Dict):
        """اضافه به تاریخچه"""
        self.history.append({
            "action": action,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })
        self._save()
    
    def add_error(self, error: str, context: Dict):
        """ثبت خطا"""
        self.errors.append({
            "error": error,
            "context": context,
            "timestamp": datetime.now().isoformat()
        })
        self._save()
    
    def get_summary(self) -> Dict:
        """دریافت خلاصه وضعیت پروژه"""
        return {
            "name": self.current_project.get("name") if self.current_project else None,
            "status": self.current_project.get("status") if self.current_project else None,
            "steps_completed": len(self.current_project.get("steps_completed", [])) if self.current_project else 0,
            "files_created": len(self.current_project.get("files_created", [])) if self.current_project else 0,
            "errors_count": len(self.errors),
            "history_count": len(self.history)
        }
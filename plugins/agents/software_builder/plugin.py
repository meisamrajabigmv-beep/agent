"""
plugins/agents/software_builder/plugin.py

عامل هوشمند ساخت نرم‌افزار
"""

import os
import sys
import threading
from typing import Dict, Any, Optional

# اضافه کردن مسیر پروژه به sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.plugin_base import PluginBase, PluginType
from core.event_bus import StandardEvents

# ========== اصلاح: استفاده از import مطلق به جای نسبی ==========
from plugins.agents.software_builder.planner import ProjectPlanner
from plugins.agents.software_builder.executor import ProjectExecutor
from plugins.agents.software_builder.memory import ProjectMemory
# ========== end اصلاح ==========


class SoftwareBuilder(PluginBase):
    """
    عامل هوشمند ساخت خودکار نرم‌افزار.
    
    این پلاگین می‌تواند:
    - درخواست کاربر را تجزیه کند
    - برنامه ساخت پروژه را طراحی کند
    - کدها را تولید کند
    - پروژه را اجرا و تست کند
    - خطاها را رفع کند
    - پروژه را در VS Code باز کند
    """
    
    def __init__(self):
        super().__init__()
        self.name = "Software Builder Agent"
        self.version = "1.0.0"
        self.plugin_id = "software_builder_v1"
        self.plugin_type = PluginType.AGENT
        self.author = "AI Agent Team"
        self.description = "عامل هوشمند ساخت خودکار نرم‌افزار"
        
        # کامپوننت‌ها
        self.planner = None
        self.executor = None
        self.memory = None
        
        # پلاگین‌های وابسته
        self.file_tool = None
        self.terminal_tool = None
        self.vscode_tool = None
        self.ai_provider = None
        
        # وضعیت اجرا
        self.is_building = False
        self.current_project = None
    
    def on_load(self, core) -> bool:
        """بارگذاری پلاگین"""
        self.core = core
        self.event_bus = core.event_bus
        self.logger = core
        self.settings_manager = core.settings_manager
        
        # گرفتن پلاگین‌های وابسته
        self._load_dependencies()
        
        # ========== اصلاح: مقداردهی با try/except ==========
        try:
            self.planner = ProjectPlanner(self.ai_provider)
            self.executor = ProjectExecutor(core, self.file_tool, self.terminal_tool, self.vscode_tool, self.ai_provider)
            self.memory = ProjectMemory(core)
        except Exception as e:
            self._log(f"Error initializing components: {e}", "ERROR")
            return False
        # ========== end اصلاح ==========
        
        # ثبت شنونده‌ها
        self.event_bus.on("software_builder.build", self.on_build_request)
        self.event_bus.on("software_builder.status", self.on_status_request)
        
        self._log("Software Builder Agent loaded successfully", "INFO")
        return True
    
    def _load_dependencies(self):
        """بارگذاری پلاگین‌های وابسته"""
        
        # File Tool
        self.file_tool = self.get_other_plugin("file_tool_v1")
        if not self.file_tool:
            self._log("⚠️ File Tool not found! Some features may be limited.", "WARNING")
        
        # Terminal Tool
        self.terminal_tool = self.get_other_plugin("terminal_tool_v1")
        if not self.terminal_tool:
            self._log("⚠️ Terminal Tool not found! Some features may be limited.", "WARNING")
        
        # VS Code Tool
        self.vscode_tool = self.get_other_plugin("vscode_tool_v1")
        if not self.vscode_tool:
            self._log("⚠️ VS Code Tool not found! Some features may be limited.", "WARNING")
        
        # AI Provider - ابتدا Ollama را امتحان کن، سپس GapAPI
        self.ai_provider = self.get_other_plugin("ollama_provider_v1")
        if not self.ai_provider:
            self.ai_provider = self.get_other_plugin("gapapi_provider_v1")
        if not self.ai_provider:
            self._log("⚠️ No AI Provider found! Software Builder will not work.", "ERROR")
    
    def on_enable(self) -> bool:
        """فعال کردن پلاگین"""
        self._log("Software Builder Agent enabled", "INFO")
        return True
    
    def on_disable(self) -> bool:
        """غیرفعال کردن پلاگین"""
        self.is_building = False
        self._log("Software Builder Agent disabled", "INFO")
        return True
    
    def on_build_request(self, data: Dict[str, Any]):
        """
        درخواست ساخت پروژه جدید
        
        Args:
            data: {"request": "درخواست کاربر"}
        """
        user_request = data.get("request", "")
        
        if not user_request:
            self._send_error("درخواستی دریافت نشد")
            return
        
        if self.is_building:
            self._send_error("در حال حاضر یک پروژه در حال ساخت است. لطفاً صبر کنید.")
            return
        
        # شروع در ترد جداگانه
        thread = threading.Thread(target=self._build_project, args=(user_request,), daemon=True)
        thread.start()
    
    def _build_project(self, user_request: str):
        """فرآیند اصلی ساخت پروژه"""
        
        self.is_building = True
        self._send_status("started", "شروع ساخت پروژه...")
        
        try:
            # مرحله 1: تجزیه درخواست
            self._send_status("parsing", "در حال تحلیل درخواست...")
            project_info = self.planner.parse_request(user_request)
            self._log(f"Project info: {project_info}", "INFO")
            
            # مرحله 2: ایجاد برنامه
            self._send_status("planning", "در حال طراحی برنامه ساخت...")
            plan = self.planner.create_plan(project_info)
            self._log(f"Plan created: {len(plan)} steps", "INFO")
            
            # مرحله 3: آماده‌سازی حافظه
            workspace_path = self.settings_manager.get("workspace.default_path", "")
            if not workspace_path:
                base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
                workspace_path = os.path.join(base_dir, "workspace")
            
            self.memory.init_project_memory(project_info["name"], workspace_path)
            
            # مرحله 4: اجرای گام‌ها
            for step in plan:
                if not self.is_building:
                    self._send_status("cancelled", "ساخت پروژه لغو شد")
                    return
                
                self._send_status("executing", step.get("description", ""))
                self._log(f"Executing step {step['step']}: {step['description']}", "INFO")
                
                result = self.executor.execute_step(step, project_info)
                
                if result.get("success"):
                    self.memory.add_completed_step(step)
                    if result.get("file"):
                        self.memory.add_file(result.get("file"))
                else:
                    error_msg = result.get("error", "خطای ناشناخته")
                    self.memory.add_error(error_msg, {"step": step})
                    
                    # تلاش برای رفع خطا
                    if self.settings_manager.get("auto_debug", True):
                        self._send_status("debugging", f"رفع خطا: {error_msg[:100]}...")
                        fixed = self.executor.fix_error(error_msg, project_info, step)
                        
                        if fixed:
                            self._log("Error fixed, retrying...", "INFO")
                            # بازگشت به همان گام
                            continue
                        else:
                            self._send_error(f"خطا در گام {step['step']}: {error_msg}")
                            self.memory.update_status("failed")
                            self.is_building = False
                            return
                    else:
                        self._send_error(f"خطا در گام {step['step']}: {error_msg}")
                        self.memory.update_status("failed")
                        self.is_building = False
                        return
            
            # مرحله 5: تکمیل
            self.memory.update_status("completed")
            self._send_status("completed", f"پروژه {project_info['name']} با موفقیت ساخته شد!")
            
            # ارسال خلاصه
            summary = self.memory.get_summary()
            self.event_bus.emit("software_builder.completed", {
                "project_name": project_info["name"],
                "summary": summary
            })
            
        except Exception as e:
            self._log(f"Build error: {e}", "ERROR")
            self._send_error(str(e))
            if self.memory:
                self.memory.update_status("failed")
        
        finally:
            self.is_building = False
    
    def on_status_request(self, data: Dict = None):
        """درخواست وضعیت ساخت"""
        
        if self.is_building:
            self._send_status("building", "در حال ساخت پروژه...")
        else:
            summary = self.memory.get_summary() if self.memory else {}
            self.event_bus.emit("software_builder.status_response", {
                "is_building": False,
                "last_project": summary
            })
    
    def _send_status(self, status: str, message: str):
        """ارسال وضعیت به UI"""
        self.event_bus.emit("software_builder.status_update", {
            "status": status,
            "message": message
        })
    
    def _send_error(self, error: str):
        """ارسال خطا به UI"""
        self.event_bus.emit("software_builder.error", {
            "error": error
        })


# ========== تابع工厂 برای ایجاد پلاگین ==========
def create_plugin():
    """تابع工厂 برای ایجاد نمونه پلاگین"""
    return SoftwareBuilder()
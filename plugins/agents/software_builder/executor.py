"""
executor.py

اجرای گام‌های برنامه و مدیریت خطاها
"""

from typing import Dict, Any, List, Optional
import os
import traceback


class ProjectExecutor:
    """
    اجرای گام‌های ساخت پروژه و مدیریت خطاها.
    
    این کلاس مسئول:
    - اجرای گام‌های برنامه
    - گرفتن خطاها
    - درخواست اصلاح از AI
    - اجرای مجدد
    """
    
    def __init__(self, core, file_tool, terminal_tool, vscode_tool, ai_provider):
        """
        Args:
            core: هسته برنامه
            file_tool: ابزار مدیریت فایل
            terminal_tool: ابزار ترمینال
            vscode_tool: ابزار VS Code
            ai_provider: ارائه دهنده هوش مصنوعی
        """
        self.core = core
        self.file_tool = file_tool
        self.terminal_tool = terminal_tool
        self.vscode_tool = vscode_tool
        self.ai_provider = ai_provider
        
        self.retry_count = 0
        self.max_retries = core.settings_manager.get("max_retries", 3) if core else 3
    
    def execute_step(self, step: Dict[str, Any], project_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        اجرای یک گام از برنامه
        
        Args:
            step: اطلاعات گام
            project_info: اطلاعات پروژه
            
        Returns:
            نتیجه اجرا
        """
        action = step.get("action")
        params = step.get("params", {})
        
        if action == "create_folder":
            return self._create_folder(params, project_info)
        
        elif action == "generate_code":
            return self._generate_code(params, project_info)
        
        elif action == "generate_dependencies":
            return self._generate_dependencies(params, project_info)
        
        elif action == "install_dependencies":
            return self._install_dependencies(params, project_info)
        
        elif action == "run_project":
            return self._run_project(params, project_info)
        
        elif action == "open_in_vscode":
            return self._open_in_vscode(params, project_info)
        
        else:
            return {"success": False, "error": f"ناشناخته: {action}"}
    
    def _create_folder(self, params: Dict, project_info: Dict) -> Dict:
        """ساخت پوشه پروژه"""
        folder_name = params.get("path", project_info["name"])
        
        # گرفتن workspace path
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        full_path = os.path.join(workspace_path, folder_name)
        
        try:
            os.makedirs(full_path, exist_ok=True)
            return {
                "success": True,
                "path": full_path,
                "message": f"پوشه {folder_name} ساخته شد"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "message": f"خطا در ساخت پوشه: {e}"
            }
    
    def _generate_code(self, params: Dict, project_info: Dict) -> Dict:
        """تولید کد با استفاده از هوش مصنوعی"""
        
        project_type = params.get("project_type", "python_cli")
        project_name = params.get("project_name", project_info["name"])
        description = params.get("description", project_info["description"])
        features = params.get("features", [])
        entry_point = params.get("entry_point", "main.py")
        
        # ساخت پرامپت برای AI
        prompt = self._build_code_prompt(project_type, project_name, description, features, entry_point)
        
        # دریافت کد از AI
        response = self.ai_provider.send_message(prompt, [])
        
        if not response or response.startswith("خطا"):
            return {"success": False, "error": response or "خطا در تولید کد"}
        
        # ذخیره کد در فایل
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        file_path = os.path.join(workspace_path, project_name, entry_point)
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(response)
            return {
                "success": True,
                "file": file_path,
                "code": response,
                "message": f"کد در {entry_point} ذخیره شد"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _build_code_prompt(self, project_type: str, project_name: str, 
                          description: str, features: List[str], entry_point: str) -> str:
        """ساخت پرامپت برای تولید کد"""
        
        prompt = f"""یک پروژه {project_type} به نام {project_name} بساز.

توضیحات: {description}

ویژگی‌ها: {', '.join(features) if features else 'بدون ویژگی خاص'}

فایل اصلی باید {entry_point} باشد.

کد کامل و کاربردی بنویس. فقط کد را برگردان، بدون توضیح اضافه.
"""
        
        return prompt
    
    def _generate_dependencies(self, params: Dict, project_info: Dict) -> Dict:
        """تولید فایل وابستگی‌ها"""
        
        project_type = params.get("project_type", "python_cli")
        dependencies_file = params.get("dependencies_file")
        
        if not dependencies_file:
            return {"success": True, "message": "بدون وابستگی", "skipped": True}
        
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        file_path = os.path.join(workspace_path, project_info["name"], dependencies_file)
        
        # تعیین محتوای فایل وابستگی بر اساس نوع پروژه
        if project_type == "python_flask":
            content = "flask==2.3.0\npython-dotenv==1.0.0"
        elif project_type == "python_cli":
            content = "# No dependencies"
        elif project_type == "react":
            content = '{\n  "name": "' + project_info["name"] + '",\n  "version": "1.0.0",\n  "dependencies": {\n    "react": "^18.2.0",\n    "react-dom": "^18.2.0"\n  }\n}'
        else:
            content = "# Dependencies file"
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return {
                "success": True,
                "file": file_path,
                "message": f"فایل {dependencies_file} ایجاد شد"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _install_dependencies(self, params: Dict, project_info: Dict) -> Dict:
        """نصب وابستگی‌ها"""
        
        auto_install = self.core.settings_manager.get("auto_install_deps", True) if self.core else True
        
        if not auto_install:
            return {"success": True, "message": "نصب خودکار غیرفعال است", "skipped": True}
        
        project_type = params.get("project_type", "python_cli")
        dependencies_file = params.get("dependencies_file")
        
        if not dependencies_file:
            return {"success": True, "message": "بدون وابستگی برای نصب"}
        
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        project_path = os.path.join(workspace_path, project_info["name"])
        
        if project_type == "python_flask" or project_type == "python_cli":
            result = self.terminal_tool.run_command({
                "command": f"cd {project_path} && pip install -r {dependencies_file}",
                "working_dir": project_path
            })
        elif project_type == "react":
            result = self.terminal_tool.run_command({
                "command": f"cd {project_path} && npm install",
                "working_dir": project_path
            })
        else:
            result = {"success": True, "message": "بدون نیاز به نصب"}
        
        return result
    
    def _run_project(self, params: Dict, project_info: Dict) -> Dict:
        """اجرای پروژه"""
        
        project_type = params.get("project_type", "python_cli")
        project_name = params.get("project_name", project_info["name"])
        entry_point = params.get("entry_point", "main.py")
        run_command = params.get("run_command", "python {entry_point}")
        
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        project_path = os.path.join(workspace_path, project_name)
        
        # جایگزینی متغیرها در دستور
        run_command = run_command.format(entry_point=entry_point)
        
        result = self.terminal_tool.run_command({
            "command": f"cd {project_path} && {run_command}",
            "working_dir": project_path,
            "timeout": 30
        })
        
        return result
    
    def _open_in_vscode(self, params: Dict, project_info: Dict) -> Dict:
        """باز کردن پروژه در VS Code"""
        
        auto_open = self.core.settings_manager.get("auto_open_vscode", True) if self.core else True
        
        if not auto_open:
            return {"success": True, "message": "باز کردن خودکار غیرفعال است", "skipped": True}
        
        project_name = params.get("path", project_info["name"])
        
        workspace_path = self.core.settings_manager.get("workspace.default_path", "")
        if not workspace_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            workspace_path = os.path.join(base_dir, "workspace")
        
        project_path = os.path.join(workspace_path, project_name)
        
        return self.vscode_tool.open_folder({"path": project_path, "new_window": True})
    
    def fix_error(self, error: str, project_info: Dict, failed_step: Dict) -> Optional[str]:
        """
        درخواست اصلاح خطا از AI
        
        Args:
            error: پیام خطا
            project_info: اطلاعات پروژه
            failed_step: گام ناموفق
            
        Returns:
            کد اصلاح شده یا None
        """
        if self.retry_count >= self.max_retries:
            return None
        
        self.retry_count += 1
        
        prompt = f"""کد زیر در پروژه {project_info['name']} خطا دارد:

خطا: {error}

گام: {failed_step.get('description', '')}

لطفاً کد اصلاح شده را برگردان. فقط کد را برگردان، بدون توضیح اضافه.
"""
        
        response = self.ai_provider.send_message(prompt, [])
        
        if response and not response.startswith("خطا"):
            return response
        
        return None
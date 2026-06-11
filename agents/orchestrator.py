"""
agents/orchestrator.py

هماهنگ‌کننده اصلی Agentها با پشتیبانی از Dual-AI
نسخه اصلاح شده - فقط provider انتخابی را صدا می‌زند
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import queue
import threading
from .base_agent import BaseAgent


class Orchestrator:
    """
    هماهنگ‌کننده اصلی Agentها با قابلیت تشخیص خودکار intent
    """
    
    def __init__(self, core):
        self.core = core
        self.agents: Dict[str, BaseAgent] = {}
        self.task_queue = []
        self.task_history = []
        self.last_ai_response = ""
        
        self._register_agents()
    
    def _register_agents(self):
        """ثبت Agentها در Orchestrator"""
        from .developer_agent import DeveloperAgent
        from .debugger_agent import DebuggerAgent
        from .tester_agent import TesterAgent
        from .reviewer_agent import ReviewerAgent
        
        agents = [
            DeveloperAgent(),
            DebuggerAgent(),
            TesterAgent(),
            ReviewerAgent()
        ]
        
        for agent in agents:
            agent.set_orchestrator(self)
            self.agents[agent.name] = agent
            self.log(f"Registered agent: {agent.name}")
    
    def log(self, message: str, level: str = "INFO"):
        """ثبت لاگ"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] [Orchestrator] [{level}] {message}")
    
    def get_agent(self, name: str) -> Optional[BaseAgent]:
        return self.agents.get(name)
    
    def set_ai_response(self, response: str):
        """ذخیره آخرین پاسخ AI"""
        self.last_ai_response = response
        dev_agent = self.agents.get("Developer Agent")
        if dev_agent and hasattr(dev_agent, 'set_last_response'):
            dev_agent.set_last_response(response)
    
    def detect_intent(self, message: str) -> str:
        """
        تشخیص intent درخواست کاربر
        
        Returns:
            'coding' برای درخواست‌های کدنویسی
            'chat' برای مکالمه معمولی
        """
        coding_keywords = [
            "کد", "بنویس", "برنامه", "تابع", "کلاس", "پایتون", 
            "برنامه‌نویسی", "کدنویسی", "اسکریپت", "الگوریتم",
            "function", "class", "code", "write", "script", "program",
            "ماشین حساب", "ساخت", "ایجاد", "طراحی", "پیاده‌سازی"
        ]
        
        msg_lower = message.lower()
        for keyword in coding_keywords:
            if keyword in msg_lower:
                return "coding"
        return "chat"
    
    def process_with_ai(self, message: str, history: List[Dict]) -> Dict[str, Any]:
        """
        پردازش پیام با استفاده از AI مناسب بر اساس intent
        این نسخه فقط provider انتخابی را صدا می‌زند
        
        Args:
            message: پیام کاربر
            history: تاریخچه مکالمه
            
        Returns:
            Dict: نتیجه پردازش شامل پاسخ AI
        """
        intent = self.detect_intent(message)
        self.log(f"Detected intent: {intent} for message: {message[:50]}", "INFO")
        
        # انتخاب Provider مناسب بر اساس intent
        provider = None
        provider_type = "unknown"
        
        if intent == "coding":
            provider = self.core.code_provider
            provider_type = "coding"
            self.log(f"Looking for Coding AI Provider...", "INFO")
        else:
            provider = self.core.chat_provider
            provider_type = "chat"
            self.log(f"Looking for Chat AI Provider...", "INFO")
        
        # اگر provider تخصصی پیدا نشد، fallback (با رعایت تنظیمات کاربر)
        if not provider:
            self.log(f"{provider_type} provider not found, looking for fallback", "WARNING")
            
            # دریافت provider مورد نظر کاربر از تنظیمات
            if intent == "coding":
                preferred = self.core.settings_manager.get("ai.coding_provider", "ollama")
            else:
                preferred = self.core.settings_manager.get("ai.chat_provider", "ollama")
            
            # جستجوی provider با نام مورد نظر
            from core.plugin_base import PluginType
            for plugin in self.core.plugins.values():
                if plugin.plugin_type == PluginType.AI_PROVIDER:
                    plugin_name_lower = plugin.name.lower()
                    
                    # اگر کاربر Ollama خواسته، GapAPI را نادیده بگیر
                    if preferred == "ollama" and "gapapi" in plugin_name_lower:
                        continue
                    # اگر کاربر GapAPI خواسته، Ollama را نادیده بگیر
                    if preferred == "gapapi" and "ollama" in plugin_name_lower:
                        continue
                    
                    provider = plugin
                    self.log(f"Fallback to: {provider.name}", "WARNING")
                    break
        
        # اگر هیچ provider ای پیدا نشد
        if not provider:
            error_msg = "هیچ ارائه‌دهنده هوش مصنوعی فعال نیست. لطفاً Ollama را نصب کنید یا GapAPI را تنظیم کنید."
            self.log(error_msg, "ERROR")
            return {
                "success": False,
                "response": error_msg,
                "error": "No AI provider available"
            }
        
        self.log(f"Selected provider: {provider.name} for {provider_type} intent", "INFO")
        
        # ایجاد صف برای دریافت پاسخ
        response_queue = queue.Queue()
        
        def response_handler(data):
            """دریافت پاسخ از provider"""
            response_queue.put(data)
        
        # ثبت شنونده موقت
        listener_id = provider.event_bus.on("ai.response", response_handler)
        
        # ارسال پیام به provider (از طریق event_bus خودش)
        provider.event_bus.emit("user.message", {
            "text": message,
            "history": history,
            "chat_id": "orchestrator"
        })
        
        # منتظر پاسخ ماندن (با timeout 60 ثانیه)
        try:
            response_data = response_queue.get(timeout=60)
            provider.event_bus.off(listener_id)
            
            response_text = response_data.get("response", "")
            
            # اگر پاسخ کدنویسی بود، ذخیره کن
            if intent == "coding" and response_text:
                self.set_ai_response(response_text)
            
            return {
                "success": True,
                "response": response_text,
                "intent": intent,
                "provider": provider.name,
                "model": response_data.get("model", "unknown")
            }
            
        except queue.Empty:
            provider.event_bus.off(listener_id)
            self.log(f"Timeout waiting for response from {provider.name}", "ERROR")
            return {
                "success": False,
                "response": "زمان پاسخ‌دهی به پایان رسید. لطفاً دوباره تلاش کنید.",
                "error": "Timeout",
                "intent": intent
            }
        except Exception as e:
            provider.event_bus.off(listener_id)
            self.log(f"Error in process_with_ai: {e}", "ERROR")
            return {
                "success": False,
                "response": f"خطا در پردازش: {str(e)}",
                "error": str(e),
                "intent": intent
            }
    
    def execute_development_cycle(self, request: str, code: str = None, ai_response: str = None) -> Dict[str, Any]:
        """
        اجرای چرخه کامل توسعه (برای درخواست‌های کدنویسی)
        """
        self.log(f"Starting development cycle for: {request[:50]}...", "INFO")
        
        if ai_response:
            self.set_ai_response(ai_response)
        
        result = {
            "success": False,
            "final_code": None,
            "test_results": None,
            "errors": [],
            "iterations": 0
        }
        
        current_code = code
        max_iterations = 3
        
        if current_code is None and self.last_ai_response:
            dev_agent = self.agents.get("Developer Agent")
            if dev_agent:
                extracted_code = dev_agent.extract_code_from_response(self.last_ai_response)
                if extracted_code:
                    current_code = extracted_code
                    self.log(f"Code extracted from AI response", "INFO")
        
        for i in range(max_iterations):
            result["iterations"] = i + 1
            
            if current_code is None:
                dev_result = self.agents["Developer Agent"].process({
                    "request": request,
                    "context": {"iteration": i}
                })
            else:
                dev_result = self.agents["Developer Agent"].process({
                    "request": f"Fix this code:\n```python\n{current_code}\n```",
                    "context": {"iteration": i, "existing_code": current_code}
                })
            
            if not dev_result.get("success", False):
                result["errors"].append(f"Developer Agent failed: {dev_result.get('error')}")
                if not dev_result.get("code"):
                    break
            
            if dev_result.get("code"):
                current_code = dev_result["code"]
            
            if current_code:
                tester_result = self.agents["Tester Agent"].process({
                    "code": current_code,
                    "context": {"request": request}
                })
                
                result["test_results"] = tester_result
                
                if tester_result.get("success", False):
                    reviewer_result = self.agents["Reviewer Agent"].process({
                        "code": current_code,
                        "test_results": tester_result
                    })
                    result["review"] = reviewer_result
                    result["final_code"] = current_code
                    result["success"] = True
                    break
                else:
                    errors = tester_result.get("errors", [])
                    for error in errors:
                        debug_result = self.agents["Debugger Agent"].process({
                            "code": current_code,
                            "error": error,
                            "context": {"iteration": i}
                        })
                        
                        if debug_result.get("fixed_code"):
                            current_code = debug_result["fixed_code"]
                            result["errors"].append({
                                "error": error,
                                "fix": debug_result.get("suggestions", [])
                            })
        
        if not result["success"] and current_code:
            result["final_code"] = current_code
            result["success"] = True
            self.log("Returning code despite test failures", "WARNING")
        
        return result
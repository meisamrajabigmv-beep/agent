"""
agents/reviewer_agent.py

Agent بازبینی کد - مسئول بررسی کیفیت کد
"""

from typing import Dict, Any, List
from .base_agent import BaseAgent


class ReviewerAgent(BaseAgent):
    """
    Agent بازبینی کد
    
    وظایف:
    - بررسی کیفیت کد
    - پیشنهاد بهبود
    - بررسی رعایت اصول کدنویسی
    """
    
    def __init__(self):
        super().__init__("Reviewer Agent", "1.0.0")
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        بازبینی کد
        
        Args:
            task: شامل "code", "test_results"
            
        Returns:
            Dict: شامل "score", "suggestions", "issues"
        """
        code = task.get("code", "")
        test_results = task.get("test_results", {})
        
        self.log(f"Reviewing code...", "INFO")
        
        result = {
            "success": True,
            "score": 0,
            "suggestions": [],
            "issues": [],
            "strengths": []
        }
        
        # بررسی Type Hints
        if "def " in code and "->" in code:
            result["strengths"].append("✅ استفاده از Type Hints")
            result["score"] += 20
        else:
            result["suggestions"].append("اضافه کردن Type Hints برای توابع")
        
        # بررسی Docstring
        if '"""' in code or "'''" in code:
            result["strengths"].append("✅ وجود Docstring")
            result["score"] += 20
        else:
            result["suggestions"].append("اضافه کردن Docstring برای توابع و کلاس‌ها")
        
        # بررسی Error Handling
        if "try:" in code and "except" in code:
            result["strengths"].append("✅ مدیریت خطا (try/except)")
            result["score"] += 20
        else:
            result["suggestions"].append("اضافه کردن مدیریت خطا برای بخش‌های حساس")
        
        # بررسی کلاس‌بندی
        if "class " in code:
            result["strengths"].append("✅ استفاده از کلاس (شیء‌گرایی)")
            result["score"] += 15
        else:
            result["suggestions"].append("استفاده از کلاس برای سازماندهی بهتر کد")
        
        # بررسی تست
        if test_results.get("success", False):
            result["strengths"].append("✅ تست‌ها با موفقیت اجرا شدند")
            result["score"] += 25
        else:
            result["issues"].append("تست‌ها با مشکل مواجه شدند")
        
        # امتیاز نهایی
        result["score"] = min(100, result["score"])
        
        if result["score"] >= 80:
            result["suggestions"].append("کد شما عالی است! 🎉")
        elif result["score"] >= 60:
            result["suggestions"].append("کد خوب است، اما قابل بهبود است.")
        else:
            result["suggestions"].append("کد نیاز به بازنگری دارد.")
        
        return result
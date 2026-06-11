"""
agents/developer_agent.py

Agent نویسنده کد - مسئول نوشتن کد حرفه‌ای
"""

from typing import Dict, Any, Optional
import re
from .base_agent import BaseAgent


class DeveloperAgent(BaseAgent):
    """
    Agent نویسنده کد
    
    وظایف:
    - نوشتن کد بر اساس درخواست کاربر
    - رعایت اصول کدنویسی حرفه‌ای
    - استفاده از الگوهای ذخیره شده در حافظه
    """
    
    def __init__(self):
        super().__init__("Developer Agent", "1.0.0")
        self.code_patterns = []
        self.last_response = ""
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        پردازش درخواست نوشتن کد
        """
        request = task.get("request", "")
        context = task.get("context", {})
        
        self.log(f"Processing code request: {request[:50]}...", "INFO")
        
        result = {
            "success": False,
            "code": "",
            "explanation": "",
            "error": None
        }
        
        # بررسی اینکه آیا درخواست شامل کد است
        if "```python" in request or "```" in request:
            code = self.extract_code_from_response(request)
            if code:
                result["code"] = code
                result["success"] = True
                result["explanation"] = "Code extracted from request"
                return result
        
        # اگر کد موجود است (برای بازنویسی)
        if "existing_code" in context and context["existing_code"]:
            result["code"] = context["existing_code"]
            result["success"] = True
            result["explanation"] = "Using existing code"
            return result
        
        # اگر درخواست "Fix this code" است
        if request.startswith("Fix this code:"):
            code_match = re.search(r"```python\n(.*?)```", request, re.DOTALL)
            if code_match:
                result["code"] = code_match.group(1).strip()
                result["success"] = True
                result["explanation"] = "Code extracted from fix request"
                return result
        
        # کد placeholder
        result["code"] = self._get_placeholder_code(request)
        result["success"] = True
        result["explanation"] = "Placeholder code generated"
        
        return result
    
    def _get_placeholder_code(self, request: str) -> str:
        """تولید کد placeholder بر اساس درخواست"""
        
        if "ماشین حساب" in request or "calculator" in request.lower():
            return '''from typing import Union

class Calculator:
    """A simple calculator class."""
    
    def add(self, a: Union[int, float], b: Union[int, float]) -> Union[int, float]:
        return a + b
    
    def subtract(self, a: Union[int, float], b: Union[int, float]) -> Union[int, float]:
        return a - b
    
    def multiply(self, a: Union[int, float], b: Union[int, float]) -> Union[int, float]:
        return a * b
    
    def divide(self, a: Union[int, float], b: Union[int, float]) -> Union[int, float]:
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b

if __name__ == "__main__":
    calc = Calculator()
    print(f"5 + 3 = {calc.add(5, 3)}")
    print(f"10 - 4 = {calc.subtract(10, 4)}")
    print(f"6 * 7 = {calc.multiply(6, 7)}")
    print(f"15 / 3 = {calc.divide(15, 3)}")
'''
        
        elif "چاپ" in request or "print" in request.lower():
            return '''def print_numbers(start: int = 1, end: int = 10) -> None:
    """Print numbers from start to end."""
    for i in range(start, end + 1):
        print(i)

if __name__ == "__main__":
    print_numbers(1, 10)
'''
        
        else:
            return '''def main() -> None:
    """Main entry point."""
    print("Hello from AI Agent Platform!")

if __name__ == "__main__":
    main()
'''
    
    def set_last_response(self, response: str):
        """ذخیره آخرین پاسخ دریافتی از AI"""
        self.last_response = response
        self.log(f"Last response saved ({len(response)} chars)", "DEBUG")
    
    def extract_code_from_response(self, response: str) -> Optional[str]:
        """استخراج کد از پاسخ AI"""
        pattern = r"```python\n(.*?)```"
        matches = re.findall(pattern, response, re.DOTALL)
        
        if matches:
            return matches[0].strip()
        
        pattern2 = r"```\n(.*?)```"
        matches2 = re.findall(pattern2, response, re.DOTALL)
        
        if matches2:
            return matches2[0].strip()
        
        return None
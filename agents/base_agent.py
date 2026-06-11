"""
agents/base_agent.py

کلاس پایه برای همه Agentهای هوشمند
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime


class BaseAgent(ABC):
    """
    کلاس پایه برای همه Agentها
    
    هر Agent باید:
    - یک نام unique داشته باشد
    - یک وظیفه مشخص انجام دهد
    - بتواند با Orchestrator ارتباط برقرار کند
    """
    
    def __init__(self, name: str, version: str = "1.0.0"):
        self.name = name
        self.version = version
        self.orchestrator = None
        self.is_active = True
        self.task_history = []
    
    def set_orchestrator(self, orchestrator):
        """اتصال به Orchestrator"""
        self.orchestrator = orchestrator
    
    @abstractmethod
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        پردازش یک وظیفه توسط Agent
        
        Args:
            task: دیکشنری شامل جزئیات وظیفه
            
        Returns:
            Dict: نتیجه پردازش
        """
        pass
    
    def log(self, message: str, level: str = "INFO"):
        """ثبت لاگ"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] [{self.name}] [{level}] {message}")
    
    def add_to_history(self, task: Dict[str, Any], result: Dict[str, Any]):
        """افزودن به تاریخچه وظایف"""
        self.task_history.append({
            "timestamp": datetime.now().isoformat(),
            "task": task,
            "result": result
        })
        
        # محدود کردن تاریخچه
        if len(self.task_history) > 100:
            self.task_history = self.task_history[-100:]
# core package
from pathlib import Path

__version__ = "1.0.0"

# حافظه
from core.memory import MemoryManager, EpisodicMemory, SemanticMemory

# اجراکننده کد (مسیر اصلاح شده)
from core.executor.code_executor import CodeExecutor
from core.executor.file_saver import FileSaver
from core.executor.sandbox import Sandbox

__all__ = [
    'MemoryManager', 
    'EpisodicMemory', 
    'SemanticMemory', 
    'CodeExecutor', 
    'FileSaver', 
    'Sandbox'
]
"""
core/memory/memory_manager.py

مدیر کل حافظه‌ها - هماهنگ‌کننده حافظه اپیزودیک و معنایی
"""
from datetime import datetime
from typing import Dict, Any, List, Optional
from .episodic_memory import EpisodicMemory, Episode
from .semantic_memory import SemanticMemory, Knowledge


class MemoryManager:
    """
    مدیر کل حافظه‌ها
    
    وظایف:
    - هماهنگی بین حافظه اپیزودیک و معنایی
    - یادگیری از تجربیات و تبدیل به دانش
    - بازیابی هوشمند اطلاعات
    """
    
    def __init__(self):
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()
    
    def record_experience(self, event_type: str, description: str, 
                          context: Dict[str, Any], result: str,
                          lesson: Optional[str] = None):
        """
        ثبت یک تجربه در حافظه اپیزودیک
        
        اگر نتیجه موفقیت‌آمیز بود و درس مشخص شد، به حافظه معنایی هم اضافه می‌شود
        """
        self.episodic.remember(event_type, description, context, result, lesson)
        
        # اگر تجربه موفق بود و درس داشت، به حافظه معنایی اضافه کن
        if result == "success" and lesson:
            self.semantic.add_lesson(lesson, description, [event_type])
    
    def remember_code(self, code: str, task: str, success: bool, error: Optional[str] = None):
        """ثبت تجربه نوشتن کد"""
        self.episodic.remember_code_written(code, task, success, error)
        
        # اگر کد موفق بود، الگو را ذخیره کن
        if success:
            pattern_name = f"Pattern for: {task[:30]}"
            self.semantic.add_code_pattern(pattern_name, code[:500], [task.split()[0] if task else "code"])
    
    def recall_similar_experiences(self, context: Dict[str, Any]) -> List[Episode]:
        """بازیابی تجربیات مشابه با شرایط فعلی"""
        return self.episodic.recall_similar(context)
    
    def recall_relevant_knowledge(self, topic: str) -> List[Knowledge]:
        """بازیابی دانش مرتبط با موضوع"""
        return self.semantic.search_by_keyword(topic)
    
    def recall_best_patterns(self, pattern_type: str) -> List[Knowledge]:
        """بازیابی بهترین الگوها"""
        return self.semantic.get_best_patterns(pattern_type)
    
    def learn_from_mistakes(self):
        """
        تحلیل خطاهای گذشته و استخراج درس
        
        این تابع باید هر شب اجرا شود
        """
        failed_experiences = self.episodic.recall_by_result("failure", limit=50)
        
        new_lessons = []
        for exp in failed_experiences:
            if exp.lesson_learned:
                # بررسی تکراری نبودن درس
                existing = self.semantic.search_by_keyword(exp.lesson_learned)
                if not existing:
                    new_lessons.append(exp.lesson_learned)
                    self.semantic.add_lesson(
                        exp.lesson_learned,
                        exp.description,
                        [exp.event_type, "learned_from_mistake"]
                    )
        
        return {
            "analyzed_count": len(failed_experiences),
            "new_lessons": len(new_lessons),
            "lessons": new_lessons
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """دریافت آمار کلی حافظه"""
        return {
            "episodic": self.episodic.get_statistics(),
            "semantic": self.semantic.get_statistics()
        }
    
    def reflect_on_day(self) -> Dict[str, Any]:
        """
        بازتاب روزانه - مرور تجربیات امروز و یادگیری
        
        این توده باید هر روز در پایان کار اجرا شود
        """
        today_experiences = self.episodic.recall_recent(24)
        
        successes = [e for e in today_experiences if e.result == "success"]
        failures = [e for e in today_experiences if e.result == "failure"]
        
        # استخراج درس از شکست‌ها
        lessons = []
        for exp in failures:
            if exp.lesson_learned:
                lessons.append(exp.lesson_learned)
                self.semantic.add_lesson(
                    exp.lesson_learned,
                    exp.description,
                    ["auto_learned", exp.event_type]
                )
        
        return {
            "date": datetime.now().isoformat(),
            "total_experiences": len(today_experiences),
            "successes": len(successes),
            "failures": len(failures),
            "success_rate": len(successes) / len(today_experiences) if today_experiences else 0,
            "new_lessons": lessons,
            "total_knowledge": len(self.semantic.knowledge)
        }
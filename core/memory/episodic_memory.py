"""
core/memory/episodic_memory.py

حافظه اپیزودیک - ذخیره‌سازی تجربیات و رویدادهای گذشته
این حافظه مانند حافظه انسان، وقایع خاص را به یاد می‌آورد.
"""

import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class Episode:
    """یک تجربه/رویداد ذخیره شده در حافظه"""
    timestamp: str
    event_type: str          # "code_written", "error_occurred", "user_feedback"
    description: str
    context: Dict[str, Any]
    result: str              # "success", "failure", "partial"
    lesson_learned: Optional[str] = None


class EpisodicMemory:
    """
    حافظه اپیزودیک - ذخیره‌سازی تجربیات
    
    ویژگی‌ها:
    - ذخیره هر تجربه با جزئیات کامل
    - بازیابی تجربیات بر اساس نوع، زمان، نتیجه
    - یادآوری تجربیات مشابه با شرایط فعلی
    """
    
    def __init__(self, storage_path: str = "data/memories/episodic.json"):
        self.storage_path = storage_path
        self.episodes: List[Episode] = []
        self._ensure_directory()
        self._load()
    
    def _ensure_directory(self):
        """اطمینان از وجود پوشه ذخیره‌سازی"""
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
    
    def _load(self):
        """بارگذاری تجربیات از فایل"""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.episodes = [Episode(**item) for item in data]
            except Exception as e:
                print(f"Error loading episodic memory: {e}")
                self.episodes = []
    
    def _save(self):
        """ذخیره تجربیات در فایل"""
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump([asdict(e) for e in self.episodes], f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving episodic memory: {e}")
    
    def remember(self, event_type: str, description: str, context: Dict[str, Any], 
                 result: str, lesson_learned: Optional[str] = None):
        """
        ذخیره یک تجربه جدید
        
        Args:
            event_type: نوع رویداد (code_written, error_occurred, user_feedback)
            description: توضیح رویداد
            context: زمینه رویداد (چه کدی، چه خطایی)
            result: نتیجه (success, failure, partial)
            lesson_learned: درس یاد گرفته شده (اختیاری)
        """
        episode = Episode(
            timestamp=datetime.now().isoformat(),
            event_type=event_type,
            description=description,
            context=context,
            result=result,
            lesson_learned=lesson_learned
        )
        self.episodes.append(episode)
        
        # محدود کردن تعداد تجربیات (آخرین 1000 تا)
        if len(self.episodes) > 1000:
            self.episodes = self.episodes[-1000:]
        
        self._save()
    
    def recall_by_type(self, event_type: str, limit: int = 10) -> List[Episode]:
        """بازیابی تجربیات بر اساس نوع"""
        filtered = [e for e in self.episodes if e.event_type == event_type]
        return filtered[-limit:]
    
    def recall_by_result(self, result: str, limit: int = 10) -> List[Episode]:
        """بازیابی تجربیات بر اساس نتیجه"""
        filtered = [e for e in self.episodes if e.result == result]
        return filtered[-limit:]
    
    def recall_similar(self, context: Dict[str, Any], limit: int = 5) -> List[Episode]:
        """
        بازیابی تجربیات مشابه با زمینه فعلی
        
        این تابع شباهت بین زمینه فعلی و تجربیات گذشته را محاسبه می‌کند
        """
        scored_episodes = []
        
        for episode in self.episodes:
            score = self._calculate_similarity(context, episode.context)
            scored_episodes.append((score, episode))
        
        scored_episodes.sort(key=lambda x: x[0], reverse=True)
        return [ep for score, ep in scored_episodes[:limit] if score > 0.3]
    
    def _calculate_similarity(self, context1: Dict, context2: Dict) -> float:
        """محاسبه شباهت بین دو زمینه (ساده - قابل توسعه)"""
        if not context1 or not context2:
            return 0.0
        
        common_keys = set(context1.keys()) & set(context2.keys())
        if not common_keys:
            return 0.0
        
        matches = 0
        for key in common_keys:
            if str(context1.get(key)) == str(context2.get(key)):
                matches += 1
        
        return matches / len(common_keys)
    
    def recall_recent(self, hours: int = 24) -> List[Episode]:
        """بازیابی تجربیات اخیر"""
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(hours=hours)
        return [e for e in self.episodes if datetime.fromisoformat(e.timestamp) > cutoff]
    
    def get_statistics(self) -> Dict[str, Any]:
        """دریافت آمار حافظه"""
        if not self.episodes:
            return {"total_episodes": 0}
        
        results = {}
        for episode in self.episodes:
            results[episode.result] = results.get(episode.result, 0) + 1
        
        return {
            "total_episodes": len(self.episodes),
            "results_distribution": results,
            "oldest_memory": self.episodes[0].timestamp if self.episodes else None,
            "newest_memory": self.episodes[-1].timestamp if self.episodes else None
        }
    
    def clear(self):
        """پاک کردن همه حافظه"""
        self.episodes = []
        self._save()
    
    def remember_code_written(self, code: str, task: str, success: bool, error: Optional[str] = None):
        """
        روش کمکی برای ذخیره تجربه نوشتن کد
        """
        self.remember(
            event_type="code_written",
            description=f"Wrote code for: {task}",
            context={
                "task": task,
                "code_length": len(code),
                "error": error,
                "code_preview": code[:200] + "..." if len(code) > 200 else code
            },
            result="success" if success else "failure",
            lesson_learned=error if error else None
        )
    
    def remember_error(self, error_type: str, error_message: str, context: Dict):
        """
        روش کمکی برای ذخیره تجربه خطا
        """
        self.remember(
            event_type="error_occurred",
            description=f"Error: {error_type}",
            context={**context, "error_message": error_message},
            result="failure",
            lesson_learned=f"Avoid: {error_type}"
        )
    
    def remember_feedback(self, feedback: str, was_positive: bool, context: Dict):
        """
        روش کمکی برای ذخیره بازخورد کاربر
        """
        self.remember(
            event_type="user_feedback",
            description=feedback[:100],
            context=context,
            result="positive" if was_positive else "negative",
            lesson_learned=None
        )
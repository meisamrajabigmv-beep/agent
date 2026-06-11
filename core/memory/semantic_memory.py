"""
core/memory/semantic_memory.py

حافظه معنایی - ذخیره‌سازی دانش، الگوها و قوانین
این حافظه مانند دانش عمومی انسان عمل می‌کند.
"""

import json
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Knowledge:
    """یک قطعه دانش/الگو ذخیره شده در حافظه معنایی"""
    id: str
    category: str              # "code_pattern", "best_practice", "rule", "lesson"
    title: str
    content: Any
    tags: List[str]
    confidence: float          # 0.0 تا 1.0 - چقدر به این دانش اطمینان دارد
    usage_count: int           # چند بار استفاده شده
    last_used: Optional[str]
    created_at: str


class SemanticMemory:
    """
    حافظه معنایی - ذخیره‌سازی دانش و الگوها
    
    ویژگی‌ها:
    - ذخیره الگوهای کد موفق
    - ذخیره درس‌های یاد گرفته شده
    - جستجوی دانش بر اساس برچسب‌ها
    - به‌روزرسانی اعتماد به دانش بر اساس موفقیت‌ها
    """
    
    def __init__(self, storage_path: str = "data/memories/semantic.json"):
        self.storage_path = storage_path
        self.knowledge: List[Knowledge] = []
        self._ensure_directory()
        self._load()
    
    def _ensure_directory(self):
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
    
    def _load(self):
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.knowledge = [Knowledge(**item) for item in data]
            except Exception as e:
                print(f"Error loading semantic memory: {e}")
                self.knowledge = []
    
    def _save(self):
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump([asdict(k) for k in self.knowledge], f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving semantic memory: {e}")
    
    def _generate_id(self, title: str) -> str:
        """تولید شناسه یکتا برای دانش"""
        import hashlib
        return hashlib.md5(f"{title}_{datetime.now().isoformat()}".encode()).hexdigest()[:16]
    
    def add_knowledge(self, category: str, title: str, content: Any, 
                      tags: List[str], confidence: float = 0.5) -> str:
        """
        اضافه کردن دانش جدید
        
        Returns:
            str: شناسه دانش اضافه شده
        """
        knowledge_id = self._generate_id(title)
        
        # بررسی نبودن تکراری
        for k in self.knowledge:
            if k.title == title and k.category == category:
                # به‌روزرسانی اعتماد
                k.confidence = (k.confidence + confidence) / 2
                k.usage_count += 1
                self._save()
                return k.id
        
        new_knowledge = Knowledge(
            id=knowledge_id,
            category=category,
            title=title,
            content=content,
            tags=tags,
            confidence=confidence,
            usage_count=0,
            last_used=None,
            created_at=datetime.now().isoformat()
        )
        self.knowledge.append(new_knowledge)
        self._save()
        return knowledge_id
    
    def search_by_tag(self, tag: str) -> List[Knowledge]:
        """جستجوی دانش بر اساس برچسب"""
        return [k for k in self.knowledge if tag in k.tags]
    
    def search_by_category(self, category: str) -> List[Knowledge]:
        """جستجوی دانش بر اساس دسته‌بندی"""
        return [k for k in self.knowledge if k.category == category]
    
    def search_by_keyword(self, keyword: str) -> List[Knowledge]:
        """جستجوی کلمه کلیدی در عنوان و محتوا"""
        keyword_lower = keyword.lower()
        results = []
        for k in self.knowledge:
            if keyword_lower in k.title.lower():
                results.append(k)
            elif isinstance(k.content, str) and keyword_lower in k.content.lower():
                results.append(k)
        return results
    
    def get_best_patterns(self, pattern_type: str, limit: int = 5) -> List[Knowledge]:
        """دریافت بهترین الگوها بر اساس اعتماد و تعداد استفاده"""
        patterns = [k for k in self.knowledge if k.category == pattern_type and k.confidence > 0.6]
        patterns.sort(key=lambda x: (x.confidence, x.usage_count), reverse=True)
        return patterns[:limit]
    
    def update_confidence(self, knowledge_id: str, success: bool):
        """به‌روزرسانی اعتماد به یک دانش بر اساس موفقیت یا شکست"""
        for k in self.knowledge:
            if k.id == knowledge_id:
                if success:
                    k.confidence = min(1.0, k.confidence + 0.1)
                else:
                    k.confidence = max(0.0, k.confidence - 0.2)
                k.usage_count += 1
                k.last_used = datetime.now().isoformat()
                self._save()
                break
    
    def add_code_pattern(self, pattern_name: str, code: str, tags: List[str]):
        """روش کمکی برای ذخیره الگوی کد"""
        return self.add_knowledge(
            category="code_pattern",
            title=pattern_name,
            content=code,
            tags=tags,
            confidence=0.7
        )
    
    def add_lesson(self, lesson: str, context: str, tags: List[str]):
        """روش کمکی برای ذخیره درس یاد گرفته شده"""
        return self.add_knowledge(
            category="lesson",
            title=lesson[:50],
            content={"lesson": lesson, "context": context},
            tags=tags,
            confidence=0.8
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """دریافت آمار حافظه معنایی"""
        categories = {}
        for k in self.knowledge:
            categories[k.category] = categories.get(k.category, 0) + 1
        
        return {
            "total_knowledge": len(self.knowledge),
            "categories": categories,
            "avg_confidence": sum(k.confidence for k in self.knowledge) / len(self.knowledge) if self.knowledge else 0
        }
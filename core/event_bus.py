"""
core/event_bus.py

سیستم انتشار/اشتراک رویدادها (Event Bus) برای ارتباط بین پلاگین‌ها.
این سیستم اجازه می‌دهد پلاگین‌ها بدون وابستگی مستقیم به هم، با یکدیگر ارتباط برقرار کنند.
"""

from typing import Dict, List, Callable, Any, Optional
from collections import defaultdict
from enum import Enum
import threading
import time
from datetime import datetime
import traceback


class EventPriority(Enum):
    """اولویت‌های مختلف برای شنوندگان رویداد"""
    HIGHEST = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3
    LOWEST = 4
    MONITOR = 5  # فقط برای نظارت، بدون تأثیر روی جریان


class EventBus:
    """
    سیستم مرکزی انتشار/اشتراک رویدادها.
    
    این کلاس به پلاگین‌ها اجازه می‌دهد:
    1. به رویدادها گوش دهند (subscribe)
    2. رویدادها را منتشر کنند (publish)
    3. از رویدادهای غیرهمزمان (async) استفاده کنند
    
    مثال:
        event_bus = EventBus()
        
        # ثبت شنونده
        def on_message(data):
            print(f"Received: {data}")
        
        event_bus.on("user_message", on_message)
        
        # انتشار رویداد
        event_bus.emit("user_message", {"text": "Hello"})
    """
    
    def __init__(self):
        """مقداردهی اولیه Event Bus"""
        # دیکشنری شنوندگان: {event_name: [(priority, callback, plugin_id)]}
        self._listeners: Dict[str, List[tuple]] = defaultdict(list)
        
        # قفل برای دسترسی همزمان (thread-safe)
        self._lock = threading.Lock()
        
        # تاریخچه رویدادها (برای دیباگ و مانیتورینگ)
        self._event_history: List[Dict] = []
        self._max_history_size = 100
        
        # وضعیت فعال/غیرفعال
        self._enabled = True
        
        # لاگر (می‌تواند از بیرون تنظیم شود)
        self.logger = None
    
    def on(self, event_name: str, callback: Callable, 
           priority: EventPriority = EventPriority.NORMAL,
           plugin_id: str = None) -> str:
        """
        ثبت یک شنونده برای رویداد مشخص.
        
        Args:
            event_name: نام رویداد (مثلاً "user_message", "file_created")
            callback: تابعی که هنگام رخداد رویداد صدا زده می‌شود
            priority: اولویت اجرا (بالاترین اولویت زودتر اجرا می‌شود)
            plugin_id: شناسه پلاگین (برای مدیریت خودکار)
            
        Returns:
            str: شناسه یکتای شنونده (برای حذف بعدی)
        """
        if not callable(callback):
            raise ValueError("Callback must be callable")
        
        listener_id = f"{event_name}_{id(callback)}_{int(time.time() * 1000)}"
        
        with self._lock:
            self._listeners[event_name].append((priority.value, callback, plugin_id, listener_id))
            # مرتب‌سازی بر اساس اولویت
            self._listeners[event_name].sort(key=lambda x: x[0])
        
        self._log(f"Listener registered for event '{event_name}' (id: {listener_id})", "DEBUG")
        return listener_id
    
    def once(self, event_name: str, callback: Callable,
             priority: EventPriority = EventPriority.NORMAL,
             plugin_id: str = None) -> str:
        """
        ثبت یک شنونده که فقط یک بار اجرا می‌شود و سپس حذف می‌گردد.
        
        Args:
            event_name: نام رویداد
            callback: تابعی که یک بار اجرا می‌شود
            priority: اولویت اجرا
            plugin_id: شناسه پلاگین
            
        Returns:
            str: شناسه یکتای شنونده
        """
        def wrapper(data):
            callback(data)
            self.off(listener_id)
        
        listener_id = self.on(event_name, wrapper, priority, plugin_id)
        return listener_id
    
    def off(self, listener_id: str) -> bool:
        """
        حذف یک شنونده با استفاده از شناسه آن.
        
        Args:
            listener_id: شناسه یکتای شنونده (که از on() دریافت شده)
            
        Returns:
            bool: True اگر حذف موفق بود
        """
        with self._lock:
            for event_name, listeners in self._listeners.items():
                for i, (_, _, _, lid) in enumerate(listeners):
                    if lid == listener_id:
                        listeners.pop(i)
                        self._log(f"Listener removed for event '{event_name}' (id: {listener_id})", "DEBUG")
                        return True
        
        self._log(f"Listener with id '{listener_id}' not found", "WARNING")
        return False
    
    def off_all(self, plugin_id: str = None):
        """
        حذف همه شنوندگان، یا فقط شنوندگان یک پلاگین خاص.
        
        Args:
            plugin_id: اگر مشخص شود، فقط شنوندگان آن پلاگین حذف می‌شوند
        """
        with self._lock:
            if plugin_id:
                # حذف شنوندگان یک پلاگین خاص
                for event_name in list(self._listeners.keys()):
                    self._listeners[event_name] = [
                        (p, cb, pid, lid) for (p, cb, pid, lid) in self._listeners[event_name]
                        if pid != plugin_id
                    ]
                self._log(f"All listeners for plugin '{plugin_id}' removed", "INFO")
            else:
                # حذف همه شنوندگان
                self._listeners.clear()
                self._log("All listeners removed", "INFO")
    
    def emit(self, event_name: str, data: Any = None, 
             async_mode: bool = False,
             timeout: float = 30.0) -> List[Any]:
        """
        انتشار یک رویداد و فراخوانی همه شنوندگان آن.
        
        Args:
            event_name: نام رویداد
            data: داده‌های همراه رویداد
            async_mode: اگر True، شنوندگان در تردهای جداگانه اجرا می‌شوند
            timeout: زمان حداکثر انتظار برای اجرای شنوندگان (ثانیه)
            
        Returns:
            List[Any]: لیست نتایج برگشتی از شنوندگان (در حالت sync)
        """
        if not self._enabled:
            return []
        
        # ثبت در تاریخچه
        self._add_to_history(event_name, data)
        
        with self._lock:
            listeners = self._listeners.get(event_name, []).copy()
        
        if not listeners:
            self._log(f"Event '{event_name}' emitted but no listeners registered", "DEBUG")
            return []
        
        self._log(f"Event '{event_name}' emitted to {len(listeners)} listeners", "INFO")
        
        if async_mode:
            # اجرای غیرهمزمان (هر شنونده در ترد جداگانه)
            threads = []
            for priority, callback, plugin_id, listener_id in listeners:
                thread = threading.Thread(
                    target=self._execute_callback,
                    args=(callback, data, event_name, plugin_id),
                    daemon=True,
                    name=f"Event-{event_name}-{plugin_id}"
                )
                thread.start()
                threads.append(thread)
            
            # اگر timeout داده شده، منتظر می‌مانیم (اختیاری)
            if timeout > 0:
                for thread in threads:
                    thread.join(timeout)
            
            return []
        else:
            # اجرای همزمان (به ترتیب اولویت)
            results = []
            for priority, callback, plugin_id, listener_id in listeners:
                result = self._execute_callback(callback, data, event_name, plugin_id)
                results.append(result)
                
                # اگر result نشان‌دهنده توقف ادامه بود، break می‌کنیم
                if result == "__STOP_PROPAGATION__":
                    self._log(f"Event '{event_name}' propagation stopped by {plugin_id}", "DEBUG")
                    break
            
            return results
    
    def _execute_callback(self, callback: Callable, data: Any, 
                          event_name: str, plugin_id: str) -> Any:
        """
        اجرای یک callback با مدیریت خطا.
        
        Args:
            callback: تابع مورد نظر
            data: داده‌های رویداد
            event_name: نام رویداد
            plugin_id: شناسه پلاگین (برای لاگ)
            
        Returns:
            Any: نتیجه callback یا خطا
        """
        try:
            start_time = time.time()
            result = callback(data)
            execution_time = (time.time() - start_time) * 1000
            
            if execution_time > 100:  # بیشتر از 100 میلی‌ثانیه
                self._log(f"Slow listener from {plugin_id} for '{event_name}': {execution_time:.0f}ms", "WARNING")
            
            return result
            
        except Exception as e:
            error_msg = f"Error in listener for '{event_name}' from {plugin_id}: {e}\n{traceback.format_exc()}"
            self._log(error_msg, "ERROR")
            return None
    
    def _add_to_history(self, event_name: str, data: Any):
        """
        افزودن رویداد به تاریخچه برای دیباگ.
        """
        with self._lock:
            self._event_history.append({
                "event": event_name,
                "data": str(data)[:200],  # محدود کردن طول
                "timestamp": datetime.now().isoformat()
            })
            
            # محدود کردن اندازه تاریخچه
            if len(self._event_history) > self._max_history_size:
                self._event_history.pop(0)
    
    def get_history(self, limit: int = 50) -> List[Dict]:
        """
        دریافت تاریخچه رویدادهای اخیر.
        
        Args:
            limit: حداکثر تعداد رویدادها
            
        Returns:
            List[Dict]: لیست رویدادهای اخیر
        """
        with self._lock:
            return self._event_history[-limit:]
    
    def get_listeners_info(self) -> Dict[str, List[Dict]]:
        """
        دریافت اطلاعات همه شنوندگان ثبت شده (برای دیباگ).
        
        Returns:
            Dict: {event_name: [{"priority": p, "plugin_id": pid, "listener_id": lid}]}
        """
        with self._lock:
            result = {}
            for event_name, listeners in self._listeners.items():
                result[event_name] = [
                    {
                        "priority": priority,
                        "plugin_id": plugin_id,
                        "listener_id": listener_id
                    }
                    for priority, _, plugin_id, listener_id in listeners
                ]
            return result
    
    def has_listeners(self, event_name: str) -> bool:
        """
        بررسی اینکه آیا برای یک رویداد خاص شنونده وجود دارد یا خیر.
        
        Args:
            event_name: نام رویداد
            
        Returns:
            bool: True اگر حداقل یک شنونده وجود داشته باشد
        """
        with self._lock:
            return len(self._listeners.get(event_name, [])) > 0
    
    def enable(self):
        """فعال کردن Event Bus (پیش‌فرض فعال است)"""
        self._enabled = True
        self._log("Event Bus enabled", "INFO")
    
    def disable(self):
        """غیرفعال کردن Event Bus (رویدادها منتشر نمی‌شوند)"""
        self._enabled = False
        self._log("Event Bus disabled", "INFO")
    
    def clear(self):
        """پاک کردن همه شنوندگان و تاریخچه"""
        with self._lock:
            self._listeners.clear()
            self._event_history.clear()
        self._log("Event Bus cleared", "INFO")
    
    def _log(self, message: str, level: str = "INFO"):
        """
        ثبت لاگ داخلی (فقط چاپ در کنسول - بدون انتشار رویداد برای جلوگیری از حلقه بی‌نهایت)
        """
        # فقط چاپ کن، نه ارسال به logger
        print(f"[{level}] [EventBus] {message}")
    
    def set_logger(self, logger):
        """تنظیم logger خارجی"""
        self.logger = logger


# ========== رویدادهای استاندارد سیستم ==========

class StandardEvents:
    """
    لیست رویدادهای استانداردی که در سراسر سیستم استفاده می‌شوند.
    این رویدادها بین پلاگین‌های مختلف مشترک هستند.
    """
    
    # رویدادهای برنامه
    APP_STARTUP = "app.startup"
    APP_SHUTDOWN = "app.shutdown"
    APP_IDLE = "app.idle"
    
    # رویدادهای UI
    UI_READY = "ui.ready"
    UI_TAB_CHANGED = "ui.tab_changed"
    UI_THEME_CHANGED = "ui.theme_changed"
    UI_FONT_CHANGED = "ui.font_changed"
    
    # رویدادهای کاربر و چت
    USER_MESSAGE = "user.message"
    AI_RESPONSE = "ai.response"
    AI_STARTED = "ai.started"
    AI_FINISHED = "ai.finished"
    AI_ERROR = "ai.error"
    
    # رویدادهای فایل و پروژه
    FILE_CREATED = "file.created"
    FILE_MODIFIED = "file.modified"
    FILE_DELETED = "file.deleted"
    FOLDER_CREATED = "folder.created"
    PROJECT_OPENED = "project.opened"
    PROJECT_CLOSED = "project.closed"
    PROJECT_SAVED = "project.saved"
    
    # رویدادهای ترمینال
    COMMAND_EXECUTED = "command.executed"
    COMMAND_OUTPUT = "command.output"
    COMMAND_ERROR = "command.error"
    
    # رویدادهای پلاگین
    PLUGIN_LOADED = "plugin.loaded"
    PLUGIN_ENABLED = "plugin.enabled"
    PLUGIN_DISABLED = "plugin.disabled"
    PLUGIN_ERROR = "plugin.error"
    
    # رویدادهای شبکه
    NETWORK_CONNECTED = "network.connected"
    NETWORK_DISCONNECTED = "network.disconnected"
    NETWORK_PROXY_CHANGED = "network.proxy_changed"
    
    # رویدادهای لاگ و مانیتورینگ
    LOG_INFO = "log.info"
    LOG_WARNING = "log.warning"
    LOG_ERROR = "log.error"
    LOG_DEBUG = "log.debug"
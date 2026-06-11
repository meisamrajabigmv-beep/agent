"""
core/plugin_loader.py

مدیریت بارگذاری پلاگین‌ها. این کلاس مسئول:
- اسکن پوشه plugins برای پیدا کردن پلاگین‌ها
- خواندن فایل manifest.json هر پلاگین
- بارگذاری داینامیک پلاگین‌ها (import کردن)
- مدیریت وابستگی‌های بین پلاگین‌ها
- ایجاد نمونه از کلاس پلاگین و مقداردهی اولیه
"""

import os
import sys
import json
import importlib
import importlib.util
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from core.plugin_base import PluginBase, PluginType
from core.event_bus import StandardEvents


class PluginLoadStatus(Enum):
    """وضعیت بارگذاری پلاگین"""
    NOT_LOADED = "not_loaded"
    LOADING = "loading"
    LOADED = "loaded"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass
class PluginInfo:
    """اطلاعات یک پلاگین (از manifest.json)"""
    id: str
    name: str
    version: str
    type: str
    author: str
    description: str
    dependencies: List[str]
    entry_point: str
    enabled: bool = True
    load_status: PluginLoadStatus = PluginLoadStatus.NOT_LOADED
    load_error: Optional[str] = None
    path: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "type": self.type,
            "author": self.author,
            "description": self.description,
            "dependencies": self.dependencies,
            "enabled": self.enabled,
            "status": self.load_status.value,
            "error": self.load_error
        }


class PluginLoader:
    """
    بارگذاری و مدیریت پلاگین‌ها.
    
    ویژگی‌ها:
    - اسکن خودکار پوشه plugins
    - بارگذاری داینامیک پلاگین‌ها
    - مدیریت وابستگی‌ها (بارگذاری به ترتیب صحیح)
    - اعتبارسنجی manifest.json
    - پشتیبانی از فعال/غیرفعال کردن پلاگین‌ها
    
    مثال:
        loader = PluginLoader("plugins")
        loader.set_logger(logger)
        loader.set_event_bus(event_bus)
        plugins = loader.load_all_plugins(core)
    """
    
    def __init__(self, plugins_path: str):
        """
        مقداردهی اولیه Plugin Loader.
        
        Args:
            plugins_path: مسیر پوشه پلاگین‌ها (نسبت به ریشه پروژه)
        """
        # مسیر مطلق پلاگین‌ها
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.plugins_path = os.path.join(base_dir, plugins_path)
        
        # اطمینان از وجود پوشه plugins
        os.makedirs(self.plugins_path, exist_ok=True)
        
        # دیتاهای پلاگین‌ها
        self._plugins_info: Dict[str, PluginInfo] = {}
        self._plugins_instances: Dict[str, PluginBase] = {}
        
        # وابستگی‌های سیستمی
        self._logger = None
        self._event_bus = None
        self._settings_manager = None
        self._core = None
        
        # کش برای جلوگیری از بارگذاری مجدد
        self._loaded_modules: Dict[str, Any] = {}
        
        self._log("PluginLoader initialized", "INFO")
    
    # ========== تنظیمات وابستگی‌ها ==========
    
    def set_logger(self, logger):
        """تنظیم logger برای ثبت رویدادها"""
        self._logger = logger
    
    def set_event_bus(self, event_bus):
        """تنظیم event_bus برای انتشار رویدادها"""
        self._event_bus = event_bus
    
    def set_settings_manager(self, settings_manager):
        """تنظیم settings_manager برای دسترسی به تنظیمات"""
        self._settings_manager = settings_manager
    
    def _log(self, message: str, level: str = "INFO"):
        """ثبت لاگ داخلی"""
        if self._logger:
            self._logger.log(f"[PluginLoader] {message}", level)
        else:
            print(f"[{level}] [PluginLoader] {message}")
    
    def _emit_event(self, event_name: str, data: Any = None):
        """انتشار رویداد در event_bus"""
        if self._event_bus:
            self._event_bus.emit(event_name, data)
    
    # ========== کشف پلاگین‌ها ==========
    
    def discover_plugins(self) -> List[str]:
        """
        اسکن بازگشتی پوشه plugins و پیدا کردن همه پلاگین‌ها.
        
        Returns:
            List[str]: لیست مسیرهای پلاگین‌های پیدا شده
        """
        discovered = []
        
        if not os.path.exists(self.plugins_path):
            self._log(f"Plugins directory not found: {self.plugins_path}", "WARNING")
            return discovered
        
        # اسکن بازگشتی همه پوشه‌ها
        for root, dirs, files in os.walk(self.plugins_path):
            # اگه توی این پوشه manifest.json وجود داره
            if "manifest.json" in files:
                discovered.append(root)
                plugin_name = os.path.basename(root)
                self._log(f"Found plugin at: {plugin_name} ({root})", "DEBUG")
        
        self._log(f"Discovered {len(discovered)} plugins", "INFO")
        return discovered
    
    def _read_manifest(self, plugin_dir: str) -> Optional[PluginInfo]:
        """
        خواندن و اعتبارسنجی فایل manifest.json یک پلاگین.
        
        Args:
            plugin_dir: مسیر پوشه پلاگین
            
        Returns:
            PluginInfo یا None اگر خطایی رخ داد
        """
        manifest_path = os.path.join(plugin_dir, "manifest.json")
        
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
            
            # اعتبارسنجی فیلدهای اجباری
            required_fields = ["id", "name", "version", "type", "entry_point"]
            for field in required_fields:
                if field not in manifest:
                    self._log(f"Missing required field '{field}' in {plugin_dir}", "ERROR")
                    return None
            
            # اعتبارسنجی نوع پلاگین
            valid_types = ["ai_provider", "tool", "agent", "ui_tab", "network", "bot"]
            if manifest["type"] not in valid_types:
                self._log(f"Invalid plugin type '{manifest['type']}' in {plugin_dir}", "ERROR")
                return None
            
            plugin_info = PluginInfo(
                id=manifest["id"],
                name=manifest["name"],
                version=manifest["version"],
                type=manifest["type"],
                author=manifest.get("author", "Unknown"),
                description=manifest.get("description", ""),
                dependencies=manifest.get("dependencies", []),
                entry_point=manifest["entry_point"],
                enabled=manifest.get("enabled", True),
                path=plugin_dir
            )
            
            return plugin_info
            
        except json.JSONDecodeError as e:
            self._log(f"Invalid JSON in manifest: {e}", "ERROR")
            return None
        except Exception as e:
            self._log(f"Error reading manifest: {e}", "ERROR")
            return None
    
    # ========== بارگذاری پلاگین‌ها ==========
    
    def _resolve_dependencies(self, plugin_infos: List[PluginInfo]) -> List[PluginInfo]:
        """
        مرتب‌سازی پلاگین‌ها بر اساس وابستگی‌ها (ترتیب بارگذاری صحیح).
        
        Args:
            plugin_infos: لیست اطلاعات پلاگین‌ها
            
        Returns:
            List[PluginInfo]: لیست مرتب شده
        """
        # ایجاد گراف وابستگی
        graph = {p.id: set(p.dependencies) for p in plugin_infos}
        sorted_plugins = []
        visited = set()
        temp_mark = set()
        
        def visit(plugin_id: str) -> bool:
            """DFS برای مرتب‌سازی توپولوژیک"""
            if plugin_id in temp_mark:
                # سیکل پیدا شد
                self._log(f"Circular dependency detected involving {plugin_id}", "ERROR")
                return False
            if plugin_id in visited:
                return True
            
            temp_mark.add(plugin_id)
            
            for dep in graph.get(plugin_id, []):
                if dep in graph:  # فقط اگر وابستگی در لیست پلاگین‌ها هست
                    if not visit(dep):
                        return False
            
            temp_mark.remove(plugin_id)
            visited.add(plugin_id)
            
            # پیدا کردن پلاگین با این id
            for p in plugin_infos:
                if p.id == plugin_id:
                    sorted_plugins.append(p)
                    break
            
            return True
        
        for plugin in plugin_infos:
            if plugin.id not in visited:
                if not visit(plugin.id):
                    # خطا در وابستگی‌ها، برگرداندن لیست اصلی
                    self._log("Dependency resolution failed, using original order", "WARNING")
                    return plugin_infos
        
        return sorted_plugins
    
    def _import_plugin_module(self, plugin_info: PluginInfo) -> Optional[Any]:
        """
        import کردن ماژول پلاگین.
        
        Args:
            plugin_info: اطلاعات پلاگین
            
        Returns:
            ماژول import شده یا None
        """
        try:
            # اضافه کردن مسیر پلاگین به sys.path (اگر قبلاً اضافه نشده)
            if plugin_info.path not in sys.path:
                sys.path.insert(0, plugin_info.path)
            
            # نام ماژول (از نام پوشه)
            module_name = os.path.basename(plugin_info.path)
            
            # اگر قبلاً بارگذاری شده، از کش استفاده کن
            if module_name in self._loaded_modules:
                return self._loaded_modules[module_name]
            
            # مسیر فایل entry_point
            entry_path = os.path.join(plugin_info.path, plugin_info.entry_point)
            
            if not os.path.exists(entry_path):
                self._log(f"Entry point not found: {entry_path}", "ERROR")
                return None
            
            # بارگذاری ماژول
            spec = importlib.util.spec_from_file_location(module_name, entry_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # ذخیره در کش
            self._loaded_modules[module_name] = module
            
            self._log(f"Imported plugin module: {plugin_info.name}", "DEBUG")
            return module
            
        except Exception as e:
            self._log(f"Error importing plugin {plugin_info.name}: {e}", "ERROR")
            return None
    
    def _create_plugin_instance(self, module, plugin_info: PluginInfo) -> Optional[PluginBase]:
        """
        ایجاد نمونه از کلاس پلاگین.
        
        Args:
            module: ماژول import شده
            plugin_info: اطلاعات پلاگین
            
        Returns:
            نمونه پلاگین یا None
        """
        try:
            # پیدا کردن کلاس پلاگین (کلاسی که از PluginBase ارث‌بری کرده)
            plugin_class = None
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (isinstance(attr, type) and 
                    issubclass(attr, PluginBase) and 
                    attr != PluginBase):
                    plugin_class = attr
                    break
            
            if not plugin_class:
                self._log(f"No PluginBase subclass found in {plugin_info.name}", "ERROR")
                return None
            
            # ایجاد نمونه
            instance = plugin_class()
            
            # پر کردن اطلاعات از manifest
            instance.plugin_id = plugin_info.id
            instance.name = plugin_info.name
            instance.version = plugin_info.version
            instance.plugin_type = PluginType(plugin_info.type)
            instance.author = plugin_info.author
            instance.description = plugin_info.description
            instance.plugin_path = plugin_info.path
            instance.dependencies = plugin_info.dependencies
            instance.enabled = plugin_info.enabled
            
            return instance
            
        except Exception as e:
            self._log(f"Error creating instance for {plugin_info.name}: {e}", "ERROR")
            return None
    
    def load_plugin(self, plugin_info: PluginInfo) -> Optional[PluginBase]:
        """
        بارگذاری یک پلاگین (بدون اجرای on_load).
        
        Args:
            plugin_info: اطلاعات پلاگین
            
        Returns:
            نمونه پلاگین بارگذاری شده یا None
        """
        if not plugin_info.enabled:
            plugin_info.load_status = PluginLoadStatus.DISABLED
            self._log(f"Plugin {plugin_info.name} is disabled, skipping", "INFO")
            return None
        
        plugin_info.load_status = PluginLoadStatus.LOADING
        
        # import ماژول
        module = self._import_plugin_module(plugin_info)
        if not module:
            plugin_info.load_status = PluginLoadStatus.FAILED
            plugin_info.load_error = "Failed to import module"
            return None
        
        # ایجاد نمونه
        instance = self._create_plugin_instance(module, plugin_info)
        if not instance:
            plugin_info.load_status = PluginLoadStatus.FAILED
            plugin_info.load_error = "Failed to create instance"
            return None
        
        # تنظیم وابستگی‌ها
        if self._event_bus:
            instance.event_bus = self._event_bus
        if self._logger:
            instance.logger = self._logger
        if self._settings_manager:
            instance.settings_manager = self._settings_manager
        
        # بارگذاری تنظیمات پلاگین
        if self._settings_manager:
            instance.load_settings(self._settings_manager)
        
        plugin_info.load_status = PluginLoadStatus.LOADED
        self._log(f"Loaded plugin: {plugin_info.name} v{plugin_info.version}", "INFO")
        
        return instance
    
    def initialize_plugin(self, plugin: PluginBase) -> bool:
        """
        مقداردهی اولیه پلاگین (فراخوانی on_load).
        
        Args:
            plugin: نمونه پلاگین
            
        Returns:
            bool: True اگر مقداردهی موفق بود
        """
        try:
            result = plugin.on_load(self._core)
            if result:
                self._log(f"Initialized plugin: {plugin.name}", "INFO")
                if self._event_bus:
                    self._event_bus.emit(StandardEvents.PLUGIN_LOADED, {
                        "plugin_id": plugin.plugin_id,
                        "name": plugin.name
                    })
            return result
        except Exception as e:
            self._log(f"Error initializing plugin {plugin.name}: {e}", "ERROR")
            plugin.loaded = False
            return False
    
    def load_all_plugins(self, core) -> Dict[str, PluginBase]:
        """
        بارگذاری و مقداردهی اولیه همه پلاگین‌ها.
        
        Args:
            core: نمونه از کلاس Application
            
        Returns:
            Dict[str, PluginBase]: دیکشنری پلاگین‌های بارگذاری شده
        """
        self._core = core
        
        # 1. کشف پلاگین‌ها
        plugin_dirs = self.discover_plugins()
        
        # 2. خواندن manifestها
        plugin_infos = []
        for plugin_dir in plugin_dirs:
            plugin_info = self._read_manifest(plugin_dir)
            if plugin_info:
                plugin_infos.append(plugin_info)
                self._plugins_info[plugin_info.id] = plugin_info
        
        self._log(f"Found {len(plugin_infos)} valid plugins", "INFO")
        
        # 3. مرتب‌سازی بر اساس وابستگی‌ها
        sorted_plugins = self._resolve_dependencies(plugin_infos)
        
        # 4. بارگذاری پلاگین‌ها (ایجاد نمونه)
        loaded_instances = {}
        for plugin_info in sorted_plugins:
            instance = self.load_plugin(plugin_info)
            if instance:
                loaded_instances[plugin_info.id] = instance
                self._plugins_instances[plugin_info.id] = instance
        
        self._log(f"Loaded {len(loaded_instances)} plugin instances", "INFO")
        
        # 5. مقداردهی اولیه (on_load) - به ترتیب وابستگی‌ها
        initialized = []
        for plugin_info in sorted_plugins:
            if plugin_info.id in loaded_instances:
                if self.initialize_plugin(loaded_instances[plugin_info.id]):
                    initialized.append(plugin_info.id)
        
        self._log(f"Initialized {len(initialized)} plugins", "INFO")
        
        # 6. فعال کردن پلاگین‌ها (on_enable)
        enabled_count = 0
        for plugin_id, plugin in loaded_instances.items():
            if plugin.enabled:
                try:
                    plugin.on_enable()
                    enabled_count += 1
                except Exception as e:
                    self._log(f"Error enabling plugin {plugin.name}: {e}", "ERROR")
        
        self._log(f"Enabled {enabled_count} plugins", "INFO")
        
        return loaded_instances
    
    # ========== متدهای دسترسی ==========
    
    def get_plugin(self, plugin_id: str) -> Optional[PluginBase]:
        """
        دریافت یک پلاگین با شناسه آن.
        
        Args:
            plugin_id: شناسه پلاگین
            
        Returns:
            نمونه پلاگین یا None
        """
        return self._plugins_instances.get(plugin_id)
    
    def get_plugin_info(self, plugin_id: str) -> Optional[PluginInfo]:
        """
        دریافت اطلاعات یک پلاگین.
        
        Args:
            plugin_id: شناسه پلاگین
            
        Returns:
            PluginInfo یا None
        """
        return self._plugins_info.get(plugin_id)
    
    def get_plugins_by_type(self, plugin_type: PluginType) -> List[PluginBase]:
        """
        دریافت همه پلاگین‌های یک نوع خاص.
        
        Args:
            plugin_type: نوع پلاگین
            
        Returns:
            لیست پلاگین‌ها
        """
        result = []
        for plugin in self._plugins_instances.values():
            if plugin.plugin_type == plugin_type:
                result.append(plugin)
        return result
    
    def get_all_plugins(self) -> List[PluginBase]:
        """
        دریافت همه پلاگین‌های بارگذاری شده.
        
        Returns:
            لیست همه پلاگین‌ها
        """
        return list(self._plugins_instances.values())
    
    def get_all_plugins_info(self) -> List[PluginInfo]:
        """
        دریافت اطلاعات همه پلاگین‌ها (حتی آنهایی که بارگذاری نشدند).
        
        Returns:
            لیست اطلاعات پلاگین‌ها
        """
        return list(self._plugins_info.values())
    
    def get_plugins_status(self) -> Dict[str, Dict[str, Any]]:
        """
        دریافت وضعیت همه پلاگین‌ها.
        
        Returns:
            دیکشنری وضعیت پلاگین‌ها
        """
        status = {}
        for plugin_id, info in self._plugins_info.items():
            status[plugin_id] = {
                "info": info.to_dict(),
                "loaded": plugin_id in self._plugins_instances,
                "instance": plugin_id in self._plugins_instances
            }
        return status
    
    def reload_plugin(self, plugin_id: str) -> bool:
        """
        بارگذاری مجدد یک پلاگین (برای توسعه).
        
        Args:
            plugin_id: شناسه پلاگین
            
        Returns:
            bool: True اگر بارگذاری مجدد موفق بود
        """
        plugin_info = self._plugins_info.get(plugin_id)
        if not plugin_info:
            self._log(f"Plugin {plugin_id} not found", "ERROR")
            return False
        
        # غیرفعال کردن پلاگین قبلی
        if plugin_id in self._plugins_instances:
            try:
                self._plugins_instances[plugin_id].on_disable()
            except Exception as e:
                self._log(f"Error disabling plugin during reload: {e}", "WARNING")
        
        # پاک کردن از کش
        module_name = os.path.basename(plugin_info.path)
        if module_name in self._loaded_modules:
            del self._loaded_modules[module_name]
        
        # حذف از sys.path
        if plugin_info.path in sys.path:
            sys.path.remove(plugin_info.path)
        
        # بارگذاری مجدد
        new_instance = self.load_plugin(plugin_info)
        if not new_instance:
            return False
        
        self._plugins_instances[plugin_id] = new_instance
        new_instance.core = self._core
        
        if not self.initialize_plugin(new_instance):
            return False
        
        try:
            new_instance.on_enable()
        except Exception as e:
            self._log(f"Error enabling reloaded plugin: {e}", "ERROR")
            return False
        
        self._log(f"Reloaded plugin: {plugin_info.name}", "INFO")
        return True
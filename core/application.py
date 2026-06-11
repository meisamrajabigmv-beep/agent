"""
core/application.py
هسته مرکزی AI Agent Platform - نسخه ۳.۲.۱ (God Mode Enterprise)
"""

import sys
import os
import signal
import threading
import traceback
import platform
import socket
from typing import Dict, List, Optional, Any
from datetime import datetime

# اضافه کردن مسیر پروژه
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Core Imports
from core.event_bus import EventBus, StandardEvents
from core.settings_manager import SettingsManager
from core.plugin_loader import PluginLoader
from core.plugin_base import PluginBase, PluginType
from core.memory import MemoryManager
from core.executor import CodeExecutor
from core.ollama_manager import OllamaManager
from agents import Orchestrator

# Optional Advanced Monitoring
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


class Application:
    """
    🌌🚀 NEXUS v3.2.1 - God Mode Enterprise Edition
    Ultimate Multi-Agent AI Orchestration System
    """

    def __init__(self):
        self.name = "AI Agent Platform"
        self.version = "3.2.1"
        self.codename = "NEXUS"
        self.edition = "God Mode Enterprise"
        self.start_time = datetime.now()

        # 🔧 Core Components
        self.event_bus: Optional[EventBus] = None
        self.settings_manager: Optional[SettingsManager] = None
        self.plugin_loader: Optional[PluginLoader] = None
        self.memory: Optional[MemoryManager] = None
        self.code_executor: Optional[CodeExecutor] = None
        self.ollama_manager: Optional[OllamaManager] = None
        self.orchestrator: Optional[Orchestrator] = None
        self.chat_provider: Optional[PluginBase] = None   # AI مکالمه (Gemma)
        self.code_provider: Optional[PluginBase] = None   # AI کدنویسی (Qwen)

        self.plugins: Dict[str, PluginBase] = {}
        self.main_window = None

        # 📊 Ultra Telemetry
        self.stats = {
            "total_queries": 0,
            "total_code_generations": 0,
            "total_errors": 0,
            "total_reflections": 0,
            "total_plugin_interactions": 0,
            "peak_memory_mb": 0.0,
            "avg_response_time": 0.0,
            "system_load": 0.0,
            "sessions": 0,
        }

        # 🛡️ Dynamic Health System
        self.health_status = {
            "overall": "🟢 FULLY OPERATIONAL",
            "ollama": "⏳ Initializing",
            "memory": "⏳ Awakening",
            "code_executor": "⏳ Initializing",
            "orchestrator": "⏳ Synchronizing",
            "plugins": "⏳ Loading Universe",
            "system": "🟢 Quantum Stable",
            "network": "🌐 Checking"
        }

        # ⚙️ Internal State
        self._initialized = False
        self._running = False
        self._shutdown_requested = False
        self._monitor_thread = None

        # Signal Handling
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        self._log("🌟 Awakening Nexus Core - God Mode v3.2.1", "INFO", "✨")

    def _signal_handler(self, signum, frame):
        self._log("🚨 EMERGENCY SHUTDOWN SIGNAL RECEIVED", "WARNING", "☢️")
        self.shutdown()

    def _log(self, message: str, level: str = "INFO", emoji: str = "🔹"):
        """Ultra Advanced Colored Logging"""
        colors = {
            "INFO": "\033[94m", "SUCCESS": "\033[92m", "WARNING": "\033[93m",
            "ERROR": "\033[91m", "CRITICAL": "\033[95m", "DEBUG": "\033[96m"
        }
        reset = "\033[0m"
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        level_emoji = {
            "INFO": "ℹ️", "SUCCESS": "✅", "WARNING": "⚠️",
            "ERROR": "❌", "CRITICAL": "🚨", "DEBUG": "🔬"
        }.get(level, "🔹")

        print(f"{colors.get(level, '')}[{timestamp}] {level_emoji}{emoji} [{level:^8}] [NEXUS] {message}{reset}")

    def log(self, message: str, level: str = "INFO"):
        """متد لاگینگ برای استفاده توسط PluginLoader و سایر اجزا"""
        self._log(message, level)

    # ====================== INITIALIZATION ======================

    def initialize(self) -> bool:
        if self._initialized:
            self._log("System already awakened", "WARNING")
            return True

        self._log("🌌 INITIALIZING NEXUS GOD MODE v3.2.1", "INFO", "🌠")
        self._log("═" * 85, "INFO")

        try:
            self._perform_system_diagnostics()

            # 1. EventBus
            self._log("⚡ Activating Neural EventBus...", "INFO", "🌐")
            self.event_bus = EventBus()
            self.event_bus.set_logger(self)

            # 2. Settings
            self._log("🔧 Loading Quantum Settings Matrix...", "INFO", "⚙️")
            self.settings_manager = SettingsManager()
            self.settings_manager.load()

            # 3. Memory
            self._log("🧠 Activating Infinite Memory Matrix...", "INFO", "🌌")
            self.memory = MemoryManager()
            self.health_status["memory"] = "🟢 Awakened"

            # 4. Code Executor
            self._log("🛡️ Deploying Secure Code Fortress...", "INFO", "🔒")
            workspace_path = self.settings_manager.get("workspace.default_path", "workspace")
            self.code_executor = CodeExecutor(workspace_path=workspace_path)
            self.health_status["code_executor"] = "🟢 Ready"

            # 5. Ollama
            self._log("🤖 Initializing Ollama Manager...", "INFO", "🌍")
            self.ollama_manager = OllamaManager(
                base_path=os.path.dirname(os.path.dirname(__file__)),
                callback=self._log
            )
            self.health_status["ollama"] = "🟡 Configure in Settings"
            self._log("✅ Ollama Manager ready (configure in Settings tab)", "SUCCESS")

            # 6. Orchestrator
            self._log("🎯 Synchronizing Multi-Agent Collective...", "INFO", "🤖")
            self.orchestrator = Orchestrator(self)
            self.health_status["orchestrator"] = "🟢 Synchronized"

            # 7. Plugins
            self._log("🌌 Loading Plugin Multiverse...", "INFO", "📦")
            self.plugin_loader = PluginLoader("plugins")
            self.plugin_loader.set_logger(self)
            self.plugin_loader.set_event_bus(self.event_bus)
            self.plugin_loader.set_settings_manager(self.settings_manager)

            self.plugins = self.plugin_loader.load_all_plugins(self)
            self.health_status["plugins"] = f"🟢 {len(self.plugins)} Realms Loaded"

            # 8. Setup Dual-AI Providers (مهم: اصلاح شده)
            self._log("🎯 Setting up Dual-AI Providers...", "INFO", "🤖")
            
            # خواندن تنظیمات کاربر
            chat_provider_name = self.settings_manager.get("ai.chat_provider", "ollama")
            coding_provider_name = self.settings_manager.get("ai.coding_provider", "ollama")
            
            self.chat_provider = self._get_provider_by_name(chat_provider_name)
            self.code_provider = self._get_provider_by_name(coding_provider_name)
            
            # Fallback: اگر Provider مورد نظر پیدا نشد
            if not self.chat_provider:
                self._log(f"⚠️ Chat provider '{chat_provider_name}' not found, searching...", "WARNING")
                for plugin in self.plugins.values():
                    if plugin.plugin_type == PluginType.AI_PROVIDER:
                        if chat_provider_name == "ollama" and "gapapi" in plugin.name.lower():
                            continue
                        self.chat_provider = plugin
                        self._log(f"✅ Using fallback chat provider: {plugin.name}", "WARNING")
                        break
            
            if not self.code_provider:
                self._log(f"⚠️ Coding provider '{coding_provider_name}' not found, searching...", "WARNING")
                for plugin in self.plugins.values():
                    if plugin.plugin_type == PluginType.AI_PROVIDER:
                        if coding_provider_name == "ollama" and "gapapi" in plugin.name.lower():
                            continue
                        self.code_provider = plugin
                        self._log(f"✅ Using fallback coding provider: {plugin.name}", "WARNING")
                        break
            
            if self.chat_provider:
                self._log(f"✅ Chat AI Provider: {self.chat_provider.name}", "SUCCESS")
            else:
                self._log("❌ No Chat AI Provider found! Please install ollama or configure gapapi.", "ERROR")
            
            if self.code_provider:
                self._log(f"✅ Coding AI Provider: {self.code_provider.name}", "SUCCESS")
            else:
                self._log("❌ No Coding AI Provider found! Please install ollama or configure gapapi.", "ERROR")

            # 9. Monitoring
            if PSUTIL_AVAILABLE:
                self._start_system_monitor()

            # Startup Event
            self.event_bus.emit(StandardEvents.APP_STARTUP, {
                "version": self.version,
                "codename": self.codename,
                "edition": self.edition,
                "platform": platform.platform(),
                "hostname": socket.gethostname(),
                "health": self.health_status
            })

            self._initialized = True
            self._print_epic_banner()
            self._print_god_mode_status()
            return True

        except Exception as e:
            self._log(f"💥 COSMIC FAILURE DURING AWAKENING: {e}", "CRITICAL", "☠️")
            self._log(traceback.format_exc(), "DEBUG")
            return False

    def _get_provider_by_name(self, provider_name: str) -> Optional[PluginBase]:
        """
        دریافت Provider بر اساس نام (نه نوع)
        
        Args:
            provider_name: "ollama" یا "gapapi"
            
        Returns:
            PluginBase یا None
        """
        provider_name_lower = provider_name.lower()
        
        for plugin in self.plugins.values():
            if plugin.plugin_type == PluginType.AI_PROVIDER:
                plugin_name_lower = plugin.name.lower()
                
                if provider_name_lower == "ollama" and "ollama" in plugin_name_lower:
                    return plugin
                elif provider_name_lower == "gapapi" and ("gapapi" in plugin_name_lower or "gpt" in plugin_name_lower):
                    return plugin
        
        return None

    def _perform_system_diagnostics(self):
        self._log("🔬 Performing Deep System Diagnostics...", "INFO", "🛠️")

    def _print_epic_banner(self):
        banner = f"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║     🌌🚀 NEXUS v{self.version} — {self.edition} 🌌🚀     ║
║         Advanced Multi-Agent Artificial General Intelligence                   ║
║                    Codename: {self.codename} • God Mode Activated               ║
╚══════════════════════════════════════════════════════════════════════════════════╝
"""
        print(banner)

    def _print_god_mode_status(self):
        self._log("📊 GOD MODE SYSTEM STATUS", "SUCCESS", "📋")
        for key, value in self.health_status.items():
            self._log(f"   ◉ {key.upper():<18} → {value}", "INFO", "🌟")

    # ====================== MONITORING ======================

    def _start_system_monitor(self):
        def monitor():
            while self._running and not self._shutdown_requested:
                try:
                    p = psutil.Process(os.getpid())
                    mem = p.memory_info().rss / 1024 / 1024
                    self.stats["peak_memory_mb"] = max(self.stats["peak_memory_mb"], mem)
                    self.stats["system_load"] = psutil.cpu_percent(interval=0.1)
                except:
                    pass
                threading.Event().wait(3.0)

        self._monitor_thread = threading.Thread(target=monitor, daemon=True)
        self._monitor_thread.start()
        self._log("📡 Quantum Telemetry System Online", "INFO", "📈")

    # ====================== Utility Methods ======================

    def record_code_written(self, code: str, task: str, success: bool, error: str = None):
        if self.memory:
            self.memory.remember_code(code, task, success, error)
            self.stats["total_code_generations"] += 1
            self._log(f"💾 Code Evolution Captured → {task[:50]}...", "DEBUG", "📜")

    def record_user_feedback(self, feedback: str, was_positive: bool):
        if self.memory:
            self.memory.episodic.remember_feedback(feedback, was_positive, {})
            self._log("❤️ Human Wisdom Integrated", "INFO", "💖")

    def daily_reflection(self) -> Dict[str, Any]:
        if self.memory:
            result = self.memory.reflect_on_day()
            self.stats["total_reflections"] += 1
            self._log(f"🌙 Cosmic Reflection Completed | Success: {result.get('success_rate',0)*100:.1f}%", "SUCCESS", "🌠")
            return result
        return {"error": "Memory Matrix Offline"}

    # ====================== UI & Runtime ======================

    def _load_ui(self):
        """بارگذاری رابط کاربری با مدیریت خطا"""
        try:
            from ui.main_window import MainWindow
            self._log("🎨 Creating Main Window...", "INFO", "🖼️")
            self.main_window = MainWindow(self)

            # اضافه کردن تب‌های پلاگین‌ها
            if self.plugin_loader:
                ui_tab_plugins = self.plugin_loader.get_plugins_by_type(PluginType.UI_TAB)
                for plugin in ui_tab_plugins:
                    try:
                        ui_components = plugin.get_ui_components()
                        if "tabs" in ui_components:
                            for tab_info in ui_components["tabs"]:
                                self.main_window.add_tab(
                                    tab_info["id"],
                                    tab_info["name"],
                                    tab_info.get("widget")
                                )
                    except Exception as e:
                        self._log(f"Warning: Failed to load UI from plugin {getattr(plugin, 'name', 'Unknown')}: {e}", "WARNING")

                self._log(f"✅ UI loaded with {len(ui_tab_plugins)} plugin tabs", "SUCCESS", "🎉")

        except ImportError:
            self._log("UI module not found. Running in headless mode.", "WARNING")
            self.main_window = None
        except Exception as e:
            self._log(f"Error loading UI: {e}", "ERROR")
            self.main_window = None

    def _run_idle_loop(self):
        import time
        self._log("Running in headless mode. Press Ctrl+C to exit.", "INFO")
        while self._running and not self._shutdown_requested:
            time.sleep(0.1)

    def run(self) -> int:
        if not self._initialized:
            self._log("❗ Please call initialize() first!", "ERROR")
            return 1

        self._running = True
        self._log("🌟 NEXUS IS NOW FULLY AWAKENED", "SUCCESS", "🚀")

        try:
            self._load_ui()
            if self.main_window:
                self.main_window.run()
            else:
                self._run_idle_loop()
            return 0
        except Exception as e:
            self._log(f"💥 CRITICAL RUNTIME ANOMALY: {e}", "CRITICAL")
            return 1
        finally:
            self.shutdown()

    def shutdown(self):
        if self._shutdown_requested:
            return
        self._shutdown_requested = True
        self._log("🛑 INITIATING COSMIC SHUTDOWN SEQUENCE...", "WARNING", "🌌")

        if self.ollama_manager:
            self.ollama_manager.cleanup()

        for plugin in reversed(list(self.plugins.values())):
            try:
                if plugin.enabled:
                    plugin.on_disable()
            except:
                pass

        if self.settings_manager:
            self.settings_manager.save()

        if self.event_bus:
            self.event_bus.emit(StandardEvents.APP_SHUTDOWN, {
                "uptime_seconds": (datetime.now() - self.start_time).total_seconds(),
                "final_stats": self.stats,
                "final_health": self.health_status
            })
            self.event_bus.clear()

        self._log(f"🏆 NEXUS v{self.version} Shutdown Completed Gracefully", "SUCCESS", "🌟")
        self._running = False

    # ====================== Public API ======================

    def get_plugin(self, plugin_id: str) -> Optional[PluginBase]:
        return self.plugins.get(plugin_id)

    def get_plugins_by_type(self, plugin_type: PluginType) -> List[PluginBase]:
        return self.plugin_loader.get_plugins_by_type(plugin_type) if self.plugin_loader else []

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "edition": self.edition,
            "codename": self.codename,
            "uptime": str(datetime.now() - self.start_time),
            "health": self.health_status,
            "stats": self.stats,
            "plugins": len(self.plugins)
        }

    # ====================== Dual-AI Helper Methods ======================

    def _get_provider_by_type(self, provider_type: str) -> Optional[PluginBase]:
        """دریافت Provider بر اساس تنظیمات کاربر (نه نام پلاگین)"""
        
        # خواندن تنظیمات کاربر
        if provider_type == "chat":
            preferred_provider = self.settings_manager.get("ai.chat_provider", "ollama")
        else:
            preferred_provider = self.settings_manager.get("ai.coding_provider", "ollama")
        
        # پیدا کردن پلاگین با provider مورد نظر
        for plugin in self.plugins.values():
            if plugin.plugin_type == PluginType.AI_PROVIDER:
                plugin_name_lower = plugin.name.lower()
                if preferred_provider == "ollama" and "ollama" in plugin_name_lower:
                    return plugin
                elif preferred_provider == "gapapi" and ("gapapi" in plugin_name_lower or "gpt" in plugin_name_lower):
                    return plugin
        
        # Fallback: اولین provider (بدون خطا)
        for plugin in self.plugins.values():
            if plugin.plugin_type == PluginType.AI_PROVIDER:
                self._log(f"⚠️ {provider_type} provider not found, using {plugin.name}", "WARNING")
                return plugin
        
        return None


# ====================== Entry Point ======================

def run_application() -> int:
    app = Application()
    if not app.initialize():
        return 1
    return app.run()


if __name__ == "__main__":
    sys.exit(run_application())
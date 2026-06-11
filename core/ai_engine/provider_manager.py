"""
core/ai_engine/provider_manager.py

مدیریت مرکزی AI Providers
"""

from typing import Optional, Dict, Any
from core.event_bus import StandardEvents, EventPriority
from core.plugin_base import PluginType


class AIProviderManager:

    def __init__(self, plugin_loader, event_bus, settings_manager, memory_manager=None):

        self.plugin_loader = plugin_loader
        self.event_bus = event_bus
        self.settings_manager = settings_manager
        self.memory_manager = memory_manager

        self.active_provider_id: Optional[str] = None
        self.active_provider = None

        # گوش دادن به پیام کاربر
        self.event_bus.on(
            StandardEvents.USER_MESSAGE,
            self._handle_user_message,
            priority=EventPriority.HIGHEST,
            plugin_id="ai_provider_manager"
        )

        self._select_default_provider()

    # ------------------------------------------------

    def _select_default_provider(self):

        default_id = self.settings_manager.get("ai.default_provider")

        providers = self.plugin_loader.get_plugins_by_type(PluginType.AI_PROVIDER)

        if not providers:
            return

        for provider in providers:
            if provider.plugin_id == default_id:
                self.set_active_provider(provider.plugin_id)
                return

        self.set_active_provider(providers[0].plugin_id)

    # ------------------------------------------------

    def set_active_provider(self, provider_id: str):

        provider = self.plugin_loader.get_plugin(provider_id)

        if not provider:
            return False

        self.active_provider = provider
        self.active_provider_id = provider_id

        print(f"[AIProviderManager] Active provider: {provider_id}")

        return True

    # ------------------------------------------------

    def _handle_user_message(self, data: Dict[str, Any]):

        if not self.active_provider:

            self.event_bus.emit(
                StandardEvents.AI_ERROR,
                {"error": "No active AI provider"}
            )

            return "__STOP_PROPAGATION__"

        user_text = data.get("text", "")

        memory_context = ""

        if self.memory_manager:

            memory_context = self._build_memory_context(user_text)

        prompt = self._build_prompt(user_text, memory_context)

        self.event_bus.emit(
            StandardEvents.AI_STARTED,
            {"provider": self.active_provider_id}
        )

        try:

            response = self.active_provider.generate(prompt)

            self.event_bus.emit(
                StandardEvents.AI_RESPONSE,
                {
                    "text": response,
                    "provider": self.active_provider_id
                }
            )

            self.event_bus.emit(
                StandardEvents.AI_FINISHED,
                {"provider": self.active_provider_id}
            )

        except Exception as e:

            self.event_bus.emit(
                StandardEvents.AI_ERROR,
                {
                    "error": str(e),
                    "provider": self.active_provider_id
                }
            )

        return "__STOP_PROPAGATION__"

    # ------------------------------------------------

    def _build_memory_context(self, text: str) -> str:

        episodes = self.memory_manager.recall_similar_experiences(
            {"query": text}
        )

        knowledge = self.memory_manager.recall_relevant_knowledge(text)

        parts = []

        if episodes:

            parts.append("Past experiences:")

            for e in episodes[:3]:
                parts.append(f"- {e.description}")

        if knowledge:

            parts.append("Relevant knowledge:")

            for k in knowledge[:3]:
                parts.append(f"- {k.content}")

        return "\n".join(parts)

    # ------------------------------------------------

    def _build_prompt(self, user_text: str, memory_context: str):

        if not memory_context:
            return user_text

        return f"""
Use the following memory context:

{memory_context}

User request:
{user_text}
"""

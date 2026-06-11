"""
plugins/ai_providers/image_generator/plugin.py
"""

import requests
import threading
from typing import Dict, Any
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.plugin_base import PluginBase, PluginType


class ImageGenerator(PluginBase):
    
    def __init__(self):
        super().__init__()
        self.name = "Image Generator Plugin"
        self.version = "1.0.0"
        self.plugin_id = "image_generator_v1"
        self.plugin_type = PluginType.AI_PROVIDER
    
    def on_load(self, core) -> bool:
        self.core = core
        self.event_bus = core.event_bus
        self.settings_manager = core.settings_manager
        
        # ثبت شنونده برای رویداد تولید تصویر
        self.event_bus.on("image.generate", self.on_generate)
        
        print("[ImageGenerator] Loaded")
        return True
    
    def on_enable(self) -> bool:
        print("[ImageGenerator] Enabled")
        return True
    
    def on_disable(self) -> bool:
        print("[ImageGenerator] Disabled")
        return True
    
    def on_generate(self, data: Dict[str, Any]):
        prompt = data.get("prompt", "")
        chat_id = data.get("chat_id", "default")
        size = data.get("size", "1024x1024")
        
        if not prompt:
            self.event_bus.emit("image.error", {"error": "توضیحات تصویر وارد نشده", "chat_id": chat_id})
            return
        
        thread = threading.Thread(target=self._generate, args=(prompt, size, chat_id), daemon=True)
        thread.start()
    
    def _generate(self, prompt: str, size: str, chat_id: str):
        api_key = self.settings_manager.get_secret("gapapi_key") if self.settings_manager else ""
        
        if not api_key:
            self.event_bus.emit("image.error", {"error": "کلید API یافت نشد", "chat_id": chat_id})
            return
        
        url = "https://api.gapgpt.app/v1/images/generations"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"model": "gpt-image-2", "prompt": prompt, "size": size, "n": 1}
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=90)
            if response.status_code == 200:
                image_url = response.json()["data"][0]["url"]
                self.event_bus.emit("image.response", {"url": image_url, "prompt": prompt, "chat_id": chat_id})
            else:
                self.event_bus.emit("image.error", {"error": f"خطای API: {response.status_code}", "chat_id": chat_id})
        except Exception as e:
            self.event_bus.emit("image.error", {"error": str(e), "chat_id": chat_id})


def create_plugin():
    return ImageGenerator()
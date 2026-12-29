"""Previs 3D for WanGP: lay out a clay set from a prompt, edit it in 3D, capture frames from its cameras and turn them into realistic
pictures, ready to be the start and end pictures of Showrunner shots."""
from __future__ import annotations

import threading
from pathlib import Path

import gradio as gr

from shared.utils.plugins import WAN2GPPlugin

PlugIn_Name = "Previs 3D"
PlugIn_Id = "Previs3D"
WEB_PATH = "/previs3d"


class Previs3DPlugin(WAN2GPPlugin):
    def __init__(self):
        super().__init__()
        self.name = PlugIn_Name
        self.version = "0.1.0"
        self.description = "Clay sets from a prompt, edited in 3D, captured as frames and made realistic for Showrunner shots."
        self._service = None
        self._lock = threading.Lock()

    def setup_ui(self):
        self.request_global("args")
        self.add_tab(tab_id=PlugIn_Id, label=PlugIn_Name, component_constructor=self.create_ui)
        self.register_web_app(WEB_PATH, self.create_web_app)
        from .toolbox import PrevisToolbox
        PrevisToolbox(self).register(self)

    def post_ui_setup(self, components):
        # v311 (WanGP 24.10): a button on Showrunner's place cards. embedded=1: WEB_PATH is also this plugin's app_url, which opens its tab
        ask = getattr(self, "app_api", None)  # an older WanGP has none
        if ask is not None and (showrunner := ask("showrunner")) is not None:
            showrunner.add_card_button("Open in Previs 3D", f"{WEB_PATH}/?embedded=1&production={{production}}&card={{card}}", cards="places",
                                       title="Build this place in 3D and send its views back")
        return {}

    @property
    def service(self):
        with self._lock:
            if self._service is None:
                from .service import PrevisService
                root = Path(getattr(getattr(self, "args", None), "settings", None) or "settings").resolve() / "previs3d"
                root.mkdir(parents=True, exist_ok=True)
                self._service = PrevisService(root, self)
            return self._service

    def create_web_app(self):
        from .api import create_app
        return create_app(self.service)

    def create_ui(self):
        # data-src: WanGP's navigation loads the page when its tab is first shown.
        gr.HTML(f"""<div class="wangp-addon-web-view">
  <iframe data-src=".{WEB_PATH}/?embedded=1" title="{PlugIn_Name}" allow="fullscreen; clipboard-write" style="width:100%;height:calc(100vh - 150px);min-height:640px;border:0;background:#2a2723"></iframe>
</div>
""", padding=False)

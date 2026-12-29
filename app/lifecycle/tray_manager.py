import os
import threading

import flet as ft

from ..utils.logger import logger


class TrayManager:
    def __init__(self, app):
        self.app = app
        self.icon = None
        self.icon_path = None
        self.tray_thread = None
        self.is_running = False
        self.assets_dir = getattr(app, "assets_dir", os.path.join(os.getcwd(), "assets"))

    def create_image(self):
        try:
            from PIL import Image

            self.icon_path = os.path.join(self.assets_dir, "icons", "tray_icon.ico")
            if os.path.exists(self.icon_path):
                return Image.open(self.icon_path)
        except Exception as e:
            logger.error(f"Failed to load icon file: {e}")
            try:
                from PIL import Image

                image = Image.new("RGB", (32, 32), color=(255, 255, 255))
                return image
            except Exception as e:
                logger.error("PIL not available, unable to create tray icon")
                raise e

    def create_tray_icon(self, page: ft.Page):
        if self.is_running:
            return

        try:
            import pystray

            def on_restore(_icon, _item):
                page.window.visible = True
                page.window.minimized = False
                page.window.focused = True
                page.run_task(page.window.to_front)
                page.update()

            def on_exit(_icon, _item):
                from .app_close_handler import exit_app

                self.is_running = False
                save_progress_overlay = getattr(self.app, "save_progress_overlay", None)
                page.run_task(exit_app, page, self.app, save_progress_overlay)

            language = self.app.language_manager.language
            _ = {}
            for key in ("tray_manager", "base"):
                _.update(language.get(key, {}))
            # default=True 让该项响应左键单击
            # visible=False 让该项不出现在右键菜单中（可选，如果希望右键菜单里也保留则去掉）
            menu = pystray.Menu(
                pystray.MenuItem(_["restore"], on_restore, default=True, visible=False),
                pystray.MenuItem(_["exit"], on_exit)
            )

            self.icon = pystray.Icon("StreamCap", self.create_image(), "StreamCap", menu)
            self.is_running = True
            self.icon.run()
        except ImportError as e:
            logger.error(e)
            self.is_running = False
            page.run_task(page.window.destroy)
            raise e

    def start(self, page: ft.Page):
        if getattr(self.app, "is_web_mode", False):
            logger.info("Tray icon not available in web mode")
            return False

        if self.tray_thread is None or not self.tray_thread.is_alive():
            self.tray_thread = threading.Thread(target=self.create_tray_icon, args=(page,), daemon=True)
            self.tray_thread.start()
            return True
        return False

    def stop(self):
        if self.icon and self.is_running:
            self.is_running = False
            try:
                self.icon.stop()
                return True
            except Exception as e:
                logger.error(f"Error stopping tray icon: {e}")
        return False

import os
import threading
import time

import flet as ft

from ..utils.logger import logger
from .tray_manager import TrayManager


async def _safe_destroy_window(page):
    try:
        await page.window.destroy()
    except Exception as ex:
        logger.error(f"close window error: {ex}")
    finally:
        os._exit(0)


async def minimize_to_tray(page: ft.Page, app) -> None:
    if getattr(app, "is_web_mode", False):
        return
    if not hasattr(app, "tray_manager"):
        app.tray_manager = TrayManager(app)
    page.window.visible = False
    page.update()


async def exit_app(page: ft.Page, app, save_progress_overlay=None) -> None:
    _ = {}
    language = app.language_manager.language
    for key in ("app_close_handler", "base"):
        _.update(language.get(key, {}))

    if not getattr(app, "is_web_mode", False) and not hasattr(app, "tray_manager"):
        app.tray_manager = TrayManager(app)

    app.recording_enabled = False

    try:
        app.settings.user_config["last_route"] = page.route
        await app.config_manager.save_user_config(app.settings.user_config)
        logger.info(f"Saved last route: {page.route}")
    except Exception as ex:
        logger.error(f"Failed to save config before exit: {ex}")

    active_recordings = [p for p in app.process_manager.ffmpeg_processes if p.returncode is None]
    active_recordings_count = len(active_recordings)

    if active_recordings_count > 0 and save_progress_overlay is not None:
        save_progress_overlay.show(
            _["saving_recordings"].format(active_recordings_count=active_recordings_count), cancellable=True
        )
        page.update()

    def close_app():
        try:
            if active_recordings_count > 0:
                base_wait_time = max(2, min(active_recordings_count, 10))
                logger.info(
                    f"waiting for {active_recordings_count} recordings to finish, waiting {base_wait_time} seconds"
                )
                time.sleep(base_wait_time)

                remaining = len([p for p in app.process_manager.ffmpeg_processes if p.returncode is None])
                if remaining > 0:
                    logger.info(f"still {remaining} recordings are not finished, waiting for extra time")
                    time.sleep(min(remaining, 5))

                time.sleep(0.5)
        except Exception as ex:
            logger.error(f"close window error: {ex}")
        finally:
            if not getattr(app, "is_web_mode", False) and hasattr(app, "tray_manager"):
                app.tray_manager.stop()
            try:
                page.run_task(page.window.destroy)
            except Exception:
                pass
            time.sleep(0.3)
            os._exit(0)

    if active_recordings_count > 0:
        threading.Thread(target=close_app, daemon=True).start()
        return

    if not getattr(app, "is_web_mode", False) and hasattr(app, "tray_manager"):
        app.tray_manager.stop()
    await _safe_destroy_window(page)


async def handle_app_close(page: ft.Page, app, save_progress_overlay) -> None:
    """Backward-compatible close handler: exit directly."""
    await exit_app(page, app, save_progress_overlay)

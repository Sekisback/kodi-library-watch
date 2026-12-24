import time
import traceback

import xbmc
import xbmcaddon

from resources.lib.controller import Controller
from resources.lib.kodi import Kodi

ADDON_ID = "service.library-watch"


def log(message, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, message), level)


class Monitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.settingsChanged = False

    def onSettingsChanged(self):
        self.settingsChanged = True


def main():
    monitor = Monitor()
    log("Started.")
    while not monitor.abortRequested():
        addon = xbmcaddon.Addon(ADDON_ID)  # A new instance reads changed settings
        controller = Controller(
            Kodi(),
            settle=max(5, addon.getSettingInt("settle")),
            interval=max(1, addon.getSettingInt("interval")) * 60,
            clean=addon.getSettingBool("clean"),
            log=log,
        )
        monitor.settingsChanged = False
        try:
            controller.start()
            log("Watching %d directories." % len(controller.inotify.watched()))
            while not monitor.abortRequested() and not monitor.settingsChanged:
                try:
                    controller.step(1.0)
                except Exception:
                    log("Error, trying again:\n" + traceback.format_exc(), xbmc.LOGERROR)
                    monitor.waitForAbort(10)
        finally:
            controller.close()
    log("Stopped.")


if __name__ == "__main__":
    main()

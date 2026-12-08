# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad (issue #74, step 6c): Huismus in one window,
always a viewer of your main device.

As the desktop app (desktop/app.py): "Huismus start…" first, then Django
on 127.0.0.1 with a token new at every start, and the window opens it. If
that fails, the desktop app's screen "Huismus kon niet starten" with
"Opnieuw proberen" and "Logbestand bewaren". What iOS does differently:

- A link that opens a new window (target="_blank": Dropbox, the site's
  help) opens in Safari; you come back to the app where you were.
- A download goes to the share sheet of iOS (huismus/core/ios_downloads.py).
- Back from the background after iOS stopped the server: "Huismus start…"
  again, a new server, and the same page.
- In the background nothing runs.
- The administration is left out of the device's backup (start.py).

Only runs on iOS (Toga, rubicon-objc); start.py holds what the tests run.
"""

import logging
import os
import threading
from ctypes import c_bool
from pathlib import Path

import toga
from rubicon.objc import Block, NSObject, ObjCClass, objc_method
from rubicon.objc.runtime import objc_id

from desktop import paths, screens
from huismus_ios import start

logger = logging.getLogger("huismus.ios")

NSURL = ObjCClass("NSURL")
NSLocale = ObjCClass("NSLocale")
NSNotificationCenter = ObjCClass("NSNotificationCenter")
UIApplication = ObjCClass("UIApplication")
UIDevice = ObjCClass("UIDevice")
UIColor = ObjCClass("UIColor")

# --bg of huismus.css, light and dark: behind the clock and the battery,
# where the page doesn't reach, so no band of another white or black shows.
BACKGROUND = {"light": (0xF1, 0xF5, 0xF4), "dark": (0x06, 0x14, 0x15)}
UIActivityViewController = ObjCClass("UIActivityViewController")
WKUserScript = ObjCClass("WKUserScript")

# The buttons of the desktop app's own screens call pywebview.api; here
# they post to the app (HuismusMessages).
BRIDGE = """
window.pywebview = {api: {
  retry: function () { window.webkit.messageHandlers.huismus.postMessage("retry"); },
  save_log: function () { window.webkit.messageHandlers.huismus.postMessage("save_log"); }
}};
"""


class HuismusMessages(NSObject):
    """WKScriptMessageHandler for the buttons of the start screens."""

    @objc_method
    def userContentController_didReceiveScriptMessage_(self, controller, message) -> None:
        # Only the app's own start screens (no host) and Huismus itself, never
        # a page from elsewhere that ended up in the window.
        if str(message.frameInfo.securityOrigin.host or "") not in ("", "127.0.0.1"):
            return
        app = toga.App.app
        name = str(message.body)
        if name == "retry":
            app.boot()
        elif name == "save_log":
            app.share(paths.log_file(), None)


class HuismusLinks(NSObject):
    """WKUIDelegate: a link to a new window (target="_blank") opens in Safari."""

    @objc_method
    def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(
        self, webview, configuration, action, features
    ) -> objc_id:
        url = action.request.URL
        if url is not None and str(url.scheme).lower() in ("http", "https"):
            UIApplication.sharedApplication.openURL(url, options={}, completionHandler=None)
        return None


class Huismus(toga.App):
    def startup(self):
        self.lang = screens.language([str(code) for code in NSLocale.preferredLanguages])
        self.data = paths.data_dir()
        self.data.mkdir(parents=True, exist_ok=True)
        start.exclude_from_backup(self.data)
        _log_to_file()
        # "iPhone" or "iPad": the name the main device lists (devices.viewer_views).
        os.environ["HUISMUS_DEVICE_KIND"] = str(UIDevice.currentDevice.model)
        start.configure(self.data)
        from huismus.core import ios_awake, ios_downloads

        ios_downloads.clean()
        ios_downloads.set_share(self.share)
        self._background_task = None
        ios_awake.set_keep_awake(self.keep_awake)

        from desktop.server import Server

        self.server = Server()
        self.url = None
        self.webview = toga.WebView(on_webview_load=None)
        # A plain window, not a MainWindow: that one has a title bar that
        # only says "Huismus" (every page has its own head), and hiding it
        # put the page under the clock (TestFlight, #74 step 6d). A plain
        # window starts below the status bar by itself.
        self.main_window = toga.Window(title="Huismus")
        self.main_window.content = self.webview
        self._colour_behind_the_page()
        self._wire_the_webview()
        self.main_window.show()
        self.boot()

    def _colour_behind_the_page(self):
        """The window's background in Huismus's own --bg, following light
        and dark as iOS switches."""

        # Both colours made once and kept: iOS asks for one again and again
        # (switching apps, light and dark), and a colour made in the
        # provider was gone before iOS used it, which crashed the app.
        self._backgrounds = {
            look: UIColor.colorWithRed(red / 255, green=green / 255, blue=blue / 255, alpha=1.0)
            for look, (red, green, blue) in BACKGROUND.items()
        }

        def colour(traits):
            return self._backgrounds["dark" if traits.userInterfaceStyle == 2 else "light"]

        self._background_provider = Block(colour, objc_id, objc_id)
        background = UIColor.colorWithDynamicProvider(self._background_provider)
        window = self.main_window._impl
        window.native.backgroundColor = background
        window.container.native.backgroundColor = background

    def _wire_the_webview(self):
        native = self.webview._impl.native
        controller = native.configuration.userContentController
        self._messages = HuismusMessages.alloc().init()
        controller.addScriptMessageHandler(self._messages, name="huismus")
        script = WKUserScript.alloc().initWithSource(BRIDGE, injectionTime=0, forMainFrameOnly=True)
        controller.addUserScript(script)
        self._links = HuismusLinks.alloc().init()
        native.UIDelegate = self._links
        # The page keeps clear of the clock and the home bar itself
        # (viewport-fit=cover, .ios-app in huismus.css). Left to iOS, the
        # tab bar at the bottom moved while scrolling (TestFlight).
        native.scrollView.contentInsetAdjustmentBehavior = 2  # never
        # Back from the background: a block, not an observer with a selector.
        # The observer crashed the app on a real iPhone at its first start
        # ("unrecognized selector", TestFlight build 38). Both the block and
        # the token iOS returns are kept, or the block would be gone.
        self._foreground_block = Block(lambda notification: self.back_in_front(), None, objc_id)
        self._foreground = NSNotificationCenter.defaultCenter.addObserverForName(
            "UIApplicationWillEnterForegroundNotification",
            object=None,
            queue=None,
            usingBlock=self._foreground_block,
        )

    # -- Starting ----------------------------------------------------------------

    def boot(self, page: str = ""):
        """ "Huismus start…", then the server in a thread of its own. Until it
        runs, self.url is None: back_in_front() then does nothing, so a
        second start never runs beside this one."""
        self.url = None
        self.webview.set_content("about:blank", screens.starting(self.lang))
        threading.Thread(target=self._start_server, args=(page,), daemon=True).start()

    def _start_server(self, page: str):
        try:
            self.server.stop()
            url = self.server.start()
        except Exception as error:
            logger.exception("Huismus kon niet starten")
            failed = screens.failed(self.lang, type(error).__name__)
            self.loop.call_soon_threadsafe(self.webview.set_content, "about:blank", failed)
            return
        self.url = url
        self.loop.call_soon_threadsafe(setattr, self.webview, "url", start.start_url(url, page))

    def back_in_front(self):
        """iOS may have stopped the server while the app was in the
        background: then start again, on the same page."""
        if self.url is None:
            return
        current = self.webview.url or ""
        page = current[len(self.url) :] if current.startswith(self.url) else ""
        if not start.server_answers(self.url):
            self.boot(page)

    # -- Keeping going while the first copy comes in (core.ios_awake) --------------

    def keep_awake(self, on: bool):
        """From any thread: the screen on and a little time in the
        background (iOS gives about half a minute), or no longer."""
        self.loop.call_soon_threadsafe(self._keep_awake, on)

    def _keep_awake(self, on: bool):
        application = UIApplication.sharedApplication
        application.idleTimerDisabled = on
        if on and self._background_task is None:
            # iOS calls this when the time is up; the copy goes on at the next start.
            self._time_up = Block(self._end_background_task, None)
            self._background_task = application.beginBackgroundTaskWithName(
                "Kopie ophalen", expirationHandler=self._time_up
            )
        elif not on:
            self._end_background_task()

    def _end_background_task(self):
        if self._background_task is not None:
            UIApplication.sharedApplication.endBackgroundTask(self._background_task)
            self._background_task = None

    # -- The share sheet -----------------------------------------------------------

    def share(self, path: Path, saved):
        """From any thread: the share sheet of iOS for one file. `saved` once
        it was saved or sent, not after Annuleren (core.ios_downloads)."""
        self.loop.call_soon_threadsafe(self._show_share_sheet, path, saved)

    def _show_share_sheet(self, path: Path, saved):
        from huismus.core import ios_downloads

        url = NSURL.fileURLWithPath(str(path))
        sheet = UIActivityViewController.alloc().initWithActivityItems(
            [url], applicationActivities=None
        )
        root = self.main_window._impl.native.rootViewController
        popover = sheet.popoverPresentationController
        if popover is not None:
            # On an iPad the sheet points at something: the middle of the window.
            popover.sourceView = root.view
            frame = root.view.bounds
            popover.sourceRect = ((frame.size.width / 2, frame.size.height / 2), (1, 1))

        def done(activity, completed, returned, error):
            if completed and saved is not None:
                saved()
            ios_downloads.forget(path)

        self._done = Block(done, None, objc_id, c_bool, objc_id, objc_id)
        sheet.completionWithItemsHandler = self._done
        root.presentViewController(sheet, animated=True, completion=None)


def _log_to_file():
    log = paths.log_file()
    log.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main():
    os.environ.setdefault("LANG", "nl_NL.UTF-8")
    return Huismus("Huismus", "nl.mijnhuismus.huismus")

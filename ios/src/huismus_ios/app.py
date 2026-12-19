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
from ctypes import CFUNCTYPE, c_bool, c_void_p, cast
from pathlib import Path

import toga
from rubicon.objc import (
    Block,
    CGPoint,
    CGRect,
    CGSize,
    NSObject,
    ObjCClass,
    ObjCInstance,
    objc_method,
)
from rubicon.objc.runtime import SEL, load_library, objc_id

from desktop import paths, screens
from huismus_ios import start

logger = logging.getLogger("huismus.ios")

NSURL = ObjCClass("NSURL")
NSLocale = ObjCClass("NSLocale")
UIApplication = ObjCClass("UIApplication")
UIDevice = ObjCClass("UIDevice")
UIColor = ObjCClass("UIColor")
# UIUserInterfaceIdiomPad and UIModalPresentationPopover.
IPAD = 1
POPOVER = 7


def _is_ipad() -> bool:
    """By the idiom, or the model's name as HUISMUS_DEVICE_KIND does."""
    device = UIDevice.currentDevice
    return device.userInterfaceIdiom == IPAD or str(device.model).startswith("iPad")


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


# Only the photo step of ios.yml sets HUISMUS_FOTO_PROEF: what the page
# hears around choosing a file, in the app's log (#74 step 6d-3).
PROBE = """
(function () {
  const say = (text) =>
    window.webkit.messageHandlers.huismus.postMessage("proef:" + text);
  const files = (input) =>
    [...(input.files || [])].map((f) => [f.name, f.size, f.type].join(" ")).join("; ");
  const isFile = (e) => e.target.matches?.("input[type=file]");
  for (const type of ["click", "input", "change", "cancel"]) {
    document.addEventListener(type, (e) => {
      if (isFile(e)) say(type + " " + e.target.files.length + " " + files(e.target));
    }, true);
  }
  for (const type of ["pageshow", "pagehide", "focus", "blur", "beforeunload", "error"]) {
    window.addEventListener(type, (e) =>
      say(type + " " + location.pathname + " " + (e.message || "")));
  }
  const nav = performance.getEntriesByType("navigation")[0];
  say("geladen " + location.pathname + " " + (nav ? nav.type : "?") + " " +
    [...document.querySelectorAll(".error, .flash")].map((e) => e.textContent.trim()).join(" / "));
  document.addEventListener("submit", (e) => {
    const input = e.target.querySelector("input[type=file]");
    say("submit " + (input ? input.files.length + " " + files(input) : "zonder bestandsveld"));
  }, true);
  // First the page again, as iOS did on a real iPhone (TestFlight build
  // 102); then fill in what Opslaan needs and save, as a person would.
  document.addEventListener("change", (e) => {
    if (!isFile(e) || !e.target.files.length) return;
    if (!e.target.dataset.restored && !sessionStorage.getItem("proef-herladen")) {
      sessionStorage.setItem("proef-herladen", "1");
      setTimeout(() => { say("herladen"); location.reload(); }, 3000);
      return;
    }
    setTimeout(() => {
      const set = (id, value) => {
        const field = document.getElementById(id);
        if (field) field.value = value;
      };
      set("id_date", new Date().toISOString().slice(0, 10));
      set("id_supplier", "Proef");
      set("id_lines-0-description", "Proef");
      set("id_lines-0-amount_cents", "12,34");
      say("opslaan, nog " + e.target.files.length + " " + files(e.target));
      e.target.form.querySelector("button.btn-primary[type=submit]").click();
    }, 8000);
  });
  document.addEventListener("visibilitychange", () =>
    say("zichtbaar " + document.visibilityState));
  setInterval(() => {
    const input = document.querySelector("#uitgave-form input[type=file]");
    const shown = document.getElementById("gekozen-bonnetje")?.textContent || "";
    if (input && input.files.length) say("bestanden " + files(input) + " | " + shown);
  }, 5000);
})();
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
        elif name.startswith("proef:"):
            logger.info("Proef %s", name[6:])


load_library("QuickLook")
foundation = load_library("Foundation")


@CFUNCTYPE(None, objc_id)
def _last_words(exception):
    """An Objective-C exception that stops the app: its name and reason in
    the log first. The crash report of iOS leaves the reason out (the
    share sheet on an iPad, the simulator, #74 step 6d-3)."""
    error = ObjCInstance(exception)
    logger.critical("Huismus stopt: %s: %s", error.name, error.reason)
    logging.shutdown()


foundation.NSSetUncaughtExceptionHandler.argtypes = [c_void_p]
foundation.NSSetUncaughtExceptionHandler.restype = None
QLPreviewController = ObjCClass("QLPreviewController")


class HuismusPreview(NSObject):
    """QLPreviewControllerDataSource: the one PDF the app shows
    (Huismus.preview)."""

    @objc_method
    def numberOfPreviewItemsInPreviewController_(self, controller) -> int:
        return 1

    @objc_method
    def previewController_previewItemAtIndex_(self, controller, index: int) -> objc_id:
        return toga.App.app._preview_url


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


def _content_stopped(self, webview) -> None:
    """WKNavigationDelegate: iOS stopped the page's process (memory, the
    photo chooser). Said in the log, then the page again, as WebKit does
    by itself when nobody answers this."""
    logger.warning("iOS stopte de webinhoud; de pagina laadt opnieuw")
    webview.reload()


class Huismus(toga.App):
    def startup(self):
        self.lang = screens.language([str(code) for code in NSLocale.preferredLanguages])
        self.data = paths.data_dir()
        self.data.mkdir(parents=True, exist_ok=True)
        start.exclude_from_backup(self.data)
        _log_to_file()
        foundation.NSSetUncaughtExceptionHandler(cast(_last_words, c_void_p))
        # "iPhone" or "iPad": the name the main device lists (devices.viewer_views).
        os.environ["HUISMUS_DEVICE_KIND"] = str(UIDevice.currentDevice.model)
        start.configure(self.data)
        from huismus.core import ios_awake, ios_downloads

        ios_downloads.clean()
        ios_downloads.set_share(self.share)
        ios_downloads.set_preview(self.preview)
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
        # The page to open first: only the simulator of ios.yml sets it, for
        # the screenshots of the iPad (issue #74, step 6d). A user can't set
        # it, and start_url only goes to a page of Huismus.
        self.boot(os.environ.get("HUISMUS_EERSTE_PAGINA", ""))

    def _colour_behind_the_page(self):
        """The window's background in Huismus's own --bg, light or dark as
        iOS is at the start. A colour that follows iOS while the app runs
        (colorWithDynamicProvider, a Python block) crashed the app when it
        came back from the background (the simulator, ios.yml); a fixed one
        only looks a shade off after switching until the next start."""
        native = self.main_window._impl.native
        look = "dark" if native.traitCollection.userInterfaceStyle == 2 else "light"
        red, green, blue = BACKGROUND[look]
        background = UIColor.colorWithRed(red / 255, green=green / 255, blue=blue / 255, alpha=1.0)
        native.backgroundColor = background
        self.main_window._impl.container.native.backgroundColor = background

    def _wire_the_webview(self):
        native = self.webview._impl.native
        # Toga's WebView is its own navigation delegate; this one method is
        # added to its class, once.
        if not native.respondsToSelector_(SEL("webViewWebContentProcessDidTerminate:")):
            objc_method(_content_stopped).class_register(
                native.objc_class, "webViewWebContentProcessDidTerminate_"
            )
        controller = native.configuration.userContentController
        self._messages = HuismusMessages.alloc().init()
        controller.addScriptMessageHandler(self._messages, name="huismus")
        script = WKUserScript.alloc().initWithSource(BRIDGE, injectionTime=0, forMainFrameOnly=True)
        controller.addUserScript(script)
        probe = os.environ.get("HUISMUS_FOTO_PROEF", "")
        if probe:
            controller.addUserScript(
                WKUserScript.alloc().initWithSource(PROBE, injectionTime=1, forMainFrameOnly=True)
            )
            self.main_window.on_gain_focus = lambda window, **kw: logger.info(
                "Proef focus terug, venster %s", native.window is not None
            )
            self.main_window.on_lose_focus = lambda window, **kw: logger.info("Proef focus weg")
            self.webview.on_webview_load = lambda widget, **kw: logger.info(
                "Proef pagina geladen %s", self.webview.url
            )
        self._links = HuismusLinks.alloc().init()
        native.UIDelegate = self._links
        if probe:
            logger.info("Proef UIDelegate %s", native.UIDelegate)
        # The page keeps clear of the clock and the home bar itself
        # (viewport-fit=cover, .ios-app in huismus.css). Left to iOS, the
        # tab bar at the bottom moved while scrolling (TestFlight).
        native.scrollView.contentInsetAdjustmentBehavior = 2  # never
        # Back by swiping from the left edge, as in every iPhone app, with
        # the page sliding along (TestFlight, #74 step 6d).
        native.allowsBackForwardNavigationGestures = True
        # Safari on a Mac may look inside the app on a phone on its cable
        # (Ontwikkel → the iPhone → Huismus), to find what the photo chooser
        # does on a real device (#74 step 6d-3). iOS 16.4 and newer only;
        # through its setter, as rubicon doesn't set this property itself.
        if native.respondsToSelector_(SEL("setInspectable:")):
            native.setInspectable_(True)
        # Back from the background: Toga's own on_show (its scene delegate
        # calls it when iOS brings the app to the front). No observer of our
        # own at the notification centre: a selector crashed the app at its
        # first start (TestFlight build 38), and a Python block now and then
        # after coming back (the simulator, ios.yml).
        self.main_window.on_show = lambda window, **kwargs: self.back_in_front()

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
        logger.info("Terug op de voorgrond")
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

    # -- The viewer of iOS for a PDF (core.ios_downloads) -----------------------------

    def preview(self, path: Path):
        """From any thread: the PDF full screen, to zoom, page and share
        (QuickLook). In a WebView a framed PDF was a small first page."""
        self.loop.call_soon_threadsafe(self._show_preview, path)

    def _show_preview(self, path: Path):
        # Kept on the app while the viewer is open: it asks for the file
        # again (paging, sharing), and a source gone by then crashes it.
        self._preview_url = NSURL.fileURLWithPath(str(path))
        self._preview_source = HuismusPreview.alloc().init()
        viewer = QLPreviewController.alloc().init()
        viewer.dataSource = self._preview_source
        self._preview_viewer = viewer
        root = self.main_window._impl.native.rootViewController
        root.presentViewController(viewer, animated=True, completion=None)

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
        # UIActivityViewController's properties come through rubicon as bound
        # methods, not values: reading one gave the method, and setting one
        # set nothing in iOS. So these go through their methods and setters.
        # On an iPad the sheet is a popover that must point at something (the
        # middle of the window), or iOS stops the app ("should have a non-nil
        # sourceView", the simulator, #74 step 6d-3). On an iPhone a source
        # made it a small floating panel (iOS 26, TestFlight): there it rises
        # from the bottom, as usual.
        if _is_ipad():
            sheet.setModalPresentationStyle_(POPOVER)
            popover = sheet.popoverPresentationController()
            if popover is None:
                logger.error("Geen popover voor het deelvenster op een iPad")
                ios_downloads.forget(path)
                return
            frame = root.view.bounds
            popover.setSourceView_(root.view)
            popover.setSourceRect_(
                CGRect(CGPoint(frame.size.width / 2, frame.size.height / 2), CGSize(1, 1))
            )

        def done(activity, completed, returned, error):
            if completed and saved is not None:
                saved()
            ios_downloads.forget(path)

        self._done = Block(done, None, objc_id, c_bool, objc_id, objc_id)
        sheet.setCompletionWithItemsHandler_(self._done)
        self._shown = Block(lambda: logger.info("Deelvenster getoond"), None)
        root.presentViewController(sheet, animated=True, completion=self._shown)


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

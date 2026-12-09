# LINUXA - HTML interface host (PyWebView).
# Install (inside the venv):  pip install "pywebview[qt]"
#
# This file only talks to the page. The real logic lives in main_gui.py, which sets:
#   app.on_start    -> user pressed the mic button (manual start, no wake word)
#   app.on_stop     -> user pressed the mic button again (manual stop)
#   app.on_confirm  -> user pressed Yes on the confirmation screen
#   app.on_cancel   -> user pressed No
# and calls:
#   app.start_listening()  app.stop_listening()  app.show_backend_result(dict)  app.set_audio_level(0..1)
import json
import os
import threading

import webview

HERE = os.path.dirname(os.path.abspath(__file__))


class _Bridge:
    """What the page calls. Underscore attrs are hidden from JS."""

    def __init__(self, app):
        self._app = app

    def _run(self, name):
        try:
            fn = getattr(self._app, name, None)
            if fn:
                fn()
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def start_recording(self):
        return self._run("on_start")

    def stop_recording(self):
        return self._run("on_stop")

    def confirm(self):
        return self._run("on_confirm")

    def cancel(self):
        return self._run("on_cancel")


class Linuxa:
    def __init__(self, hidden=False):
        self._hide_timer = None
        self.hide_on_close = hidden     # background mode: the X button hides the window, it does not quit
        self.on_start = None
        self.on_stop = None
        self.on_confirm = None
        self.on_cancel = None
        self.window = webview.create_window(
            "LINUXA - Sound OS",
            os.path.join(HERE, "index.html"),
            js_api=_Bridge(self),
            width=1280, height=820, min_size=(980, 640),
            hidden=hidden,
        )
        self.window.events.closing += self._on_closing

    def _on_closing(self):
        if self.hide_on_close:
            self.window.hide()
            return False                # cancel the close

    def mainloop(self, on_ready=None):
        # on_ready runs in its own thread once the GUI loop is up
        if on_ready:
            webview.start(on_ready)
        else:
            webview.start()

    # ---- background mode: show on wake word, hide when the session is over ----
    def _cancel_hide(self):
        if self._hide_timer is not None:
            self._hide_timer.cancel()
            self._hide_timer = None

    def show(self):
        self._cancel_hide()
        try:
            self.window.show()
            self.window.on_top = True                   # pop above other windows for a moment
            threading.Timer(1.5, self._drop_on_top).start()
        except Exception:
            pass

    def _drop_on_top(self):
        try:
            self.window.on_top = False
        except Exception:
            pass

    def hide(self):
        try:
            self.window.hide()
        except Exception:
            pass

    def hide_later(self, seconds):
        self._cancel_hide()
        self._hide_timer = threading.Timer(seconds, self.hide)
        self._hide_timer.daemon = True
        self._hide_timer.start()

    def _js(self, code):
        try:
            self.window.evaluate_js(code)
        except Exception:
            pass

    def show_backend_result(self, result):
        self._js(f"linuxa.showBackendResult({json.dumps(result, ensure_ascii=False)})")

    def start_listening(self):
        self._js("linuxa.startListening()")

    def stop_listening(self):
        self._js("linuxa.stopListening()")

    def show_processing(self):
        # used after a spoken yes/no: leave the confirm screen, show "processing" (+ 120s timeout)
        self._js("view('busy');wait()")

    def set_audio_level(self, level):
        self._js(f"linuxa.setAudioLevel({float(level)})")


if __name__ == "__main__":
    Linuxa().mainloop()

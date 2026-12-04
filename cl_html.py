# LINUXA - HTML interface host (replaces the Tkinter cl.py window).
# Install:  pip install pywebview
# Same contract as before, so the backend integration stays the same:
#   app.show_backend_result(result_dict)   app.set_audio_level(0.0 .. 1.0)
#   mock_start_recording / mock_stop_recording / mock_confirm_action / mock_cancel_action
# Launch is the same too:  app = Linuxa(); app.mainloop()
import json
import os
import random
import threading
import time

import webview

HERE = os.path.dirname(os.path.abspath(__file__))


class _Bridge:
    """What the page calls. Underscore attrs are hidden from JS."""

    def __init__(self, app):
        self._app = app

    def _run(self, fn):
        try:
            fn()
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def start_recording(self):
        return self._run(self._app.mock_start_recording)

    def stop_recording(self):
        return self._run(self._app.mock_stop_recording)

    def confirm(self):
        return self._run(self._app.mock_confirm_action)

    def cancel(self):
        return self._run(self._app.mock_cancel_action)


class Linuxa:
    def __init__(self):
        self.window = webview.create_window(
            "LINUXA - Sound OS",
            os.path.join(HERE, "index.html"),
            js_api=_Bridge(self),
            width=1280, height=820, min_size=(980, 640),
        )

    def mainloop(self):
        webview.start()

    # ---- the only calls the backend needs ----
    def show_backend_result(self, result):
        try:
            self.window.evaluate_js(f"linuxa.showBackendResult({json.dumps(result, ensure_ascii=False)})")
        except Exception:
            pass

    # ---- hands-free (wake word) ----
    # Backend heard the wake word and already opened the mic: show the listening screen.
    def start_listening(self):
        try:
            self.window.evaluate_js("linuxa.startListening()")
        except Exception:
            pass

    # Backend decided the user finished speaking: show the processing screen
    # (starts the 120s timeout). Then send the result with show_backend_result.
    def stop_listening(self):
        try:
            self.window.evaluate_js("linuxa.stopListening()")
        except Exception:
            pass

    def set_audio_level(self, level):
        try:
            self.window.evaluate_js(f"linuxa.setAudioLevel({float(level)})")
        except Exception:
            pass

    # ---- MOCKS: replace with real backend calls (same as before) ----
    def mock_start_recording(self):
        print("[Backend Mock] Recording started...")

    def mock_stop_recording(self):
        print("[Backend Mock] Recording stopped. Processing...")
        threading.Thread(target=self._mock_backend_processing, daemon=True).start()

    def _mock_backend_processing(self):
        time.sleep(2.5)
        s = random.choice(["success", "error", "confirmation"])
        if s == "success":
            self.show_backend_result({"success": True, "transcription": "Open Google Chrome",
                                      "command": "open_browser(target='Chrome')",
                                      "status": "Successfully completed", "error": None})
        elif s == "error":
            self.show_backend_result({"success": False, "transcription": "...", "command": "Unknown",
                                      "status": "Failed",
                                      "error": "I couldn't understand your voice clearly. Please try again."})
        else:
            self.show_backend_result({"needs_confirmation": True,
                                      "message": "This action might affect your system files. Are you sure you want to continue?"})

    def mock_confirm_action(self):
        # The page already shows the "processing" screen and starts the timeout.
        threading.Thread(target=self._mock_finish_confirmed, daemon=True).start()

    def _mock_finish_confirmed(self):
        time.sleep(1.5)
        self.show_backend_result({"success": True, "transcription": "Delete system file",
                                  "command": "delete_file()", "status": "Executed successfully"})

    def mock_cancel_action(self):
        self.show_backend_result({"success": True, "transcription": "Delete system file",
                                  "command": "delete_file()", "status": "Cancelled by you"})


if __name__ == "__main__":
    Linuxa().mainloop()

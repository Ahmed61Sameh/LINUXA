import os
import time
import threading

# Make every relative path work even from autostart/systemd
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from mylogging import get_logger, log_event
import events
from wake_word import WakeWordListener
from orchestrator import handle_voice_command

SESSION_TIMEOUT = 60

log = get_logger("main")

detected = threading.Event()
state = {"score": None, "error": None}


def on_detected(score):
    state["score"] = score
    detected.set()


def on_error(error):
    state["error"] = error
    detected.set()


def main():
    listener = WakeWordListener(
        on_detected=on_detected,
        on_error=on_error
    )

    log.info("LINUXA started, waiting for the wake word...")

    try:
        while True:

            detected.clear()
            state["score"] = None
            state["error"] = None

            listener.start()

            detected.wait()

            if state["error"] is not None:
                log_event(
                    log,
                    events.FAILED,
                    step="wake_word",
                    error=str(state["error"])
                )
                time.sleep(3)
                continue

            log_event(
                log,
                events.WAKE_WORD_DETECTED,
                score=round(state["score"], 2)
            )

            print("\nLINUXA activated")
            print("Session started")

            last_activity = time.time()

            while True:

                # End session after 60 seconds from last successful command
                if time.time() - last_activity > SESSION_TIMEOUT:
                    print("Session expired")
                    break

                result = handle_voice_command()

                print(result)

                # orchestrator requested closing the session
                if isinstance(result, dict) and result.get("close_session", False):
                    print("Unknown request - closing session")
                    break

                # handle non-fatal errors
                if isinstance(result, dict) and not result.get("ok", True):

                    error_code = result.get("error", {}).get("code", "")

                    if error_code in (
                        "NO_SPEECH",
                        "RECORDING_FAILED",
                        "CANCELLED_BY_USER",
                        "LOW_CONFIDENCE"
                    ):
                        continue

                    print("Error - closing session")
                    break

                # Successful command -> refresh session timeout
                last_activity = time.time()

                time.sleep(0.2)

            print("Back to wake-word mode")

    except KeyboardInterrupt:
        listener.stop()
        print("LINUXA stopped.")


if __name__ == "__main__":
    main()
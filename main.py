import os
import time
import threading

# Make every relative path (model file, recorded_commands folder, .env, linuxa.log)
# work, even when the program is started from another folder or from autostart.
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from mylogging import get_logger, log_event
import events
from wake_word import WakeWordListener          # module 1
from orchestrator import handle_voice_command

log = get_logger("main")

detected = threading.Event()
state = {"score": None, "error": None}


def on_detected(score):
    # called by the listener thread AFTER it closed the microphone.
    # We only set a flag here; the main thread does the real work.
    state["score"] = score
    detected.set()


def on_error(error):
    state["error"] = error
    detected.set()


def main():
    listener = WakeWordListener(on_detected=on_detected, on_error=on_error)
    log.info("LINUXA started, waiting for the wake word...")

    try:
        while True:
            detected.clear()
            state["score"] = None
            state["error"] = None

            listener.start()
            detected.wait()                      # sleeps until the wake word or an error

            if state["error"] is not None:
                log_event(log, events.FAILED, step="wake_word", error=str(state["error"]))
                time.sleep(3)                    # do not restart in a fast loop
                continue

            log_event(log, events.WAKE_WORD_DETECTED, score=round(state["score"], 2))
            result = handle_voice_command()      # record -> STT -> LLM -> check -> execute
            print(result)
            # the loop starts the listener again

    except KeyboardInterrupt:
        listener.stop()
        print("LINUXA stopped.")


if __name__ == "__main__":
    main()

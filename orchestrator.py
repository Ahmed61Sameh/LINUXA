
from TTS import speak
from mylogging import get_logger, log_event
import events
from stt_config import CONFIDENCE_THRESHOLD
from sound_recording import recorder
from stt import speech_to_text
from llm_adapter import llm_real as llm
from security_validator import Decision, validate_command, approved_command
from os_executor import execute
from stubs import ask_confirmation_stub as ask_confirmation
from project_linuxa import generate_response


log = get_logger("orchestrator")
WAIT_FOR_SPEECH_SECONDS = 8


def record():
    if not recorder.start_recording():
        return None

    if not recorder.stop_event.wait(timeout=WAIT_FOR_SPEECH_SECONDS):
        if not recorder.speech_detected:
            recorder.stop_recording()

    recorder.stop_event.wait()

    if recorder.stop_thread is not None:
        recorder.stop_thread.join()

    return recorder.audio_path if recorder.last_success else None


def run_module6(cmd):
    result = execute(dict(cmd))

    if result.get("status") == "success":
        return {"ok": True, "data": result.get("message", "")}

    return {
        "ok": False,
        "error": {
            "code": "EXEC_FAILED",
            "message": result.get("error", "unknown error")
        }
    }


SUPPORTED_ACTIONS = {
    "open", "close", "search", "lock", "lock_screen", "restart", "reboot",
    "mute", "shutdown", "set", "create", "delete", "remove", "rename",
    "list", "show", "enable", "disable", "run_command",
}


def is_supported(cmd):
    return str(cmd.get("action") or "").lower() in SUPPORTED_ACTIONS


def confirmation_message(cmd):
    action = str(cmd.get("action") or "").lower()
    target = str(cmd.get("target") or "").lower()
    name = cmd.get("name")

    if action in ("delete", "remove"):
        return "Move " + (target or "item") + " '" + str(name) + "' to the trash?"

    if action == "rename":
        return "Rename '" + str(name) + "' to '" + str(cmd.get("new_name") or cmd.get("path")) + "'?"

    if action == "shutdown":
        return "Shut down the computer?"

    if action in ("restart", "reboot") and target == "system":
        return "Restart the computer?"

    if action in ("restart", "reboot") and target == "app":
        return "Restart the app '" + str(name) + "'?"

    if action in ("lock", "lock_screen"):
        return "Lock the screen?"

    return "Do you want to run this command (" + action + ")?"


def handle_command(cmd, text=None):
    if not is_supported(cmd):
        log_event(log, events.UNSUPPORTED, text=text, command=cmd)
        return {
            "ok": False,
            "error": {
                "code": "ACTION_NOT_FOUND",
                "message": "unsupported action: " + str(cmd.get("action"))
            }
        }

    validation = validate_command(cmd)

    if validation.decision == Decision.CONFIRM:
        log_event(log, events.CONFIRMATION_REQUESTED, command=cmd)

        confirmed = ask_confirmation(confirmation_message(cmd))
        validation = approved_command(validation, confirmed)

        if validation.decision != Decision.APPROVED:
            log_event(log, events.CANCELLED, command=cmd)
            return {
                "ok": False,
                "error": {
                    "code": "CANCELLED_BY_USER",
                    "message": "cancelled"
                }
            }

        log_event(log, events.CONFIRMED, command=cmd)

    else:
        log_event(log, events.VALIDATED, command=cmd)

    result = run_module6(cmd)

    if result["ok"]:
        log_event(log, events.EXECUTED, command=cmd, result=result["data"])
    else:
        log_event(
            log,
            events.FAILED,
            step="exec",
            command=cmd,
            error=result["error"]["message"]
        )

    try:
        response = generate_response(text or "", cmd, result)
        speak(response)

    except Exception as e:
        print(f"AI Response Error: {e}")
        speak(
            str(result["data"]) if result["ok"]
            else str(result["error"]["message"])
        )

    return result


def handle_voice_command():
    audio = record()

    if audio is None:
        log_event(log, events.FAILED, step="record")
        return {
            "ok": False,
            "error": {
                "code": "RECORDING_FAILED",
                "message": "no speech was recorded"
            }
        }

    log_event(log, events.RECORDING_DONE, file=str(audio))

    stt_result = speech_to_text(audio)

    # No speech detected
    if stt_result["error"] == "NO_SPEECH":
        print("No speech detected.")
        return {
            "ok": False,
            "error": {
                "code": "NO_SPEECH",
                "message": "No speech detected"
            }
        }

    # Low confidence: ask user for confirmation
    if stt_result["error"] == "LOW_CONFIDENCE":
        print(f'\nI heard: "{stt_result["text"]}"')

        answer = input(
            "\nIs this what you said? (y/n): "
        ).strip().lower()

        if answer not in ("y", "yes"):
            print("Command cancelled.")
            return {
                "ok": False,
                "error": {
                    "code": "CANCELLED_BY_USER",
                    "message": "Speech was not confirmed"
                }
            }

        print("Speech confirmed. Continuing...")
        stt_result["ok"] = True

    # Handle other STT errors
    elif not stt_result["ok"]:
        print("STT Error:", stt_result["detail"])
        return {
            "ok": False,
            "error": {
                "code": "STT_FAILED",
                "message": stt_result["detail"]
            }
        }

    # Continue with accepted text
    text = stt_result["text"]

    log_event(
        log,
        events.TRANSCRIBED,
        text=text,
        language=stt_result["language"],
        confidence=stt_result["confidence"]
    )

    commands = llm(text)

    if commands is None:
        log_event(log, events.FAILED, step="llm", text=text)
        return {
            "ok": False,
            "error": {
                "code": "LLM_FAILED",
                "message": "could not understand the command"
            }
        }

    if not commands:
        log_event(log, events.UNSUPPORTED, text=text)
        return {
            "ok": False,
            "close_session": True,
            "error": {
                "code": "ACTION_NOT_FOUND",
                "message": "this command is not supported"
            }
        }

    log_event(log, events.LLM_OUTPUT, commands=commands)

    return [
        handle_command(c, text)
        for c in commands
    ]


if __name__ == "__main__":
    print(handle_voice_command())

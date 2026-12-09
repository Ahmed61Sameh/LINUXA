# LINUXA - spoken confirmation: LINUXA asks out loud, you answer yes/no out loud.
# Works on its own (terminal mode) and is also used by main_gui.py.
#
# Terminal mode (main.py): in orchestrator.py replace the line
#     from stubs import ask_confirmation_stub as ask_confirmation
# with
#     from voice_confirm import ask_confirmation_voice as ask_confirmation
import re
import time

import sound_recording
from TTS import speak
from sound_recording import recorder
from stt import speech_to_text

WAIT_FOR_SPEECH_SECONDS = 8
RETRIES = 1          # unclear answer -> ask once more, then treat as "no"
SHORT_ANSWER_MIN_SECONDS = 0.2   # the recorder drops anything under 0.5s; "la"/"aa" are shorter than that
STRICT_LOW_CONFIDENCE_YES = False  # True = a low-confidence "yes" is not trusted (re-asks instead)
DEBUG = True         # prints what the STT heard during confirmation

_YES = ["yes", "yeah", "yep", "yup", "sure", "ok", "okay", "confirm", "do it", "go ahead",
        "proceed", "ايوه", "ايوة", "اه", "ماشي", "تمام", "اوكي", "نفذ", "كمل", "موافق",
        "اكيد", "طبعا", "ايوا"]
_NO = ["no", "nope", "nah", "cancel", "stop", "abort", "don't", "dont", "do not",
       "لا", "لأ", "لاء", "بلاش", "الغي", "الغاء", "وقف", "متنفذش", "ماتنفذش",
       "مش موافق", "كنسل", "سيبك"]

_DIAC = re.compile(r"[\u064B-\u0652\u0640]")
_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})


def _norm(text):
    t = _DIAC.sub("", str(text).lower()).translate(_MAP)
    t = re.sub(r"[^\w\s']", " ", t)
    return " ".join(t.split())


_YES_N = [_norm(p) for p in _YES]
_NO_N = [_norm(p) for p in _NO]


def parse_yes_no(text):
    """True = yes, False = no, None = unclear. 'No' wins if both appear (safer)."""
    t = f" {_norm(text)} "
    if any(f" {p} " in t for p in _NO_N):
        return False
    if any(f" {p} " in t for p in _YES_N):
        return True
    return None


# ---- phrases used by main_gui.py ----
_END = ["انهي السيشن", "انهاء السيشن", "خلص السيشن", "اقفل السيشن", "قفل السيشن",
        "انهي الجلسه", "انهاء الجلسه", "خلص الجلسه", "اقفل الجلسه", "قفل الجلسه",
        "اقفل خلاص", "خلاص", "كفايه", "كفايه كده", "مع السلامه",
        "end session", "close session", "stop session", "end the session",
        "that's all", "thats all", "goodbye", "bye", "we are done", "i am done"]
# harmless read-only questions: never ask "is this what you said?" for these
_SAFE = ["الساعه كام", "كام الساعه", "الساعه كم", "كم الساعه", "الوقت كام", "الوقت الان",
         "التاريخ", "النهارده كام",
         "what time", "what's the time", "whats the time", "time is it", "current time",
         "what date", "today's date", "what day is it"]
_END_N = [_norm(p) for p in _END]
_SAFE_N = [_norm(p) for p in _SAFE]


def _matches(text, phrases, max_words=6):
    n = _norm(text)
    if not n or len(n.split()) > max_words:
        return False
    padded = f" {n} "
    return any(f" {p} " in padded for p in phrases)


def is_end_session(text):
    return _matches(text, _END_N)


_RISKY = {_norm(w) for w in [
    "delete", "remove", "rename", "shutdown", "restart", "reboot", "lock", "create", "open",
    "close", "run", "sudo", "kill", "احذف", "امسح", "شيل", "اقفل", "افتح", "اطفي", "اعمل",
    "غير", "سمي"]}


def is_safe_to_skip_confirm(text):
    if set(_norm(text).split()) & _RISKY:     # an action word in the sentence -> keep the check
        return False
    return _matches(text, _SAFE_N)


def _record():
    old_min = sound_recording.MIN_RECORDING_DURATION
    sound_recording.MIN_RECORDING_DURATION = SHORT_ANSWER_MIN_SECONDS
    try:
        if not recorder.start_recording():
            return None
        if not recorder.stop_event.wait(timeout=WAIT_FOR_SPEECH_SECONDS):
            if not recorder.speech_detected:
                recorder.stop_recording()
        recorder.stop_event.wait()
        if recorder.stop_thread is not None:
            recorder.stop_thread.join()
        return recorder.audio_path if recorder.last_success else None
    finally:
        sound_recording.MIN_RECORDING_DURATION = old_min


def listen_yes_no():
    """Records one answer. True / False / None (nothing heard or unclear)."""
    audio = _record()
    if DEBUG:
        print("[confirm] recorded:", audio)
    if audio is None:
        return None
    r = speech_to_text(audio)
    if DEBUG:
        print("[confirm] stt:", r)
    if not isinstance(r, dict):
        return None
    text = r.get("text") or ""
    low_conf = r.get("error") == "LOW_CONFIDENCE"
    if not (r.get("ok") or low_conf):
        return None
    answer = parse_yes_no(text)
    # short one-word answers often come back low-confidence; a "no" is always safe to accept
    if low_conf and answer is True and STRICT_LOW_CONFIDENCE_YES:
        return None
    return answer


def ask_confirmation_voice(message):
    speak(message + " Say yes or no.")
    time.sleep(0.3)                      # let the speaker finish before the mic opens
    for attempt in range(RETRIES + 1):
        answer = listen_yes_no()
        if answer is not None:
            return answer
        if attempt < RETRIES:
            speak("Sorry, I didn't get that. Please say yes or no.")
            time.sleep(0.3)
    return False


if __name__ == "__main__":
    for s in ["yes", "No!", "ايوه نفذ", "لأ بلاش", "yes no", "maybe", "اه"]:
        print(repr(s), "->", parse_yes_no(s))
    for s in ["انهي السيشن", "اقفل خلاص", "اقفل كروم", "الساعة كام", "What time is it?"]:
        print(repr(s), "end:", is_end_session(s), "safe:", is_safe_to_skip_confirm(s))

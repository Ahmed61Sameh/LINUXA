import os
import re
import threading
import time

# Keep relative paths working when launched from Ubuntu startup.
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

from TTS import speak
from cl_html import Linuxa
from wake_word import WakeWordListener
from sound_recording import recorder
from stt import speech_to_text
from project_linuxa import generate_response
from security_validator import Decision, validate_command, approved_command
import orchestrator as orch
from mylogging import get_logger, log_event
import events


log = get_logger("main_gui")

RESULT_DISPLAY_SECONDS = 10
WAKE_RETRY_SECONDS = 3
IDLE_TIMEOUT_SECONDS = 8      # no speech after recording starts -> close session
RESULT_PAUSE_SECONDS = 1.5    # how long the success screen stays before listening again

_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def _normalize(text):
    text = (text or "").lower().translate(_AR_MAP)
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


END_SESSION_PHRASES = [
    _normalize(p) for p in (
        "اقفل السيشن", "اقفل الجلسة", "انهي السيشن", "انهي الجلسة",
        "اقفل المحادثة", "خلصنا", "كفاية كده", "وقف الاستماع",
        "close session", "end session", "stop listening",        "اقفلي السيشن", "اقفلي الجلسة", "اقفلي المحادثة", "وقفي الاستماع",
        "انهي الجلسة دي", "اقفل الجلسة دي", "اقفلي الجلسة دي","مع السلامة"
    )
]
YES_WORDS = {_normalize(w) for w in (
    "أيوه", "أيوة", "ايوا", "اه", "آه", "نعم", "موافق", "صح", "yes", "yeah",
)}
NO_WORDS = {_normalize(w) for w in (
    "لأ", "لا", "مش", "غلط", "no", "nope",
)}


class LinuxaController:
    def __init__(self):
        self.app = Linuxa(hidden=True)
        self.listener = WakeWordListener(
            on_detected=self._on_wake_word,
            on_error=self._on_wake_error,
        )

        self.lock = threading.RLock()
        self.session_active = False
        self.shutting_down = False

        self.pending = None
        self.current_text = ""
        self.commands = []
        self.command_index = 0
        self.results = []

        self.mode = "command"  # "command" | "confirm_speech" | "confirm_command"
        self.recording = False
        self.ignore_recording = False
        self.idle_timer = None
        self.idle_expired = False

        self.app.on_start = self.on_start
        self.app.on_stop = self.on_stop
        self.app.on_confirm = self.on_confirm
        self.app.on_cancel = self.on_cancel

        # The recorder calls this only after its microphone stream is closed.
        recorder.on_finished = self._on_recording_finished

    # --------------------------------------------------
    # Wake word
    # --------------------------------------------------

    def start(self):
        log.info("LINUXA GUI started; waiting for LINKSA.")
        self.app.mainloop(on_ready=self._start_wake_listener)

    def _start_wake_listener(self):
        with self.lock:
            if self.shutting_down or self.session_active:
                return
            if self.listener.running:
                return

            try:
                self.listener.start()
                log.info("Wake-word listener started.")
            except Exception as exc:
                log.exception("Could not start wake-word listener: %s", exc)
                self._retry_wake_listener()

    def _retry_wake_listener(self):
        def retry():
            time.sleep(WAKE_RETRY_SECONDS)
            self._start_wake_listener()

        threading.Thread(target=retry, daemon=True).start()

    def _on_wake_word(self, score):
        with self.lock:
            if self.shutting_down or self.session_active:
                return
            self.session_active = True

        log_event(log, events.WAKE_WORD_DETECTED, score=round(score, 2))
        log.info("LINKSA detected.")

        threading.Thread(
            target=self._start_wake_session,
            daemon=True,
        ).start()

    def _on_wake_error(self, error):
        log_event(
            log,
            events.FAILED,
            step="wake_word",
            error=str(error),
        )
        log.error("Wake-word listener error: %s", error)
        self._retry_wake_listener()

    def _start_wake_session(self):
        try:
            self.app.show()
            speak("أنا سامعاك، اتفضل.")
            self.app.start_listening()
            self._start_recording()
        except Exception as exc:
            log.exception("Could not start voice session: %s", exc)
            self._show_error("", "حصلت مشكلة وأنا ببدأ أسمعك.")
            self._finish_session_later()

    # --------------------------------------------------
    # GUI recording controls
    # --------------------------------------------------

    def on_start(self):
        with self.lock:
            if self.shutting_down:
                return
            self.session_active = True

        self._start_recording()

    def _start_recording(self, mode="command", show_listening=True):
        self.mode = mode
        self.idle_expired = False
        self.ignore_recording = False

        if show_listening:
            self.app.start_listening()

        self.recording = True
        if not recorder.start_recording():
            self.recording = False
            self._show_error(
                self.current_text,
                "مش قادر أفتح المايك دلوقتي. جرّب تاني.",
            )
            self._finish_session_later()
            return

        self._arm_idle_timer()

    def on_stop(self):
        recorder.stop_recording()

    def _on_recording_finished(self, recording_result):
        # This callback runs after finalize_recording closes the input stream.
        self._cancel_idle_timer()
        self.recording = False

        if self.ignore_recording:
            self.ignore_recording = False
            return

        # During confirmation keep the confirmation screen visible.
        if self.mode == "command":
            self.app.stop_listening()

        if not recording_result.get("success"):
            if self.idle_expired:
                threading.Thread(target=self._handle_silence, daemon=True).start()
                return

            error = recording_result.get("error") or "التسجيل ما اكتملش."
            self._show_error(self.current_text, error)
            self._finish_session_later()
            return

        audio_path = recording_result.get("audio_path")
        threading.Thread(
            target=self._process_audio,
            args=(audio_path,),
            daemon=True,
        ).start()

    # --------------------------------------------------
    # Speech-to-text and low-confidence confirmation
    # --------------------------------------------------

    def _process_audio(self, audio_path):
        try:
            log_event(log, events.RECORDING_DONE, file=str(audio_path))
            stt_result = speech_to_text(audio_path)
            log.info("STT RESULT: %s", stt_result)
            if self.mode != "command":
                self._handle_confirmation_answer(stt_result)
                return

            if stt_result.get("error") == "NO_SPEECH":
                self._handle_silence()
                return

            if stt_result.get("error") == "LOW_CONFIDENCE":
                text = stt_result.get("text", "").strip()
                self.current_text = text
                self.pending = {
                    "type": "speech",
                    "text": text,
                }

                self.app.show_backend_result({
                    "success": False,
                    "needs_confirmation": True,
                    "transcription": text,
                    "command": "",
                    "status": "محتاج أتأكد من الكلام",
                    "message": (
                        f"أنا سمعتك بتقول: «{text}». "
                        "هل ده اللي قصدك عليه؟"
                    ),
                    "error": None,
                })

                pending = self.pending
                speak(
                    f"أنا سمعتك بتقول: {text}. "
                    "هل ده اللي قصدك عليه؟ قول أيوه أو لأ."
                )
                if self.pending is not pending:
                    return
                self._start_recording("confirm_speech", show_listening=False)
                return

            if not stt_result.get("ok"):
                log.warning("STT failed: %s", stt_result.get("detail"))
                self._speak_and_resume("حصل خطأ أثناء تحويل الصوت لنص.")
                return

            self._accept_transcription(stt_result)

        except Exception as exc:
            log.exception("Speech processing failed: %s", exc)
            self._speak_and_resume("حصل خطأ أثناء فهم كلامك.")

    def _accept_transcription(self, stt_result):
        self.current_text = stt_result.get("text", "").strip()

        log_event(
            log,
            events.TRANSCRIBED,
            text=self.current_text,
            language=stt_result.get("language"),
            confidence=stt_result.get("confidence"),
        )

        if self._is_end_session(self.current_text):
            self._say_goodbye()
            return

        self._process_text(self.current_text)

    # --------------------------------------------------
    # LLM and command validation
    # --------------------------------------------------

    def _process_text(self, text):
        self.app.show_processing()

        try:
            commands = orch.llm(text)
            log.info("LLM COMMANDS: %s", commands)

            if commands is None:
                self._speak_and_resume("مقدرتش أفهم الأمر. ممكن تقوله بطريقة تانية؟")
                return

            if hasattr(commands, "commands"):
                commands = commands.commands

            normalized = []
            for command in commands:
                if hasattr(command, "model_dump"):
                    command = command.model_dump()
                normalized.append(dict(command))

            if not normalized:
                self._speak_and_resume("للأسف، الأمر ده مش مدعوم حاليًا.")
                return

            log_event(log, events.LLM_OUTPUT, commands=normalized)

            self.commands = normalized
            self.command_index = 0
            self.results = []
            self._process_next_command()

        except Exception as exc:
            log.exception("Command understanding failed: %s", exc)
            self._speak_and_resume("حصلت مشكلة وأنا بفهم الأمر.")

    def _process_next_command(self):
        if self.command_index >= len(self.commands):
            self._finish_commands()
            return

        command = self.commands[self.command_index]

        if not orch.is_supported(command):
            result = {
                "ok": False,
                "error": {
                    "code": "ACTION_NOT_FOUND",
                    "message": "الأمر ده مش مدعوم حاليًا.",
                },
            }
            self.results.append((command, result, ""))
            self._speak_failure("الأمر ده مش مدعوم حاليًا.")
            self.command_index += 1
            self._process_next_command()
            return

        validation = validate_command(command)

        if validation.decision == Decision.CONFIRM:
            self.pending = {
                "type": "command",
                "command": command,
            }

            log_event(log, events.CONFIRMATION_REQUESTED, command=command)

            self.app.show_backend_result({
                "success": False,
                "needs_confirmation": True,
                "transcription": self.current_text,
                "command": self._command_label(command),
                "status": "محتاج موافقتك",
                "message": self._arabic_confirmation_message(command),
                "error": None,
            })

            pending = self.pending
            speak(
                self._arabic_confirmation_message(command)
                + " قول أيوه أو لأ."
            )
            if self.pending is not pending:
                return
            self._start_recording("confirm_command", show_listening=False)
            return

        self._execute_current_command(command)

    def _execute_current_command(self, command):
        try:
            result = orch.run_module6(command)
            log.info("EXECUTION RESULT: %s", result)
            if result.get("ok"):
                log_event(
                    log,
                    events.EXECUTED,
                    command=command,
                    result=result.get("data"),
                )
            else:
                error_message = result.get("error", {}).get("message", "حصل خطأ أثناء التنفيذ.")
                log_event(
                    log,
                    events.FAILED,
                    step="exec",
                    command=command,
                    error=error_message,
                )

            try:
                response = generate_response(self.current_text, command, result)
                speak(response)
            except Exception as exc:
                log.exception("AI response generation failed: %s", exc)
                response = (
                    str(result.get("data", "تم تنفيذ الأمر."))
                    if result.get("ok")
                    else "للأسف، الأمر ما اتنفذش."
                )
                speak(response)

            self.results.append((command, result, response))

        except Exception as exc:
            log.exception("Command execution failed: %s", exc)
            result = {
                "ok": False,
                "error": {
                    "code": "EXEC_FAILED",
                    "message": "حصل خطأ أثناء تنفيذ الأمر.",
                },
            }
            self.results.append((command, result, ""))
            self._speak_failure("حصل خطأ أثناء تنفيذ الأمر.")

        self.command_index += 1
        self._process_next_command()

    # --------------------------------------------------
    # Arabic confirmation buttons
    # --------------------------------------------------

    def on_confirm(self):
        pending = self.pending
        if not pending:
            return

        self.pending = None
        self._interrupt_recording()

        if pending["type"] == "speech":
            text = pending["text"]
            threading.Thread(
                target=self._process_text,
                args=(text,),
                daemon=True,
            ).start()
            return

        if pending["type"] == "command":
            command = pending["command"]
            validation = validate_command(command)
            approved = approved_command(validation, True)

            if approved.decision != Decision.APPROVED:
                threading.Thread(
                    target=self._speak_and_resume,
                    args=("ما قدرتش أعتمد الموافقة على الأمر.",),
                    daemon=True,
                ).start()
                return

            log_event(log, events.CONFIRMED, command=command)
            threading.Thread(
                target=self._execute_current_command,
                args=(command,),
                daemon=True,
            ).start()

    def on_cancel(self):
        pending = self.pending
        self.pending = None
        self._interrupt_recording()

        if pending and pending.get("type") == "command":
            log_event(
                log,
                events.CANCELLED,
                command=pending.get("command"),
            )

        self.app.show_backend_result({
            "success": False,
            "needs_confirmation": False,
            "transcription": self.current_text,
            "command": "",
            "status": "تم الإلغاء",
            "message": "حاضر، فهمت. ألغيت الأمر.",
            "error": None,
        })

        speak("حاضر، فهمت. ألغيت الأمر.")
        self._resume_listening()

    @staticmethod
    def _arabic_confirmation_message(command):
        action = str(command.get("action") or "").lower()
        target = str(command.get("target") or "").lower()
        name = command.get("name") or ""

        if action in ("delete", "remove"):
            return f"هل أنت متأكد إنك عايز تحذف {name}؟"
        if action == "rename":
            new_name = command.get("new_name") or ""
            return f"هل أنت متأكد إنك عايز تغيّر اسم {name} إلى {new_name}؟"
        if action == "shutdown":
            return "هل أنت متأكد إنك عايز تقفل الجهاز؟"
        if action in ("restart", "reboot") and target == "system":
            return "هل أنت متأكد إنك عايز تعمل إعادة تشغيل للجهاز؟"
        if action in ("lock", "lock_screen"):
            return "هل أنت متأكد إنك عايز تقفل الشاشة؟"

        return "هل أنت متأكد إنك عايز أنفّذ الأمر ده؟"

    @staticmethod
    def _command_label(command):
        action = str(command.get("action") or "")
        target = str(command.get("target") or "")
        name = str(command.get("name") or "")
        return " ".join(part for part in (action, target, name) if part)

    # --------------------------------------------------
    # Results and returning to wake-word mode
    # --------------------------------------------------

    def _finish_commands(self):
        if not self.results:
            self._resume_listening()
            return

        all_success = all(result.get("ok") for _, result, _ in self.results)
        command_labels = [
            self._command_label(command)
            for command, _, _ in self.results
        ]
        responses = [
            response
            for _, _, response in self.results
            if response
        ]

        error_messages = [
            result.get("error", {}).get("message", "")
            for _, result, _ in self.results
            if not result.get("ok")
        ]

        if not all_success:
            # Failure was already spoken; no error screen.
            self._resume_listening()
            return

        self.app.show_backend_result({
            "success": all_success,
            "needs_confirmation": False,
            "transcription": self.current_text,
            "command": "، ".join(command_labels),
            "status": "تم التنفيذ بنجاح" if all_success else "فيه أمر ما اتنفذش",
            "message": " ".join(responses) if responses else (
                "تم تنفيذ الأمر." if all_success else "، ".join(error_messages)
            ),
            "error": None if all_success else "، ".join(error_messages),
        })

        time.sleep(RESULT_PAUSE_SECONDS)
        self._resume_listening()

    # --------------------------------------------------
    # Continuous session, idle timeout, voice answers
    # --------------------------------------------------

    def _speak_failure(self, reason):
        try:
            speak(f"للأسف، الأمر ما اتنفذش. {reason}")
        except Exception as exc:
            log.exception("Could not speak failure message: %s", exc)

    def _speak_and_resume(self, message):
        try:
            speak(message)
        except Exception as exc:
            log.exception("Could not speak message: %s", exc)
        self._resume_listening()

    def _resume_listening(self):
        with self.lock:
            if self.shutting_down or not self.session_active:
                return
            self.pending = None
            self.current_text = ""
            self.commands = []
            self.command_index = 0
            self.results = []

        self._start_recording("command")

    def _arm_idle_timer(self):
        self._cancel_idle_timer()
        timer = threading.Timer(IDLE_TIMEOUT_SECONDS, self._on_idle_timeout)
        timer.daemon = True
        self.idle_timer = timer
        timer.start()

    def _cancel_idle_timer(self):
        timer = self.idle_timer
        self.idle_timer = None
        if timer:
            timer.cancel()

    def _on_idle_timeout(self):
        with self.lock:
            if self.shutting_down or not self.session_active or not self.recording:
                return
            self.idle_expired = True
        recorder.stop_recording()

    def _interrupt_recording(self):
        # Used when a GUI button answers while a voice answer is being recorded.
        self._cancel_idle_timer()
        self.mode = "command"
        if self.recording:
            self.ignore_recording = True
            recorder.stop_recording()

    def _handle_silence(self):
        if self.mode != "command":
            # Confirmation got no answer: never execute without a clear yes.
            pending = self.pending
            self.pending = None
            self.mode = "command"
            if pending and pending.get("type") == "command":
                log_event(log, events.CANCELLED, command=pending.get("command"))
            self._speak_and_resume("ما سمعتش إجابة، ألغيت الأمر.")
            return

        self._idle_close()

    def _idle_close(self):
        try:
            speak("مفيش أمر اتقال، هقفل الجلسة.")
        except Exception as exc:
            log.exception("Could not speak idle message: %s", exc)
        self._end_session()

    def _say_goodbye(self):
        try:
            speak("حاضر، هنهي الجلسة. لو احتجتيني ناديني LINKSA.")
        except Exception as exc:
            log.exception("Could not speak goodbye: %s", exc)
        self._end_session()

    def _end_session(self):
        self._cancel_idle_timer()
        with self.lock:
            if self.shutting_down:
                return
            self.session_active = False
            self.pending = None
            self.current_text = ""
            self.commands = []
            self.command_index = 0
            self.results = []
            self.mode = "command"

        self.app.hide()
        self._start_wake_listener()

    @staticmethod
    def _is_end_session(text):
        normalized = _normalize(text)
        return any(phrase in normalized for phrase in END_SESSION_PHRASES)

    @staticmethod
    def _classify_answer(text):
        words = set(_normalize(text).split())
        if words & NO_WORDS:
            return False
        if words & YES_WORDS:
            return True
        return None

    def _handle_confirmation_answer(self, stt_result):
        mode = self.mode
        text = (stt_result.get("text") or "").strip()

        if stt_result.get("error") == "NO_SPEECH" or not text:
            self._handle_silence()
            return

        answer = self._classify_answer(text)
        log.info("Confirmation answer heard: %r -> %s", text, answer)

        if answer is True:
            self.mode = "command"
            self.on_confirm()
        elif answer is False:
            self.mode = "command"
            self.on_cancel()
        else:
            speak("ممكن تقول أيوه للموافقة أو لأ للإلغاء؟")
            if self.pending is None:
                return
            self._start_recording(mode, show_listening=False)

    def _show_error(self, transcription, message):
        self.app.show_backend_result({
            "success": False,
            "needs_confirmation": False,
            "transcription": transcription,
            "command": "",
            "status": "حصلت مشكلة",
            "message": message,
            "error": message,
        })

    def _finish_session_later(self):
        def finish():
            time.sleep(RESULT_DISPLAY_SECONDS)
            with self.lock:
                if self.shutting_down:
                    return
                self.session_active = False
                self.pending = None
                self.current_text = ""
                self.commands = []
                self.command_index = 0
                self.results = []

            self.app.hide()
            self._start_wake_listener()

        threading.Thread(target=finish, daemon=True).start()


if __name__ == "__main__":
    controller = LinuxaController()
    try:
        controller.start()
    except KeyboardInterrupt:
        controller.shutting_down = True
        controller.listener.stop()
        recorder.stop_recording()
        log.info("LINUXA GUI stopped.")

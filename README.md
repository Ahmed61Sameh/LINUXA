# LINUXA

A voice assistant for Ubuntu. Say the wake word, speak a command in Egyptian Arabic or English, and LINUXA runs it on your machine and answers out loud.

![LINUXA demo](docs/demo.gif)

LINUXA listens for the wake word "Linksa" in the background, records the command that follows, transcribes it with Whisper, turns it into a structured command with Gemini, checks whether that command is safe to run, executes it on the desktop, and speaks the result back in Egyptian Arabic.

## Features

- **Wake word detection** - an SVM classifier over mel-spectrogram features runs on the live microphone, so no key press is needed.
- **Arabic and English speech recognition** - faster-whisper (`small`, int8 on CPU) transcribes in both languages and keeps the more confident result.
- **Natural command understanding** - Gemini turns free speech into a structured command (`action`, `target`, `name`, `url`, `value`, ...), and one sentence can produce several commands.
- **Desktop actions** - open and close apps, open websites, Google search, create, rename, list and delete files and folders (deletes go to the trash).
- **System control** - volume, mute, brightness, lock screen, restart, shutdown, Wi-Fi, Bluetooth, airplane mode.
- **System information** - time, date, CPU, RAM, disk, running processes, battery, weather.
- **Safety checks** - destructive actions ask for confirmation first (terminal prompt, spoken yes/no, or the GUI confirmation screen), and `run_command` only accepts a short list of read-only commands (`date`, `df`, `free`, `uptime`, `whoami`, `acpi`).
- **Spoken replies** - edge-tts with the Egyptian Arabic voice `ar-EG-SalmaNeural`, played with `ffplay`.
- **Two front ends** - a terminal loop (`main.py`) and a graphical interface (`main_gui.py` with `index.html`).

## How it works

```
microphone
   |
   v
wake_word.py        SVM classifier scores 3.5 s windows, fires above 65%
   |
   v
sound_recording.py  records the command, webrtcvad finds start/end of speech
   |
   v
stt.py              faster-whisper, Arabic + English, best confidence wins
   |
   v
project_linuxa.py   Gemini extracts a JSON command list (Pydantic schema)
   |
   v
security_validator.py  ALLOW, or CONFIRM for destructive actions
   |
   v
os_executor.py      runs the action on the desktop
   |
   v
project_linuxa.py   Gemini writes a short spoken reply
   |
   v
TTS.py              edge-tts synthesises the reply, ffplay plays it
```

Every step writes a JSON line to `linuxa.log`, so a session can be replayed from the log.

## Requirements

A Linux desktop, tested on Ubuntu. These system tools are used:

| Tool | Used for |
| --- | --- |
| `xdg-open`, `.desktop` files | opening apps, folders, files and URLs |
| `gio trash` | deleting files and folders |
| `pactl` | volume and mute |
| `brightnessctl` | screen brightness |
| `loginctl`, `systemctl` | lock, restart, shutdown |
| `nmcli`, `rfkill`, `bluetoothctl` | Wi-Fi, Bluetooth, airplane mode |
| `acpi` | battery status |
| `curl` | weather from `wttr.in` |
| `ffplay` (ffmpeg) | playing the spoken reply |

On Ubuntu the tools above come from these packages:

```bash
sudo apt install ffmpeg xdg-utils pulseaudio-utils brightnessctl network-manager rfkill bluez acpi curl
```

Python 3.10 or newer (developed on Python 3.14). The Python packages are in `requirements.txt`:

```bash
pip install -r requirements.txt
```

You also need a Google AI Studio API key for Gemini, and a microphone.

## Install

```bash
git clone https://github.com/Ahmed61Sameh/LINUXA.git
cd LINUXA
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```bash
GOOGLE_API_KEY=your_google_ai_studio_key
```

Two actions call `sudo -n` so they never wait for a password prompt. If you want them to work, allow them without a password:

```
# sudo visudo -f /etc/sudoers.d/linuxa
%sudo ALL=(ALL) NOPASSWD: /usr/bin/brightnessctl, /usr/sbin/rfkill
```

Everything else runs as your user.

## Run

Terminal mode:

```bash
python main.py
```

Graphical mode:

```bash
python main_gui.py
```

The first run downloads the Whisper `small` model (a few hundred megabytes), so give it a minute before the wake word answers.

Say **Linksa**, wait for the activation line, then speak your command. A session stays open for 60 seconds after the last successful command, then LINUXA goes back to waiting for the wake word. In terminal mode the prompt `Is this what you said? (y/n)` appears when speech recognition is not confident.

## Usage examples

| You say | What LINUXA does |
| --- | --- |
| `لينكسا ... افتح فايرفوكس` | opens Firefox |
| `افتح يوتيوب` | opens youtube.com in the browser |
| `دوري على أفضل لابتوب للبرمجة` | Google search for the topic |
| `الساعة كام` | reads the current time aloud |
| `البطارية كام` | reads the battery state |
| `حط الصوت على خمسين` | sets the volume to 50% |
| `قفل الشاشة` | asks for confirmation, then locks the screen |
| `اعمل فولدر اسمه reports على الديسكتوب` | creates `~/Desktop/reports` |
| `امسح الملف report.txt` | asks for confirmation, then moves it to the trash |

Commands can mix Arabic and English, and one sentence can ask for several things ("افتح كروم وادورلي على Python tutorials").

## Project structure

| File | Role |
| --- | --- |
| `main.py` | entry point, terminal mode: wake word, session loop, error handling |
| `main_gui.py` | entry point, graphical mode: controller that connects the interface to the same pipeline |
| `wake_word.py` | records the microphone, segments speech, extracts mel features, runs the SVM wake-word classifier |
| `linksa_svm_v30.joblib` | the trained wake-word classifier used by `wake_word.py` |
| `sound_recording.py` | records the command audio, webrtcvad voice activity detection, saves the clip |
| `stt.py` | faster-whisper transcription, confidence scoring, hallucination filtering |
| `stt_config.py` | STT settings: model size, language mode, confidence threshold, Arabic/English app-name synonyms, known Whisper hallucinations |
| `project_linuxa.py` | Gemini prompt, command schema, command extraction, spoken reply generation |
| `llm_adapter.py` | adapts the extracted commands to the flat dict shape the executor expects |
| `security_validator.py` | decides ALLOW or CONFIRM for each command, and applies the user's answer |
| `os_executor.py` | all desktop actions: apps, files, folders, volume, brightness, network, system info |
| `orchestrator.py` | the pipeline for one voice command: record, transcribe, understand, validate, execute, reply |
| `TTS.py` | text to speech with edge-tts and `ffplay` |
| `voice_confirm.py` | spoken yes/no confirmation, with Arabic and English answers |
| `stubs.py` | terminal fallback used for confirmation |
| `cl.py` | standalone Tkinter mock of the interface, kept for design work |
| `cl_html.py` | PyWebView host that connects `index.html` to `main_gui.py` |
| `index.html` | the interface page: mic button, listening, confirmation and result screens |
| `mylogging.py` | JSON-lines logging to `linuxa.log` |
| `events.py` | event names used in the log |
| `requirements.txt` | Python packages needed by the project |

## Configuration

- `stt_config.py` - `MODEL_SIZE`, `DEVICE`, `COMPUTE_TYPE`, `LANGUAGE_MODE` (`auto`, `ar`, `en`, `best_of_two`), `CONFIDENCE_THRESHOLD`, `APP_SYNONYMS` (maps Arabic app names to the installed English names), `HALLUCINATIONS` (sentences Whisper invents on silence).
- `wake_word.py` - `THRESHOLD` (detection score, default 65) and `COOLDOWN_SECONDS`.
- `os_executor.py` - `SHOW_WINDOW` also opens results such as process lists in a text window.

## Data and logs

- `linuxa.log` - one JSON object per event: wake word score, transcription, extracted commands, validation decisions, execution results. Ignored by git.
- `recorded_commands/` - the recorded command clips, created at runtime. Ignored by git.
- `.env` - your API key. Ignored by git.

## Limitations

- Ubuntu and GNOME oriented: it relies on `.desktop` files, `nmcli`, `bluetoothctl`, `pactl` and `loginctl`.
- One user, one microphone; there is no speaker identification.
- Command understanding depends on Gemini, so it needs a network connection and can misread unusual phrasing. Low-confidence speech is re-checked with the user before anything runs.
- The wake word is a classifier trained on one voice, so other speakers may score lower.

## Contributors

LINUXA is a team project, built by:

- **[@Ahmed61Sameh](https://github.com/Ahmed61Sameh)** (Ahmed Sameh) - lead maintainer; integration, wiring the modules together and adding logging
- **[@ahmedkhaled21-ml](https://github.com/ahmedkhaled21-ml)** (Ahmed Khaled Ahmed) - voice recording and the wake word
- **[@yasminselimcom-creator](https://github.com/yasminselimcom-creator)** (Yasmin Monei'a) - speech to text
- **[@manolasayed0-ai](https://github.com/manolasayed0-ai)** (Manal) - the AI / LLM part
- **[@amoncraft2006-netizen](https://github.com/amoncraft2006-netizen)** (Reem Hussein) - security and validation
- **[@Ahmed2rizk-os](https://github.com/Ahmed2rizk-os)** (Ahmed Rizk) - OS execution
- **[@yasmin-e-h](https://github.com/yasmin-e-h)** (Yasmin Essam) - the graphical interface
- **[@Mkk456](https://github.com/Mkk456)** (Malak Kenawy) - text to speech

## License

MIT. See [LICENSE](LICENSE).

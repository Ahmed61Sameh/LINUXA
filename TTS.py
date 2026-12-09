import asyncio
import uuid
import subprocess

from pathlib import Path

import edge_tts

VOICE = "ar-EG-SalmaNeural"
# أو:
#VOICE = "ar-EG-ShakirNeural"


async def _synthesize(text: str, path: str):
    await edge_tts.Communicate(
        text=text,
        voice=VOICE,rate="+5%"
    ).save(path)


def text_to_speech(text: str) -> str:

    if not isinstance(text, str):
        raise ValueError("text must be a string")

    if not text.strip():
        raise ValueError("text must not be empty")

    filename = f"reply_{uuid.uuid4().hex}.mp3"

    try:
        asyncio.run(
            _synthesize(text, filename)
        )

    except Exception as e:
        raise RuntimeError(
            f"TTS failed: {e}"
        ) from e

    return filename


def speak(text: str):

    audio_file = text_to_speech(text)

    try:
        subprocess.run(
            [
                "ffplay",
                "-nodisp",
                "-autoexit",
                audio_file
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

    finally:
        path = Path(audio_file)

        if path.exists():
            path.unlink()


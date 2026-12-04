import os
import sys
import json
import math
import time

from faster_whisper import WhisperModel
import stt_config as cfg


# ============================================================
# Model Singleton
# ============================================================

_model = None


def get_model():
    global _model

    if _model is None:
        _model = WhisperModel(
            cfg.MODEL_SIZE,
            device=cfg.DEVICE,
            compute_type=cfg.COMPUTE_TYPE,
            download_root=cfg.MODEL_DIR,
        )

    return _model


# ============================================================
# Constants
# ============================================================

HALLUCINATIONS_LOWER = {
    h.lower().strip()
    for h in cfg.HALLUCINATIONS
}


# ============================================================
# Result Helper
# ============================================================

def make_result(**kwargs):
    result = {
        "ok": False,
        "text": "",
        "language": None,
        "language_probability": 0.0,
        "confidence": 0.0,
        "duration": 0.0,
        "processing_time": 0.0,
        "error": None,
        "detail": "",
    }

    result.update(kwargs)
    return result


# ============================================================
# Text Cleaning
# ============================================================

def clean_text(text):
    text = " ".join(text.split())

    for wake_word in cfg.WAKE_WORDS:
        if text.lower().startswith(wake_word.lower()):
            text = text[len(wake_word):].strip()
            break

    text = text.strip(" ,،.؟?!")

    if text.lower() in HALLUCINATIONS_LOWER:
        return ""

    return text


# ============================================================
# Confidence Calculation
# ============================================================

def calc_confidence(segments):
    if not segments:
        return 0.0

    total = 0.0

    for segment in segments:
        score = (
            math.exp(segment.avg_logprob)
            * (1 - segment.no_speech_prob)
        )

        score = max(0.0, min(1.0, score))
        total += score

    return round(total / len(segments), 3)


# ============================================================
# Single Transcription
# ============================================================

def transcribe_once(audio_path, language):
    model = get_model()

    segments, info = model.transcribe(
        audio_path,
        language=language,
        beam_size=cfg.BEAM_SIZE,
        initial_prompt=cfg.INITIAL_PROMPT or None,
        vad_filter=cfg.VAD_FILTER,
    )

    segments = list(segments)

    text = clean_text(
        " ".join(
            segment.text.strip()
            for segment in segments
        )
    )

    return {
        "text": text,
        "language": info.language,
        "language_probability": round(
            info.language_probability,
            3,
        ),
        "confidence": (
            calc_confidence(segments)
            if text
            else 0.0
        ),
        "duration": round(info.duration, 2),
    }


# ============================================================
# Language Selection
# ============================================================

def run_mode(audio_path):
    mode = cfg.LANGUAGE_MODE

    if mode == "auto":
        return transcribe_once(audio_path, None)

    if mode in ("ar", "en"):
        return transcribe_once(audio_path, mode)

    if mode == "best_of_two":
        ar_result = transcribe_once(audio_path, "ar")
        en_result = transcribe_once(audio_path, "en")

        if not ar_result["text"]:
            return en_result

        if not en_result["text"]:
            return ar_result

        return (
            ar_result
            if ar_result["confidence"]
            >= en_result["confidence"]
            else en_result
        )

    raise ValueError(
        f"Invalid LANGUAGE_MODE: {mode}"
    )


# ============================================================
# Main STT Function
# ============================================================

def speech_to_text(audio_path):
    start_time = time.time()

    try:
        if not audio_path:
            return make_result(
                error="FILE_NOT_FOUND",
                detail="No file path provided",
            )

        if not os.path.isfile(audio_path):
            return make_result(
                error="FILE_NOT_FOUND",
                detail=f"File not found: {audio_path}",
            )

        result = run_mode(audio_path)

        result["processing_time"] = round(
            time.time() - start_time,
            2,
        )

        if not result["text"]:
            return make_result(
                error="NO_SPEECH",
                detail="No speech detected",
                **result,
            )

        if (
            result["confidence"]
            < cfg.CONFIDENCE_THRESHOLD
        ):
            return make_result(
                error="LOW_CONFIDENCE",
                detail=(
                    f"Confidence "
                    f"({result['confidence']}) "
                    f"below threshold "
                    f"({cfg.CONFIDENCE_THRESHOLD})"
                ),
                **result,
            )

        return make_result(
            ok=True,
            **result,
        )

    except Exception as e:
        return make_result(
            error="INTERNAL_ERROR",
            detail=f"{type(e).__name__}: {e}",
            processing_time=round(
                time.time() - start_time,
                2,
            ),
        )


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":

    if len(sys.argv) < 2:
        print(
            "Usage: python stt.py audio.wav"
        )
        sys.exit(1)

    output = speech_to_text(
        sys.argv[1]
    )

    json_output = json.dumps(
        output,
        ensure_ascii=False,
        indent=2,
    )

    print(json_output)

    with open(
        "result.json",
        "w",
        encoding="utf-8",
    ) as file:
        file.write(json_output)
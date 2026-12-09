import os
import json
import logging


LOG_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "linuxa.log"
)

_handler = None


def _get_handler():
    global _handler

    if _handler is None:
        _handler = logging.FileHandler(
            LOG_FILE,
            mode="a",          # append instead of overwrite
            encoding="utf-8"
        )

        formatter = logging.Formatter(
            "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
        )

        _handler.setFormatter(formatter)

    return _handler


def get_logger(name):
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(logging.INFO)
        logger.addHandler(_get_handler())
        logger.propagate = False

    return logger


def log_event(logger, event, **data):
    logger.info(
        json.dumps(
            {
                "event": event,
                **data
            },
            ensure_ascii=False
        )
    )


def log_error(logger, event, error, **data):
    logger.error(
        json.dumps(
            {
                "event": event,
                "error": str(error),
                **data
            },
            ensure_ascii=False
        )
    )


def log_exception(logger, event, **data):
    logger.exception(
        json.dumps(
            {
                "event": event,
                **data
            },
            ensure_ascii=False
        )
    )

"""Local application errors, separate from experimental records."""

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure(root):
    logger = logging.getLogger("electrobot")
    if any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers):
        return
    try:
        folder = Path(root) / "logs"
        folder.mkdir(exist_ok=True)
        handler = RotatingFileHandler(
            folder / "electrobot.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
    except OSError:
        logger.warning("Local diagnostics unavailable", exc_info=True)
        return
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s [%(threadName)s] %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    previous = sys.excepthook
    thread_previous = threading.excepthook

    def exception_hook(kind, error, trace):
        if not issubclass(kind, (KeyboardInterrupt, SystemExit)):
            logger.critical("Unhandled exception", exc_info=(kind, error, trace))
        previous(kind, error, trace)

    def thread_hook(args):
        if args.exc_type is not SystemExit:
            logger.critical(
                "Unhandled thread exception",
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        thread_previous(args)

    sys.excepthook = exception_hook
    threading.excepthook = thread_hook
    logger.info("Starting Electrobot")

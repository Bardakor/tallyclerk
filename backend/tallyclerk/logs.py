"""One JSON object per line, which is what a log search expects."""

import json
import logging
import sys

STANDARD = set(vars(logging.makeLogRecord({})))


class JsonLines(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extra = {key: value for key, value in vars(record).items() if key not in STANDARD}
        line = {"level": record.levelname.lower(), "event": record.getMessage(), **extra}
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str)


def log_json() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLines())
    logger = logging.getLogger("tallyclerk")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False

import os
import threading
from datetime import datetime


class ConversationLogger:
    _log_path = None
    _lock = threading.Lock()
    _turn_id = 0

    @classmethod
    def set_log_path(cls, path: str):
        cls._log_path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)

    @classmethod
    def start_turn(cls):
        with cls._lock:
            cls._turn_id += 1
            cls._write_line("\n" + "#" * 72)
            cls._write_line(f"TURN {cls._turn_id} START — {cls._now()}")
            cls._write_line("#" * 72)

    @classmethod
    def end_turn(cls):
        with cls._lock:
            cls._write_line(f"TURN {cls._turn_id} END — {cls._now()}\n")

    @classmethod
    def log(cls, label: str, content: str):
        with cls._lock:
            cls._write_line(f"[{cls._now()}] {label}: {content}")

    @classmethod
    def _write_line(cls, line: str):
        if not cls._log_path:
            return
        with open(cls._log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    @staticmethod
    def _now() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")



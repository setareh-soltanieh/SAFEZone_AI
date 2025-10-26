import threading
import time
import logging
import sys
from rich.console import Console

logger = logging.getLogger(__name__)
console = Console()


class KeyboardListener:
    """
    Listens for keyboard events to control the should_listen event.
    Windows-friendly implementation using msvcrt:
      - Press 'R' to start recording
      - Press 'S' to stop recording
    """

    def __init__(self, should_listen_event, start_key='R', stop_key='S'):
        self.should_listen = should_listen_event
        self.start_key = start_key
        self.stop_key = stop_key
        self.stop_event = threading.Event()
        self.running = False

    def start(self):
        if self.running:
            return
        self.running = True
        thread = threading.Thread(target=self._listen_loop, daemon=True)
        thread.start()
        console.print(
            f"[green]Keyboard listener ready. Press '{self.start_key}' to start, '{self.stop_key}' to stop.[/green]"
        )
        logger.debug(
            f"Keyboard listener started. Start key: {self.start_key}, Stop key: {self.stop_key}"
        )

    def stop(self):
        self.stop_event.set()
        self.running = False
        logger.info("Keyboard listener stopped")

    def _listen_loop(self):
        try:
            if sys.platform.startswith("win"):
                import msvcrt

                while not self.stop_event.is_set():
                    if msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch.upper() == self.start_key.upper():
                            if not self.should_listen.is_set():
                                self.should_listen.set()
                                logger.debug("Recording started (R pressed)")
                        elif ch.upper() == self.stop_key.upper():
                            if self.should_listen.is_set():
                                self.should_listen.clear()
                                logger.debug("Recording stopped (S pressed)")
                    else:
                        time.sleep(0.01)
            else:
                # Fallback (non-Windows) - noop to avoid extra deps
                while not self.stop_event.is_set():
                    time.sleep(0.1)
        except Exception as e:
            logger.error(f"Error in keyboard listener: {e}")


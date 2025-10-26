import threading


class ThreadManager:
    """
    Manages multiple threads used to execute given handler tasks.
    """

    def __init__(self, handlers):
        self.handlers = handlers
        self.threads = []

    def start(self):
        for handler in self.handlers:
            thread = threading.Thread(target=handler.run)
            self.threads.append(thread)
            thread.start()

    def stop(self):
        for handler in self.handlers:
            handler.stop_event.set()
        # Unblock any waiting queue.get calls
        for handler in self.handlers:
            try:
                handler.queue_in.put(b"END")
            except Exception:
                pass
        for thread in self.threads:
            thread.join()

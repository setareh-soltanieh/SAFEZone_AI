import logging
import numpy as np
from baseHandler import BaseHandler
from rich.console import Console

logger = logging.getLogger(__name__)
console = Console()


class EmptyVADHandler(BaseHandler):
    """
    Press-to-talk VAD handler that buffers audio chunks when listening and yields complete segments.
    Wait for should_listen event to be set, then buffer audio until it's cleared.
    """

    def setup(
        self,
        should_listen,
        thresh=0.3,
        sample_rate=16000,
        min_silence_ms=1000,
        min_speech_ms=500,
        max_speech_ms=float("inf"),
        speech_pad_ms=30,
        audio_enhancement=False,
        record_key='SPACE',  # Key to press and hold for recording
    ):
        self.should_listen = should_listen
        self.sample_rate = sample_rate
        self.record_key = record_key
        self.audio_buffer = []
        self.is_listening = False
        self.keep_alive_counter = 0
        logger.info("Press-to-Talk VAD handler initialized. Use 'R' to start and 'S' to stop.")
        console.print("[cyan]Press-to-Talk: Press 'R' to record, 'S' to stop.[/cyan]")

    def process(self, audio_chunk):
        """
        Manual VAD: start buffering when should_listen is set (R pressed),
        stop and flush buffer when should_listen is cleared (S pressed).
        """
        # Convert audio chunk to numpy array
        if isinstance(audio_chunk, bytes):
            audio_int16 = np.frombuffer(audio_chunk, dtype=np.int16)
        else:
            audio_int16 = audio_chunk
            
        # Convert to float32 for consistency with original VAD handler
        audio_float32 = audio_int16.astype(np.float32) / 32768.0
        
        # Check if we should be listening (triggered by keyboard listener)
        currently_listening = self.should_listen.is_set()
        
        if currently_listening:
            # Start recording or continue buffering
            if not self.is_listening:
                self.is_listening = True
                self.audio_buffer = []
                console.print("[yellow]🎤 Recording... (press 'S' to stop)[/yellow]")
                from utils.conversation_logger import ConversationLogger
                ConversationLogger.start_turn()
            
            # Buffer chunks for the current turn (no rolling drop while recording)
            self.audio_buffer.append(audio_float32)
        else:
            # Stop listening - yield buffered audio if we were recording
            if self.is_listening:
                if self.audio_buffer:
                    # Concatenate all buffered audio chunks
                    complete_audio = np.concatenate(self.audio_buffer)
                    console.print(f"[yellow]✓ Recording stopped. Sending {len(complete_audio)/self.sample_rate:.2f}s audio...[/yellow]")
                    from utils.conversation_logger import ConversationLogger
                    ConversationLogger.log("STT Input (audio)", f"{len(complete_audio)/self.sample_rate:.2f}s of audio")
                    yield complete_audio
                else:
                    logger.debug("No audio buffered")
                self.audio_buffer = []
                from utils.conversation_logger import ConversationLogger
                ConversationLogger.end_turn()
            self.is_listening = False

    @property
    def min_time_to_debug(self):
        return 0.00001

import logging
import os
import base64
import io
import wave
import numpy as np
from time import perf_counter

from openai import OpenAI
from rich.console import Console

from baseHandler import BaseHandler

console = Console()
logger = logging.getLogger(__name__)


class OpenAISTTHandler(BaseHandler):
    """
    Handles Speech To Text generation using OpenAI's audio understanding via chat.completions.
    """

    def setup(
        self,
        api_key: str = None,
        base_url: str = None,
        model_name: str = "gpt-4o-mini-transcribe",
        gen_kwargs={},
    ):
        self.gen_kwargs = gen_kwargs
        self.model_name = model_name

        # API key from environment if not provided
        if api_key is None:
            api_key = os.getenv("OPENAI_API_KEY")

        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def process(self, audio):
        logger.debug("Processing audio with OpenAI STT...")

        global pipeline_start
        pipeline_start = perf_counter()

        # Convert numpy array to WAV format (16k mono)
        if hasattr(audio, 'dtype') and audio.dtype == np.float32:
            audio_int16 = (audio * 32767).astype(np.int16)
        else:
            audio_int16 = audio.astype(np.int16)

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(audio_int16.tobytes())

        wav_buffer.seek(0)
        audio_base64 = base64.b64encode(wav_buffer.read()).decode("utf-8")

        try:
            # Always use audio.transcriptions for OpenAI STT
            wav_bytes = wav_buffer.getvalue()
            # Pass as (filename, bytes) tuple per OpenAI SDK file upload spec
            resp = self.client.audio.transcriptions.create(
                model=self.model_name,
                file=("audio.wav", wav_bytes),
            )
            pred_text = getattr(resp, "text", "").strip()

            logger.debug("Finished OpenAI STT inference")
            if pred_text:
                console.print(f"\n[bold cyan]{'='*60}[/bold cyan]")
                console.print(f"[bold yellow]STT Output (OpenAI) →[/bold yellow] {pred_text}")
                console.print(f"[bold cyan]{'='*60}[/bold cyan]\n")
                yield pred_text
            else:
                logger.debug("No text detected. skipping...")

        except Exception as e:
            logger.error(f"Error in OpenAI STT processing: {e}")
            return

    def cleanup(self):
        print("Stopping OpenAISTTHandler")
        # No model to delete since we're using API



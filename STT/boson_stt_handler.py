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


class BosonSTTHandler(BaseHandler):
    """
    Handles Speech To Text generation using Boson AI's audio understanding API.
    """

    def setup(
        self,
        api_key: str = None,
        base_url: str = "https://hackathon.boson.ai/v1",
        model_name: str = "higgs-audio-understanding-Hackathon",
        gen_kwargs={},
    ):
        self.gen_kwargs = gen_kwargs
        self.model_name = model_name
        
        # Get API key from environment if not provided
        if api_key is None:
            api_key = os.getenv("BOSON_API_KEY")
            if api_key is None:
                raise ValueError("BOSON_API_KEY environment variable must be set or api_key parameter provided")
        
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def process(self, audio):
        logger.debug("Processing audio with Boson AI STT...")
        
        global pipeline_start
        pipeline_start = perf_counter()
        
        # Convert numpy array to WAV format
        if hasattr(audio, 'dtype') and audio.dtype == np.float32:
            # Convert float32 to int16
            audio_int16 = (audio * 32767).astype(np.int16)
        else:
            audio_int16 = audio.astype(np.int16)
        
        # Create WAV file in memory
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(16000)  # 16kHz sample rate
            wav_file.writeframes(audio_int16.tobytes())
        
        wav_buffer.seek(0)
        audio_base64 = base64.b64encode(wav_buffer.read()).decode("utf-8")
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "Transcribe the audio accurately."},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_audio",
                                "input_audio": {
                                    "data": audio_base64,
                                    "format": "wav"
                                }
                            }
                        ]
                    }
                ],
                **self.gen_kwargs
            )
            
            pred_text = response.choices[0].message.content.strip()
            
            logger.debug("Finished Boson AI STT inference")
            if pred_text:
                console.print(f"\n[bold cyan]{'='*60}[/bold cyan]")
                console.print(f"[bold yellow]STT Output →[/bold yellow] {pred_text}")
                console.print(f"[bold cyan]{'='*60}[/bold cyan]\n")
                from utils.conversation_logger import ConversationLogger
                ConversationLogger.log("STT Output", pred_text)
                yield pred_text
            else:
                logger.debug("No text detected. skipping...")
                
        except Exception as e:
            logger.error(f"Error in Boson STT processing: {e}")
            return

    def cleanup(self):
        print("Stopping BosonSTTHandler")
        # No model to delete since we're using API

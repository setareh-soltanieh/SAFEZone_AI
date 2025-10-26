import logging
import os
import base64
import io
import wave
import numpy as np
from time import perf_counter
from threading import Thread

from openai import OpenAI
from rich.console import Console

from baseHandler import BaseHandler

logger = logging.getLogger(__name__)
console = Console()

WHISPER_LANGUAGE_TO_BOSON_VOICE = {
    "en": "en_woman",
    "fr": "en_woman",  # Fallback to English voice
    "es": "en_woman",  # Fallback to English voice
    "zh": "zh_man_sichuan",
    "ja": "en_woman",  # Fallback to English voice
    "ko": "en_woman",  # Fallback to English voice
}

class BosonTTSHandler(BaseHandler):
    """
    Handles Text To Speech generation using Boson AI's audio generation API.
    """
    
    def setup(
        self,
        should_listen,
        model_name="higgs-audio-generation-Hackathon",
        api_key=None,
        base_url="https://hackathon.boson.ai/v1",
        gen_kwargs={},
        voice="en_woman",
        play_steps_s=1,
        blocksize=512,
        # Voice cloning options
        clone_enabled=False,
        clone_reference_path=None,
        clone_reference_transcript="",
        clone_reference_transcript_path=None,
        clone_system_prompt=(
            "You are an AI assistant designed to convert text into speech.\n"
            "Be superised when generating the audio.\n"
            "<|scene_desc_start|>\nAudio is recorded from a quiet room.\n<|scene_desc_end|>"
        ),
    ):
        self.should_listen = should_listen
        self.model_name = model_name
        self.gen_kwargs = gen_kwargs
        self.voice = voice
        self.play_steps_s = play_steps_s
        self.blocksize = blocksize
        self.clone_enabled = clone_enabled
        self.clone_reference_path = clone_reference_path
        self.clone_reference_transcript = clone_reference_transcript
        self.clone_reference_transcript_path = clone_reference_transcript_path
        self.clone_system_prompt = clone_system_prompt
        
        # Get API key from environment if not provided
        if api_key is None:
            api_key = os.getenv("BOSON_API_KEY")
            if api_key is None:
                raise ValueError("BOSON_API_KEY environment variable must be set or api_key parameter provided")
        
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        
        # Audio parameters for PCM output
        self.sample_rate = 24000
        self.num_channels = 1
        self.sample_width = 2  # 16-bit
        
        self.warmup()

    def warmup(self):
        logger.info(f"Warming up {self.__class__.__name__}")
        start = perf_counter()
        
        try:
            # Remove unsupported parameters for TTS API
            tts_kwargs = {k: v for k, v in self.gen_kwargs.items() 
                         if k not in ['temperature', 'top_p', 'top_k']}
            
            response = self.client.audio.speech.create(
                model=self.model_name,
                voice=self.voice,
                input="Hello, this is a test.",
                response_format="pcm",
                **tts_kwargs
            )
            _ = response.content  # Consume the response
            
        except Exception as e:
            logger.warning(f"TTS warmup failed: {e}")
            
        end = perf_counter()
        logger.info(
            f"{self.__class__.__name__}: warmed up! time: {(end - start):.3f} s"
        )

    def process(self, llm_sentence):
        if isinstance(llm_sentence, tuple):
            llm_sentence, language_code = llm_sentence
            self.voice = WHISPER_LANGUAGE_TO_BOSON_VOICE.get(language_code, "en_woman")
        
        console.print(f"[bold blue]TTS Input →[/bold blue] {llm_sentence}")
        from utils.conversation_logger import ConversationLogger
        ConversationLogger.log("TTS Input", llm_sentence)
        
        try:
            # Remove unsupported parameters for TTS API
            tts_kwargs = {k: v for k, v in self.gen_kwargs.items() 
                         if k not in ['temperature', 'top_p', 'top_k']}

            from pathlib import Path
            import os, wave, base64, io
            out_dir = Path(__file__).resolve().parent.parent / "tts_out"
            os.makedirs(out_dir, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")

            if self.clone_enabled and self.clone_reference_path:
                # Voice cloning via chat.completions returning audio
                with open(self.clone_reference_path, "rb") as rf:
                    ref_b64 = base64.b64encode(rf.read()).decode("utf-8")

                # Determine reference transcript: explicit string takes precedence, else from file path if provided
                reference_transcript = (self.clone_reference_transcript or "").strip()
                if not reference_transcript and self.clone_reference_transcript_path:
                    try:
                        with open(self.clone_reference_transcript_path, "r", encoding="utf-8") as tf:
                            reference_transcript = tf.read().strip()
                    except Exception as _:
                        reference_transcript = ""

                messages = [
                    {"role": "system", "content": self.clone_system_prompt},
                    {"role": "user", "content": reference_transcript},
                    {
                        "role": "assistant",
                        "content": [{
                            "type": "input_audio",
                            "input_audio": {"data": ref_b64, "format": "wav"}
                        }],
                    },
                    {"role": "user", "content": llm_sentence},
                ]

                extra_body = {"top_k": self.gen_kwargs.get("top_k", 50)}
                resp = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    modalities=["text", "audio"],
                    max_completion_tokens=int(self.gen_kwargs.get("max_completion_tokens", 4096)),
                    temperature=float(self.gen_kwargs.get("temperature", 1.0)),
                    top_p=float(self.gen_kwargs.get("top_p", 0.95)),
                    stream=False,
                    stop=["<|eot_id|>", "<|end_of_text|>", "<|audio_eos|>"],
                    extra_body=extra_body,
                )

                # Extract audio (base64-encoded), assumed wav bytes
                audio_b64 = resp.choices[0].message.audio.data
                wav_bytes = base64.b64decode(audio_b64)

                # Save to file
                wav_path = out_dir / f"tts_boson_clone_{ts}.wav"
                with open(wav_path, "wb") as f:
                    f.write(wav_bytes)

                # Read WAV and prepare for playback
                with wave.open(io.BytesIO(wav_bytes), "rb") as r:
                    sr = r.getframerate()
                    frames = r.readframes(r.getnframes())
                audio_int16 = np.frombuffer(frames, dtype=np.int16)
                if sr != 16000:
                    audio_float32 = audio_int16.astype(np.float32) / 32768.0
                    duration_s = len(audio_float32) / float(sr)
                    target_len = max(1, int(round(duration_s * 16000)))
                    x = np.linspace(0.0, 1.0, num=len(audio_float32), endpoint=False)
                    xp = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                    audio_resampled = np.interp(xp, x, audio_float32)
                    audio_int16 = (np.clip(audio_resampled, -1.0, 1.0) * 32768).astype(np.int16)

            else:
                # Non-cloning path: Non-streaming generation using audio/speech endpoint
                response = self.client.audio.speech.create(
                    model=self.model_name,
                    voice=self.voice,
                    input=llm_sentence,
                    response_format="pcm",
                    **tts_kwargs
                )

                # Convert PCM (24 kHz) to numpy
                pcm_data = response.content
                audio_int16 = np.frombuffer(pcm_data, dtype=np.int16)

                # Save original 24k PCM to WAV file
                wav_path = out_dir / f"tts_boson_{ts}.wav"
                wf = wave.open(str(wav_path), "wb")
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_int16.tobytes())
                wf.close()

                # Resample to 16kHz for playback if needed
                if self.sample_rate != 16000:
                    audio_float32 = audio_int16.astype(np.float32) / 32768.0
                    orig_len = len(audio_float32)
                    if orig_len > 0:
                        duration_s = orig_len / float(self.sample_rate)
                        target_len = max(1, int(round(duration_s * 16000)))
                        x = np.linspace(0.0, 1.0, num=orig_len, endpoint=False)
                        xp = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                        audio_resampled = np.interp(xp, x, audio_float32)
                        audio_int16 = (np.clip(audio_resampled, -1.0, 1.0) * 32768).astype(np.int16)

            # Yield audio in blocks (both paths)
            for i in range(0, len(audio_int16), self.blocksize):
                chunk = audio_int16[i : i + self.blocksize]
                if len(chunk) < self.blocksize:
                    chunk = np.pad(chunk, (0, self.blocksize - len(chunk)))
                yield chunk
                
        except Exception as e:
            logger.error(f"Error in Boson TTS processing: {e}")
            return
        
        console.print(f"[bold green]✓ TTS complete. Press 'R' to speak again.[/bold green]\n")
        from utils.conversation_logger import ConversationLogger
        ConversationLogger.log("TTS Complete", "done")
        # Return to idle and wait for next R press
        self.should_listen.clear()

    def cleanup(self):
        print("Stopping BosonTTSHandler")
        # No model to delete since we're using API

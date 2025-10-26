import logging
import os
import base64
import wave
import numpy as np
from time import perf_counter
from pathlib import Path
from datetime import datetime

from openai import OpenAI
from openai import AsyncOpenAI
from rich.console import Console

from baseHandler import BaseHandler

logger = logging.getLogger(__name__)
console = Console()


class OpenAITTSHandler(BaseHandler):
    """
    TTS using OpenAI audio.speech non-streaming for fast tests.
    """

    def setup(
        self,
        should_listen,
        model_name="tts-1",
        api_key=None,
        base_url=None,
        gen_kwargs={},
        voice="alloy",
        play_steps_s=1,
        blocksize=512,
        stream_chat=False,
        stream_speech=False,
    ):
        self.should_listen = should_listen
        self.model_name = model_name
        self.gen_kwargs = gen_kwargs
        self.voice = voice
        self.play_steps_s = play_steps_s
        self.blocksize = blocksize
        self.stream_chat = stream_chat
        self.stream_speech = stream_speech

        if api_key is None:
            api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.async_client = AsyncOpenAI(api_key=api_key, base_url=base_url)

        # Target playback/sample params
        self.sample_rate = 24000  # OpenAI tts-1 returns 24k

    def process(self, llm_sentence):
        if isinstance(llm_sentence, tuple):
            llm_sentence, _ = llm_sentence

        console.print(f"[bold blue]TTS Input (OpenAI) →[/bold blue] {llm_sentence}")
        try:
            # Prefer speech streaming API if enabled
            if self.stream_speech:
                import asyncio
                import queue as pyqueue
                chunk_queue: pyqueue.Queue = pyqueue.Queue()

                out_dir = Path(__file__).resolve().parent.parent / "tts_out"
                os.makedirs(out_dir, exist_ok=True)
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                wav_path = out_dir / f"tts_openai_stream_speech_{ts}.wav"

                async def stream_task():
                    # Stream PCM @ 24kHz
                    async with self.async_client.audio.speech.with_streaming_response.create(
                        model=self.model_name,
                        voice=self.voice,
                        input=llm_sentence,
                        response_format="pcm",
                        **self.gen_kwargs,
                    ) as response:
                        wf = wave.open(str(wav_path), "wb")
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(24000)
                        try:
                            async for chunk_bytes in response.iter_bytes():
                                if not chunk_bytes:
                                    continue
                                # save to file
                                wf.writeframes(chunk_bytes)
                                # convert to int16 (24k)
                                a24 = np.frombuffer(chunk_bytes, dtype=np.int16)
                                if len(a24) == 0:
                                    continue
                                # resample to 16k for playback
                                a24f = a24.astype(np.float32) / 32768.0
                                duration_s = len(a24f) / 24000.0
                                target_len = max(1, int(round(duration_s * 16000)))
                                x = np.linspace(0.0, 1.0, num=len(a24f), endpoint=False)
                                xp = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                                a16f = np.interp(xp, x, a24f)
                                a16 = (np.clip(a16f, -1.0, 1.0) * 32768).astype(np.int16)
                                if len(a16) > 0:
                                    chunk_queue.put(a16)
                        finally:
                            try:
                                wf.close()
                            except Exception:
                                pass
                    chunk_queue.put(None)  # sentinel

                # Run the async streaming in a separate loop/thread
                loop = asyncio.new_event_loop()
                import threading

                def runner():
                    asyncio.set_event_loop(loop)
                    try:
                        loop.run_until_complete(stream_task())
                    except RuntimeError as e:
                        # Ignore interpreter shutdown race during exit
                        if "interpreter shutdown" not in str(e).lower():
                            logger.error(f"OpenAI TTS streaming error: {e}")
                    finally:
                        try:
                            loop.close()
                        except Exception:
                            pass
                        # Ensure consumer unblocks on error
                        try:
                            chunk_queue.put(None)
                        except Exception:
                            pass

                t = threading.Thread(target=runner, daemon=True)
                t.start()

                # Playback buffering and yielding
                playback_buffer = np.array([], dtype=np.int16)
                started_playback = False
                threshold_samples = max(self.blocksize, int(self.play_steps_s * 16000))

                from utils.conversation_logger import ConversationLogger
                ConversationLogger.log("TTS File", str(wav_path))

                while True:
                    item = chunk_queue.get()
                    if item is None:
                        break
                    if len(item) > 0:
                        playback_buffer = np.concatenate((playback_buffer, item))
                    if not started_playback and len(playback_buffer) >= self.blocksize:
                        started_playback = True
                    while started_playback and len(playback_buffer) >= self.blocksize:
                        to_play = playback_buffer[: self.blocksize]
                        playback_buffer = playback_buffer[self.blocksize :]
                        yield to_play

                # Flush remaining buffer
                while len(playback_buffer) > 0:
                    to_play = playback_buffer[: self.blocksize]
                    playback_buffer = playback_buffer[self.blocksize :]
                    if len(to_play) < self.blocksize:
                        to_play = np.pad(to_play, (0, self.blocksize - len(to_play)))
                    yield to_play

                # Ensure streaming thread finishes cleanly
                try:
                    t.join(timeout=2.0)
                except Exception:
                    pass

            elif self.stream_chat and any(key in self.model_name for key in ["gpt-4o", "gpt-4.1", "gpt-4.0"]):
                # Use Chat Completions streaming with audio modality (PCM16 @ 24 kHz)
                tts_kwargs = {k: v for k, v in self.gen_kwargs.items() if k not in ['temperature', 'top_p', 'top_k']}
                messages = [
                    {"role": "system", "content": "Convert the following text from the user into speech."},
                    {"role": "user", "content": llm_sentence},
                ]
                stream = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    modalities=["text", "audio"],
                    audio={"format": "pcm16"},
                    stream=True,
                    **tts_kwargs,
                )

                # Save streamed audio to WAV and play as we go
                out_dir = Path(__file__).resolve().parent.parent / "tts_out"
                os.makedirs(out_dir, exist_ok=True)
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                wav_path = out_dir / f"tts_openai_stream_{ts}.wav"
                wf = wave.open(str(wav_path), "wb")
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)

                playback_buffer = np.array([], dtype=np.int16)
                started_playback = False
                threshold_samples = max(self.blocksize, int(self.play_steps_s * 16000))

                from utils.conversation_logger import ConversationLogger
                ConversationLogger.log("TTS File", str(wav_path))

                try:
                    for chunk in stream:
                        delta = getattr(chunk.choices[0], "delta", None)
                        audio = getattr(delta, "audio", None)
                        if not audio:
                            continue
                        pcm24 = base64.b64decode(audio["data"])  # bytes, 24 kHz PCM16
                        wf.writeframes(pcm24)

                        audio24 = np.frombuffer(pcm24, dtype=np.int16)
                        # Resample 24k -> 16k for local output
                        if len(audio24) > 0:
                            a24 = audio24.astype(np.float32) / 32768.0
                            duration_s = len(a24) / 24000.0
                            target_len = max(1, int(round(duration_s * 16000)))
                            x = np.linspace(0.0, 1.0, num=len(a24), endpoint=False)
                            xp = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
                            a16 = np.interp(xp, x, a24)
                            a16_i16 = (np.clip(a16, -1.0, 1.0) * 32768).astype(np.int16)
                            playback_buffer = np.concatenate((playback_buffer, a16_i16))

                        if not started_playback and len(playback_buffer) >= self.blocksize:
                            started_playback = True

                        while started_playback and len(playback_buffer) >= self.blocksize:
                            to_play = playback_buffer[: self.blocksize]
                            playback_buffer = playback_buffer[self.blocksize :]
                            yield to_play
                finally:
                    try:
                        wf.close()
                    except Exception:
                        pass

                # Flush remaining buffer
                while len(playback_buffer) > 0:
                    to_play = playback_buffer[: self.blocksize]
                    playback_buffer = playback_buffer[self.blocksize :]
                    if len(to_play) < self.blocksize:
                        to_play = np.pad(to_play, (0, self.blocksize - len(to_play)))
                    yield to_play
            else:
                # Fallback: non-streaming TTS via audio.speech (works with tts-1)
                response = self.client.audio.speech.create(
                    model=self.model_name,
                    voice=self.voice,
                    input=llm_sentence,
                    response_format="pcm",
                    **self.gen_kwargs,
                )

                pcm_data = response.content  # bytes, 24kHz PCM16
                audio_int16 = np.frombuffer(pcm_data, dtype=np.int16)

                # Save to file (24kHz WAV)
                out_dir = Path(__file__).resolve().parent.parent / "tts_out"
                os.makedirs(out_dir, exist_ok=True)
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                wav_path = out_dir / f"tts_openai_{ts}.wav"
                wf = wave.open(str(wav_path), "wb")
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_int16.tobytes())
                wf.close()

                # Yield in playback blocks (resample to 16kHz for output path if needed)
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

                for i in range(0, len(audio_int16), self.blocksize):
                    chunk = audio_int16[i : i + self.blocksize]
                    if len(chunk) < self.blocksize:
                        chunk = np.pad(chunk, (0, self.blocksize - len(chunk)))
                        
                    yield chunk

        except Exception as e:
            logger.error(f"Error in OpenAI TTS processing: {e}")
            return

        console.print(f"[bold green]✓ TTS complete. Press 'R' to speak again.[/bold green]\n")
        # Ensure we return to idle (wait for user to press R)
        self.should_listen.clear()



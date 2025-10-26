import threading
import pyaudio
import numpy as np
import time
import logging

logger = logging.getLogger(__name__)


class LocalAudioStreamer:
    def __init__(
        self,
        input_queue,
        output_queue,
        list_play_chunk_size=512,
    ):
        self.list_play_chunk_size = list_play_chunk_size
        self.stop_event = threading.Event()
        self.input_queue = input_queue
        self.output_queue = output_queue
        
        # PyAudio configuration
        self.sample_rate = 16000
        self.channels = 1
        self.format = pyaudio.paInt16
        self.chunk_size = list_play_chunk_size
        
        self.audio = None
        self.input_stream = None
        self.output_stream = None

    def run(self):
        try:
            self.audio = pyaudio.PyAudio()
            
            logger.debug("Available devices:")
            for i in range(self.audio.get_device_count()):
                info = self.audio.get_device_info_by_index(i)
                logger.debug(f"Device {i}: {info['name']}")
            
            # Open input stream (microphone) - use pulse device
            self.input_stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=0,  # Use pulse device
                frames_per_buffer=self.chunk_size,
                stream_callback=self.input_callback
            )
            
            # Open output stream (speakers) - use pulse device
            self.output_stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                output=True,
                output_device_index=0,  # Use pulse device
                frames_per_buffer=self.chunk_size,
                stream_callback=self.output_callback
            )
            
            logger.info("Starting local audio stream")
            
            # Start streams
            self.input_stream.start_stream()
            self.output_stream.start_stream()
            
            # Keep running until stopped
            while not self.stop_event.is_set():
                time.sleep(0.001)
                
        except Exception as e:
            logger.error(f"Audio stream error: {e}")
        finally:
            self.cleanup()

    def input_callback(self, in_data, frame_count, time_info, status):
        """Callback for input stream (microphone)"""
        if status:
            logger.warning(f"Input status: {status}")
        
        # Convert bytes to numpy array and put in queue
        audio_data = np.frombuffer(in_data, dtype=np.int16)
        self.input_queue.put(audio_data.copy())
        
        return (None, pyaudio.paContinue)

    def output_callback(self, in_data, frame_count, time_info, status):
        """Callback for output stream (speakers)"""
        if status:
            logger.warning(f"Output status: {status}")
        
        # Get audio data from output queue
        if not self.output_queue.empty():
            audio_data = self.output_queue.get()
            # Convert numpy array to bytes
            return (audio_data.tobytes(), pyaudio.paContinue)
        else:
            # Return silence if no audio data
            silence = np.zeros(frame_count, dtype=np.int16)
            return (silence.tobytes(), pyaudio.paContinue)

    def cleanup(self):
        """Clean up audio resources"""
        logger.info("Stopping recording")
        
        if self.input_stream:
            self.input_stream.stop_stream()
            self.input_stream.close()
            
        if self.output_stream:
            self.output_stream.stop_stream()
            self.output_stream.close()
            
        if self.audio:
            self.audio.terminate()

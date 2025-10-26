import logging
import os
import sys
import argparse
from copy import copy
from pathlib import Path
from queue import Queue
from threading import Event
from typing import Optional
from sys import platform

# Boson AI specific imports
from VAD.empty_vad_handler import EmptyVADHandler
from STT.boson_stt_handler import BosonSTTHandler
from LLM.boson_llm_handler import BosonLLMHandler
from TTS.boson_tts_handler import BosonTTSHandler

import nltk
from rich.console import Console

from utils.thread_manager import ThreadManager
from utils.conversation_logger import ConversationLogger
from utils.keyboard_listener import KeyboardListener

# Ensure that the necessary NLTK resources are available
try:
    nltk.data.find("tokenizers/punkt_tab")
except (LookupError, OSError):
    nltk.download("punkt_tab")
try:
    nltk.data.find("tokenizers/averaged_perceptron_tagger_eng")
except (LookupError, OSError):
    nltk.download("averaged_perceptron_tagger_eng")

console = Console()
logging.getLogger("numba").setLevel(logging.WARNING)  # quiet down numba logs


def parse_arguments():
    import json
    
    # Check if a JSON config file is provided
    if len(sys.argv) == 2 and sys.argv[1].endswith(".json"):
        # Load configuration from JSON file
        config_path = os.path.abspath(sys.argv[1])
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Create a simple args object with the config values
        class Args:
            def __init__(self, config):
                # Module arguments
                self.mode = config.get("mode", "local")
                self.log_level = config.get("log_level", "info")
                
                # Socket arguments
                self.recv_host = config.get("recv_host", "0.0.0.0")
                self.recv_port = config.get("recv_port", 12345)
                self.send_host = config.get("send_host", "0.0.0.0")
                self.send_port = config.get("send_port", 12346)
                self.chunk_size = config.get("chunk_size", 1024)
                
                # Empty VAD arguments
                self.empty_vad_thresh = config.get("empty_vad_thresh", 0.3)
                self.empty_vad_sample_rate = config.get("empty_vad_sample_rate", 16000)
                self.empty_vad_min_silence_ms = config.get("empty_vad_min_silence_ms", 1000)
                self.empty_vad_min_speech_ms = config.get("empty_vad_min_speech_ms", 500)
                self.empty_vad_max_speech_ms = config.get("empty_vad_max_speech_ms", float("inf"))
                self.empty_vad_speech_pad_ms = config.get("empty_vad_speech_pad_ms", 30)
                self.empty_vad_audio_enhancement = config.get("empty_vad_audio_enhancement", False)
                
                # Boson STT arguments
                self.boson_stt_model_name = config.get("boson_stt_model_name", "higgs-audio-understanding-Hackathon")
                self.boson_stt_api_key = config.get("boson_stt_api_key", None)
                self.boson_stt_base_url = config.get("boson_stt_base_url", "https://hackathon.boson.ai/v1")
                self.boson_stt_gen_max_completion_tokens = config.get("boson_stt_gen_max_completion_tokens", 256)
                self.boson_stt_gen_temperature = config.get("boson_stt_gen_temperature", 0.0)
                
                # Boson LLM arguments
                self.boson_llm_model_name = config.get("boson_llm_model_name", "Qwen3-32B-thinking-Hackathon")
                self.boson_llm_api_key = config.get("boson_llm_api_key", None)
                self.boson_llm_base_url = config.get("boson_llm_base_url", "https://hackathon.boson.ai/v1")
                self.boson_llm_gen_max_tokens = config.get("boson_llm_gen_max_tokens", 128)
                self.boson_llm_gen_temperature = config.get("boson_llm_gen_temperature", 0.7)
                self.boson_llm_gen_top_p = config.get("boson_llm_gen_top_p", 1.0)
                self.boson_llm_stream = config.get("boson_llm_stream", False)
                self.boson_llm_user_role = config.get("boson_llm_user_role", "user")
                self.boson_llm_chat_size = config.get("boson_llm_chat_size", 1)
                self.boson_llm_init_chat_role = config.get("boson_llm_init_chat_role", "system")
                self.boson_llm_init_chat_prompt = config.get("boson_llm_init_chat_prompt", "You are a helpful AI assistant.")
                
                # Boson TTS arguments
                self.boson_tts_model_name = config.get("boson_tts_model_name", "higgs-audio-generation-Hackathon")
                self.boson_tts_api_key = config.get("boson_tts_api_key", None)
                self.boson_tts_base_url = config.get("boson_tts_base_url", "https://hackathon.boson.ai/v1")
                self.boson_tts_voice = config.get("boson_tts_voice", "en_woman")
                self.boson_tts_gen_temperature = config.get("boson_tts_gen_temperature", 1.0)
                self.boson_tts_gen_top_p = config.get("boson_tts_gen_top_p", 0.95)
                self.boson_tts_gen_top_k = config.get("boson_tts_gen_top_k", 50)
                self.boson_tts_play_steps_s = config.get("boson_tts_play_steps_s", 1.0)
                self.boson_tts_blocksize = config.get("boson_tts_blocksize", 512)
        
        args = Args(config)
    else:
        # Use command line arguments as fallback
        parser = argparse.ArgumentParser(description="Boson AI Speech-to-Speech Pipeline")
        
        # Module arguments
        parser.add_argument("--mode", default="local", choices=["local", "socket"],
                           help="The mode to run the pipeline in. Either 'local' or 'socket'. Default is 'local'.")
        parser.add_argument("--log_level", default="info", 
                           help="Provide logging level. Example --log_level debug, default=info.")
        
        # Socket arguments
        parser.add_argument("--recv_host", default="0.0.0.0",
                           help="Host for receiving audio. Default is '0.0.0.0'.")
        parser.add_argument("--recv_port", type=int, default=12345,
                           help="Port for receiving audio. Default is 12345.")
        parser.add_argument("--send_host", default="0.0.0.0",
                           help="Host for sending audio. Default is '0.0.0.0'.")
        parser.add_argument("--send_port", type=int, default=12346,
                           help="Port for sending audio. Default is 12346.")
        parser.add_argument("--chunk_size", type=int, default=1024,
                           help="Chunk size for audio processing. Default is 1024.")
        
        # Empty VAD arguments
        parser.add_argument("--empty_vad_thresh", type=float, default=0.3,
                           help="Threshold for voice activity detection (not used in empty VAD). Default is 0.3.")
        parser.add_argument("--empty_vad_sample_rate", type=int, default=16000,
                           help="Sample rate for audio processing. Default is 16000.")
        parser.add_argument("--empty_vad_min_silence_ms", type=int, default=1000,
                           help="Minimum silence duration in milliseconds (not used in empty VAD). Default is 1000.")
        parser.add_argument("--empty_vad_min_speech_ms", type=int, default=500,
                           help="Minimum speech duration in milliseconds (not used in empty VAD). Default is 500.")
        parser.add_argument("--empty_vad_max_speech_ms", type=float, default=float("inf"),
                           help="Maximum speech duration in milliseconds (not used in empty VAD). Default is infinity.")
        parser.add_argument("--empty_vad_speech_pad_ms", type=int, default=30,
                           help="Speech padding in milliseconds (not used in empty VAD). Default is 30.")
        parser.add_argument("--empty_vad_audio_enhancement", action="store_true",
                           help="Whether to apply audio enhancement (not used in empty VAD). Default is False.")
        
        # Boson STT arguments
        parser.add_argument("--boson_stt_model_name", default="higgs-audio-understanding-Hackathon",
                           help="The Boson AI model to use for speech-to-text. Default is 'higgs-audio-understanding-Hackathon'.")
        parser.add_argument("--boson_stt_api_key", default=None,
                           help="Boson AI API key. If not provided, will use BOSON_API_KEY environment variable.")
        parser.add_argument("--boson_stt_base_url", default="https://hackathon.boson.ai/v1",
                           help="Base URL for Boson AI API. Default is 'https://hackathon.boson.ai/v1'.")
        parser.add_argument("--boson_stt_gen_max_completion_tokens", type=int, default=256,
                           help="Maximum number of tokens to generate. Default is 256.")
        parser.add_argument("--boson_stt_gen_temperature", type=float, default=0.0,
                           help="Temperature for generation. Default is 0.0 for deterministic output.")
        
        # Boson LLM arguments
        parser.add_argument("--boson_llm_model_name", default="Qwen3-32B-thinking-Hackathon",
                           help="The Boson AI model to use for language modeling. Default is 'Qwen3-32B-thinking-Hackathon'.")
        parser.add_argument("--boson_llm_api_key", default=None,
                           help="Boson AI API key. If not provided, will use BOSON_API_KEY environment variable.")
        parser.add_argument("--boson_llm_base_url", default="https://hackathon.boson.ai/v1",
                           help="Base URL for Boson AI API. Default is 'https://hackathon.boson.ai/v1'.")
        parser.add_argument("--boson_llm_gen_max_tokens", type=int, default=128,
                           help="Maximum number of tokens to generate. Default is 128.")
        parser.add_argument("--boson_llm_gen_temperature", type=float, default=0.7,
                           help="Temperature for generation. Default is 0.7.")
        parser.add_argument("--boson_llm_gen_top_p", type=float, default=1.0,
                           help="Top-p sampling parameter. Default is 1.0.")
        parser.add_argument("--boson_llm_stream", action="store_true",
                           help="Whether to stream responses. Default is False.")
        parser.add_argument("--boson_llm_user_role", default="user",
                           help="Role for user messages. Default is 'user'.")
        parser.add_argument("--boson_llm_chat_size", type=int, default=1,
                           help="Size of chat history to maintain. Default is 1.")
        parser.add_argument("--boson_llm_init_chat_role", default="system",
                           help="Role for initial chat message. Default is 'system'.")
        parser.add_argument("--boson_llm_init_chat_prompt", default="You are a helpful AI assistant.",
                           help="Initial prompt for the chat. Default is 'You are a helpful AI assistant.'.")
        
        # Boson TTS arguments
        parser.add_argument("--boson_tts_model_name", default="higgs-audio-generation-Hackathon",
                           help="The Boson AI model to use for text-to-speech. Default is 'higgs-audio-generation-Hackathon'.")
        parser.add_argument("--boson_tts_api_key", default=None,
                           help="Boson AI API key. If not provided, will use BOSON_API_KEY environment variable.")
        parser.add_argument("--boson_tts_base_url", default="https://hackathon.boson.ai/v1",
                           help="Base URL for Boson AI API. Default is 'https://hackathon.boson.ai/v1'.")
        parser.add_argument("--boson_tts_voice", default="en_woman",
                           help="Voice to use for speech generation. Available voices: 'belinda', 'broom_salesman', 'chadwick', 'en_man', 'en_woman', 'mabel', 'vex', 'zh_man_sichuan'. Default is 'en_woman'.")
        parser.add_argument("--boson_tts_gen_temperature", type=float, default=1.0,
                           help="Temperature for generation. Default is 1.0.")
        parser.add_argument("--boson_tts_gen_top_p", type=float, default=0.95,
                           help="Top-p sampling parameter. Default is 0.95.")
        parser.add_argument("--boson_tts_gen_top_k", type=int, default=50,
                           help="Top-k sampling parameter. Default is 50.")
        parser.add_argument("--boson_tts_play_steps_s", type=float, default=1.0,
                           help="Play steps in seconds. Default is 1.0.")
        parser.add_argument("--boson_tts_blocksize", type=int, default=512,
                           help="Block size for audio processing. Default is 512.")

        args = parser.parse_args()
    
    # Convert to namespace objects to match the original structure
    class ModuleArgs:
        def __init__(self, args):
            self.mode = args.mode
            self.log_level = args.log_level
    
    class SocketReceiverArgs:
        def __init__(self, args):
            self.recv_host = args.recv_host
            self.recv_port = args.recv_port
            self.chunk_size = args.chunk_size
    
    class SocketSenderArgs:
        def __init__(self, args):
            self.send_host = args.send_host
            self.send_port = args.send_port
    
    class EmptyVADArgs:
        def __init__(self, args):
            self.empty_vad_thresh = args.empty_vad_thresh
            self.empty_vad_sample_rate = args.empty_vad_sample_rate
            self.empty_vad_min_silence_ms = args.empty_vad_min_silence_ms
            self.empty_vad_min_speech_ms = args.empty_vad_min_speech_ms
            self.empty_vad_max_speech_ms = args.empty_vad_max_speech_ms
            self.empty_vad_speech_pad_ms = args.empty_vad_speech_pad_ms
            self.empty_vad_audio_enhancement = args.empty_vad_audio_enhancement
    
    class BosonSTTArgs:
        def __init__(self, args):
            self.boson_stt_model_name = args.boson_stt_model_name
            self.boson_stt_api_key = args.boson_stt_api_key
            self.boson_stt_base_url = args.boson_stt_base_url
            self.boson_stt_gen_max_completion_tokens = args.boson_stt_gen_max_completion_tokens
            self.boson_stt_gen_temperature = args.boson_stt_gen_temperature
    
    class BosonLLMArgs:
        def __init__(self, args):
            self.boson_llm_model_name = args.boson_llm_model_name
            self.boson_llm_api_key = args.boson_llm_api_key
            self.boson_llm_base_url = args.boson_llm_base_url
            self.boson_llm_gen_max_tokens = args.boson_llm_gen_max_tokens
            self.boson_llm_gen_temperature = args.boson_llm_gen_temperature
            self.boson_llm_gen_top_p = args.boson_llm_gen_top_p
            self.boson_llm_stream = args.boson_llm_stream
            self.boson_llm_user_role = args.boson_llm_user_role
            self.boson_llm_chat_size = args.boson_llm_chat_size
            self.boson_llm_init_chat_role = args.boson_llm_init_chat_role
            self.boson_llm_init_chat_prompt = args.boson_llm_init_chat_prompt
    
    class BosonTTSArgs:
        def __init__(self, args):
            self.boson_tts_model_name = args.boson_tts_model_name
            self.boson_tts_api_key = args.boson_tts_api_key
            self.boson_tts_base_url = args.boson_tts_base_url
            self.boson_tts_voice = args.boson_tts_voice
            self.boson_tts_gen_temperature = args.boson_tts_gen_temperature
            self.boson_tts_gen_top_p = args.boson_tts_gen_top_p
            self.boson_tts_gen_top_k = args.boson_tts_gen_top_k
            self.boson_tts_play_steps_s = args.boson_tts_play_steps_s
            self.boson_tts_blocksize = args.boson_tts_blocksize
    
    return (
        ModuleArgs(args),
        SocketReceiverArgs(args),
        SocketSenderArgs(args),
        EmptyVADArgs(args),
        BosonSTTArgs(args),
        BosonLLMArgs(args),
        BosonTTSArgs(args),
    )


def setup_logger(log_level):
    global logger
    logging.basicConfig(
        level=log_level.upper(),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)
    # File logger for turns
    ConversationLogger.set_log_path(os.path.join(Path(__file__).parent, "logs", "turns.log"))


def prepare_all_args(
    module_kwargs,
    empty_vad_handler_kwargs,
    boson_stt_handler_kwargs,
    boson_llm_handler_kwargs,
    boson_tts_handler_kwargs,
):
    # Convert empty VAD arguments (remove prefix)
    empty_vad_handler_kwargs.__dict__ = {
        "thresh": empty_vad_handler_kwargs.empty_vad_thresh,
        "sample_rate": empty_vad_handler_kwargs.empty_vad_sample_rate,
        "min_silence_ms": empty_vad_handler_kwargs.empty_vad_min_silence_ms,
        "min_speech_ms": empty_vad_handler_kwargs.empty_vad_min_speech_ms,
        "max_speech_ms": empty_vad_handler_kwargs.empty_vad_max_speech_ms,
        "speech_pad_ms": empty_vad_handler_kwargs.empty_vad_speech_pad_ms,
        "audio_enhancement": empty_vad_handler_kwargs.empty_vad_audio_enhancement,
    }
    
    # Convert arguments to dictionaries for the handlers
    boson_stt_handler_kwargs.__dict__ = {
        "model_name": boson_stt_handler_kwargs.boson_stt_model_name,
        "api_key": boson_stt_handler_kwargs.boson_stt_api_key,
        "base_url": boson_stt_handler_kwargs.boson_stt_base_url,
        "gen_kwargs": {
            "max_completion_tokens": boson_stt_handler_kwargs.boson_stt_gen_max_completion_tokens,
            "temperature": boson_stt_handler_kwargs.boson_stt_gen_temperature,
        }
    }
    
    boson_llm_handler_kwargs.__dict__ = {
        "model_name": boson_llm_handler_kwargs.boson_llm_model_name,
        "api_key": boson_llm_handler_kwargs.boson_llm_api_key,
        "base_url": boson_llm_handler_kwargs.boson_llm_base_url,
        "gen_kwargs": {
            "max_tokens": boson_llm_handler_kwargs.boson_llm_gen_max_tokens,
            "temperature": boson_llm_handler_kwargs.boson_llm_gen_temperature,
            "top_p": boson_llm_handler_kwargs.boson_llm_gen_top_p,
        },
        "stream": boson_llm_handler_kwargs.boson_llm_stream,
        "user_role": boson_llm_handler_kwargs.boson_llm_user_role,
        "chat_size": boson_llm_handler_kwargs.boson_llm_chat_size,
        "init_chat_role": boson_llm_handler_kwargs.boson_llm_init_chat_role,
        "init_chat_prompt": boson_llm_handler_kwargs.boson_llm_init_chat_prompt,
    }
    
    boson_tts_handler_kwargs.__dict__ = {
        "model_name": boson_tts_handler_kwargs.boson_tts_model_name,
        "api_key": boson_tts_handler_kwargs.boson_tts_api_key,
        "base_url": boson_tts_handler_kwargs.boson_tts_base_url,
        "gen_kwargs": {
            "temperature": boson_tts_handler_kwargs.boson_tts_gen_temperature,
            "top_p": boson_tts_handler_kwargs.boson_tts_gen_top_p,
            "top_k": boson_tts_handler_kwargs.boson_tts_gen_top_k,
        },
        "voice": boson_tts_handler_kwargs.boson_tts_voice,
        "play_steps_s": boson_tts_handler_kwargs.boson_tts_play_steps_s,
        "blocksize": boson_tts_handler_kwargs.boson_tts_blocksize,
    }


def initialize_queues_and_events():
    return {
        "stop_event": Event(),
        "should_listen": Event(),
        "recv_audio_chunks_queue": Queue(),
        "send_audio_chunks_queue": Queue(),
        "spoken_prompt_queue": Queue(),
        "text_prompt_queue": Queue(),
        "lm_response_queue": Queue(),
    }


def build_pipeline(
    module_kwargs,
    socket_receiver_kwargs,
    socket_sender_kwargs,
    empty_vad_handler_kwargs,
    boson_stt_handler_kwargs,
    boson_llm_handler_kwargs,
    boson_tts_handler_kwargs,
    queues_and_events,
):
    stop_event = queues_and_events["stop_event"]
    should_listen = queues_and_events["should_listen"]
    recv_audio_chunks_queue = queues_and_events["recv_audio_chunks_queue"]
    send_audio_chunks_queue = queues_and_events["send_audio_chunks_queue"]
    spoken_prompt_queue = queues_and_events["spoken_prompt_queue"]
    text_prompt_queue = queues_and_events["text_prompt_queue"]
    lm_response_queue = queues_and_events["lm_response_queue"]
    
    if module_kwargs.mode == "local":
        from connections.local_audio_streamer import LocalAudioStreamer

        local_audio_streamer = LocalAudioStreamer(
            input_queue=recv_audio_chunks_queue, output_queue=send_audio_chunks_queue
        )
        
        # Add keyboard listener for press-to-talk (R=start, S=stop)
        keyboard_listener = KeyboardListener(should_listen, start_key='R', stop_key='S')
        keyboard_listener.start()
        
        comms_handlers = [local_audio_streamer]
        # Don't set should_listen initially - wait for key press
    else:
        from connections.socket_receiver import SocketReceiver
        from connections.socket_sender import SocketSender

        comms_handlers = [
            SocketReceiver(
                stop_event,
                recv_audio_chunks_queue,
                should_listen,
                host=socket_receiver_kwargs.recv_host,
                port=socket_receiver_kwargs.recv_port,
                chunk_size=socket_receiver_kwargs.chunk_size,
            ),
            SocketSender(
                stop_event,
                send_audio_chunks_queue,
                host=socket_sender_kwargs.send_host,
                port=socket_sender_kwargs.send_port,
            ),
        ]

    # Use empty VAD handler
    vad = EmptyVADHandler(
        stop_event,
        queue_in=recv_audio_chunks_queue,
        queue_out=spoken_prompt_queue,
        setup_args=(should_listen,),
        setup_kwargs=vars(empty_vad_handler_kwargs),
    )

    # Boson STT handler
    stt = BosonSTTHandler(
        stop_event,
        queue_in=spoken_prompt_queue,
        queue_out=text_prompt_queue,
        setup_kwargs=vars(boson_stt_handler_kwargs),
    )

    # Boson LLM handler
    lm = BosonLLMHandler(
        stop_event,
        queue_in=text_prompt_queue,
        queue_out=lm_response_queue,
        setup_kwargs=vars(boson_llm_handler_kwargs),
    )

    # Boson TTS handler
    tts = BosonTTSHandler(
        stop_event,
        queue_in=lm_response_queue,
        queue_out=send_audio_chunks_queue,
        setup_args=(should_listen,),
        setup_kwargs=vars(boson_tts_handler_kwargs),
    )

    return ThreadManager([*comms_handlers, vad, stt, lm, tts])


def main():
    (
        module_kwargs,
        socket_receiver_kwargs,
        socket_sender_kwargs,
        empty_vad_handler_kwargs,
        boson_stt_handler_kwargs,
        boson_llm_handler_kwargs,
        boson_tts_handler_kwargs,
    ) = parse_arguments()

    setup_logger(module_kwargs.log_level)

    prepare_all_args(
        module_kwargs,
        empty_vad_handler_kwargs,
        boson_stt_handler_kwargs,
        boson_llm_handler_kwargs,
        boson_tts_handler_kwargs,
    )

    queues_and_events = initialize_queues_and_events()

    pipeline_manager = build_pipeline(
        module_kwargs,
        socket_receiver_kwargs,
        socket_sender_kwargs,
        empty_vad_handler_kwargs,
        boson_stt_handler_kwargs,
        boson_llm_handler_kwargs,
        boson_tts_handler_kwargs,
        queues_and_events,
    )

    try:
        console.print("\n[bold green]Pipeline started. Press 'R' to record, 'S' to stop.[/bold green]\n")
        pipeline_manager.start()
    except KeyboardInterrupt:
        console.print("[yellow]Stopping pipeline...[/yellow]")
        pipeline_manager.stop()


if __name__ == "__main__":
    main()

import logging
import os
import sys
import json
from pathlib import Path
from queue import Queue
from threading import Event

from rich.console import Console

# VAD
from VAD.empty_vad_handler import EmptyVADHandler

# STT
from STT.openai_stt_handler import OpenAISTTHandler
from STT.boson_stt_handler import BosonSTTHandler

# LLM
from LLM.openai_llm_handler import OpenAILLMHandler
from LLM.boson_llm_handler import BosonLLMHandler

# TTS
from TTS.openai_tts_handler import OpenAITTSHandler
from TTS.boson_tts_handler import BosonTTSHandler

# IO / utils
from utils.thread_manager import ThreadManager
from utils.keyboard_listener import KeyboardListener
from utils.conversation_logger import ConversationLogger

console = Console()

# Ensure that the necessary NLTK resources are available for sentence tokenization
try:
    import nltk  # type: ignore
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except (LookupError, OSError):
        nltk.download("punkt_tab")
    try:
        nltk.data.find("tokenizers/averaged_perceptron_tagger_eng")
    except (LookupError, OSError):
        nltk.download("averaged_perceptron_tagger_eng")
except Exception:
    # If NLTK is unavailable, streaming sentence chunking will be less effective, but pipeline can run
    pass


def load_config() -> dict:
    """
    Load configuration from a JSON file path provided as the first CLI argument.
    If not provided, try the environment variable PIPELINE_CONFIG.
    If neither is provided, exit with usage help.
    """
    config_path = None
    if len(sys.argv) >= 2 and sys.argv[1].endswith(".json"):
        config_path = sys.argv[1]
    elif os.getenv("PIPELINE_CONFIG"):
        config_path = os.getenv("PIPELINE_CONFIG")

    if not config_path:
        console.print(
            "[red]No config provided.[/red] Usage: python main.py configs/your_config.json\n"
            "Or set env PIPELINE_CONFIG to a config path."
        )
        sys.exit(2)

    config_path = os.path.abspath(config_path)
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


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


def build_comms_handlers(mode: str, queues_and_events: dict, socket_cfg: dict):
    stop_event = queues_and_events["stop_event"]
    should_listen = queues_and_events["should_listen"]
    recv_audio_chunks_queue = queues_and_events["recv_audio_chunks_queue"]
    send_audio_chunks_queue = queues_and_events["send_audio_chunks_queue"]

    handlers = []
    if mode == "local":
        from connections.local_audio_streamer import LocalAudioStreamer

        local_audio_streamer = LocalAudioStreamer(
            input_queue=recv_audio_chunks_queue, output_queue=send_audio_chunks_queue
        )
        handlers.append(local_audio_streamer)

        keyboard_listener = KeyboardListener(should_listen, start_key='R', stop_key='S')
        keyboard_listener.start()
    else:
        # socket mode
        from connections.socket_receiver import SocketReceiver
        from connections.socket_sender import SocketSender

        handlers.extend([
            SocketReceiver(
                stop_event,
                recv_audio_chunks_queue,
                should_listen,
                host=socket_cfg.get("recv_host", "0.0.0.0"),
                port=int(socket_cfg.get("recv_port", 12345)),
                chunk_size=int(socket_cfg.get("chunk_size", 1024)),
            ),
            SocketSender(
                stop_event,
                send_audio_chunks_queue,
                host=socket_cfg.get("send_host", "0.0.0.0"),
                port=int(socket_cfg.get("send_port", 12346)),
            ),
        ])

    return handlers


def build_pipeline_from_config(cfg: dict, queues_and_events: dict) -> ThreadManager:
    stop_event = queues_and_events["stop_event"]
    should_listen = queues_and_events["should_listen"]
    recv_audio_chunks_queue = queues_and_events["recv_audio_chunks_queue"]
    send_audio_chunks_queue = queues_and_events["send_audio_chunks_queue"]
    spoken_prompt_queue = queues_and_events["spoken_prompt_queue"]
    text_prompt_queue = queues_and_events["text_prompt_queue"]
    lm_response_queue = queues_and_events["lm_response_queue"]

    mode = cfg.get("mode", "local").lower()

    socket_cfg = {
        "recv_host": cfg.get("recv_host", "0.0.0.0"),
        "recv_port": cfg.get("recv_port", 12345),
        "send_host": cfg.get("send_host", "0.0.0.0"),
        "send_port": cfg.get("send_port", 12346),
        "chunk_size": cfg.get("chunk_size", 1024),
    }

    comms_handlers = build_comms_handlers(mode, queues_and_events, socket_cfg)

    # VAD
    vad_cfg = {
        "thresh": cfg.get("empty_vad_thresh", 0.3),
        "sample_rate": cfg.get("empty_vad_sample_rate", 16000),
        "min_silence_ms": cfg.get("empty_vad_min_silence_ms", 1000),
        "min_speech_ms": cfg.get("empty_vad_min_speech_ms", 500),
        "max_speech_ms": cfg.get("empty_vad_max_speech_ms", float("inf")),
        "speech_pad_ms": cfg.get("empty_vad_speech_pad_ms", 30),
        "audio_enhancement": cfg.get("empty_vad_audio_enhancement", False),
    }

    vad = EmptyVADHandler(
        stop_event,
        queue_in=recv_audio_chunks_queue,
        queue_out=spoken_prompt_queue,
        setup_args=(should_listen,),
        setup_kwargs=vad_cfg,
    )

    # STT
    stt_provider = cfg.get("stt_provider", "openai").lower()
    if stt_provider == "boson":
        stt = BosonSTTHandler(
            stop_event,
            queue_in=spoken_prompt_queue,
            queue_out=text_prompt_queue,
            setup_kwargs={
                "model_name": cfg.get("stt_model_name", "higgs-audio-understanding-Hackathon"),
                "api_key": cfg.get("stt_api_key"),
                "base_url": cfg.get("stt_base_url", "https://hackathon.boson.ai/v1"),
                "gen_kwargs": cfg.get("stt_gen_kwargs", {}),
            },
        )
    else:
        stt = OpenAISTTHandler(
            stop_event,
            queue_in=spoken_prompt_queue,
            queue_out=text_prompt_queue,
            setup_kwargs={
                "model_name": cfg.get("stt_model_name", "gpt-4o-mini-transcribe"),
                "api_key": cfg.get("stt_api_key"),
                "base_url": cfg.get("stt_base_url"),
                "gen_kwargs": cfg.get("stt_gen_kwargs", {}),
            },
        )

    # LLM
    llm_provider = cfg.get("llm_provider", "openai").lower()
    llm_common_kwargs = {
        "model_name": cfg.get("llm_model_name", "gpt-4o-mini" if llm_provider == "openai" else "Qwen3-32B-thinking-Hackathon"),
        "api_key": cfg.get("llm_api_key"),
        "base_url": cfg.get("llm_base_url", None if llm_provider == "openai" else "https://hackathon.boson.ai/v1"),
        "gen_kwargs": cfg.get("llm_gen_kwargs", {"max_tokens": 128, "temperature": 0.7, "top_p": 1.0}),
        "stream": cfg.get("llm_stream", False),
        "user_role": cfg.get("llm_user_role", "user"),
        "chat_size": int(cfg.get("llm_chat_size", 1)),
        "init_chat_role": cfg.get("llm_init_chat_role", "system"),
        "init_chat_prompt": cfg.get("llm_init_chat_prompt", "You are a helpful AI assistant."),
    }
    if llm_provider == "boson":
        lm = BosonLLMHandler(
            stop_event,
            queue_in=text_prompt_queue,
            queue_out=lm_response_queue,
            setup_kwargs=llm_common_kwargs,
        )
    else:
        lm = OpenAILLMHandler(
            stop_event,
            queue_in=text_prompt_queue,
            queue_out=lm_response_queue,
            setup_kwargs=llm_common_kwargs,
        )

    # TTS
    tts_provider = cfg.get("tts_provider", "openai").lower()
    if tts_provider == "boson":
        tts_kwargs = {
            "model_name": cfg.get("tts_model_name", "higgs-audio-generation-Hackathon"),
            "api_key": cfg.get("tts_api_key"),
            "base_url": cfg.get("tts_base_url", "https://hackathon.boson.ai/v1"),
            "gen_kwargs": cfg.get("tts_gen_kwargs", {"temperature": 1.0, "top_p": 0.95, "top_k": 50}),
            "voice": cfg.get("tts_voice", "en_woman"),
            "play_steps_s": float(cfg.get("tts_play_steps_s", 1.0)),
            "blocksize": int(cfg.get("tts_blocksize", 512)),
            # cloning
            "clone_enabled": bool(cfg.get("tts_clone_enabled", False)),
            "clone_reference_path": cfg.get("tts_clone_reference_path"),
            "clone_reference_transcript": cfg.get("tts_clone_reference_transcript", ""),
            "clone_reference_transcript_path": cfg.get("tts_clone_reference_transcript_path", ""),
            "clone_system_prompt": cfg.get("tts_clone_system_prompt", ""),
        }
        tts = BosonTTSHandler(
            stop_event,
            queue_in=lm_response_queue,
            queue_out=send_audio_chunks_queue,
            setup_args=(should_listen,),
            setup_kwargs=tts_kwargs,
        )
    else:
        tts_kwargs = {
            "model_name": cfg.get("tts_model_name", "tts-1"),
            "api_key": cfg.get("tts_api_key"),
            "base_url": cfg.get("tts_base_url"),
            "gen_kwargs": cfg.get("tts_gen_kwargs", {}),
            "voice": cfg.get("tts_voice", "alloy"),
            "play_steps_s": float(cfg.get("tts_play_steps_s", 1.0)),
            "blocksize": int(cfg.get("tts_blocksize", 512)),
            "stream_chat": bool(cfg.get("tts_stream_chat", False)),
            "stream_speech": bool(cfg.get("tts_stream_speech", False)),
        }
        tts = OpenAITTSHandler(
            stop_event,
            queue_in=lm_response_queue,
            queue_out=send_audio_chunks_queue,
            setup_args=(should_listen,),
            setup_kwargs=tts_kwargs,
        )

    return ThreadManager([*comms_handlers, vad, stt, lm, tts])


def main():
    cfg = load_config()

    # Configure logging
    log_level = cfg.get("log_level", "info").upper()
    logging.basicConfig(level=log_level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    # Reduce noisy logs
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    # File logger for turns
    log_name = cfg.get("log_file", "turns_unified.log")
    ConversationLogger.set_log_path(os.path.join(Path(__file__).parent, "logs", log_name))

    mode = cfg.get("mode", "local").lower()
    if mode == "local":
        console.print("\n[bold green]Unified pipeline (local). Press 'R' to record, 'S' to stop.[/bold green]\n")
    else:
        console.print("\n[bold green]Unified pipeline (socket). Waiting for client connections...[/bold green]\n")

    queues_and_events = initialize_queues_and_events()
    pipeline_manager = build_pipeline_from_config(cfg, queues_and_events)

    try:
        pipeline_manager.start()
    except KeyboardInterrupt:
        pipeline_manager.stop()


if __name__ == "__main__":
    main()



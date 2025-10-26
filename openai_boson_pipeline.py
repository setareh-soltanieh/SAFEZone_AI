import logging
import os
import sys
from pathlib import Path
from queue import Queue
from threading import Event

from VAD.empty_vad_handler import EmptyVADHandler
from STT.openai_stt_handler import OpenAISTTHandler
from LLM.openai_llm_handler import OpenAILLMHandler
from TTS.boson_tts_handler import BosonTTSHandler

from rich.console import Console

from utils.thread_manager import ThreadManager
from utils.keyboard_listener import KeyboardListener
from utils.conversation_logger import ConversationLogger

console = Console()


def parse_arguments():
    import json
    if len(sys.argv) == 2 and sys.argv[1].endswith('.json'):
        config_path = os.path.abspath(sys.argv[1])
        with open(config_path, 'r') as f:
            c = json.load(f)
        class Args:
            mode = c.get("mode", "local")
            log_level = c.get("log_level", "info")
            empty_vad_sample_rate = c.get("empty_vad_sample_rate", 16000)
            openai_stt_model_name = c.get("openai_stt_model_name", "whisper-1")
            openai_stt_max_tokens = c.get("openai_stt_max_tokens", 256)
            openai_llm_model_name = c.get("openai_llm_model_name", "gpt-4o-mini")
            openai_llm_max_tokens = c.get("openai_llm_max_tokens", 128)
            openai_llm_temperature = c.get("openai_llm_temperature", 0.7)
            openai_llm_top_p = c.get("openai_llm_top_p", 1.0)
            openai_llm_stream = c.get("openai_llm_stream", False)
            boson_tts_model_name = c.get("boson_tts_model_name", "higgs-audio-generation-Hackathon")
            boson_tts_voice = c.get("boson_tts_voice", "en_woman")
            boson_tts_play_steps_s = c.get("boson_tts_play_steps_s", 1.0)
            boson_tts_blocksize = c.get("boson_tts_blocksize", 512)
            boson_tts_clone_enabled = c.get("boson_tts_clone_enabled", False)
            boson_tts_clone_reference_path = c.get("boson_tts_clone_reference_path", "")
            boson_tts_clone_reference_transcript = c.get("boson_tts_clone_reference_transcript", "")
            boson_tts_clone_system_prompt = c.get("boson_tts_clone_system_prompt", "")
            boson_tts_clone_reference_transcript_path = c.get("boson_tts_clone_reference_transcript_path", "")
        return Args()
    class Args:
        mode = "local"
        log_level = "info"
        empty_vad_sample_rate = 16000
        openai_stt_model_name = "whisper-1"
        openai_stt_max_tokens = 256
        openai_llm_model_name = "gpt-4o-mini"
        openai_llm_max_tokens = 128
        openai_llm_temperature = 0.7
        openai_llm_top_p = 1.0
        openai_llm_stream = False
        boson_tts_model_name = "higgs-audio-generation-Hackathon"
        boson_tts_voice = "en_woman"
        boson_tts_play_steps_s = 1.0
        boson_tts_blocksize = 512
        boson_tts_clone_enabled = False
        boson_tts_clone_reference_path = ""
        boson_tts_clone_reference_transcript = ""
        boson_tts_clone_system_prompt = ""
        boson_tts_clone_reference_transcript_path = ""
    return Args()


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


def build_pipeline(queues_and_events, args):
    stop_event = queues_and_events["stop_event"]
    should_listen = queues_and_events["should_listen"]
    recv_audio_chunks_queue = queues_and_events["recv_audio_chunks_queue"]
    send_audio_chunks_queue = queues_and_events["send_audio_chunks_queue"]
    spoken_prompt_queue = queues_and_events["spoken_prompt_queue"]
    text_prompt_queue = queues_and_events["text_prompt_queue"]
    lm_response_queue = queues_and_events["lm_response_queue"]

    from connections.local_audio_streamer import LocalAudioStreamer

    local_audio_streamer = LocalAudioStreamer(
        input_queue=recv_audio_chunks_queue, output_queue=send_audio_chunks_queue
    )
    keyboard_listener = KeyboardListener(should_listen, start_key='R', stop_key='S')
    keyboard_listener.start()
    comms_handlers = [local_audio_streamer]

    vad = EmptyVADHandler(
        stop_event,
        queue_in=recv_audio_chunks_queue,
        queue_out=spoken_prompt_queue,
        setup_args=(should_listen,),
        setup_kwargs={"sample_rate": args.empty_vad_sample_rate},
    )

    stt = OpenAISTTHandler(
        stop_event,
        queue_in=spoken_prompt_queue,
        queue_out=text_prompt_queue,
        setup_kwargs={
            "model_name": args.openai_stt_model_name,
            "gen_kwargs": {"max_tokens": args.openai_stt_max_tokens},
        },
    )

    lm = OpenAILLMHandler(
        stop_event,
        queue_in=text_prompt_queue,
        queue_out=lm_response_queue,
        setup_kwargs={
            "model_name": args.openai_llm_model_name,
            "gen_kwargs": {"max_tokens": args.openai_llm_max_tokens, "temperature": args.openai_llm_temperature, "top_p": args.openai_llm_top_p},
            "stream": args.openai_llm_stream,
        },
    )

    tts = BosonTTSHandler(
        stop_event,
        queue_in=lm_response_queue,
        queue_out=send_audio_chunks_queue,
        setup_args=(should_listen,),
        setup_kwargs={
            "model_name": args.boson_tts_model_name,
            "voice": args.boson_tts_voice,
            "play_steps_s": args.boson_tts_play_steps_s,
            "blocksize": args.boson_tts_blocksize,
            "clone_enabled": args.boson_tts_clone_enabled,
            "clone_reference_path": args.boson_tts_clone_reference_path,
            "clone_reference_transcript": args.boson_tts_clone_reference_transcript,
            "clone_system_prompt": args.boson_tts_clone_system_prompt,
            "clone_reference_transcript_path": args.boson_tts_clone_reference_transcript_path,
        },
    )

    return ThreadManager([*comms_handlers, vad, stt, lm, tts])


def main():
    args = parse_arguments()
    logging.basicConfig(
        level=args.log_level.upper(),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    ConversationLogger.set_log_path(os.path.join(Path(__file__).parent, "logs", "turns_openai_boson.log"))
    console.print("\n[bold green]OpenAI (STT+LLM) + Boson (TTS) pipeline. Press 'R' to record, 'S' to stop.[/bold green]\n")

    queues_and_events = initialize_queues_and_events()
    pipeline_manager = build_pipeline(queues_and_events, args)
    try:
        pipeline_manager.start()
    except KeyboardInterrupt:
        pipeline_manager.stop()


if __name__ == "__main__":
    main()



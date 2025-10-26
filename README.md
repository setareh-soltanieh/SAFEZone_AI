## SAFEZone AI — Your AI Therapist for Realistic, Emotionally Intelligent Sessions

This repository provides a unified, configurable speech-to-speech pipeline that lets you mix providers per stage:

- STT (speech-to-text): OpenAI or Boson AI
- LLM (text generation): OpenAI or Boson AI 
- TTS (text-to-speech): OpenAI or Boson AI

You control the combination with a single JSON config passed to `main.py`.

### Presentation Video

Watch the SAFEZone AI presentation: [Presentation Video (Google Drive)](https://drive.google.com/file/d/1CqxBj3Go6H3Opm6P-1mPiUsH8TcX5OJI/view?usp=sharing)

The slide deck is included in this repository as `SAFEZone AI.pptx`.

### What this project represents

We are building an AI-powered online therapy experience that enables users to engage in realistic, emotionally intelligent therapy sessions with virtual therapists. Users begin by completing a short information form about themselves and then select the therapist they’d like to talk to, including familiar TV characters such as Dr. Paul Weston and Dr. Gina Toll from In Treatment, as well as Matthew McConaughey, Keanu Reeves, and Scarlett Johansson.

Once the session begins, our model uses the background information provided in the questionnaire to personalize the experience. During the session, the system leverages Higgs Audio models to analyze the user’s speech, detect emotions and concerns, and generate meaningful responses based on a database of real therapy sessions. The responses are then delivered in the voice and style of the selected therapist. To enhance immersion, we have also built animated avatars for each therapist, creating a realistic and engaging interaction.

Each therapy session is securely recorded in the user’s profile to support personalized follow-up sessions, allowing the AI to grow more empathetic and adaptive over time.

Looking ahead, we envision extending this experience to VR-based therapy sessions, offering users a fully interactive, calming, and accessible mental health environment — one that feels truly human and emotionally supportive.

In production, this server connects to a Unity-based frontend (game engine) that renders an interactive therapist avatar. The avatar mirrors the emotional tone embedded in the TTS output, providing expressive facial and body cues that align with the synthesized voice for a more immersive experience.

We leverage Boson AI’s model capabilities for voice cloning and emotion recognition to deliver familiar, personalized voices and emotionally aware responses. This enhances user trust and comfort by matching the selected therapist’s voice and adapting to the user’s detected emotional state.

To minimize latency and provide a more realtime experience, SAFEZone AI adopts a system design and multi-threaded pipeline approach inspired by the open-source speech-to-speech project from Hugging Face. See: https://github.com/huggingface/speech-to-speech

### Quick Start (local machine)

1) Install dependencies (Python 3.12 recommended):

```bash
pip install -r requirements.txt
```

2) Set API keys as environment variables:

```bash
export OPENAI_API_KEY="<your-openai-key>"
export BOSON_API_KEY="<your-boson-key>"
```

3) Run with one of the example configs:

```bash
python main.py configs/openai_all.json
# or
python main.py configs/openai_stt_llm__boson_tts.json
# or
python main.py configs/boson_stt_tts__openai_llm.json
```

Press 'R' to start recording and 'S' to stop. The pipeline runs locally using your microphone and speakers.

### Socket Mode

To run with external audio clients (instead of local mic/speaker), set `"mode": "socket"` in your config. The app will listen on:

- Receiver (audio in): TCP `recv_host:recv_port` (default `0.0.0.0:12345`)
- Sender (audio out): TCP `send_host:send_port` (default `0.0.0.0:12346`)

### Configuration

All configuration is in one JSON file. Key fields:

- General: `mode`, `log_level`
- VAD: `empty_vad_*` options
- STT: `stt_provider` ("openai" | "boson"), `stt_model_name`, `stt_api_key`, `stt_base_url`, `stt_gen_kwargs`
- LLM: `llm_provider` ("openai" | "boson"), `llm_model_name`, `llm_api_key`, `llm_base_url`, `llm_gen_kwargs`, `llm_stream`, `llm_user_role`, `llm_chat_size`, `llm_init_chat_role`, `llm_init_chat_prompt`
- TTS: `tts_provider` ("openai" | "boson"), `tts_model_name`, `tts_api_key`, `tts_base_url`, `tts_gen_kwargs`, `tts_voice`, `tts_play_steps_s`, `tts_blocksize`, plus optional cloning fields for Boson

Example configs are provided in `configs/`:

- `openai_all.json`: OpenAI for STT + LLM + TTS
- `openai_stt_llm__boson_tts.json`: OpenAI STT/LLM, Boson TTS
- `boson_stt_tts__openai_llm.json`: Boson STT/TTS, OpenAI LLM

Set `PIPELINE_CONFIG` to run without passing the JSON path:

```bash
setx PIPELINE_CONFIG configs/openai_all.json
python main.py
```

### Docker

Build and run with Docker (socket mode recommended inside containers):

```bash
docker build -t therapy-pipeline .
docker run --rm -it \
  -e OPENAI_API_KEY=$OPENAI_API_KEY \
  -e BOSON_API_KEY=$BOSON_API_KEY \
  -e PIPELINE_CONFIG=configs/openai_all.json \
  -p 12345:12345 -p 12346:12346 \
  therapy-pipeline
```

Or use docker-compose:

```bash
docker compose up --build
```

Note: Local audio I/O from inside containers is limited; prefer `mode=socket` in Docker and connect a client to the exposed ports.

### Logs

Conversation turns are logged under `logs/`. You can customize the log filename via `"log_file"` in your config.

### Troubleshooting

- Ensure `OPENAI_API_KEY` and/or `BOSON_API_KEY` are set depending on your provider selection.
- On Windows, run from a terminal that supports keypress capture. Press 'R' to start, 'S' to stop.
- If you see NLTK warnings, the app will attempt to download required resources automatically.

import argparse
import socket
import struct
import numpy as np
import sounddevice as sd
from flask import Flask, request, jsonify
import threading
import time

app = Flask(__name__)

FLASK_PORT = 5004
SAMPLE_RATE = 48000
CHANNELS = 1
FRAME_SAMPLES = 960  # 20 ms at 48 kHz
PAYLOAD_SAMPLES = FRAME_SAMPLES * CHANNELS
HEADER_FMT = "<I"  # seq (uint32 little-endian)
HEADER_SIZE = struct.calcsize(HEADER_FMT)

# Global variables
is_recording = False
recording_thread = None
sock = None
dest = None
stream = None

@app.route('/recording-control', methods=['POST'])
def recording_control():
    """Single endpoint to handle both start and stop recording"""
    global is_recording
    
    data = request.get_json()
    print("Received JSON data:", data)
    
    if not data:
        return jsonify({"status": "error", "message": "No JSON data received"}), 400
    
    action = data.get("action")
    
    if action == "start":
        if not is_recording:
            is_recording = True
            print("Starting microphone recording...")
            start_audio_stream()
            return jsonify({"status": "success", "message": "Recording started", "is_recording": True})
        else:
            return jsonify({"status": "info", "message": "Already recording", "is_recording": True})
    
    elif action == "stop":
        if is_recording:
            is_recording = False
            print("Stopping microphone recording...")
            stop_audio_stream()
            return jsonify({"status": "success", "message": "Recording stopped", "is_recording": False})
        else:
            return jsonify({"status": "info", "message": "No recording to stop", "is_recording": False})
    
    elif action == "status":
        # Optional: Get current recording status
        return jsonify({"status": "success", "is_recording": is_recording})
    
    else:
        return jsonify({"status": "error", "message": f"Unknown action: {action}"}), 400


def start_audio_stream():
    """Start the audio streaming"""
    global stream
    
    seq = 0
    
    def callback(indata, frames, time_info, status):
        nonlocal seq
        if not is_recording:
            return
            
        if status:
            print(f"Audio stream status: {status}")
            
        # float32 [-1,1] -> int16 PCM little-endian
        pcm = np.clip(indata[:, 0], -1.0, 1.0)
        pcm_int16 = (pcm * 32767.0).astype(np.int16)
        
        pkt = struct.pack(HEADER_FMT, seq) + pcm_int16.tobytes(order="C")
        try:
            sock.sendto(pkt, dest)
        except Exception as e:
            # Log but don't stop on network errors
            print(f"Network error: {e}")
            
        seq = (seq + 1) & 0xFFFFFFFF
    
    try:
        # Start the audio stream
        stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            blocksize=FRAME_SAMPLES,
            device=args.device if 'args' in globals() else None,
            callback=callback
        )
        stream.start()
        print(f"Audio stream started. Streaming to {dest}")
    except Exception as e:
        print(f"Error starting audio stream: {e}")
        global is_recording
        is_recording = False


def stop_audio_stream():
    """Stop the audio streaming"""
    global stream
    
    if stream and stream.active:
        stream.stop()
        stream.close()
        stream = None
        print("Audio stream stopped")


def main():
    global sock, dest, args
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", default="127.0.0.1", help="Receiver IP (Unity client)")
    parser.add_argument("--port", type=int, default=50005, help="Receiver UDP port")
    parser.add_argument("--device", default=None, help="Input device name or index (optional)")
    parser.add_argument("--flask-port", type=int, default=FLASK_PORT, help="Flask server port")
    args = parser.parse_args()
    
    # Setup UDP socket for audio streaming
    dest = (args.ip, args.port)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 20)
    
    print(f"Audio will stream to UDP {dest[0]}:{dest[1]}")
    print(f"Flask server starting on port {args.flask_port}")
    
    # Run Flask app
    try:
        app.run(debug=False, host=args.ip, port=args.flask_port, threaded=True)
    except KeyboardInterrupt:
        print("\nShutting down...")
        if is_recording:
            stop_audio_stream()
        sock.close()


if __name__ == "__main__":
    main()
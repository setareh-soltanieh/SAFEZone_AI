import argparse
import socket
import struct
import numpy as np
import sounddevice as sd

SAMPLE_RATE = 48000
CHANNELS = 1
FRAME_SAMPLES = 960  # 20 ms at 48 kHz
PAYLOAD_SAMPLES = FRAME_SAMPLES * CHANNELS
HEADER_FMT = "<I"  # seq (uint32 little-endian)
HEADER_SIZE = struct.calcsize(HEADER_FMT)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", default="127.0.0.1", help="Receiver IP (Unity client)")
    parser.add_argument("--port", type=int, default=50005, help="Receiver UDP port")
    parser.add_argument("--device", default=None, help="Input device name or index (optional)")
    args = parser.parse_args()

    dest = (args.ip, args.port)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 20)

    seq = 0

    def callback(indata, frames, time, status):
        nonlocal seq
        if status:
            # You could log xruns here
            pass
        # float32 [-1,1] -> int16 PCM little-endian
        pcm = np.clip(indata[:, 0], -1.0, 1.0)
        pcm_int16 = (pcm * 32767.0).astype(np.int16)

        pkt = struct.pack(HEADER_FMT, seq) + pcm_int16.tobytes(order="C")
        try:
            sock.sendto(pkt, dest)
        except Exception:
            # Ignore transient network errors to keep audio flowing
            pass
        seq = (seq + 1) & 0xFFFFFFFF

    print(f"Streaming mic -> {dest}  ({SAMPLE_RATE} Hz, mono, 16-bit, {FRAME_SAMPLES} samples/frame)")
    with sd.InputStream(samplerate=SAMPLE_RATE,
                        channels=CHANNELS,
                        dtype="float32",
                        blocksize=FRAME_SAMPLES,
                        device=args.device,
                        callback=callback):
        print("Press Ctrl+C to stop.")
        try:
            sd.sleep(10**9)  # “forever”
        except KeyboardInterrupt:
            print("\nStopping…")

if __name__ == "__main__":
    main()

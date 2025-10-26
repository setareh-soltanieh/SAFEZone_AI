// AudioWebSocketPlayerV2.cs
// Plays raw PCM16 mono chunks coming via WebSocket (matching the Python sender).
// - Expected chunk: 960 samples @ 48 kHz, mono (20 ms)
// - If Unity's output sample rate != 48000, a simple linear resampler is used.

using System;
using System.IO;
using System.Net.WebSockets;
using System.Threading;
using System.Threading.Tasks;
using System.Runtime.CompilerServices;
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public class AudioWebSocketPlayer : MonoBehaviour
{
    [Header("WebSocket")]
    public string serverUrl = "ws://127.0.0.1:8765";
    public int receiveBufferBytes = 4096; // must be >= typical message fragments

    [Header("Stream Format (must match sender)")]
    public int streamSampleRate = 48000;  // Python SAMPLE_RATE
    public int streamChannels = 1;        // Python channels (1 = mono)
    public int chunkSamples = 960;        // Python SAMPLES_PER_CHUNK

    [Header("Jitter / Latency Control")]
    [Tooltip("Ring buffer capacity in samples (mono). 48k = ~1s. 9600 = 200ms.")]
    public int ringBufferCapacitySamples = 9600; // ~200 ms at 48 kHz
    [Tooltip("If buffer exceeds this many samples, drop oldest to keep latency bounded.")]
    public int maxBufferedSamplesBeforeDrop = 12000;

    private ClientWebSocket ws;
    private CancellationTokenSource cts;
    private Task receiveTask;

    // Float ring buffer (mono samples)
    private FloatRingBuffer ring;

    // Resampler state (if Unity SR != stream SR)
    private int unityOutRate;
    private double resamplePhase = 0.0;
    private double resampleRatio = 1.0; // unityOutRate / streamSampleRate

    void Awake()
    {
        var src = GetComponent<AudioSource>();
        src.playOnAwake = true;
        src.loop = true;
    }

    async void OnEnable()
    {
        Application.runInBackground = true;
        unityOutRate = AudioSettings.outputSampleRate;
        resampleRatio = (double)unityOutRate / streamSampleRate;

        ring = new FloatRingBuffer(Math.Max(ringBufferCapacitySamples, chunkSamples * 4));

        ws = new ClientWebSocket();
        cts = new CancellationTokenSource();

        try
        {
            await ws.ConnectAsync(new Uri(serverUrl), cts.Token);
            Debug.Log($"WebSocket connected: {serverUrl}");

            receiveTask = Task.Run(() => ReceiveLoop(ws, cts.Token));
        }
        catch (Exception ex)
        {
            Debug.LogError("WebSocket connect failed: " + ex.Message);
        }
    }

    void OnAudioFilterRead(float[] data, int channelsFromUnity)
    {
        // Unity asks for N interleaved samples (frames * channels).
        // We’ll provide audio by:
        //   - reading mono from ring buffer (at stream SR),
        //   - resampling (if needed) to Unity SR,
        //   - duplicating to all output channels.

        int total = data.Length;
        int frames = total / channelsFromUnity;

        if (Math.Abs(resampleRatio - 1.0) < 1e-6)
        {
            // Same sample rate: just read frames from ring and duplicate to channels.
            // Need 'frames' mono samples.
            var temp = TempArrayPool<float>.Rent(frames);
            int got = ring.Read(temp, 0, frames);
            if (got < frames)
            {
                // underrun: zero the tail
                Array.Clear(temp, got, frames - got);
            }

            // mono -> N channels
            int i = 0;
            for (int n = 0; n < frames; n++)
            {
                float s = temp[n];
                for (int c = 0; c < channelsFromUnity; c++)
                    data[i++] = s;
            }

            TempArrayPool<float>.Return(temp);
        }
        else
        {
            // Resample using simple linear interpolation from stream SR -> Unity SR
            // How many source samples do we roughly need?
            // frames (dst frames) at unityOutRate requires frames / resampleRatio source samples.
            int approxSrcNeeded = (int)Math.Ceiling(frames / resampleRatio) + 4;
            var srcTemp = TempArrayPool<float>.Rent(approxSrcNeeded);
            int got = ring.Read(srcTemp, 0, approxSrcNeeded);
            if (got == 0)
            {
                // full underrun
                Array.Clear(data, 0, data.Length);
                TempArrayPool<float>.Return(srcTemp);
                return;
            }

            int outIndex = 0;
            for (int n = 0; n < frames; n++)
            {
                double srcPos = resamplePhase; // fractional index into srcTemp
                int i0 = (int)srcPos;
                int i1 = i0 + 1;

                float s0 = (i0 < got) ? srcTemp[i0] : 0f;
                float s1 = (i1 < got) ? srcTemp[i1] : s0;
                float frac = (float)(srcPos - i0);
                float sample = s0 + (s1 - s0) * frac;

                // write to all channels
                for (int c = 0; c < channelsFromUnity; c++)
                    data[outIndex++] = sample;

                resamplePhase += 1.0 / resampleRatio;

                // When phase exceeds what we've got, advance ring: we already consumed.
                // We don’t actually "put back" anything—since we pre-read, we just clamp.
                // If we run beyond 'got - 2', the samples after will be zero (handled above).
            }

            // Keep phase bounded by the number of source samples we just used
            // (phase is relative to this batch).
            if (resamplePhase >= got) resamplePhase -= got;

            TempArrayPool<float>.Return(srcTemp);
        }
    }

    async Task ReceiveLoop(ClientWebSocket socket, CancellationToken token)
    {
        var buffer = new byte[receiveBufferBytes];

        try
        {
            while (socket.State == WebSocketState.Open && !token.IsCancellationRequested)
            {
                WebSocketReceiveResult result;
                using var msg = new MemoryStream();
                do
                {
                    var seg = new ArraySegment<byte>(buffer);
                    result = await socket.ReceiveAsync(seg, token);
                    if (result.MessageType == WebSocketMessageType.Close)
                    {
                        await socket.CloseAsync(WebSocketCloseStatus.NormalClosure, "Closed by server", token);
                        return;
                    }
                    msg.Write(buffer, 0, result.Count);
                } while (!result.EndOfMessage);

                // Convert PCM16 LE -> float mono
                byte[] data = msg.ToArray();
                int samples = data.Length / 2;
                if (samples == 0) continue;

                // If buffer is getting too full, drop oldest to keep latency bounded
                if (ring.Count > maxBufferedSamplesBeforeDrop)
                {
                    int toDrop = Math.Min(ring.Count - maxBufferedSamplesBeforeDrop + samples, ring.Count);
                    ring.Drop(toDrop);
                }

                // Fast convert with unsafe BitConverter assumptions (little-endian)
                // s / 32768f to map [-32768,32767] -> [-1,1)
                var ftemp = TempArrayPool<float>.Rent(samples);
                int o = 0;
                for (int i = 0; i < data.Length; i += 2)
                {
                    short s = (short)(data[i] | (data[i + 1] << 8));
                    ftemp[o++] = Mathf.Clamp(s / 32768f, -1f, 1f);
                }

                ring.Write(ftemp, 0, samples);
                TempArrayPool<float>.Return(ftemp);
            }
        }
        catch (OperationCanceledException) { /* normal on shutdown */ }
        catch (Exception ex)
        {
            Debug.LogError("ReceiveLoop error: " + ex.Message);
        }
    }

    async void OnDisable()
    {
        try
        {
            cts?.Cancel();
            if (ws != null && ws.State == WebSocketState.Open)
                await ws.CloseAsync(WebSocketCloseStatus.NormalClosure, "Client closing", CancellationToken.None);
            if (receiveTask != null) await receiveTask;
        }
        catch { /* ignore */ }
        finally
        {
            ws?.Dispose();
            cts?.Dispose();
        }
    }

    // --------- Helpers ---------

    // A minimal threadsafe single-producer/single-consumer ring buffer for floats.
    // Producer: WebSocket receive thread. Consumer: Unity audio thread.
    private sealed class FloatRingBuffer
    {
        private readonly float[] buf;
        private int head = 0; // write
        private int tail = 0; // read
        private int count = 0;
        private readonly object gate = new object();

        public int Capacity => buf.Length;
        public int Count { get { lock (gate) return count; } }

        public FloatRingBuffer(int capacity)
        {
            if (capacity <= 0) capacity = 1024;
            buf = new float[capacity];
        }

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public int Write(float[] src, int offset, int len)
        {
            lock (gate)
            {
                int written = 0;
                while (written < len && count < buf.Length)
                {
                    buf[head] = src[offset + written];
                    head = (head + 1) % buf.Length;
                    count++;
                    written++;
                }
                return written; // if full, we silently drop remainder (caller can pre-drop)
            }
        }

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public int Read(float[] dst, int offset, int len)
        {
            lock (gate)
            {
                int read = 0;
                while (read < len && count > 0)
                {
                    dst[offset + read] = buf[tail];
                    tail = (tail + 1) % buf.Length;
                    count--;
                    read++;
                }
                return read;
            }
        }

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public int Drop(int len)
        {
            lock (gate)
            {
                int drop = Math.Min(len, count);
                tail = (tail + drop) % buf.Length;
                count -= drop;
                return drop;
            }
        }
    }

    // Tiny array pool to avoid per-callback allocations
    private static class TempArrayPool<T>
    {
        [ThreadStatic] private static T[] _arr;
        public static T[] Rent(int minLen)
        {
            if (_arr == null || _arr.Length < minLen) _arr = new T[Mathf.NextPowerOfTwo(Math.Max(256, minLen))];
            return _arr;
        }
        public static void Return(T[] _) { /* no-op: thread static */ }
    }
}

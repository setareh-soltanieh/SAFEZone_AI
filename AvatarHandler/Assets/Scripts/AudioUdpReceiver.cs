using System;
using System.Collections.Concurrent;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public class AudioUdpReceiver : MonoBehaviour
{
    [Header("Network")]
    public int listenPort = 50005;

    [Header("Audio Format (must match sender)")]
    public int sampleRate = 48000;
    public int channels = 1;
    public int frameSamples = 960; // 20ms at 48k

    private UdpClient udp;
    private Thread recvThread;
    private volatile bool running;

    private readonly ConcurrentQueue<float> sampleQueue = new ConcurrentQueue<float>();
    private float[] convertBuf;

    private AudioSource audioSource;
    private const int HeaderSize = 4;

    private bool loggedFirstPacket = false;
    [Header("Meter")]
    [Range(0f, 1f)] public float meterSmoothing = 0.08f;  // 0 = raw, 1 = very slow
    private volatile float _meterRms;                      // written on audio thread
    public float MeterRms => _meterRms;  
    void Awake()
    {
        Application.runInBackground = true;
        audioSource = GetComponent<AudioSource>();
        convertBuf = new float[frameSamples * channels];

        // Create a tiny silent clip to ensure the audio pipeline pulls data (so OnAudioFilterRead fires).
        var silent = AudioClip.Create("SilenceDriver", sampleRate, Mathf.Max(1, channels), sampleRate, false);
        var zeros = new float[sampleRate * Mathf.Max(1, channels)]; // 1s silence
        silent.SetData(zeros, 0);

        audioSource.clip = silent;
        audioSource.loop = true;
        audioSource.playOnAwake = false; // we'll call Play() explicitly
    }

    void OnEnable()
    {
        StartReceiver();
        // Start audio pull
        audioSource.Play();
    }

    void OnDisable()
    {
        StopReceiver();
        audioSource.Stop();
        while (sampleQueue.TryDequeue(out _)) { }
    }

    private void StartReceiver()
    {
        if (running) return;
        try
        {
            udp = new UdpClient(listenPort);
            udp.Client.ReceiveBufferSize = 1 << 20;
            running = true;
            recvThread = new Thread(ReceiveLoop) { IsBackground = true, Name = "UDP Audio Receiver" };
            recvThread.Start();
            Debug.Log($"Listening for UDP audio on port {listenPort} …");
        }
        catch (Exception ex)
        {
            Debug.LogError("Failed to bind UDP socket: " + ex);
            running = false;
        }
    }

    private void StopReceiver()
    {
        running = false;
        try { udp?.Close(); } catch { }
        udp = null;
        if (recvThread != null && recvThread.IsAlive)
        {
            try { recvThread.Join(200); } catch { }
            recvThread = null;
        }
    }

    private void ReceiveLoop()
    {
        IPEndPoint any = new IPEndPoint(IPAddress.Parse("127.0.0.1"), listenPort);

        uint lastSeq = 0;
        bool haveSeq = false;

        while (running)
        {
            byte[] buf;
            try
            {
                buf = udp.Receive(ref any);
            }
            catch (SocketException)
            {
                if (!running) break;
                continue;
            }
            catch (ObjectDisposedException) { break; }

            if (buf.Length < HeaderSize) continue;

            if (!loggedFirstPacket)
            {
                loggedFirstPacket = true;
                Debug.Log($"First UDP audio packet received from {any.Address}:{any.Port} (bytes={buf.Length})");
            }

            uint seq = BitConverter.ToUInt32(buf, 0);
            if (haveSeq && unchecked(seq - lastSeq) != 1)
                Debug.LogWarning($"Packet gap/reorder: got {seq}, expected {lastSeq + 1}");
            haveSeq = true; lastSeq = seq;

            int payloadBytes = buf.Length - HeaderSize;
            int samples = payloadBytes / 2;
            if (samples == 0) continue;

            if (convertBuf.Length < samples)
                convertBuf = new float[samples];

            int bi = HeaderSize;
            for (int i = 0; i < samples; i++, bi += 2)
            {
                short s = (short)(buf[bi] | (buf[bi + 1] << 8));
                convertBuf[i] = s / 32767.0f;
            }
            for (int i = 0; i < samples; i++)
                sampleQueue.Enqueue(convertBuf[i]);
        }
    }

    private float[] tempMono = Array.Empty<float>();

    
    
    private void OnAudioFilterRead(float[] data, int channelsOut)
    {
        int needed = data.Length;

        // Duplicate mono to stereo if needed
        if (channelsOut == 2 && channels == 1)
        {
            int monoNeeded = data.Length / 2;
            EnsureTemp(monoNeeded);
            for (int i = 0; i < monoNeeded; i++)
                tempMono[i] = sampleQueue.TryDequeue(out float v) ? v : 0f;

            int di = 0;
            for (int i = 0; i < monoNeeded; i++)
            {
                float v = tempMono[i];
                data[di++] = v;
                data[di++] = v;
            }
        }
        else
        {
            for (int i = 0; i < data.Length; i++)
                data[i] = sampleQueue.TryDequeue(out float v) ? v : 0f;
        }
        

        // (keep your prebuffer logic and queue-dequeue filling into 'data' exactly as you have it)

        // --- NEW: compute RMS of the samples we just wrote to output ---
        double sum = 0.0;
        for (int i = 0; i < needed; i++)
            sum += (double)data[i] * (double)data[i];

        float frameRms = (needed > 0) ? Mathf.Sqrt((float)(sum / needed)) : 0f;

        // Exponential smoothing on the audio thread
        // meterSmoothing is an "alpha": higher = smoother/slower
        float alpha = Mathf.Clamp01(meterSmoothing);
        _meterRms = Mathf.Lerp(frameRms, _meterRms, alpha);
        
        
        string dd = "";
        for (int i = 0; i < data.Length; i++)
        {
            dd += data[i].ToString("F2") + " ";
        }
        Debug.Log("OnAudioFilterRead: " + dd);
    }

    private void EnsureTemp(int n)
    {
        if (tempMono.Length < n) tempMono = new float[n];
    }
}

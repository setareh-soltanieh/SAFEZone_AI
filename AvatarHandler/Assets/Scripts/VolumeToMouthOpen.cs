using System;
using UnityEngine;

public class VolumeToMouthOpen : MonoBehaviour
{
    [Header("Bind these")]
    public SkinnedMeshRenderer faceRenderer;
    public int mouthOpenBlendshapeIndex = 0;  // set to your "jaw open" blendshape
    public AudioUdpReceiver udpReceiver;      // reference your receiver in the Inspector

    [Header("Response")]
    [Range(0f, 200f)] public float gain = 120f;     // amplitude sensitivity
    [Range(0f, 1f)]  public float smooth = 0.2f;    // 0 = snappy, 1 = very smooth
    [Range(0f, 0.05f)] public float noiseFloor = 0.003f; // ignore tiny room noise
    [Range(0f, 200f)] public float maxOpen = 100f;  // blendshape weight cap

    private float _smoothed;

    void Update()
    {
        if (udpReceiver == null || faceRenderer == null) return;

        // Pull the smoothed RMS from the receiver (already thread-safe enough for this use)
        float rms = Mathf.Max(0f, udpReceiver.MeterRms - noiseFloor);

        // Map to blendshape weight
        float target = Mathf.Clamp01(rms * gain) * maxOpen;

        // Frame-rate–independent smoothing
        float k = 1f - Mathf.Pow(1f - Mathf.Clamp01(smooth), Time.deltaTime * 60f);
        _smoothed = Mathf.Lerp(_smoothed, target, k);

        faceRenderer.SetBlendShapeWeight(mouthOpenBlendshapeIndex, _smoothed);
    }
}
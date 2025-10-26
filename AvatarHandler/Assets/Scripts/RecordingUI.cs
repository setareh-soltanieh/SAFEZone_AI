using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class RecordingUI : MonoBehaviour
{
    [Header("UI References")]
    [SerializeField] private Button recordButton;
    [SerializeField] private TextMeshProUGUI recordButtonText;
    [SerializeField] private Image recordIndicator;
    [SerializeField] private Color recordingColor = Color.red;
    [SerializeField] private Color notRecordingColor = Color.gray;
    
    [Header("Components")]
    [SerializeField] private MicControl micControl;
    
    private void Start()
    {
        // Get MicControl component if not assigned
        if (micControl == null)
        {
            micControl = FindObjectOfType<MicControl>();
        }
        
        // Setup button listener
        if (recordButton != null)
        {
            recordButton.onClick.AddListener(OnRecordButtonClicked);
        }
        
        // Initial UI state
        UpdateUI();
    }
    
    private void Update()
    {
        // Update UI based on recording state
        UpdateUI();
    }
    
    private void OnRecordButtonClicked()
    {
        if (micControl != null)
        {
            micControl.ToggleRecording();
        }
    }
    
    private void UpdateUI()
    {
        if (micControl == null) return;
        
        bool isRecording = micControl.IsRecording;
        
        // Update button text
        if (recordButtonText != null)
        {
            recordButtonText.text = isRecording ? "Stop Recording" : "Start Recording";
        }
        
        // Update indicator color
        if (recordIndicator != null)
        {
            recordIndicator.color = isRecording ? recordingColor : notRecordingColor;
        }
        
        // Optional: Add pulsing animation when recording
        if (isRecording && recordIndicator != null)
        {
            float pulse = Mathf.PingPong(Time.time * 2f, 1f);
            Color currentColor = recordIndicator.color;
            currentColor.a = 0.5f + (pulse * 0.5f);
            recordIndicator.color = currentColor;
        }
    }
    
    private void OnDestroy()
    {
        // Clean up button listener
        if (recordButton != null)
        {
            recordButton.onClick.RemoveListener(OnRecordButtonClicked);
        }
    }
}
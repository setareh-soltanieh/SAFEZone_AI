using System;
using UnityEngine;
using UnityEngine.Networking;
using System.Collections;

public class MicControl : MonoBehaviour
{
    [Header("Server Configuration")]
    [SerializeField] private string serverIP = "127.0.0.1";
    [SerializeField] private int serverPort = 5004; // Flask server port
    
    [Header("Recording Status")]
    [SerializeField] private bool isRecording = false;
    
    private string serverURL;
    
    // Public property to check recording status
    public bool IsRecording => isRecording;
    
    private void Awake()
    {
        // Build the server URL
        serverURL = $"http://{serverIP}:{serverPort}";
    }
    
    /// <summary>
    /// Toggle recording on/off
    /// </summary>
    public void ToggleRecording()
    {
        if (isRecording)
        {
            StopRecording();
        }
        else
        {
            StartRecording();
        }
    }
    
    /// <summary>
    /// Start recording
    /// </summary>
    public void StartRecording()
    {
        SendRecordingCommand("start");
    }
    
    /// <summary>
    /// Stop recording
    /// </summary>
    public void StopRecording()
    {
        SendRecordingCommand("stop");
    }
    
    /// <summary>
    /// Get current recording status from server
    /// </summary>
    public void GetRecordingStatus()
    {
        SendRecordingCommand("status");
    }
    
    /// <summary>
    /// Single function to handle all recording commands
    /// </summary>
    /// <param name="action">The action to perform: "start", "stop", or "status"</param>
    private void SendRecordingCommand(string action)
    {
        StartCoroutine(SendRecordingRequest(action));
    }
    
    /// <summary>
    /// Coroutine to send recording command to the server
    /// </summary>
    private IEnumerator SendRecordingRequest(string action)
    {
        string url = serverURL + "/recording-control";
        
        // Create JSON payload
        RecordingCommand command = new RecordingCommand { action = action };
        string jsonData = JsonUtility.ToJson(command);
        
        // Create UnityWebRequest
        UnityWebRequest request = new UnityWebRequest(url, "POST");
        
        // Set up the request
        byte[] jsonToSend = new System.Text.UTF8Encoding().GetBytes(jsonData);
        request.uploadHandler = new UploadHandlerRaw(jsonToSend);
        request.downloadHandler = new DownloadHandlerBuffer();
        request.SetRequestHeader("Content-Type", "application/json");
        
        // Send the request
        yield return request.SendWebRequest();
        
        // Handle the response
        if (request.result == UnityWebRequest.Result.Success)
        {
            Debug.Log($"Recording command '{action}' succeeded: {request.downloadHandler.text}");
            
            // Parse the response
            try
            {
                RecordingResponse response = JsonUtility.FromJson<RecordingResponse>(request.downloadHandler.text);
                
                // Update local recording status if provided
                if (response.is_recording.HasValue)
                {
                    isRecording = response.is_recording.Value;
                    Debug.Log("response: "+ isRecording);

                }
                
                // Handle different response statuses
                switch (response.status)
                {
                    case "success":
                        OnRecordingCommandSuccess(action, response.message);
                        break;
                    case "info":
                        Debug.LogWarning($"Recording info: {response.message}");
                        break;
                    case "error":
                        Debug.LogError($"Recording error: {response.message}");
                        break;
                }
            }
            catch (Exception e)
            {
                Debug.LogError($"Failed to parse response: {e.Message}");
            }
        }
        else
        {
            Debug.LogError($"Recording command '{action}' failed: {request.error}");
            OnRecordingCommandError(action, request.error);
        }
    }
    
    /// <summary>
    /// Called when a recording command succeeds
    /// </summary>
    private void OnRecordingCommandSuccess(string action, string message)
    {
        switch (action)
        {
            case "start":
                Debug.Log("Recording started successfully");
                isRecording = true;
                // You can add UI updates or events here
                break;
            case "stop":
                Debug.Log("Recording stopped successfully");
                isRecording = false;
                // You can add UI updates or events here
                break;
            case "status":
                Debug.Log($"Recording status: {(isRecording ? "Recording" : "Not recording")}");
                break;
        }
    }
    
    /// <summary>
    /// Called when a recording command fails
    /// </summary>
    private void OnRecordingCommandError(string action, string error)
    {
        // Handle errors - you can show UI notifications here
        Debug.LogError($"Failed to {action} recording: {error}");
    }
    
    /// <summary>
    /// JSON structure for sending commands
    /// </summary>
    [Serializable]
    private class RecordingCommand
    {
        public string action;
    }
    
    /// <summary>
    /// JSON structure for receiving responses
    /// </summary>
    [Serializable]
    private class RecordingResponse
    {
        public string status;
        public string message;
        public bool? is_recording;  // Nullable bool in C#
    }
}
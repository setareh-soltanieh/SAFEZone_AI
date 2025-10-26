using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;
using System.Collections;


using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;
using System.Collections;

/// <summary>
/// Singleton AppManager that handles global application state
/// </summary>
public class AppManager : MonoBehaviour
{
    private static AppManager _instance;
    public static AppManager Instance
    {
        get
        {
            if (_instance == null)
            {
                _instance = FindObjectOfType<AppManager>();
                if (_instance == null)
                {
                    GameObject go = new GameObject("AppManager");
                    _instance = go.AddComponent<AppManager>();
                    DontDestroyOnLoad(go);
                }
            }
            return _instance;
        }
    }

    [Header("Server Configuration")]
    [SerializeField] private string serverIP = "127.0.0.1";
    [SerializeField] private int serverPort = 5004;
    
    [Header("Current Session Data")]
    public TherapistProfile selectedTherapist;
    [SerializeField] private TherapyType selectedTherapyType;
    public List<Question> completedQuestions;
    [SerializeField] private UserProfile currentUser;
    
    // Events
    public event Action<TherapistProfile> OnTherapistSelected;
    public event Action<TherapyType> OnTherapyTypeChanged;
    public event Action<QuestionnaireData> OnQuestionnaireSubmitted;
    public event Action<bool> OnQuestionnaireSubmissionComplete;
    
    // Properties
    public TherapistProfile SelectedTherapist => selectedTherapist;
    public TherapyType SelectedTherapyType => selectedTherapyType;

    public UserProfile CurrentUser => currentUser;
    
    // The submission endpoint URL for ClientInfoSender's format
    public string ServerSubmissionURL => $"http://{serverIP}:{serverPort}/submit-questionnaire";
    
    private void Awake()
    {
        if (_instance != null && _instance != this)
        {
            Destroy(gameObject);
            return;
        }
        
        _instance = this;
        DontDestroyOnLoad(gameObject);
        
        Initialize();
    }
    
    private void Initialize()
    {

        currentUser = new UserProfile();
    }
    
    /// <summary>
    /// Set the selected therapist
    /// </summary>
    public void SetSelectedTherapist(TherapistProfile therapist)
    {
        selectedTherapist = therapist;
        OnTherapistSelected?.Invoke(therapist);
        Debug.Log($"Selected therapist: {therapist?.name}");
    }
    
    /// <summary>
    /// Set the therapy type
    /// </summary>
    public void SetTherapyType(TherapyType therapyType)
    {
        selectedTherapyType = therapyType;
        OnTherapyTypeChanged?.Invoke(therapyType);
        Debug.Log($"Selected therapy type: {therapyType}");
    }
    
    /// <summary>
    /// Submit questionnaire to server using the format expected by the Python server.
    /// This method is now the centralized submission handler.
    /// </summary>
    public void SubmitQuestionnaire()
    {
        if (SelectedTherapist == null || completedQuestions == null || completedQuestions.Count == 0)
        {
            Debug.LogError("Cannot submit: No therapist selected.");
            OnQuestionnaireSubmissionComplete?.Invoke(false);
            return;
        }
        
        // 1. Convert C# objects to the server's expected JSON format (SubmissionPayload)
        SubmissionPayload payload = CreateSubmissionPayload(SelectedTherapist, completedQuestions);

        // 2. Convert payload to JSON string
        string jsonPayload = JsonUtility.ToJson(payload);

        Debug.Log("Submitting JSON payload: " + jsonPayload);
        
        // 3. Send the JSON to the server
        StartCoroutine(SendQuestionnaireDataToServer(jsonPayload));
    }
    
    /// <summary>
    /// Combines therapist and questionnaire data into the SubmissionPayload structure.
    /// </summary>
    private SubmissionPayload CreateSubmissionPayload(TherapistProfile therapistData, List<Question> questions)
    {
        // Convert TherapistProfile to the simplified submission format
        TherapistSubmission therapistSub = new TherapistSubmission
        {
            id = therapistData.id,
            name = therapistData.name,
            specialization = therapistData.specialization
        };

        // Convert Question list to the submission format
        List<QuestionSubmission> qSubs = new List<QuestionSubmission>();
        foreach (var q in questions)
        {
            qSubs.Add(new QuestionSubmission
            {
                question = q.prompt,
                answer = q.answer 
            });
        }

        // Create the final payload
        SubmissionPayload payload = new SubmissionPayload
        {
            therapist = therapistSub,
            questionnaire = qSubs,
            timestamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"),
            userId = CurrentUser.userId // Use the user ID from AppManager
        };

        return payload;
    }
    
    /// <summary>
    /// Coroutine to send questionnaire data to server
    /// </summary>
    private IEnumerator SendQuestionnaireDataToServer(string jsonData)
    {
        MenuManager.Instance.ShowLoading(true, "Submitting data...");
        
        UnityWebRequest request = new UnityWebRequest(ServerSubmissionURL, "POST");
        byte[] jsonToSend = new System.Text.UTF8Encoding().GetBytes(jsonData);
        request.uploadHandler = new UploadHandlerRaw(jsonToSend);
        request.downloadHandler = new DownloadHandlerBuffer();
        request.SetRequestHeader("Content-Type", "application/json");
        
        yield return request.SendWebRequest();
        
        MenuManager.Instance.ShowLoading(false);
        
        if (request.result == UnityWebRequest.Result.Success)
        {
            Debug.Log($"Questionnaire submitted successfully: {request.downloadHandler.text}");
            OnQuestionnaireSubmissionComplete?.Invoke(true);
        }
        else
        {
            Debug.LogError($"Failed to submit questionnaire: {request.error}");
            OnQuestionnaireSubmissionComplete?.Invoke(false);
            MenuManager.Instance.ShowNotification("Submission failed. Check server connection.", 3f);
        }
    }
    
    // ... (rest of AppManager methods remain the same) ...

    /// <summary>
    /// Set user profile
    /// </summary>
    public void SetUserProfile(string userId, string userName)
    {
        currentUser.userId = userId;
        currentUser.userName = userName;
    }
    
    /// <summary>
    /// Clear session data
    /// </summary>
    public void ClearSession()
    {
        selectedTherapist = null;
        selectedTherapyType = TherapyType.None;
        completedQuestions = new List<Question>();
        Debug.Log("Session cleared");
    }
}

// ... (TherapyType, TherapistProfile, QuestionnaireData, QuestionAnswer, QuestionType, UserProfile, and SessionData structs/classes remain the same) ...

/// <summary>
/// Therapy types available
/// </summary>
[Serializable]
public enum TherapyType
{
    None,
    CognitiveBehavioral,
    Psychodynamic,
    Humanistic,
    Mindfulness,
    FamilyTherapy,
    GroupTherapy,
    ArtTherapy,
    MusicTherapy
}

/// <summary>
/// Therapist profile data
/// </summary>
[Serializable]
public class TherapistProfile
{
    public string id;
    public string name;
    public string description;
    public string specialization;
    public int yearsOfExperience;
    public float rating;
    public Sprite profileImage;
    public List<string> languages;
    public List<TherapyType> therapyTypes;
    
    public TherapistProfile()
    {
        languages = new List<string>();
        therapyTypes = new List<TherapyType>();
    }
}

/// <summary>
/// Questionnaire data structure
/// </summary>
[Serializable]
public class QuestionnaireData
{
    public List<QuestionAnswer> answers;
    public string additionalNotes;
    public DateTime submissionDate;
    
    public QuestionnaireData()
    {
        answers = new List<QuestionAnswer>();
        submissionDate = DateTime.Now;
    }
    
    public void AddAnswer(string question, string answer, QuestionType type)
    {
        answers.Add(new QuestionAnswer
        {
            question = question,
            answer = answer,
            questionType = type
        });
    }
}

/// <summary>
/// Individual question-answer pair
/// </summary>
[Serializable]
public class QuestionAnswer
{
    public string question;
    public string answer;
    public QuestionType questionType;
}

/// <summary>
/// Question types for the questionnaire
/// </summary>
[Serializable]
public enum QuestionType
{
    Text,
    MultipleChoice,
    Scale,
    YesNo
}

/// <summary>
/// User profile data
/// </summary>
[Serializable]
public class UserProfile
{
    public string userId;
    public string userName;
    public string email;
    public int age;
    public string gender;
    
    public UserProfile()
    {
        userId = Guid.NewGuid().ToString();
        userName = "Guest User";
    }
}

/// <summary>
/// Complete session data to send to server
/// </summary>
[Serializable]
public class SessionData
{
    public string timestamp;
    public string therapistId;
    public string therapistName;
    public string therapyType;
    public string userId;
    public string userName;
    public QuestionnaireData questionnaire;
}

[System.Serializable]
public struct QuestionSubmission
{
    public string question;
    public int answer;
}

/// <summary>
/// Simplified therapist data structure for submission.
/// </summary>
[System.Serializable]
public struct TherapistSubmission
{
    public string id;
    public string name;
    public string specialization;
}

/// <summary>
/// The main payload structure for the entire submission.
/// </summary>
[System.Serializable]
public struct SubmissionPayload
{
    public TherapistSubmission therapist;
    public List<QuestionSubmission> questionnaire;
    public string timestamp;
    public string userId;
}
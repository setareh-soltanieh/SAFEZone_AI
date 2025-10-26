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
    [SerializeField] private TherapistProfile selectedTherapist;
    [SerializeField] private TherapyType selectedTherapyType;
    [SerializeField] private QuestionnaireData currentQuestionnaire;
    [SerializeField] private UserProfile currentUser;
    
    // Events
    public event Action<TherapistProfile> OnTherapistSelected;
    public event Action<TherapyType> OnTherapyTypeChanged;
    public event Action<QuestionnaireData> OnQuestionnaireSubmitted;
    public event Action<bool> OnQuestionnaireSubmissionComplete;
    
    // Properties
    public TherapistProfile SelectedTherapist => selectedTherapist;
    public TherapyType SelectedTherapyType => selectedTherapyType;
    public QuestionnaireData CurrentQuestionnaire => currentQuestionnaire;
    public UserProfile CurrentUser => currentUser;
    public string ServerURL => $"http://{serverIP}:{serverPort}";
    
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
        // Initialize default data
        currentQuestionnaire = new QuestionnaireData();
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
    /// Submit questionnaire to server
    /// </summary>
    public void SubmitQuestionnaire(QuestionnaireData questionnaire)
    {
        currentQuestionnaire = questionnaire;
        StartCoroutine(SendQuestionnaireToServer(questionnaire));
    }
    
    /// <summary>
    /// Coroutine to send questionnaire data to server
    /// </summary>
    private IEnumerator SendQuestionnaireToServer(QuestionnaireData questionnaire)
    {
        string url = ServerURL + "/submit-questionnaire";
        
        // Create session data with all relevant information
        SessionData sessionData = new SessionData
        {
            timestamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"),
            therapistId = selectedTherapist?.id ?? "",
            therapistName = selectedTherapist?.name ?? "",
            therapyType = selectedTherapyType.ToString(),
            userId = currentUser.userId,
            userName = currentUser.userName,
            questionnaire = questionnaire
        };
        
        string jsonData = JsonUtility.ToJson(sessionData, true);
        Debug.Log($"Sending questionnaire data: {jsonData}");
        
        UnityWebRequest request = new UnityWebRequest(url, "POST");
        byte[] jsonToSend = new System.Text.UTF8Encoding().GetBytes(jsonData);
        request.uploadHandler = new UploadHandlerRaw(jsonToSend);
        request.downloadHandler = new DownloadHandlerBuffer();
        request.SetRequestHeader("Content-Type", "application/json");
        
        yield return request.SendWebRequest();
        
        if (request.result == UnityWebRequest.Result.Success)
        {
            Debug.Log($"Questionnaire submitted successfully: {request.downloadHandler.text}");
            OnQuestionnaireSubmitted?.Invoke(questionnaire);
            OnQuestionnaireSubmissionComplete?.Invoke(true);
        }
        else
        {
            Debug.LogError($"Failed to submit questionnaire: {request.error}");
            OnQuestionnaireSubmissionComplete?.Invoke(false);
        }
    }
    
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
        currentQuestionnaire = new QuestionnaireData();
        Debug.Log("Session cleared");
    }
}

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
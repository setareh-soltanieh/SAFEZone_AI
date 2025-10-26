using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.SceneManagement;

/// <summary>
/// Manages menu navigation and screen transitions
/// </summary>
public class MenuManager : MonoBehaviour
{
    [Header("Menu Panels")]
    [SerializeField] private GameObject mainMenuPanel;
    [SerializeField] private GameObject therapistSelectionPanel;
    [SerializeField] private GameObject questionnairePanel;
    [SerializeField] private GameObject therapyTypePanel;
    [SerializeField] private GameObject sessionPanel;
    [SerializeField] private GameObject settingsPanel;
    [SerializeField] private GameObject loadingPanel;
    
    [Header("UI Elements")]
    [SerializeField] private Button backButton;
    [SerializeField] private TextMeshProUGUI titleText;
    [SerializeField] private Image fadeOverlay;
    
    [Header("Navigation Settings")]
    [SerializeField] private float transitionDuration = 0.3f;
    [SerializeField] private AnimationCurve transitionCurve = AnimationCurve.EaseInOut(0, 0, 1, 1);
    
    private GameObject currentPanel;
    private Stack<GameObject> navigationHistory;
    private bool isTransitioning = false;
    
    // Singleton instance
    private static MenuManager _instance;
    public static MenuManager Instance => _instance;
    
    private void Awake()
    {
        if (_instance != null && _instance != this)
        {
            Destroy(gameObject);
            return;
        }
        
        _instance = this;
        navigationHistory = new Stack<GameObject>();
    }
    
    private void Start()
    {
        InitializeMenu();
        ShowMainMenu();
    }
    
    private void InitializeMenu()
    {
        // Hide all panels initially
        HideAllPanels();
        
        // Setup back button
        if (backButton != null)
        {
            backButton.onClick.RemoveAllListeners();
            backButton.onClick.AddListener(GoBack);
        }
        
        // Setup fade overlay
        if (fadeOverlay != null)
        {
            fadeOverlay.gameObject.SetActive(false);
        }
    }
    
    /// <summary>
    /// Hide all menu panels
    /// </summary>
    private void HideAllPanels()
    {
        GameObject[] panels = {
            mainMenuPanel,
            therapistSelectionPanel,
            questionnairePanel,
            therapyTypePanel,
            sessionPanel,
            settingsPanel,
            loadingPanel
        };
        
        foreach (var panel in panels)
        {
            if (panel != null)
                panel.SetActive(false);
        }
    }
    
    /// <summary>
    /// Show main menu
    /// </summary>
    public void ShowMainMenu()
    {
        ShowPanel(mainMenuPanel, "Main Menu", false);
    }
    
    /// <summary>
    /// Show therapist selection screen
    /// </summary>
    public void ShowTherapistSelection()
    {
        ShowPanel(therapistSelectionPanel, "Select Therapist", true);
    }
    
    /// <summary>
    /// Show questionnaire screen
    /// </summary>
    public void ShowQuestionnaire()
    {
        if (AppManager.Instance.SelectedTherapist == null)
        {
            ShowNotification("Please select a therapist first");
            return;
        }
        ShowPanel(questionnairePanel, "Health Questionnaire", true);
    }
    
    /// <summary>
    /// Show therapy type selection
    /// </summary>
    public void ShowTherapyTypeSelection()
    {
        ShowPanel(therapyTypePanel, "Select Therapy Type", true);
    }
    
    /// <summary>
    /// Show session screen
    /// </summary>
    public void ShowSession()
    {
        if (AppManager.Instance.SelectedTherapist == null)
        {
            ShowNotification("Please complete setup first");
            return;
        }
        ShowPanel(sessionPanel, "Therapy Session", true);
    }
    
    /// <summary>
    /// Show settings screen
    /// </summary>
    public void ShowSettings()
    {
        ShowPanel(settingsPanel, "Settings", true);
    }
    
    /// <summary>
    /// Generic panel showing method with transition
    /// </summary>
    private void ShowPanel(GameObject panel, string title, bool showBack)
    {
        if (panel == null || isTransitioning) return;
        
        StartCoroutine(TransitionToPanel(panel, title, showBack));
    }
    
    /// <summary>
    /// Coroutine for smooth panel transitions
    /// </summary>
    private IEnumerator TransitionToPanel(GameObject newPanel, string title, bool showBack)
    {
        isTransitioning = true;
        
        // Fade out
        if (fadeOverlay != null)
        {
            fadeOverlay.gameObject.SetActive(true);
            yield return StartCoroutine(FadeOverlay(0, 0.5f, transitionDuration * 0.5f));
        }
        
        // Switch panels
        if (currentPanel != null)
        {
            if (showBack && !navigationHistory.Contains(currentPanel))
            {
                navigationHistory.Push(currentPanel);
            }
            currentPanel.SetActive(false);
        }
        
        newPanel.SetActive(true);
        currentPanel = newPanel;
        
        // Update UI
        if (titleText != null)
            titleText.text = title;
        
        if (backButton != null)
            backButton.gameObject.SetActive(showBack && navigationHistory.Count > 0);
        
        // Fade in
        if (fadeOverlay != null)
        {
            yield return StartCoroutine(FadeOverlay(0.5f, 0, transitionDuration * 0.5f));
            fadeOverlay.gameObject.SetActive(false);
        }
        
        isTransitioning = false;
    }
    
    /// <summary>
    /// Fade overlay animation
    /// </summary>
    private IEnumerator FadeOverlay(float startAlpha, float endAlpha, float duration)
    {
        if (fadeOverlay == null) yield break;
        
        float elapsed = 0;
        Color color = fadeOverlay.color;
        
        while (elapsed < duration)
        {
            elapsed += Time.deltaTime;
            float t = elapsed / duration;
            float alpha = Mathf.Lerp(startAlpha, endAlpha, transitionCurve.Evaluate(t));
            color.a = alpha;
            fadeOverlay.color = color;
            yield return null;
        }
        
        color.a = endAlpha;
        fadeOverlay.color = color;
    }
    
    /// <summary>
    /// Navigate back to previous screen
    /// </summary>
    public void GoBack()
    {
        if (isTransitioning || navigationHistory.Count == 0) return;
        
        GameObject previousPanel = navigationHistory.Pop();
        string title = GetPanelTitle(previousPanel);
        bool showBack = navigationHistory.Count > 0;
        
        StartCoroutine(TransitionToPanel(previousPanel, title, showBack));
    }
    
    /// <summary>
    /// Get title for a panel
    /// </summary>
    private string GetPanelTitle(GameObject panel)
    {
        if (panel == mainMenuPanel) return "Main Menu";
        if (panel == therapistSelectionPanel) return "Select Therapist";
        if (panel == questionnairePanel) return "Health Questionnaire";
        if (panel == therapyTypePanel) return "Select Therapy Type";
        if (panel == sessionPanel) return "Therapy Session";
        if (panel == settingsPanel) return "Settings";
        return "Menu";
    }
    
    /// <summary>
    /// Show loading screen
    /// </summary>
    public void ShowLoading(bool show, string message = "Loading...")
    {
        if (loadingPanel != null)
        {
            loadingPanel.SetActive(show);
            
            Text loadingText = loadingPanel.GetComponentInChildren<Text>();
            if (loadingText != null)
                loadingText.text = message;
        }
    }
    
    /// <summary>
    /// Show notification popup
    /// </summary>
    public void ShowNotification(string message, float duration = 2f)
    {
        StartCoroutine(ShowNotificationCoroutine(message, duration));
    }
    
    private IEnumerator ShowNotificationCoroutine(string message, float duration)
    {
        // This would show a notification UI element
        // For now, just log it
        Debug.Log($"Notification: {message}");
        yield return new WaitForSeconds(duration);
    }
    
    /// <summary>
    /// Quit application
    /// </summary>
    public void QuitApplication()
    {
        #if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
        #else
            Application.Quit();
        #endif
    }
    
    /// <summary>
    /// Load a scene
    /// </summary>
    public void LoadScene(string sceneName)
    {
        StartCoroutine(LoadSceneAsync(sceneName));
    }
    
    private IEnumerator LoadSceneAsync(string sceneName)
    {
        ShowLoading(true, "Loading scene...");
        
        AsyncOperation asyncLoad = SceneManager.LoadSceneAsync(sceneName);
        
        while (!asyncLoad.isDone)
        {
            yield return null;
        }
        
        ShowLoading(false);
    }
}
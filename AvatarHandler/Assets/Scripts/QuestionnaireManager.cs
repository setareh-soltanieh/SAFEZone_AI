using System;
using System.Collections.Generic;
using Lean.Gui;
using UnityEngine;

// If you use TextMesh Pro:
using TMPro;
using UnityEngine.UI;

// If you're using legacy UI instead, uncomment the next line and replace TMP types below:
// using UnityEngine.UI;

[Serializable]
public class Question
{
    [TextArea] public string prompt;
    public int minAllowed = int.MinValue;   // optional validation
    public int maxAllowed = int.MaxValue;   // optional validation
    public int answer = 0;               // default answer
}

public class QuestionnaireManager : MonoBehaviour
{
    [Header("Questions")]
    [Tooltip("Populate in the Inspector")]
    public List<Question> questions = new List<Question>();

    [Header("UI (assign in Inspector)")]
    public Text questionText;           // For legacy UI: public Text questionText;
    public LeanSwitch answerInput;     // For legacy UI: public InputField answerInput;
    [Header("Navigation")]
    public GameObject nextButton;           // Hook up your Next/Submit button
    public GameObject finishPanel;          // Optional: a panel that appears when done

    private int _currentIndex = -1;

    void Start()
    {
        // Guard: no questions
        if (questions == null || questions.Count == 0)
        {
            Debug.LogWarning("QuestionnaireManager: No questions configured.");
            SetUIInteractable(false);
            return;
        }
        

        // Kick off the first question
        ShowNextQuestion();
    }

    /// <summary>
    /// Call from your Next/Submit button OnClick.
    /// Attempts to read/validate the current input and advances.
    /// </summary>
    public void OnSubmitAnswer()
    {
        int value = answerInput.State;
        var q = questions[_currentIndex];
        questions[_currentIndex].answer = value;

        // Advance to next or finish
        if (_currentIndex < questions.Count - 1)
        {
            ShowNextQuestion();
        }
        else
        {
            OnQuestionnaireCompleted();
        }
    }

    /// <summary>
    /// Shows the next question in the list.
    /// </summary>
    public void ShowNextQuestion()
    {
        _currentIndex++;

        // Safety check
        if (_currentIndex < 0 || _currentIndex >= questions.Count)
        {
            OnQuestionnaireCompleted();
            return;
        }

        var q = questions[_currentIndex];

        // Update UI
        questionText.text = q.prompt;
        answerInput.State = 0;
        // Optional: update button label if you want
        // (For TMP Button child text, find it and set to "Next" / "Finish")
    }
    
    /// <summary>
    /// Example finish handler. You can replace with your own logic or UnityEvent.
    /// </summary>
    private void OnQuestionnaireCompleted()
    {
        SetUIInteractable(false);
        AppManager.Instance.completedQuestions = questions;
        // Show a finish panel or do something with the data.
        if (finishPanel != null) finishPanel.SetActive(true);
        

        // TODO: fire an event, save to disk, send to another system, etc.
        // e.g., OnCompleted?.Invoke(_answers);
    }

    // -------------------- helpers --------------------

    private bool TryReadInt(string raw, out int value)
    {
        // Trim and parse strictly as int
        return int.TryParse(raw?.Trim(), out value);
    }
    
    private void SetUIInteractable(bool enabled)
    {
        if (answerInput != null) answerInput.enabled = enabled;
        if (nextButton != null) nextButton.SetActive(enabled);
    }
}

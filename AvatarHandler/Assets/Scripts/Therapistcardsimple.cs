using System.Collections;
using System.Collections.Generic;
using Lean.Gui;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;

/// <summary>
/// Individual therapist card component that displays therapist info and handles selection
/// </summary>
public class TherapistCardSimple : MonoBehaviour, IPointerClickHandler, IPointerEnterHandler, IPointerExitHandler
{
    [Header("UI References")]
    [SerializeField] private Image profilePicture;
    [SerializeField] private Text therapistNameText;
    [SerializeField] private TextMeshProUGUI specializationText;
    [SerializeField] private TextMeshProUGUI descriptionText;
    [SerializeField] private Text experienceText;
    [SerializeField] private Text ratingText;
    [SerializeField] private GameObject selectedIndicator;
    [SerializeField] private LeanButton selectButton;
    [SerializeField] private Image backgroundImage;
    
    [Header("Visual Settings")]
    [SerializeField] private Color normalBackgroundColor = new Color(1f, 1f, 1f, 0.9f);
    [SerializeField] private Color hoverBackgroundColor = new Color(0.95f, 0.95f, 1f, 1f);
    [SerializeField] private Color selectedBackgroundColor = new Color(0.9f, 0.95f, 1f, 1f);
    [SerializeField] private float hoverScale = 1.05f;
    [SerializeField] private float animationDuration = 0.2f;
    
    private TherapistData therapistData;
    private TherapistSelectionUI _selectionUI;
    private int cardIndex;
    private bool isSelected = false;
    private Coroutine scaleCoroutine;
    private Vector3 originalScale;
    
    private void Awake()
    {
        originalScale = transform.localScale;
        
        // Hide selected indicator initially
        if (selectedIndicator != null)
        {
            selectedIndicator.SetActive(false);
        }
    }
    
    /// <summary>
    /// Initialize the card with therapist data
    /// </summary>
    public void Initialize(TherapistData data, int index, TherapistSelectionUI manager)
    {
        therapistData = data;
        cardIndex = index;
        _selectionUI = manager;
        
        UpdateUI();
    }
    
    /// <summary>
    /// Update all UI elements with therapist data
    /// </summary>
    private void UpdateUI()
    {
        if (therapistData == null) return;
        
        // Update profile picture
        if (profilePicture != null && therapistData.profilePicture != null)
        {
            profilePicture.sprite = therapistData.profilePicture;
        }
        
        // Update text fields
        if (therapistNameText != null)
        {
            therapistNameText.text = therapistData.therapistName;
        }
        
        if (specializationText != null)
        {
            specializationText.text = therapistData.specialization;
        }
        
        if (descriptionText != null)
        {
            descriptionText.text = therapistData.description;
        }
        
        if (experienceText != null)
        {
            experienceText.text = $"{therapistData.yearsOfExperience} years experience";
        }
        
        if (ratingText != null)
        {
            ratingText.text = $"★ {therapistData.rating:F1}";
        }
        
        // Apply custom color if specified
        if (backgroundImage != null && therapistData.cardColor != Color.white)
        {
            backgroundImage.color = therapistData.cardColor;
        }
    }
    
    
    
    /// <summary>
    /// Handle mouse enter (IPointerEnterHandler)
    /// </summary>
    public void OnPointerEnter(PointerEventData eventData)
    {
        if (!isSelected)
        {
            // Change background color
            if (backgroundImage != null)
            {
                backgroundImage.color = hoverBackgroundColor;
            }
            
            // Scale up animation
            AnimateScale(originalScale * hoverScale);
        }
    }
    
    /// <summary>
    /// Handle mouse exit (IPointerExitHandler)
    /// </summary>
    public void OnPointerExit(PointerEventData eventData)
    {
        if (!isSelected)
        {
            // Restore background color
            if (backgroundImage != null)
            {
                backgroundImage.color = normalBackgroundColor;
            }
            
            // Scale back to normal
            AnimateScale(originalScale);
        }
    }
    
    /// <summary>
    /// Select this card
    /// </summary>
    public void SelectThisCard()
    {
        if (_selectionUI != null && therapistData != null)
        {
            SetSelected(true);
            _selectionUI.OnTherapistCardSelected(this, therapistData);
        }
    }
    
    /// <summary>
    /// Set the selected state of this card
    /// </summary>
    public void SetSelected(bool selected)
    {
        isSelected = selected;
        
        // Update visual state
        if (selectedIndicator != null)
        {
            selectedIndicator.SetActive(selected);
        }
        
        // Update background color
        if (backgroundImage != null)
        {
            backgroundImage.color = selected ? selectedBackgroundColor : normalBackgroundColor;
        }
        

        Text buttonText = selectButton.GetComponentInChildren<Text>();
        if (buttonText != null)
        {
            buttonText.text = selected ? "Selected" : "Select";
        }
        
        // Optionally disable button when selected
        // selectButton.interactable = !selected;
    
        // Animate selection
        if (selected)
        {
            AnimateSelection();
        }
        else
        {
            AnimateScale(originalScale);
        }
    }
    
    /// <summary>
    /// Animate the selection with a pulse effect
    /// </summary>
    private void AnimateSelection()
    {
        StartCoroutine(PulseAnimation());
    }
    
    private IEnumerator PulseAnimation()
    {
        // Quick pulse effect
        float elapsed = 0;
        float pulseDuration = 0.3f;
        Vector3 targetScale = originalScale * 1.1f;
        
        // Scale up
        while (elapsed < pulseDuration / 2)
        {
            elapsed += Time.deltaTime;
            float t = elapsed / (pulseDuration / 2);
            transform.localScale = Vector3.Lerp(originalScale, targetScale, t);
            yield return null;
        }
        
        // Scale back down
        elapsed = 0;
        while (elapsed < pulseDuration / 2)
        {
            elapsed += Time.deltaTime;
            float t = elapsed / (pulseDuration / 2);
            transform.localScale = Vector3.Lerp(targetScale, originalScale, t);
            yield return null;
        }
        
        transform.localScale = originalScale;
    }
    
    /// <summary>
    /// Animate scale smoothly
    /// </summary>
    private void AnimateScale(Vector3 targetScale)
    {
        if (scaleCoroutine != null)
        {
            StopCoroutine(scaleCoroutine);
        }
        scaleCoroutine = StartCoroutine(ScaleAnimation(targetScale));
    }
    
    private IEnumerator ScaleAnimation(Vector3 targetScale)
    {
        Vector3 startScale = transform.localScale;
        float elapsed = 0;
        
        while (elapsed < animationDuration)
        {
            elapsed += Time.deltaTime;
            float t = elapsed / animationDuration;
            transform.localScale = Vector3.Lerp(startScale, targetScale, t);
            yield return null;
        }
        
        transform.localScale = targetScale;
    }
    
    /// <summary>
    /// Get therapist data
    /// </summary>
    public TherapistData GetTherapistData()
    {
        return therapistData;
    }
    
    /// <summary>
    /// Get card index
    /// </summary>
    public int GetCardIndex()
    {
        return cardIndex;
    }

    public void OnPointerClick(PointerEventData eventData)
    {
        
    }
}
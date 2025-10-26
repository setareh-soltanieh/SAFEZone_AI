using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Simplified therapist selection manager that works with pre-placed therapist cards.
/// Focuses purely on initializing cards and managing the selection state.
/// </summary>
public class TherapistSelectionUI : MonoBehaviour
{
    // Ensure this list is populated in the Inspector with the therapists you want to display
    [Header("Therapist Data")]
    [SerializeField] private List<TherapistData> therapistDataList;
    
    [Header("UI References")]
    [SerializeField] private Button confirmSelectionButton;
    [SerializeField] private Image selectedTherapistImage;
    [SerializeField] private TextMeshProUGUI selectedTherapistText;
    
    [SerializeField] private List<TherapistCardSimple> therapistCards = new List<TherapistCardSimple>();
    private TherapistCardSimple currentlySelectedCard;
    public TherapistData currentlySelectedData;

    [SerializeField] private Canvas therapistSelection;
    
    private void Start()
    {
        SetupTherapistCards();
        
        if (confirmSelectionButton != null)
        {
            // Set up confirmation action and initially disable the button
            confirmSelectionButton.onClick.RemoveAllListeners();
            confirmSelectionButton.onClick.AddListener(OnConfirmSelection);
            confirmSelectionButton.interactable = false;
        }
        
        // // Ensure data exists before calling the selection method
        // if (therapistCards.Count > 0 && therapistDataList.Count > 0)
        // {
        //      OnTherapistCardSelected(therapistCards[0], therapistDataList[0]);
        // }
    }
    
    /// <summary>
    /// Finds all existing TherapistCardSimple components in children and populates them with data.
    /// </summary>
    private void SetupTherapistCards()
    {
        PopulateCardsWithData();
    }
    

    
    /// <summary>
    /// Populate existing cards with therapist data
    /// </summary>
    private void PopulateCardsWithData()
    {
        if (therapistDataList == null || therapistDataList.Count == 0)
        {
            Debug.LogError("Therapist Data List is empty. Please assign data in the Inspector.");
            return;
        }
        
        int dataCount = therapistDataList.Count;
        int cardCount = therapistCards.Count;
        
        // Populate cards with available data
        for (int i = 0; i < cardCount; i++)
        {
            if (i < dataCount)
            {
                // Initialize card with data, its index, and a reference to this manager
                therapistCards[i].gameObject.SetActive(true); // Ensure card is active
                therapistCards[i].Initialize(therapistDataList[i], i, this);
            }
            else
            {
                // If we have more cards than data, hide the extra cards.
                therapistCards[i].gameObject.SetActive(false);
            }
        }
        
        // Log if we have more data than cards
        if (dataCount > cardCount)
        {
            Debug.LogWarning($"You have {dataCount} therapist data entries but only {cardCount} cards. Some data will not be displayed.");
        }
    }
    
    /// <summary>
    /// Called when a therapist card is selected. Manages the selection state.
    /// </summary>
    public void OnTherapistCardSelected(TherapistCardSimple selectedCard, TherapistData data)
    {
        // Deselect the previously selected card, if any, and if it's a different card
        if (currentlySelectedCard != null && currentlySelectedCard != selectedCard)
        {
            currentlySelectedCard.SetSelected(false);
        }
        
        // Update the current selection
        currentlySelectedCard = selectedCard;
        currentlySelectedData = data;
        
        // Update UI
        if (selectedTherapistText != null)
        {
            selectedTherapistText.text = $"Selected: {data.therapistName}";
        }
        selectedTherapistImage.sprite = data.profilePicture;
        
        // Enable the confirm button
        if (confirmSelectionButton != null)
        {
            confirmSelectionButton.interactable = true;
        }
        
        Debug.Log($"Selected therapist: {data.therapistName}");
        
        // V V V --- THE REQUIRED UPDATE IS HERE --- V V V
        
        // Convert the simple TherapistData to the AppManager's TherapistProfile structure
        TherapistProfile profile = ConvertToTherapistProfile(currentlySelectedData);
        
        // Set the converted profile in the global AppManager state
        AppManager.Instance.SetSelectedTherapist(profile);
        
        // ^ ^ ^ --- END OF REQUIRED UPDATE --- ^ ^ ^
        
        MenuManager.Instance.ShowMainMenu();
    }
    
    
    
    /// <summary>
    /// Confirm the selection and proceed with the selected therapist data.
    /// </summary>
    private void OnConfirmSelection()
    {
        if (currentlySelectedData != null)
        {
            Debug.Log($"Confirmed selection: {currentlySelectedData.therapistName} (ID: {currentlySelectedData.therapistId}). Ready to proceed!");
            
            // --- ACTION: Use the 'currentlySelectedData' to transition to the next scene or flow ---
            // Example:
            // GameState.SelectedTherapist = currentlySelectedData; 
            // SceneLoader.LoadScene("QuestionnaireScene");
            // ---------------------------------------------------------------------------------------
        }
    }
    
    /// <summary>
    /// Helper method to map TherapistData to TherapistProfile.
    /// Note: Missing fields in TherapistData (like languages, therapyTypes) are left as default/empty.
    /// </summary>
    private TherapistProfile ConvertToTherapistProfile(TherapistData data)
    {
        return new TherapistProfile
        {
            id = data.therapistId,
            name = data.therapistName,
            description = data.description,
            specialization = data.specialization,
            yearsOfExperience = data.yearsOfExperience,
            rating = data.rating,
            profileImage = data.profilePicture,
            // Languages and TherapyTypes are not available in TherapistData, so they remain empty lists (as defined in TherapistProfile constructor)
        };
    }
}

// -------------------------------------------------------------------------------------------------------------------

/// <summary>
/// Data structure for therapist information (Kept for reference, should be in a separate script/file)
/// </summary>
[System.Serializable]
public class TherapistData
{
    public string therapistId;
    public string therapistName;
    public string specialization;
    public string description;
    public int yearsOfExperience;
    public float rating;
    public Sprite profilePicture;
    public Color cardColor = Color.white;
}

/*
 * ASSUMPTIONS:
 * 1. 'TherapistCardSimple' exists and has a public 'Initialize(TherapistData data, int index, SimplifiedTherapistSelectionUI manager)' method.
 * 2. 'TherapistCardSimple' calls 'manager.OnTherapistCardSelected(this, this.data)' when clicked.
 * 3. The 'therapistDataList' is populated in the Unity Inspector
 * 4. 'AppManager' and 'TherapistProfile' exist and are accessible.
 */
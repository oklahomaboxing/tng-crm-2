using System;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem.UI;
#endif

namespace BoxingRPG.Career
{
    public sealed class CharacterCreator : MonoBehaviour
    {
        public Transform previewModel;
        public Camera previewCamera;
        [Tooltip("Leave empty until a city scene has a profile-aware career entry. Never automatically send the player back to the old block scene.")]
        public string careerScene = "";
        FighterProfile draft, existing;
        InputField nameInput;
        Text status, stanceText, jobText, heightText;
        RectTransform panel;
        bool portrait, loading;
        Font font;
        Color ink = new Color(.92f, .94f, .98f);

        void Start()
        {
            existing = FighterProfileStore.Load();
            draft = existing == null ? new FighterProfile { id = Guid.NewGuid().ToString("N"), boxerName = "" }
                : JsonUtility.FromJson<FighterProfile>(JsonUtility.ToJson(existing));
            BuildUI(); ApplyHeight(); Layout();
        }
        void Update() { if (panel && portrait != (Screen.height > Screen.width)) Layout(); }
        void Layout()
        {
            portrait = Screen.height > Screen.width;
            panel.anchorMin = portrait ? Vector2.zero : new Vector2(.51f, 0);
            panel.anchorMax = portrait ? new Vector2(1, .6f) : Vector2.one;
            panel.offsetMin = new Vector2(16, 16); panel.offsetMax = new Vector2(-16, -16);
            if (previewCamera) previewCamera.rect = portrait ? new Rect(0, .6f, 1, .4f) : new Rect(0, 0, .5f, 1);
        }
        void BuildUI()
        {
            font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            var canvasObject = new GameObject("Character creation UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasObject.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = canvasObject.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1280, 800); scaler.matchWidthOrHeight = .5f;
            if (!EventSystem.current)
            {
                var events = new GameObject("Creator EventSystem", typeof(EventSystem));
#if ENABLE_INPUT_SYSTEM
                events.AddComponent<InputSystemUIInputModule>();
#else
                events.AddComponent<StandaloneInputModule>();
#endif
            }
            panel = UI("Creator panel", canvasObject.transform);
            panel.gameObject.AddComponent<Image>().color = new Color(.035f, .045f, .07f, .98f);
            var scroll = panel.gameObject.AddComponent<ScrollRect>(); scroll.horizontal = false;
            var viewport = UI("Viewport", panel); Stretch(viewport); viewport.gameObject.AddComponent<RectMask2D>();
            var content = UI("Choices", viewport); content.anchorMin = new Vector2(0, 1); content.anchorMax = Vector2.one;
            content.pivot = new Vector2(.5f, 1); content.offsetMin = Vector2.zero; content.offsetMax = Vector2.zero;
            var layout = content.gameObject.AddComponent<VerticalLayoutGroup>(); layout.padding = new RectOffset(24, 24, 20, 24);
            layout.spacing = 12; layout.childControlWidth = layout.childControlHeight = true; layout.childForceExpandHeight = false;
            var fitter = content.gameObject.AddComponent<ContentSizeFitter>(); fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
            scroll.viewport = viewport; scroll.content = content;
            Text(content, "CREATE YOUR BOXER", 30, 48);
            Text(content, "TNG RPG / EARNED NOT GIVEN", 17, 30);
            Text(content, "Start with a name, a stance and a job. Build your career from the ground up.", 18, 65);
            Text(content, "START: TNG BOXING / 35.569092, -97.664108", 17, 48);
            Text(content, "BOXER NAME", 16, 26);
            var fieldRoot = UI("Boxer name", content); Size(fieldRoot, 52);
            fieldRoot.gameObject.AddComponent<Image>().color = new Color(.12f, .14f, .19f);
            nameInput = fieldRoot.gameObject.AddComponent<InputField>(); nameInput.characterLimit = 32;
            var inputText = ChildText(fieldRoot, "", 22); inputText.supportRichText = false;
            var placeholder = ChildText(fieldRoot, "Enter a name (2–32 characters)", 18); placeholder.color = Color.gray;
            nameInput.textComponent = inputText; nameInput.placeholder = placeholder; nameInput.lineType = InputField.LineType.SingleLine;
            nameInput.text = draft.boxerName;
            nameInput.onValueChanged.AddListener(value => { draft.boxerName = value.Trim(); });
            Text(content, "BASE APPEARANCE: DAVID", 18, 30);
            Text(content, "Your imported character is the base. Face, hair and skin editing need a compatible customizable model and are not available yet.", 16, 85);
            heightText = Text(content, "", 18, 30);
            var sliderRoot = UI("Height", content); Size(sliderRoot, 40);
            sliderRoot.gameObject.AddComponent<Image>().color = new Color(.15f, .17f, .23f);
            var slider = sliderRoot.gameObject.AddComponent<Slider>(); slider.minValue = 165; slider.maxValue = 200; slider.wholeNumbers = true;
            var handle = UI("Handle", sliderRoot); handle.sizeDelta = new Vector2(24, 38);
            var handleImage = handle.gameObject.AddComponent<Image>(); handleImage.color = new Color(.85f, .07f, .13f);
            slider.handleRect = handle; slider.targetGraphic = handleImage; slider.value = draft.heightCm;
            slider.onValueChanged.AddListener(value => { draft.heightCm = Mathf.RoundToInt(value); ApplyHeight(); });
            Button(content, "Rotate preview ↻", () => { if (previewModel) previewModel.Rotate(Vector3.up, 45, Space.World); });
            stanceText = Text(content, "Stance: " + draft.stance, 20, 32);
            Button(content, "Switch Orthodox / Southpaw", () => { draft.stance = draft.stance == "Orthodox" ? "Southpaw" : "Orthodox"; stanceText.text = "Stance: " + draft.stance; });
            Text(content, "Stance is a saved preference. Southpaw combat animations are not configured yet.", 15, 50);
            jobText = Text(content, "Starting job: " + draft.job, 20, 32);
            Button(content, "Choose next starter job", () => { draft.job = draft.job == "Warehouse" ? "Cafe" : draft.job == "Cafe" ? "Courier" : "Warehouse"; jobText.text = "Starting job: " + draft.job; });
            Text(content, "Jobs are starting background choices. Playable cafe and courier shifts will be added later.", 15, 50);
            Button(content, "SAVE BOXER", Save);
            Button(content, "START A DIFFERENT BOXER", () =>
            {
                draft = new FighterProfile { id = Guid.NewGuid().ToString("N"), boxerName = "" };
                nameInput.text = ""; stanceText.text = "Stance: " + draft.stance; jobText.text = "Starting job: " + draft.job;
                slider.value = 180; ApplyHeight(); status.text = "New draft. Previous career saves remain stored; saving makes this boxer active.";
            });
            Button(content, "CONTINUE TO CAREER", Continue);
            status = Text(content, existing == null ? "Offline profile. No existing careers are reset." : "Loaded " + existing.boxerName + ". Edit and save, or continue.", 17, 100);
        }
        void ApplyHeight()
        {
            if (previewModel) previewModel.localScale = Vector3.one * draft.heightCm / 180f;
            if (heightText) heightText.text = "Height: " + draft.heightCm + " cm";
        }
        void Save()
        {
            if (!draft.IsValid()) { status.text = "Enter a name of 2–32 characters without angle brackets or control characters."; return; }
            FighterProfileStore.Save(draft); existing = JsonUtility.FromJson<FighterProfile>(JsonUtility.ToJson(draft));
            status.text = "Saved " + draft.boxerName + " • " + draft.stance + " • " + draft.heightCm + " cm • " + draft.job;
        }
        void Continue()
        {
            if (loading) return;
            if (existing == null || JsonUtility.ToJson(existing) != JsonUtility.ToJson(draft)) { status.text = "Save your boxer before continuing."; return; }
            if (string.IsNullOrWhiteSpace(careerScene) || !Application.CanStreamedLevelBeLoaded(careerScene))
            { status.text = "Boxer saved. The playable city career is not linked yet. Your profile is ready for that next step."; return; }
            loading = true; status.text = "Loading career…";
            SceneManager.LoadSceneAsync(careerScene, LoadSceneMode.Single);
        }
        static RectTransform UI(string name, Transform parent)
        { var obj = new GameObject(name, typeof(RectTransform)); obj.transform.SetParent(parent, false); return (RectTransform)obj.transform; }
        static void Size(RectTransform rect, float height) { rect.gameObject.AddComponent<LayoutElement>().preferredHeight = height; }
        static void Stretch(RectTransform rect) { rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.offsetMin = rect.offsetMax = Vector2.zero; }
        Text Text(Transform parent, string value, int fontSize, float height)
        {
            var rect = UI("Label", parent); Size(rect, height);
            var label = rect.gameObject.AddComponent<Text>(); label.font = font; label.fontSize = fontSize;
            label.text = value; label.color = ink; label.supportRichText = false; label.raycastTarget = false;
            label.verticalOverflow = VerticalWrapMode.Overflow; return label;
        }
        Text ChildText(Transform parent, string value, int fontSize)
        {
            var rect = UI("Text", parent); Stretch(rect); rect.offsetMin = new Vector2(12, 5); rect.offsetMax = new Vector2(-12, -5);
            var label = rect.gameObject.AddComponent<Text>(); label.font = font; label.fontSize = fontSize;
            label.text = value; label.color = ink; label.alignment = TextAnchor.MiddleLeft; label.raycastTarget = false; return label;
        }
        void Button(Transform parent, string title, UnityEngine.Events.UnityAction action)
        {
            var rect = UI(title, parent); Size(rect, 52);
            var image = rect.gameObject.AddComponent<Image>(); image.color = new Color(.65f, .035f, .09f);
            var button = rect.gameObject.AddComponent<Button>(); button.targetGraphic = image; button.onClick.AddListener(action);
            var label = ChildText(rect, title, 19); label.alignment = TextAnchor.MiddleCenter;
        }
    }
}

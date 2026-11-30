using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace ARPG
{
    /// <summary>
    /// The game's splash screen (the owner, 2026-11-03: "Make. splash screen for the game"; remade 2026-11-28: "Make a new,
    /// better looking splash screen when the game starts"): a moonlit night over the Thornwood in pixel art
    /// (ArtSource/pixel/sixteen/splash_art.py, Resources/UI/Splash), its layers rising into place apart from each other,
    /// the mist drifting, the stars twinkling and fireflies about the trees; the studio's name; then an arrow streaks in
    /// and the title, WILD ARROW, flashes up where it strikes, with the company's line under it; the whole
    /// fades into the menu. Shown at whole screen pixels a picture pixel, enough to cover the screen. A tap skips it.
    /// Without the pictures it falls back to the title in text.
    /// </summary>
    public class SplashScreen : MonoBehaviour
    {
        const float ArtWidth = 200f, ArtHeight = 400f;
        const float RevealSeconds = 0.9f, RiseSeconds = 1.8f, StudioAt = 0.5f, StudioSeconds = 1.5f, ArrowAt = 2.2f,
            ArrowSeconds = 0.32f, LineAt = 2.8f, HoldUntil = 5.2f, FadeSeconds = 0.5f;
        const int Fireflies = 14;

        CanvasGroup group;
        RectTransform scene, far, mist, forest, front, logo, arrow;
        Image black, flash, stars;
        CanvasGroup studio, logoGroup, line;
        readonly RectTransform[] flies = new RectTransform[Fireflies];
        readonly Image[] flyImages = new Image[Fireflies];
        readonly Vector2[] flyHome = new Vector2[Fireflies];
        bool skip;
        float clock;

        /// <summary>While the splash is up (the menu's music plays under it).</summary>
        public static bool Showing { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => Showing = false;

        void OnDestroy() => Showing = false;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Create()
        {
            if (!Features.CompanyMenu)
                return;
            var go = new GameObject("Splash Screen");
            DontDestroyOnLoad(go);
            Showing = true;
            go.AddComponent<SplashScreen>().Build();
        }

        static Sprite Art(string name) => Resources.Load<Sprite>("UI/Splash/" + name);

        void Build()
        {
            var canvasObject = new GameObject("Splash Canvas", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster), typeof(CanvasGroup));
            canvasObject.transform.SetParent(transform, false);
            var canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 200;
            canvas.pixelPerfect = true;
            // Whole screen pixels a picture pixel, as many as it takes to cover the screen.
            var scale = Mathf.Max(1, Mathf.CeilToInt(Mathf.Max(Screen.width / ArtWidth, Screen.height / ArtHeight)));
            var scaler = canvasObject.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ConstantPixelSize;
            scaler.scaleFactor = scale;
            group = canvasObject.GetComponent<CanvasGroup>();

            var backdrop = UiStyle.Image(canvasObject.transform, "Backdrop", new Color32(7, 10, 28, 255), true);
            UiStyle.Stretch(backdrop.rectTransform);
            backdrop.gameObject.AddComponent<Button>().onClick.AddListener(() => skip = true);

            scene = UiStyle.Rect(canvasObject.transform, "Scene");
            UiStyle.Place(scene, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(ArtWidth, ArtHeight));
            if (Art("sky") == null)
            {
                BuildPlain(canvasObject.transform);
                return;
            }

            Picture("Sky", "sky", Vector2.zero);
            stars = Picture("Stars", "stars", Vector2.zero).GetComponent<Image>();
            far = Picture("Far", "far", Vector2.zero);
            mist = Picture("Mist", "mist", Vector2.zero);
            forest = Picture("Forest", "forest", Vector2.zero);
            front = Picture("Front", "front", Vector2.zero);
            BuildFireflies();

            // The studio's name, small in the sky, then gone.
            studio = Layer(scene, "Studio");
            Words(studio.transform, "FILBUS SOFTWARE", new Vector2(0f, 138f), PixelUi.Text);
            Words(studio.transform, "presents", new Vector2(0f, 126f), PixelUi.TextDim);

            // The title where the arrow strikes, the flash it strikes with, the company's line and motto under it.
            logoGroup = Layer(scene, "Title");
            logo = Picture("Logo", "logo", new Vector2(0f, 36f), logoGroup.transform);
            flash = UiStyle.Image(logoGroup.transform, "Flash", new Color(1f, 0.95f, 0.8f, 0f));
            flash.raycastTarget = false;
            UiStyle.Place(flash.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0f, 36f), new Vector2(ArtWidth, 40f));
            line = Layer(scene, "Line");
            Words(line.transform, "MERCENARY COMPANY", new Vector2(0f, 12f), PixelUi.Gold);
            arrow = Picture("Arrow", "arrow", new Vector2(-ArtWidth, 36f));

            // Black over it all at first, lifting to show the night.
            black = UiStyle.Image(canvasObject.transform, "Black", Color.black);
            black.raycastTarget = false;
            UiStyle.Stretch(black.rectTransform);

            studio.alpha = logoGroup.alpha = line.alpha = 0f;
            StartCoroutine(Play());
        }

        RectTransform Picture(string objectName, string art, Vector2 at, Transform parent = null)
        {
            var image = UiStyle.Image(parent ?? scene, objectName, Color.white);
            image.sprite = Art(art);
            image.raycastTarget = false;
            image.SetNativeSize();
            var rect = image.rectTransform;
            rect.anchorMin = rect.anchorMax = new Vector2(0.5f, 0.5f);
            rect.anchoredPosition = at;
            // The wider mist hangs from its left so it can drift and wrap.
            if (art == "mist")
            {
                rect.anchorMin = rect.anchorMax = new Vector2(0f, 0.5f);
                rect.pivot = new Vector2(0f, 0.5f);
                rect.anchoredPosition = Vector2.zero;
            }
            return rect;
        }

        void Words(Transform parent, string text, Vector2 at, Color colour)
        {
            var label = PixelUi.Available
                ? PixelUi.Label(parent, text, PixelUi.BodyFont, colour, TextAnchor.MiddleCenter)
                : UiStyle.Text(parent, text, 10, colour, TextAnchor.MiddleCenter, true);
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            label.raycastTarget = false;
            UiStyle.Place(label.rectTransform, new Vector2(0.5f, 0.5f), at, new Vector2(ArtWidth, 12f));
            var shadow = label.gameObject.AddComponent<Shadow>();
            shadow.effectColor = new Color(0f, 0f, 0f, 0.85f);
            shadow.effectDistance = new Vector2(1f, -1f);
        }

        static CanvasGroup Layer(Transform parent, string name)
        {
            var rect = UiStyle.Rect(parent, name);
            UiStyle.Stretch(rect);
            return rect.gameObject.AddComponent<CanvasGroup>();
        }

        // Fireflies about the trees: single warm pixels drifting and blinking in the lower half.
        void BuildFireflies()
        {
            var random = new System.Random(5);
            for (var i = 0; i < Fireflies; i++)
            {
                var image = UiStyle.Image(scene, "Firefly", new Color(1f, 0.95f, 0.55f, 0f));
                image.raycastTarget = false;
                var rect = image.rectTransform;
                rect.anchorMin = rect.anchorMax = new Vector2(0.5f, 0.5f);
                rect.sizeDelta = Vector2.one;
                flyHome[i] = new Vector2(random.Next(-90, 90), random.Next(-150, -40));
                flies[i] = rect;
                flyImages[i] = image;
            }
            front.SetAsLastSibling();
        }

        void Update()
        {
            if (scene == null || stars == null)
                return;
            clock += Time.unscaledDeltaTime;
            // The mist drifts left and wraps; the stars breathe; the fireflies wander and blink.
            var drift = Mathf.Repeat(clock * 3f, ArtWidth);
            mist.anchoredPosition = new Vector2(-Mathf.Round(drift), mist.anchoredPosition.y);
            stars.color = new Color(1f, 1f, 1f, 0.75f + 0.25f * Mathf.Sin(clock * 2.1f));
            for (var i = 0; i < Fireflies; i++)
            {
                var p = flyHome[i] + new Vector2(Mathf.Sin(clock * 0.6f + i * 1.7f) * 8f, Mathf.Sin(clock * 0.45f + i * 2.9f) * 5f);
                flies[i].anchoredPosition = new Vector2(Mathf.Round(p.x), Mathf.Round(p.y));
                var blink = Mathf.Clamp01(Mathf.Sin(clock * (1.1f + i * 0.13f) + i) * 1.6f - 0.4f);
                flyImages[i].color = new Color(1f, 0.95f, 0.55f, blink * Mathf.Clamp01(clock - 0.6f));
            }
        }

        IEnumerator Play()
        {
            var t0 = Time.unscaledTime;
            float Now() => skip ? HoldUntil : Time.unscaledTime - t0;
            while (Now() < HoldUntil)
            {
                var t = Now();
                // The black lifts; the layers rise into place, the nearer from further down.
                black.color = new Color(0f, 0f, 0f, 1f - Mathf.Clamp01(t / RevealSeconds));
                var rise = 1f - Ease(Mathf.Clamp01(t / RiseSeconds));
                far.anchoredPosition = new Vector2(0f, -Mathf.Round(10f * rise));
                forest.anchoredPosition = new Vector2(0f, -Mathf.Round(22f * rise));
                front.anchoredPosition = new Vector2(0f, -Mathf.Round(40f * rise));
                // The studio's name, in and out.
                var s = (t - StudioAt) / StudioSeconds;
                studio.alpha = s < 0f || s > 1f ? 0f : Mathf.Clamp01(Mathf.Min(s * 4f, (1f - s) * 4f));
                // The arrow streaks in from the left; where it stops, the title flashes up.
                var a = (t - ArrowAt) / ArrowSeconds;
                arrow.gameObject.SetActive(a >= 0f && a < 1f);
                if (a >= 0f && a < 1f)
                    arrow.anchoredPosition = new Vector2(Mathf.Round(Mathf.Lerp(-ArtWidth * 0.75f, 70f, Ease(a))), 36f);
                var struck = t - ArrowAt - ArrowSeconds;
                logoGroup.alpha = struck >= 0f ? 1f : 0f;
                flash.color = new Color(1f, 0.95f, 0.8f, struck >= 0f ? Mathf.Clamp01(0.85f - struck * 2.2f) : 0f);
                logo.anchoredPosition = new Vector2(0f, 36f + (struck >= 0f && struck < 0.2f ? 1f : 0f));
                line.alpha = Mathf.Clamp01((t - LineAt) / 0.5f);
                yield return null;
            }
            arrow.gameObject.SetActive(false);
            logoGroup.alpha = line.alpha = 1f;
            flash.color = Color.clear;
            black.color = Color.clear;
            far.anchoredPosition = forest.anchoredPosition = front.anchoredPosition = Vector2.zero;
            // The whole splash fades away into the menu behind it.
            for (var t = 0f; t < 1f; t += Time.unscaledDeltaTime / FadeSeconds)
            {
                group.alpha = 1f - t;
                yield return null;
            }
            Destroy(gameObject);
        }

        static float Ease(float t) => 1f - (1f - t) * (1f - t) * (1f - t);

        // Without the pictures: the title in text over black, as before the remake.
        void BuildPlain(Transform root)
        {
            var name = UiStyle.Text(scene, "WILD ARROW", 24, UiStyle.Gold, TextAnchor.MiddleCenter, true, FontStyle.Bold);
            name.horizontalOverflow = HorizontalWrapMode.Overflow;
            UiStyle.Place(name.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0f, 20f), new Vector2(ArtWidth, 40f));
            StartCoroutine(PlainFade());
        }

        IEnumerator PlainFade()
        {
            for (var t = 0f; t < 2.5f && !skip; t += Time.unscaledDeltaTime)
                yield return null;
            for (var t = 0f; t < 1f; t += Time.unscaledDeltaTime / FadeSeconds)
            {
                group.alpha = 1f - t;
                yield return null;
            }
            Destroy(gameObject);
        }
    }
}

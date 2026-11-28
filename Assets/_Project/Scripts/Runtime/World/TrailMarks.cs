using System.Collections.Generic;
using UnityEngine;

namespace ARPG
{
    /// <summary>
    /// The way on marked plainly (2026-11-24, the owner: the level exits "are still not too clear"): three glowing arrows
    /// down the trail's middle pointing in, lit one after another from the clearing toward the dark, so the eye is led in.
    /// </summary>
    public class TrailArrows : MonoBehaviour
    {
        static readonly Color Glow = new Color(1f, 0.82f, 0.4f, 1f);
        static readonly string[] Picture =
        {
            "AA.....",
            "AAA....",
            ".AAA...",
            "..AAA..",
            ".AAA...",
            "AAA....",
            "AA.....",
        };

        static Sprite arrow;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => arrow = null;

        readonly List<SpriteRenderer> arrows = new List<SpriteRenderer>();
        float clock;

        /// <param name="mouth">The trail's mouth, in world space.</param>
        /// <param name="inward">The world direction into the trail.</param>
        /// <param name="cell">The world length of one cell's step along it.</param>
        public static void Add(Transform parent, Vector3 mouth, Vector2 inward, float cell)
        {
            var go = new GameObject("Trail Arrows");
            go.transform.SetParent(parent, false);
            var marks = go.AddComponent<TrailArrows>();
            var angle = Mathf.Atan2(inward.y, inward.x) * Mathf.Rad2Deg;
            for (var i = 0; i < 3; i++)
            {
                var piece = GroundMarker.NewSprite("Arrow", ArrowSprite(), Glow, go.transform, 70);
                piece.transform.position = mouth + (Vector3)(inward * cell * (i * 1.2f - 1.6f));
                piece.transform.rotation = Quaternion.Euler(0f, 0f, angle);
                piece.transform.localScale = Vector3.one * 1.8f;
                marks.arrows.Add(piece.GetComponent<SpriteRenderer>());
            }
        }

        static Sprite ArrowSprite()
        {
            if (arrow != null)
                return arrow;
            int h = Picture.Length, w = Picture[0].Length;
            var pixels = new Color32[w * h];
            for (var y = 0; y < h; y++)
                for (var x = 0; x < w; x++)
                    pixels[y * w + x] = Picture[h - 1 - y][x] == 'A' ? new Color32(255, 255, 255, 255) : new Color32(0, 0, 0, 0);
            var texture = new Texture2D(w, h, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            arrow = UnityEngine.Sprite.Create(texture, new Rect(0, 0, w, h), new Vector2(0.5f, 0.5f), 27f / 2f, 0, SpriteMeshType.FullRect);
            return arrow;
        }

        void Update()
        {
            clock += Time.deltaTime;
            for (var i = 0; i < arrows.Count; i++)
            {
                // A light running inward along them, once a little over a second.
                var lit = Mathf.Repeat(clock * 0.9f - i * 0.25f, 1f) < 0.3f;
                var c = Glow;
                c.a = lit ? 1f : 0.35f;
                arrows[i].color = c;
            }
        }
    }

    /// <summary>
    /// The way in shut behind her (2026-11-24, the owner: "It is also possible to walk back through an exit which should not
    /// be possible"): once she is out of the trail she arrived by, bushes grow across it with a rustle of leaves and it
    /// blocks her like the trees. Closed at once when she did not walk out of it.
    /// </summary>
    public class TrailGate : MonoBehaviour
    {
        const float OutBy = 0.4f;
        const float LongestWait = 6f;
        static readonly Color Leaves = new Color(0.35f, 0.6f, 0.3f, 1f);

        List<Vector3> cells;
        Vector3 mouth;
        Vector2 inward;
        string bush;
        PlayerController player;
        float clock;

        public bool Closed { get; private set; }

        public void Init(List<Vector3> trailCells, Vector3 mouthWorld, Vector2 into, string bushName)
        {
            cells = trailCells;
            mouth = mouthWorld;
            inward = into;
            bush = bushName;
        }

        void Update()
        {
            if (Closed)
                return;
            clock += Time.deltaTime;
            if (player == null)
                player = FindAnyObjectByType<PlayerController>();
            var outside = player == null || Vector2.Dot((Vector2)(player.transform.position - mouth), inward) < -OutBy;
            if (outside || clock > LongestWait)
                Close();
        }

        void Close()
        {
            Closed = true;
            var obstacle = LayerMask.NameToLayer(GameLayers.Obstacle);
            for (var i = 0; i < cells.Count; i++)
            {
                var at = cells[i];
                var block = new GameObject("Blocked", typeof(CircleCollider2D));
                block.transform.SetParent(transform, false);
                block.transform.position = at;
                if (obstacle >= 0)
                    block.layer = obstacle;
                block.GetComponent<CircleCollider2D>().radius = 0.55f;
                // A bush on each cell nearer the clearing, so it reads as grown shut.
                if (Vector2.Dot((Vector2)(at - mouth), inward) < 0.9f)
                {
                    var name = "forest_bush_" + (1 + i % 3);
                    if (WorldArt.Place(WorldArt.Get(name) != null ? name : bush, transform, at) == null)
                        continue;
                    ArrowFx.Current?.Burst((Vector2)at, 0.5f, Leaves);
                }
            }
        }
    }
}

namespace ARPG
{
    /// <summary>
    /// The way on seen from afar (2026-11-28, the owner: the exits are "easy to miss depending on where they spawn"): a
    /// soft column of warm light rising from the trail's gate high over the canopy, drawn over the trees and in the dark,
    /// breathing slowly, with motes of light drifting up it. Drawn in code in the 16x16 style (2 screen pixels a pixel).
    /// </summary>
    public class TrailBeacon : MonoBehaviour
    {
        const int Width = 26, Height = 170, Motes = 16;
        static readonly Color Warm = new Color(1f, 0.82f, 0.45f, 1f);
        static Sprite column, mote;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => column = mote = null;

        SpriteRenderer shaft;
        readonly SpriteRenderer[] motes = new SpriteRenderer[Motes];
        readonly float[] moteAge = new float[Motes];
        float clock;

        /// <param name="ground">Where the column stands, in world space (the gate's middle).</param>
        public static TrailBeacon Add(Transform parent, Vector3 ground)
        {
            var go = new GameObject("Trail Beacon");
            go.transform.SetParent(parent, false);
            go.transform.position = ground;
            var beacon = go.AddComponent<TrailBeacon>();
            beacon.Build();
            return beacon;
        }

        void Build()
        {
            column ??= MakeColumn();
            mote ??= MakeMote();
            shaft = NewRenderer("Light", column, 40);
            for (var i = 0; i < Motes; i++)
            {
                motes[i] = NewRenderer("Mote", mote, 41);
                moteAge[i] = i / (float)Motes;
            }
        }

        SpriteRenderer NewRenderer(string objectName, Sprite sprite, int order)
        {
            var go = new GameObject(objectName, typeof(SpriteRenderer));
            go.transform.SetParent(transform, false);
            var renderer = go.GetComponent<SpriteRenderer>();
            renderer.sprite = sprite;
            renderer.sortingLayerName = GameSortingLayers.Effects;
            renderer.sortingOrder = order;
            if (SpriteMaterials.Unlit != null)
                renderer.sharedMaterial = SpriteMaterials.Unlit;
            return renderer;
        }

        void Update()
        {
            clock += Time.deltaTime;
            // A slow breath, never gone.
            var breath = 0.75f + 0.25f * Mathf.Sin(clock * 1.6f);
            shaft.color = new Color(1f, 1f, 1f, breath);
            var tall = Height / (float)PixelsPerUnit;
            for (var i = 0; i < Motes; i++)
            {
                moteAge[i] += Time.deltaTime / 4.5f;
                if (moteAge[i] >= 1f)
                    moteAge[i] -= 1f;
                var t = moteAge[i];
                var x = Mathf.Sin(i * 2.3f + clock * 0.9f) * 0.4f;
                motes[i].transform.localPosition = new Vector3(Snap(x), Snap(0.2f + t * tall * 0.8f), 0f);
                motes[i].color = new Color(1f, 1f, 1f, Mathf.Sin(t * Mathf.PI) * 0.9f);
            }
        }

        // The world is drawn at 27 pixels a unit, each drawn pixel 2 of them.
        const float PixelsPerUnit = GroundPainter.ScreenUnit / 2f;
        static float Snap(float v) => Mathf.Round(v * PixelsPerUnit) / PixelsPerUnit;

        // A column brightest at its foot and its middle, fading to nothing up and to the sides, in a few hard steps.
        static Sprite MakeColumn()
        {
            var pixels = new Color32[Width * Height];
            for (var y = 0; y < Height; y++)
                for (var x = 0; x < Width; x++)
                {
                    var across = 1f - Mathf.Abs((x + 0.5f) / Width * 2f - 1f);
                    var up = (float)y / Height;
                    var a = Mathf.Pow(across, 1.6f) * Mathf.Pow(1f - up, 1.3f) * (0.55f + 0.45f * Mathf.Clamp01(1f - up * 4f));
                    a = Mathf.Floor(a * 6f) / 6f * 0.9f;
                    var core = across > 0.8f && up < 0.7f;
                    var c = core ? new Color(1f, 0.95f, 0.75f) : Warm;
                    pixels[x + y * Width] = new Color(c.r, c.g, c.b, a);
                }
            return Make("Trail Beacon", pixels, Width, Height, new Vector2(0.5f, 0f));
        }

        static Sprite MakeMote()
        {
            var pixels = new Color32[4];
            for (var i = 0; i < 4; i++)
                pixels[i] = new Color(1f, 0.92f, 0.6f, 1f);
            return Make("Trail Mote", pixels, 2, 2, new Vector2(0.5f, 0.5f));
        }

        static Sprite Make(string name, Color32[] pixels, int width, int height, Vector2 pivot)
        {
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, false)
            {
                name = name,
                filterMode = FilterMode.Point,
                wrapMode = TextureWrapMode.Clamp,
            };
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return Sprite.Create(texture, new Rect(0, 0, width, height), pivot, PixelsPerUnit, 0, SpriteMeshType.FullRect, Vector4.zero, false);
        }
    }
}

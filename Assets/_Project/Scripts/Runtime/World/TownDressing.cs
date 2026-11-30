using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Tilemaps;
using UnityEngine.SceneManagement;

namespace ARPG
{
    /// <summary>
    /// Dresses the town when it loads (<see cref="TownLayout"/>): each piece's sprite from <see cref="WorldArt"/>,
    /// standing on its cell, blocking the character with its footprint (on the Obstacle layer, as walls do), the fires
    /// and lamps lit and flickering. Moves the town stairway into the mausoleum's doorway, and puts the player before it
    /// when she comes up from the first level. Pieces not imported yet are skipped. Created from code before the first scene and kept across scenes, so the town scene needs no rebuild.
    /// </summary>
    public class TownDressing : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Create()
        {
            var go = new GameObject("Town Dressing");
            DontDestroyOnLoad(go);
            go.AddComponent<TownDressing>();
        }

        void OnEnable() => SceneManager.sceneLoaded += OnSceneLoaded;

        void OnDisable() => SceneManager.sceneLoaded -= OnSceneLoaded;

        void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            if (scene.name != SceneTravel.TownScene || Features.TownHidden)
                return;
            // One static body under every footprint (2026-11-29): a body each, 246 in the camp, was a slow part of its load.
            var root = new GameObject("Town Pieces", typeof(Rigidbody2D)).transform;
            root.GetComponent<Rigidbody2D>().bodyType = RigidbodyType2D.Static;
            SceneManager.MoveGameObjectToScene(root.gameObject, scene);
            var obstacle = LayerMask.NameToLayer(GameLayers.Obstacle);
            var pieces = Features.Camp ? CampLayout.Pieces : TownLayout.Pieces;
            // Beyond the last tree the camp's night, not the camera's blue (2026-11-28).
            if (Features.Camp && Camera.main != null)
                Camera.main.backgroundColor = new Color(0.03f, 0.05f, 0.04f, 1f);
            // The camp's fires throw sparks and smoke and fireflies drift in its dusk (FireFx, the forest levels' own).
            var fx = Features.Camp ? FireFx.Begin(root, MoteKind.Fireflies) : null;
            // The camp's woods (2026-11-29): its 1,300 trees and bushes, which block nothing and hold no light, drawn as tiles
            // on one tilemap sorted with the characters, as the forest levels draw theirs; a GameObject each was the
            // slowest part of the camp's load on the iPhone 11.
            var woods = Features.Camp ? Woods(scene) : null;
            var woodCells = new List<Vector3Int>();
            var woodTiles = new List<TileBase>();
            for (var i = 0; i < pieces.Length; i++)
            {
                var piece = pieces[i];
                if (woods != null && IsWood(piece))
                {
                    var tile = DungeonArt.Piece(piece.Name);
                    if (tile != null)
                    {
                        woodCells.Add(new Vector3Int(piece.Cell.x, piece.Cell.y, 0));
                        woodTiles.Add(tile);
                        continue;
                    }
                }
                var world = IsoMath.GroundToWorld(IsoMath.CellToGround(piece.Cell));
                GameObject go;
                if (piece.Name.Length == 0)
                {
                    // A footprint only (a gatehouse's towers either side of its open arch).
                    go = new GameObject("Footprint Only");
                    go.transform.SetParent(root, false);
                    go.transform.position = new Vector3(world.x, world.y, 0f);
                }
                else
                {
                    var renderer = WorldArt.Place(piece.Name, root, new Vector3(world.x, world.y, 0f));
                    if (renderer == null)
                        continue;
                    go = renderer.gameObject;
                    // The camp's wolf breathes, flicks an ear and blinks like the keepers (2026-11-24).
                    if (piece.Name == "camp_wolf")
                        CampIdle.Attach(renderer, piece.Name);
                }
                if (piece.Half.x > 0f && piece.Half.y > 0f)
                {
                    // On a child with no sprite: a polygon collider added beside a sprite traces the sprite's outline
                    // first, which logs "Sprite outline generation failed" on iOS (the textures are not readable).
                    var footprint = new GameObject("Footprint");
                    footprint.transform.SetParent(go.transform, false);
                    if (obstacle >= 0)
                        footprint.layer = obstacle;
                    footprint.AddComponent<PolygonCollider2D>().points = TownLayout.Footprint(piece.Half);
                }
                if (fx != null)
                    AddCampFire(fx, piece.Name, world);
                switch (piece.Light)
                {
                    case TownLayout.Glow.Fire:
                        Flicker(WorldLights.Add(go.transform, new Color(1f, 0.55f, 0.22f), 1.4f, 0.5f, 5f, 0.3f), i);
                        break;
                    case TownLayout.Glow.Lamp:
                        Flicker(WorldLights.Add(go.transform, new Color(1f, 0.75f, 0.4f), 0.9f, 0.3f, 3.5f, 1.8f), i);
                        break;
                }
            }

            if (woods != null)
                woods.SetTiles(woodCells.ToArray(), woodTiles.ToArray());
            LoadTimer.Mark("town: pieces");
            // The stairs down are the mausoleum's doorway (2026-10-11): the scene's stairway moves there and shows nothing
            // of its own; the mausoleum piece draws the door and the steps going down inside.
            var stairs = GameObject.Find("Stairs Down");
            if (Features.Camp)
            {
                // The camp has no stairs: the contracts are chosen from the billboard.
                if (stairs != null)
                    stairs.SetActive(false);
                GameSession.Current.Travel = default;
                return;
            }
            if (stairs != null && WorldArt.Get("mausoleum") != null)
            {
                var door = IsoMath.GroundToWorld(IsoMath.CellToGround(TownLayout.StairsCell));
                stairs.transform.position = new Vector3(door.x, door.y, stairs.transform.position.z);
                if (stairs.TryGetComponent<SpriteRenderer>(out var stairsRenderer))
                    stairsRenderer.enabled = false;
                if (stairs.TryGetComponent<CircleCollider2D>(out var trigger))
                    trigger.radius = 0.9f;
            }

            // Up the stairs from the first level: she comes out of the mausoleum, on the road before its door.
            var session = GameSession.Current;
            if (session.Travel.Arrival == Arrival.FromBelow)
            {
                var player = FindAnyObjectByType<PlayerController>();
                if (player != null)
                {
                    var outside = IsoMath.GroundToWorld(IsoMath.CellToGround(TownLayout.StairsCell + new Vector2Int(0, -3)));
                    player.transform.position = new Vector3(outside.x, outside.y, player.transform.position.z);
                }
            }
            session.Travel = default;
        }

        static bool IsWood(TownLayout.Piece piece) =>
            piece.Light == TownLayout.Glow.None && !(piece.Half.x > 0f && piece.Half.y > 0f) &&
            (piece.Name.StartsWith("camp_pine_", System.StringComparison.Ordinal) ||
             piece.Name.StartsWith("camp_broadleaf_", System.StringComparison.Ordinal) ||
             piece.Name.StartsWith("forest_bush_", System.StringComparison.Ordinal));

        /// <summary>A tilemap on the scene's grid drawn as the pieces are: each tile sorted by its foot with the characters,
        /// lit, on the Entities layer.</summary>
        static Tilemap Woods(Scene scene)
        {
            Grid grid = null;
            foreach (var root in scene.GetRootGameObjects())
                if ((grid = root.GetComponentInChildren<Grid>()) != null)
                    break;
            if (grid == null)
                return null;
            var go = new GameObject("Camp Woods", typeof(Tilemap), typeof(TilemapRenderer), typeof(DecorTilemap));
            go.transform.SetParent(grid.transform, false);
            var map = go.GetComponent<Tilemap>();
            map.tileAnchor = new Vector3(0.5f, 0.5f, 0f);
            var renderer = go.GetComponent<TilemapRenderer>();
            renderer.mode = TilemapRenderer.Mode.Individual;
            renderer.sortingLayerName = GameSortingLayers.Entities;
            var pipeline = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline;
            if (pipeline != null && pipeline.default2DMaterial != null)
                renderer.sharedMaterial = pipeline.default2DMaterial;
            return map;
        }

        // Where each camp piece burns, from its drawing (camp_art.py): the fire's flames, the forge's hearth and the smoke
        // from its chimney, a lamp's lantern and the billboard's.
        static void AddCampFire(FireFx fx, string name, Vector2 world)
        {
            switch (name)
            {
                case "camp_fire":
                    fx.Add(world + new Vector2(0f, 0.45f), FireKind.Campfire);
                    break;
                case "camp_forge":
                    fx.Add(world + new Vector2(0.74f, 0.2f), FireKind.Brazier);
                    fx.Add(world + new Vector2(0.74f, 2.0f), FireKind.Torch);
                    break;
                case "camp_lamp":
                    fx.Add(world + new Vector2(0.15f, 1.3f), FireKind.Lantern);
                    break;
                case "camp_billboard":
                    fx.Add(world + new Vector2(1.1f, 1.55f), FireKind.Lantern);
                    break;
            }
        }

        static void Flicker(UnityEngine.Rendering.Universal.Light2D light, int index)
        {
            if (light != null)
                light.gameObject.AddComponent<FlickerLight>().Init(light, index * 1.9f);
        }
    }
}

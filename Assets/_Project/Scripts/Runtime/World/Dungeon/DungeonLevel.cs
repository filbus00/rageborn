using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Tilemaps;

namespace ARPG
{
    /// <summary>
    /// Builds the dungeon level the player is heading to when the dungeon scene loads: generates its layout from the
    /// session's dungeon seed and the depth (<see cref="DungeonGenerator"/>), paints the tilemaps, and places the
    /// player, the stairs, the chests and the packs. It runs before the <see cref="EnemyManager"/> bakes its
    /// navigation grid from those tilemaps, and before the packs spawn their members.
    /// </summary>
    [DefaultExecutionOrder(-200)]
    public class DungeonLevel : MonoBehaviour
    {
        [SerializeField] Tilemap ground;
        [SerializeField] Tilemap walls;

        // The props (barrels, braziers, bones) on a tilemap of their own beside the walls, with no collider: she walks
        // through them (the owner, 2026-10-10: "make it so that they have no collision, it is annoying").
        Tilemap props;

        // The crypt and cave pieces (2026-10-10) drawn on their own tilemap; the walls tilemap keeps only invisible
        // blockers under them.
        Tilemap wallArt;

        /// <summary>Walls at full height everywhere, those in front of her faded (2026-10-26); false cuts the camera-side
        /// walls low as before.</summary>
        public const bool TallWalls = true;
        [Tooltip("No longer painted: the floors come from DungeonArt (2026-09-30). Kept so the scene's reference stays valid.")]
        [SerializeField] TileBase[] floorTiles;
        [SerializeField] TileBase wallTile;

        [Tooltip("The cut-down wall for walls between the camera and a room (WallRules). Empty draws every wall full height.")]
        [SerializeField] TileBase lowWallTile;

        [Tooltip("The room library the generator draws from.")]
        [SerializeField] RoomTemplate[] rooms;

        [SerializeField] EnemyDefinition normalEnemy;
        [SerializeField] EnemyDefinition championEnemy;
        [SerializeField] EnemyDefinition eliteEnemy;

        [Tooltip("The monsters (2026-10-13, the concept roster) and the bosses, found by name: a pack member's (Zombie, " +
                 "Mummy...) or a boss's (Tidewife, SaintMarrow, FirstWatchman).")]
        [SerializeField] EnemyDefinition[] deepRoster;

        [Tooltip("The act boss, fought in the arena on the act's last level.")]
        [SerializeField] EnemyDefinition bossEnemy;

        [SerializeField] Sprite stairsSprite;
        [SerializeField] Sprite chestClosedSprite;
        [SerializeField] Sprite chestOpenSprite;

        [Tooltip("This scene's own name, which the stairs between dungeon levels load.")]
        [SerializeField] string dungeonScene = "Dungeon";

        [SerializeField] string townScene = "Town";

        [Tooltip("The depth built when the scene is opened directly (in the editor), not reached by stairs.")]
        [SerializeField, Min(1)] int editorDepth = 1;

        string levelId;
        int depth;
        int levelSeed;

        public DungeonLayout Layout { get; private set; }

        /// <summary>This level's depth, 1 for the first.</summary>
        public int Depth => depth;

        // Shown once the level is up (Start), when reaching this depth brought a newcomer to town.
        string arrivalNotice;

        void Start()
        {
            LoadTimer.Mark("until the level's start");
            if (arrivalNotice != null)
                HintBanner.Current?.Show(arrivalNotice);
        }

        void Awake()
        {
            LoadTimer.Mark("scene");
            var session = GameSession.Current;
            var travel = session.Travel;
            depth = travel.Depth > 0 ? travel.Depth : editorDepth;
            var arrival = travel.Depth > 0 ? travel.Arrival : Arrival.FromAbove;
            session.Travel = default;
            // The contract's ground (2026-11-03): the Thornwood is the forest, the deeper contracts the old themes. A depth
            // outside the contract (the editor's test depth) takes the contract it belongs to.
            var contract = session.Company.Contract;
            if (depth < contract.FirstDepth || depth > contract.LastDepth)
                contract = ContractRules.At(depth);
            DungeonRules.Forest = contract.Forest;

            levelId = DungeonRules.LevelId(depth);
            LevelContext.Set(levelId);
            // Elite packs roll their affixes by depth (2026-10-08).
            var enemies = FindAnyObjectByType<EnemyManager>();
            if (enemies != null)
                enemies.Depth = depth;
            // The deepest depth reached brings newcomers to town (2026-10-05); the first time, a banner says who.
            // A new depth owes a boon (the roguelite, 2026-10-13; BoonDirector offers it).
            if (session.ReachDepth(depth) && !Features.Roguelite && Newcomers.TryArrivingAt(depth, out var newcomer))
                arrivalNotice = $"Word from town: a {Newcomers.Name(newcomer).ToLowerInvariant()} has arrived.";

            var shapes = new List<RoomShape>();
            foreach (var template in rooms)
            {
                var shape = template != null ? template.TryGetShape() : null;
                if (shape != null)
                    shapes.Add(shape);
            }
            if (shapes.Count == 0)
            {
                Debug.LogError("[ARPG] The dungeon has no usable room templates.", this);
                return;
            }

            var settings = new DungeonSettings();
            if (normalEnemy != null)
                settings.NormalAggroRange = normalEnemy.AggroRange;
            if (eliteEnemy != null)
                settings.EliteAggroRange = eliteEnemy.AggroRange;
            // Smaller packs (2026-11-03): packs of 8 to 15 put about 290 enemies on a level, slow to load and to tick; 5 to
            // 8 put about 185. The forest first, then every contract's levels (the Iron Gaol came up with 286). Claude's
            // numbers, to review.
            settings.MinPackSize = 5;
            settings.MaxPackSize = 8;

            levelSeed = DungeonRules.LevelSeed(session.DungeonSeed, depth);
            Layout = DungeonGenerator.Generate(levelSeed, depth, shapes, settings);
            GroundRules.ForestTrail.Clear();
            if (ForestLevel)
                CutTrails();
            // Raised and sunken floors are drawn at their height, and what stands on them lifted with them (2026-10-20).
            Elevation.Current = ElevationMap.From(Layout);
            if (wayIn != null)
                DarkenTrail(wayIn, transform);
            LoadTimer.Mark("generate");

            Paint();
            // Dust, rats, bats, drips and flickering candles in the crypt (2026-10-20).
            if (Layout.Theme == DungeonTheme.Crypt)
                Ambience.Begin(transform, Layout, levelSeed);
            LoadTimer.Mark("paint");
            RescueCorpses(session);
            if (arrival == Arrival.AtPortal && session.PortalDepth == depth)
            {
                // Back through the portal: it closes behind the player (as in Diablo 1).
                PlacePlayerAt(session.PortalPosition);
                session.ClosePortal();
            }
            else if (ForestLevel && wayIn != null && arrival == Arrival.FromAbove)
            {
                // Out of the way in (2026-11-10): from three cells in, in the dark, walking out onto the level.
                var start = wayIn.Mouth + wayIn.Into * Mathf.Min(3, wayIn.Length);
                PlacePlayer(start);
                var player = FindAnyObjectByType<PlayerController>();
                if (player != null)
                    TrailWalk.Begin(player, StickToward(start, -wayIn.Into), CellWorld(wayIn.Mouth - wayIn.Into), 1.5f);
            }
            else
            {
                PlacePlayer(ArrivalCell(arrival));
            }
            // The way in closes behind her once she is out of it (2026-11-24, the owner: "It is also possible to walk back
            // through an exit which should not be possible"): bushes grow across it and it blocks.
            if (ForestLevel && wayIn != null)
                CloseWayIn(wayIn);

            var root = new GameObject("Level " + depth).transform;
            // The roguelite (2026-10-13): a straight descent, no way back up.
            if (Features.Roguelite) { }
            else if (depth > 1)
                AddStairs(root, "Stairs Up", Layout.StairsUp, Layout.StairsUpInto, dungeonScene, depth - 1, Arrival.FromBelow);
            else
                AddStairs(root, "Stairs Up", Layout.StairsUp, Layout.StairsUpInto, townScene, 0, Arrival.FromBelow);
            if (Layout.HasStairsDown)
                AddStairs(root, "Stairs Down", Layout.StairsDown, Layout.StairsDownInto, dungeonScene, depth + 1, Arrival.FromAbove);

            for (var i = 0; i < Layout.Chests.Count; i++)
                AddChest(root, i, Layout.Chests[i]);

            for (var i = 0; i < Layout.Packs.Count; i++)
                AddPack(root, i, Layout.Packs[i]);
            LoadTimer.Mark("packs");

            if (Layout.HasBossArena)
                SetUpBoss(session, root);

            // The quests' things for this depth (2026-10-08).
            QuestObjectives.Create(this, Layout, root, depth, levelSeed);

            // Docs/05: a waypoint on every level; the Wanderer with the Portal Tome on its depth; an open portal. None in
            // the roguelite (2026-10-13): the run is one straight descent.
            if (!Features.Roguelite)
                Waypoint.Create(depth, IsoMath.CellToGround(Layout.Waypoint), root);
            if (!Features.Roguelite && depth == DungeonRules.PortalTomeDepth && Layout.HasWandererSpot)
                Wanderer.Create(IsoMath.CellToGround(Layout.WandererSpot), root);
            if (session.PortalDepth == depth)
                TownPortal.Create(false, depth, session.PortalPosition, root);

            var playerController = FindAnyObjectByType<PlayerController>();
            if (playerController != null)
                gameObject.AddComponent<Minimap>().Init(Layout, levelId, playerController.transform);
            LoadTimer.Mark("objectives, minimap");
        }

        Vector2Int ArrivalCell(Arrival arrival)
        {
            if (arrival == Arrival.FromBelow && (Layout.HasStairsDown || Layout.HasBossArena))
                return Layout.ArrivalFromBelow;
            if (arrival == Arrival.AtBoss && Layout.HasBossArena)
                return Layout.BossArenaEntry;
            if (arrival == Arrival.AtWaypoint)
                return Layout.Waypoint;
            return Layout.ArrivalFromAbove;
        }

        /// <summary>
        /// The boss waits in the arena until it is killed; after that, and for good in this game session, the arena
        /// holds the stairs down to the next depth (2026-10-05: one dungeon of 24 levels), or back to town from the last.
        /// The stairs stand near the arena's far edge, not in its middle, so walking over to the boss's loot does not end
        /// the level.
        /// </summary>
        void SetUpBoss(GameSession session, Transform root)
        {
            var key = levelId + "/Boss";
            var stairsCell = Layout.StairsDown;
            void AddWayOn()
            {
                // Past a contract's last boss the way leads back to the company (2026-11-03), not further down.
                if (depth < DungeonRules.Depths && depth < session.Company.Contract.LastDepth)
                    AddStairs(root, "Stairs Down", stairsCell, Vector2Int.zero, dungeonScene, depth + 1, Arrival.FromAbove);
                else
                    AddStairs(root, "Stairs To The Company", stairsCell, Vector2Int.zero, townScene, 0, Arrival.FromAbove);
            }
            if (session.IsKilled(key, 0))
            {
                AddWayOn();
                return;
            }
            if (bossEnemy == null)
            {
                Debug.LogError("[ARPG] The boss arena has no boss definition.", this);
                return;
            }

            // The boss of this depth (2026-10-05: one every 6 levels) and the adds it calls; a missing deep boss falls
            // back to the Warden so the arena is never empty.
            // A boss missing from the roster falls back to the Warden or the Tidewife without a word (found 2026-11-15, when
            // Add Deep Roster had dropped the Bandit King and the Brood Mother): say so.
            if (DungeonRules.Forest && (depth == 6 && Deep("BanditKing") == null || depth == 12 && Deep("BroodMother") == null))
                Debug.LogError($"[ARPG] The forest's boss for depth {depth} is missing from the dungeon's deep roster: run Tools > ARPG > Add Deep Roster.");
            BossFight fight;
            EnemyDefinition definition = bossEnemy, adds = normalEnemy;
            switch (depth)
            {
                // The forest's bosses while every level is a forest (2026-11-03; the owner: the forest is depths 1 to
                // 12): the Bandit King with his cutthroats and bowmen, the Brood Mother with her brood.
                case 6 when DungeonRules.Forest && Deep("BanditKing") != null:
                    var king = new GameObject("Bandit King Fight").AddComponent<BanditKingFight>();
                    king.Bowmen = Deep("BanditArcher");
                    fight = king;
                    definition = Deep("BanditKing");
                    adds = Deep("Bandit") ?? normalEnemy;
                    break;
                case 12 when DungeonRules.Forest && Deep("BroodMother") != null:
                    fight = new GameObject("Brood Mother Fight").AddComponent<BroodMotherFight>();
                    definition = Deep("BroodMother");
                    adds = Deep("Spider") ?? normalEnemy;
                    break;
                case 12 when Deep("Tidewife") != null:
                    fight = new GameObject("Tidewife Fight").AddComponent<TidewifeFight>();
                    definition = Deep("Tidewife");
                    adds = Deep("Zombie") ?? normalEnemy;
                    break;
                // The prison (2026-10-12): the Gaoler with the prisoners he lets out, the Hanged Magistrate with his bailiffs.
                case 18 when Deep("Gaoler") != null:
                    fight = new GameObject("Gaoler Fight").AddComponent<GaolerFight>();
                    definition = Deep("Gaoler");
                    adds = Deep("ShackledWretch") ?? Deep("Mummy") ?? normalEnemy;
                    break;
                case 24 when Deep("HangedMagistrate") != null:
                    fight = new GameObject("Hanged Magistrate Fight").AddComponent<HangedMagistrateFight>();
                    definition = Deep("HangedMagistrate");
                    adds = Deep("Turnkey") ?? Deep("SkeletonWarrior") ?? normalEnemy;
                    break;
                // Each 12 deeper since the prison came between (2026-10-12).
                case 30 when Deep("SaintMarrow") != null:
                    fight = new GameObject("Saint Marrow Fight").AddComponent<SaintMarrowFight>();
                    definition = Deep("SaintMarrow");
                    adds = Deep("AshPenitent") ?? Deep("SkeletonWarrior") ?? normalEnemy;
                    break;
                // The burnt library's end and the caves (2026-10-11): the Ash Archivist with his scribes, the Rift Mother
                // with her brood, and the First Watchman at the bottom.
                case 36 when Deep("AshArchivist") != null:
                    fight = new GameObject("Ash Archivist Fight").AddComponent<AshArchivistFight>();
                    definition = Deep("AshArchivist");
                    adds = Deep("QuillScribe") ?? Deep("DarkCultist") ?? normalEnemy;
                    break;
                case 42 when Deep("RiftMother") != null:
                    fight = new GameObject("Rift Mother Fight").AddComponent<RiftMotherFight>();
                    definition = Deep("RiftMother");
                    adds = Deep("Riftspawn") ?? Deep("Imp") ?? normalEnemy;
                    break;
                case 48 when Deep("FirstWatchman") != null:
                    fight = new GameObject("First Watchman Fight").AddComponent<FirstWatchmanFight>();
                    definition = Deep("FirstWatchman");
                    adds = Deep("OathlessWatchman") ?? Deep("Wraith") ?? normalEnemy;
                    break;
                default:
                    fight = new GameObject("Cinder Warden Fight").AddComponent<CinderWardenFight>();
                    break;
            }
            fight.Configure(definition, adds, Layout.EnemyLevel, IsoMath.CellToGround(Layout.BossArenaCenter),
                Layout.BossArenaRadius * 0.7071f, key,
                () =>
                {
                    AddWayOn();
                    // A quest waiting on this boss moves on (the kill is recorded by now).
                    QuestSync.Bosses();
                });
        }

        /// <summary>A corpse on this level whose spot is no longer floor (the generator changed since it fell) moves to
        /// the arrival point, so its gear can always be reached. Runs before the corpse spawner places the markers.</summary>
        void RescueCorpses(GameSession session)
        {
            var corpses = session.Corpses;
            for (var i = 0; i < corpses.Count; i++)
            {
                var corpse = corpses[i];
                if (corpse.LevelId != levelId || Layout.IsFloor(IsoMath.GroundToCell(corpse.GroundPosition)))
                    continue;
                session.MoveCorpse(corpse, IsoMath.CellToGround(Layout.ArrivalFromAbove));
            }
        }

        void OnDestroy()
        {
            // The next level may already have named itself; only clear our own name.
            if (LevelContext.CurrentId == levelId)
                LevelContext.Clear();
            if (Layout != null && Elevation.Current != null && Elevation.Current == elevation)
                Elevation.Current = null;
        }

        void Paint()
        {
            var bounds = Layout.Bounds;
            var area = new BoundsInt(bounds.xMin, bounds.yMin, 0, bounds.width, bounds.height, 1);
            var groundTiles = new TileBase[bounds.width * bounds.height];
            var wallTiles = new TileBase[groundTiles.Length];
            var propTiles = new TileBase[groundTiles.Length];
            var artTiles = new TileBase[groundTiles.Length];
            var steps = new List<(TileChangeData tile, int level)>();
            var theme = Layout.Theme;
            elevation = Elevation.Current;
            MeasureRock();
            if (theme == DungeonTheme.Crypt && !Layout.Cathedral)
                MeasureCorners();

            for (var y = 0; y < bounds.height; y++)
                for (var x = 0; x < bounds.width; x++)
                {
                    var cell = Layout.Get(bounds.xMin + x, bounds.yMin + y);
                    if (cell == DungeonCell.Void)
                        continue;
                    var index = x + y * bounds.width;
                    var at = new Vector2Int(bounds.xMin + x, bounds.yMin + y);
                    // A chasm (2026-10-20): the drop, no ground under it, an invisible blocker to stop her walking in.
                    if (Layout.Chasm.Contains(at))
                    {
                        var drop = DungeonArt.Piece(ThemePieces.Chasm(!Layout.Chasm.Contains(at + Vector2Int.right), !Layout.Chasm.Contains(at + Vector2Int.up)));
                        if (drop != null)
                            artTiles[index] = drop;
                        wallTiles[index] = DungeonArt.Blocker;
                        continue;
                    }
                    // Rock further from the open floor than this is left out: darkness, the earth around the rooms.
                    // The trail is open ground, though the trees round it stay dark as if it were not there.
                    var rock = trail.Contains(at) ? 0 : RockDistance(at);
                    // The cathedral shows only the walls; beyond them is dark, as in Diablo 1 (2026-10-26: rock drawn behind
                    // the walls made them look several blocks thick).
                    if (rock > (Layout.Cathedral ? 1 : RockShown))
                        continue;
                    if (rock > 1)
                    {
                        // The forest's depths spaced out (2026-11-24, ForestRules): a tree, a bush or the dark.
                        if (ForestLevel && !trailFront.Contains(at))
                        {
                            var growth = Growth(at, false);
                            if (growth == ForestGrowth.Bare)
                            {
                                // The forest floor between the trees, darker the deeper in (no hole of black).
                                groundTiles[index] = DungeonArt.Floor(Layout.StyleAt(at), 0, -1);
                                bareGround.Add((at, RockShade[Mathf.Min(rock, RockShade.Length - 1)] * 0.8f));
                                continue;
                            }
                            jitter[at] = ForestRules.Offset(PieceHash(at));
                            if (growth == ForestGrowth.Bush)
                            {
                                var bushPiece = DungeonArt.Piece(TrailBush(at));
                                if (bushPiece != null)
                                {
                                    artTiles[index] = bushPiece;
                                    continue;
                                }
                            }
                        }
                        var rockPiece = DungeonArt.Piece(trailFront.Contains(at) ? TrailBush(at) : ThemePieces.Rock(theme, PieceHash(at)));
                        if (rockPiece != null)
                            artTiles[index] = rockPiece;
                        else
                            wallTiles[index] = DungeonArt.Wall(false, WallVariant(at.x, at.y), false);
                        continue;
                    }
                    var freeStanding = Layout.FreeStanding.Contains(at);
                    // Every wall at full height since 2026-10-26 (the owner: "in diablo 1, the walls are higher and become see
                    // trough when you are behind them"); the ones in front of her fade (WallFade). Before, the walls on the
                    // camera side of the floor were cut low.
                    var cameraSide = !TallWalls && !freeStanding && WallRules.IsCameraSide(IsOpenCell, at.x, at.y);
                    // The room's floor style in one of its variants, with any decal drawn on; under walls too, so a wall
                    // never shows the void behind it.
                    var style = Layout.StyleAt(at);
                    var variant = DungeonArt.VariantAt(style, at, (int)(LightingRules.FloorShade(at * 7).r * 1000f));
                    var decal = Layout.Decals.TryGetValue(at, out var kind) ? (int)kind : -1;
                    groundTiles[index] = DungeonArt.Floor(style, variant, decal);
                    // Only the level's outer and dividing walls are cut low on the camera side: a pillar or stub standing
                    // inside a room keeps its height (cut low, a 2 x 2 pillar read as a cross of stubs).
                    // Rock with no floor beside it is drawn the same but blocks nothing (2026-10-08: the rock between and
                    // around the rooms is many thousand cells; colliders only where she can reach).
                    // The crypt or cave piece when imported (2026-10-10), over an invisible blocker; else the older walls.
                    var pieceName = cell == DungeonCell.Wall && !IsStairsWall(at)
                        ? trailFront.Contains(at) ? TrailBush(at) : CutWall(at, cameraSide, freeStanding) ??
                          ThemePieces.Wall(theme, IsOpenCell, at.x, at.y, cameraSide, freeStanding, Layout.Ledges.Contains(at), PieceHash(at))
                        : null;
                    // The clearing's edge spaced out too (2026-11-24, ForestRules): bushes in the gaps between its trees.
                    if (ForestLevel && pieceName != null && pieceName.StartsWith("forest_tree_"))
                    {
                        if (Growth(at, true) == ForestGrowth.Bush)
                            pieceName = TrailBush(at);
                        jitter[at] = ForestRules.Offset(PieceHash(at));
                    }
                    var piece = pieceName != null ? DungeonArt.Piece(pieceName) : null;
                    if (piece != null)
                    {
                        artTiles[index] = piece;
                        if (TouchesOpen(at))
                            wallTiles[index] = DungeonArt.Blocker;
                    }
                    else if (cell == DungeonCell.Wall && IsStairsWall(at))
                        wallTiles[index] = DungeonArt.Blocker;
                    else if (cell == DungeonCell.Wall)
                        wallTiles[index] = DungeonArt.Wall(cameraSide, cameraSide ? LowWallVariant(at.x, at.y) : freeStanding ? WallVariant(at.x, at.y) : TallWallVariant(at.x, at.y),
                            TouchesOpen(at));
                    else if (cell == DungeonCell.Prop && Layout.Props.TryGetValue(at, out var prop))
                    {
                        propTiles[index] = DungeonArt.Prop(prop, (int)(WallHash(at.x, at.y, 11) * 1000f));
                        // A big prop is walked around (2026-11-10); the nav grid marks it low (EnemyManager).
                        if (DungeonDressing.Blocks(prop))
                            wallTiles[index] = DungeonArt.Blocker;
                    }
                    // Steps go on the floor's own layers, under whoever walks them (2026-10-20); a pit's sunk with it.
                    if (Layout.TerraceStairs.TryGetValue(at, out var down))
                    {
                        Elevation.Current.StepLevels(at, down, out _, out var foot);
                        // In the crypt a flight is one piece three cells wide, drawn at its middle cell (2026-10-20: three
                        // pieces showed their sides across the flight).
                        var across = new Vector2Int(down.y, down.x);
                        var middle = Layout.TerraceStairs.TryGetValue(at + across, out var a) && a == down &&
                                     Layout.TerraceStairs.TryGetValue(at - across, out var b) && b == down;
                        var stepPiece = theme == DungeonTheme.Cave ? DungeonArt.Piece(ThemePieces.Stairs(theme, down))
                            : middle ? DungeonArt.Piece(ThemePieces.Flight(down)) : null;
                        if (stepPiece != null)
                            steps.Add((new TileChangeData(new Vector3Int(at.x, at.y, 0), stepPiece, Color.white, Matrix4x4.identity), foot));
                    }
                    // The crypt's rims (2026-10-20): a pit's edge, a balustrade at floor level with stone dropping into it; a
                    // dais's front, the stone face dropping from the raised floor (drawn over the rim, LiftFloors), with a
                    // shadow on the floor before it.
                    if (theme != DungeonTheme.Cave && Layout.Ledges.Contains(at))
                    {
                        if (NextToPit(at))
                        {
                            var sides = (Layout.Sunken.Contains(at + Vector2Int.left) ? 1 : 0) | (Layout.Sunken.Contains(at + Vector2Int.down) ? 2 : 0) |
                                        (Layout.Sunken.Contains(at + Vector2Int.right) ? 4 : 0) | (Layout.Sunken.Contains(at + Vector2Int.up) ? 8 : 0);
                            var name = ThemePieces.PitRim(sides);
                            artTiles[index] = name != null ? DungeonArt.Piece(name) : null;
                        }
                        else
                            artTiles[index] = null; // its face is drawn by Layer, a level down

                    }
                }

            ground.ClearAllTiles();
            walls.ClearAllTiles();
            // One ground through every room, painted from the ground textures (GroundPainter); the old per-room floors
            // only when those are missing.
            var floorCells = new List<Vector2Int>();
            for (var y = 0; y < bounds.height; y++)
                for (var x = 0; x < bounds.width; x++)
                    if (groundTiles[x + y * bounds.width] != null)
                        floorCells.Add(new Vector2Int(bounds.xMin + x, bounds.yMin + y));
            // The painter shades its cells as it paints them (2026-10-06); the fallback floors are tinted tile by tile.
            LoadTimer.Mark("paint: cells");
            if (!GroundPainter.PaintDungeon(ground, floorCells, Layout.Decals, theme, Layout.Raised, Layout.Sunken))
            {
                ground.SetTilesBlock(area, groundTiles);
                WorldLights.ShadeGround(ground);
            }
            var meshes = GroundPainter.DrawsAsMeshes(ground);
            foreach (var (bareCell, shade) in bareGround)
            {
                if (meshes)
                {
                    GroundPainter.Tint(bareCell, new Color(shade, shade, shade, 1f));
                    continue;
                }
                var at3 = new Vector3Int(bareCell.x, bareCell.y, 0);
                ground.SetTileFlags(at3, TileFlags.None);
                ground.SetColor(at3, new Color(shade, shade, shade, 1f));
            }
            if (meshes)
                GroundPainter.ApplyTints();
            LoadTimer.Mark("paint: ground");
            SetShaded(walls, area, wallTiles);
            var propMap = PropTilemap();
            propMap.ClearAllTiles();
            propMap.SetTilesBlock(area, propTiles);
            wallArt ??= Overlay("Wall Art");
            wallArt.ClearAllTiles();
            SetShaded(wallArt, area, artTiles);
            Layer(steps);
            if (TallWalls)
            {
                var fade = GetComponent<WallFade>();
                if (fade == null)
                    fade = gameObject.AddComponent<WallFade>();
                var wallMaps = new List<Tilemap> { walls };
                foreach (Transform child in walls.transform.parent)
                    if (child.name.StartsWith("Wall Art", System.StringComparison.Ordinal) && child.TryGetComponent<Tilemap>(out var map))
                        wallMaps.Add(map);
                fade.Watch(wallMaps);
            }
            LoadTimer.Mark("paint: walls");

            // Braziers and candles light their corner of a dark level.
            var lights = new GameObject("Prop Lights").transform;
            lights.SetParent(transform, false);
            // At most MaxPropLights lit (2026-10-08: lairs bring fires, braziers and candles; the phone draws every 2D
            // light): fires first, then braziers and torches, then candles.
            var lit = new List<KeyValuePair<Vector2Int, PropKind>>();
            foreach (var pair in Layout.Props)
                if (DungeonDressing.IsLit(pair.Value))
                    lit.Add(pair);
            lit.Sort((a, b) => LightRank(a.Value).CompareTo(LightRank(b.Value)));
            if (lit.Count > MaxPropLights)
                lit.RemoveRange(MaxPropLights, lit.Count - MaxPropLights);
            // Sparks and smoke at every fire, lit or not, and what drifts in the air (2026-11-15).
            foreach (var pair in Layout.Props)
                if (DungeonDressing.IsLit(pair.Value))
                    Fires.Add((Vector2)CellWorld(pair.Key) + new Vector2(0f, FlameHeight(pair.Value)), FireOf(pair.Value));
            foreach (var pair in lit)
            {
                var go = new GameObject(pair.Value.ToString());
                go.transform.SetParent(lights, false);
                go.transform.position = CellWorld(pair.Key);
                var brazier = pair.Value == PropKind.Brazier;
                var torch = pair.Value == PropKind.Torch;
                var campfire = pair.Value == PropKind.Campfire;
                var hellfire = pair.Value == PropKind.Hellfire;
                var light = campfire
                    ? WorldLights.Add(go.transform, new Color(1f, 0.6f, 0.3f), 1.4f, 0.3f, 5.5f, 0.3f)
                    : hellfire
                        // Red in the old deep; the Rift's own fire is violet (2026-11-16).
                        ? WorldLights.Add(go.transform, RiftLevel ? new Color(0.72f, 0.45f, 1f) : new Color(1f, 0.25f, 0.15f), 1.5f, 0.3f, 5f, 0.3f)
                        : WorldLights.Add(go.transform, new Color(1f, 0.55f, 0.25f), brazier ? 1.3f : torch ? 1.1f : 0.9f, 0.3f,
                            brazier ? 4.5f : torch ? 4f : 3f, torch ? 1.2f : 0.3f);
                if (light != null)
                    go.AddComponent<FlickerLight>().Init(light, pair.Key.x * 1.7f + pair.Key.y);
            }

            DressWalls(lights);
        }

        const int MaxPropLights = 48;

        FireFx fires;

        // Made when the first fire asks (the props' in Paint, or a stairway's torches before it).
        FireFx Fires => fires != null ? fires
            : fires = FireFx.Begin(transform, ForestLevel ? MoteKind.Fireflies : Layout.Theme == DungeonTheme.Prison ? MoteKind.Dust :
                Layout.Theme == DungeonTheme.Library ? MoteKind.Embers : RiftLevel ? MoteKind.RiftSparks : MoteKind.None);

        static FireKind FireOf(PropKind kind) =>
            kind == PropKind.Campfire ? FireKind.Campfire : kind == PropKind.Brazier ? FireKind.Brazier : kind == PropKind.Torch ? FireKind.Torch
            : kind == PropKind.Hellfire ? FireKind.Hellfire : kind == PropKind.BurningBooks ? FireKind.Campfire : FireKind.Candles;

        // Where a prop's flame is over its cell's middle (world units), by its picture.
        static float FlameHeight(PropKind kind) =>
            kind == PropKind.Torch ? 0.95f : kind == PropKind.Brazier ? 0.8f : kind == PropKind.Candles ? 0.35f : 0.45f;

        static int LightRank(PropKind kind) =>
            kind == PropKind.Campfire || kind == PropKind.Hellfire ? 0 : kind == PropKind.Brazier || kind == PropKind.Torch ? 1 : 2;

        // Wall details (WorldArt, the owner's "torches"; 2026-10-04): about one full-height wall block in nine that
        // faces into the room carries a torch, chains or a banner on its face (candles, skulls and cobwebs on its top until
        // 2026-10-11, when the walls became twice her height).
        // Picked by a hash of the cell, so a level dresses the same every time without touching the generator. Torches
        // light their stretch of wall, at most MaxWallTorches a level.
        const float WallDetailChance = 0.11f;
        const int MaxWallTorches = 14;
        const float LibraryPierChance = 0.6f;
        static readonly string[] FaceDetails = { "wall_torch", "wall_torch", "wall_torch", "wall_chains", "wall_banner" };

        void DressWalls(Transform parent)
        {
            var bounds = Layout.Bounds;
            var torches = 0;
            for (var x = bounds.xMin; x < bounds.xMax; x++)
                for (var y = bounds.yMin; y < bounds.yMax; y++)
                {
                    var at = new Vector2Int(x, y);
                    // The burnt library's stone piers carry a fitting more often than not (2026-11-16): its light is theirs.
                    var pier = Layout.Theme == DungeonTheme.Library && !Layout.FreeStanding.Contains(at) && ThemePieces.LibraryPier(x, y) &&
                               WorldArt.Get("library_wall_torch_x") != null;
                    if (Layout.Get(at) != DungeonCell.Wall || WallHash(x, y, 1) > (pier ? LibraryPierChance : WallDetailChance))
                        continue;
                    // Torches and banners hang on built walls: not on the caves' boulders or a cut corner (2026-10-10), nor on
                    // the burnt library's shelves (2026-10-11); in the prison on its walls, not on its cages' bars (2026-10-12).
                    var built = pier || Layout.Theme == DungeonTheme.Crypt || Layout.Theme == DungeonTheme.Prison && !Layout.FreeStanding.Contains(at);
                    if (!built || ThemePieces.Diagonal(IsOpenCell, x, y) != null)
                        continue;
                    if (IsStairsWall(at) || IsStairsWall(at + Vector2Int.right) || IsStairsWall(at + Vector2Int.left) ||
                        IsStairsWall(at + Vector2Int.up) || IsStairsWall(at + Vector2Int.down))
                        continue;
                    if (!Layout.FreeStanding.Contains(at) && WallRules.IsCameraSide(IsOpenCell, x, y))
                        continue;
                    // The faces the camera sees: toward -x (left front) and -y (right front).
                    bool faceX = IsOpenCell(x - 1, y), faceY = IsOpenCell(x, y - 1);
                    if (!faceX && !faceY)
                        continue;
                    var name = FaceDetails[(int)(WallHash(x, y, 3) * FaceDetails.Length) % FaceDetails.Length];
                    var torch = name == "wall_torch";
                    if (torch && torches >= MaxWallTorches)
                        name = "wall_chains";
                    name += faceX && (!faceY || WallHash(x, y, 4) < 0.5f) ? "_x" : "_y";
                    // The gaol's own fittings, drawn for its walls (2026-11-14), when they are in.
                    if (Layout.Theme == DungeonTheme.Prison && WorldArt.Get("gaol_" + name) != null)
                        name = "gaol_" + name;
                    // The library's: a sconce of candles, a portrait, a hanging (library_art.py).
                    if (pier)
                        name = "library_" + name;
                    // A hair in front of its own block, so it draws over the wall and under anyone standing before it.
                    var detail = WorldArt.Place(name, parent, CellWorld(at) + new Vector3(0f, DrawLevel(at) * elevation.LevelHeight - 0.01f, 0f));
                    if (detail == null || !torch || name.EndsWith("wall_chains_x") || name.EndsWith("wall_chains_y"))
                        continue;
                    torches++;
                    // The gaol's torch burns on the block's face: left of its middle on the -x face, right on the -y.
                    if (name.StartsWith("gaol_") || name.StartsWith("library_"))
                        Fires.Add((Vector2)detail.transform.position + new Vector2(name.EndsWith("_x") ? -0.26f : 0.26f, 1.3f), name.StartsWith("library_") ? FireKind.Candles : FireKind.Torch);
                    var glow = WorldLights.Add(detail.transform, new Color(1f, 0.55f, 0.25f), 1.0f, 0.3f, 3.5f, 0.5f);
                    if (glow != null)
                        detail.gameObject.AddComponent<FlickerLight>().Init(glow, x * 1.3f + y * 0.7f);
                }
        }

        static float WallHash(int x, int y, int salt)
        {
            unchecked
            {
                var h = (uint)(x * 73856093) ^ (uint)(y * 19349663) ^ (uint)(salt * 83492791);
                h ^= h >> 13;
                h *= 0x5bd1e995;
                h ^= h >> 15;
                return (h & 0xFFFFFF) / (float)0x1000000;
            }
        }

        /// <summary>Which wall variant a block shows: the plain one (wall_1) about half the time, else the timber,
        /// broken or mossy one, by a hash of the cell.</summary>
        static int WallVariant(int x, int y)
        {
            var h = WallHash(x, y, 5);
            return h < 0.55f ? 0 : 1 + Mathf.Min(2, (int)((h - 0.55f) / 0.45f * 3f));
        }

        // The tall wall faces (2026-10-08): wall_5 to wall_16, three themes of four, crypt at the top, ruin in the middle,
        // demonic at the bottom (the owner: "more rugged and broken down and more demonic the further down"). Each block
        // takes its theme from the depth with a little spread, so the change comes on gradually, and its variant by a
        // hash. Without them (an older import), the short walls.
        const int FirstTallWall = 4;
        const int TallThemes = 3;
        const int TallPerTheme = 4;

        int TallWallVariant(int x, int y)
        {
            if (DungeonArt.WallVariants(false) < FirstTallWall + TallThemes * TallPerTheme)
                return WallVariant(x, y);
            var theme = Mathf.Clamp(Mathf.FloorToInt(ThemeAt(x, y)), 0, TallThemes - 1);
            var h = WallHash(x, y, 6);
            // The plain variant half the time, the others shared out.
            var variant = h < 0.45f ? 0 : 1 + Mathf.Min(2, (int)((h - 0.45f) / 0.55f * 3f));
            return FirstTallWall + theme * TallPerTheme + variant;
        }

        // The theme a depth leans to, 0 (crypt) to 3: depth 1 is 0, 24 is 3, each block nudged by up to half a theme.
        float ThemeAt(int x, int y) => (depth - 1) / (float)(DungeonRules.Depths - 1) * TallThemes + (WallHash(x, y, 7) - 0.5f);

        // Camera-side walls: the demonic low walls (wall_low_5, 6) where the demonic theme has come.
        int LowWallVariant(int x, int y)
        {
            if (DungeonArt.WallVariants(true) >= 6 && ThemeAt(x, y) >= 2f)
                return 4 + (WallHash(x, y, 8) < 0.7f ? 0 : 1);
            return WallVariant(x, y);
        }

        // How many cells of rock around the open floor are drawn, darkening into black (2026-10-08: the rock between the
        // rooms, so the level reads as dug out of the earth rather than laid on a black page).
        const int RockShown = 4;
        static readonly float[] RockShade = { 1f, 1f, 0.5f, 0.26f, 0.1f };
        int[,] rockDistance;

        // Chebyshev distance from each wall cell to the nearest open cell, up to RockShown + 1.
        // How open each grid corner is, smoothed (WallCutRules), for the crypt's curved walls (2026-10-25). Corner (i, j)
        // is the -x -y corner of cell (i, j).
        float[] corners;

        void MeasureCorners()
        {
            var b = Layout.Bounds;
            var w = b.width + 1;
            var h = b.height + 1;
            var raw = new float[w * h];
            for (var j = 0; j < h; j++)
                for (var i = 0; i < w; i++)
                {
                    var x = b.xMin + i;
                    var y = b.yMin + j;
                    raw[i + j * w] = WallCutRules.CornerOpen(IsOpenCell(x - 1, y - 1), IsOpenCell(x, y - 1), IsOpenCell(x - 1, y), IsOpenCell(x, y));
                }
            corners = new float[w * h];
            for (var j = 0; j < h; j++)
                for (var i = 0; i < w; i++)
                {
                    float sum = 0f, weight = 0f;
                    for (var dj = -1; dj <= 1; dj++)
                        for (var di = -1; di <= 1; di++)
                        {
                            var ii = i + di;
                            var jj = j + dj;
                            if (ii < 0 || jj < 0 || ii >= w || jj >= h)
                                continue;
                            var k = (di == 0 ? 2f : 1f) * (dj == 0 ? 2f : 1f);
                            sum += raw[ii + jj * w] * k;
                            weight += k;
                        }
                    corners[i + j * w] = sum / weight;
                }
        }

        float Corner(int x, int y)
        {
            var b = Layout.Bounds;
            var i = x - b.xMin;
            var j = y - b.yMin;
            if (corners == null || i < 0 || j < 0 || i > b.width || j > b.height)
                return 0f;
            return corners[i + j * (b.width + 1)];
        }

        // A crypt wall beside the floor cut along the smoothed outline, or null for its usual piece.
        string CutWall(Vector2Int at, bool cameraSide, bool freeStanding)
        {
            if (corners == null || freeStanding || Layout.Ledges.Contains(at) || Layout.Chasm.Contains(at))
                return null;
            if (!WallCutRules.TryCut(Corner(at.x, at.y), Corner(at.x + 1, at.y), Corner(at.x + 1, at.y + 1), Corner(at.x, at.y + 1), out var a, out var b))
                return null;
            return "crypt_cut_" + a + b + (cameraSide ? "_low" : "");
        }

        void MeasureRock()
        {
            var b = Layout.Bounds;
            rockDistance = new int[b.width, b.height];
            var queue = new Queue<Vector2Int>();
            for (var x = b.xMin; x < b.xMax; x++)
                for (var y = b.yMin; y < b.yMax; y++)
                {
                    // The trail cut into the trees keeps the trees round it as deep and dark as before.
                    var open = IsOpenCell(x, y) && !trail.Contains(new Vector2Int(x, y));
                    rockDistance[x - b.xMin, y - b.yMin] = open ? 0 : RockShown + 1;
                    if (open)
                        queue.Enqueue(new Vector2Int(x, y));
                }
            while (queue.Count > 0)
            {
                var cell = queue.Dequeue();
                var d = rockDistance[cell.x - b.xMin, cell.y - b.yMin] + 1;
                if (d > RockShown)
                    continue;
                for (var dx = -1; dx <= 1; dx++)
                    for (var dy = -1; dy <= 1; dy++)
                    {
                        var next = new Vector2Int(cell.x + dx, cell.y + dy);
                        if (!b.Contains(next) || rockDistance[next.x - b.xMin, next.y - b.yMin] <= d)
                            continue;
                        rockDistance[next.x - b.xMin, next.y - b.yMin] = d;
                        queue.Enqueue(next);
                    }
            }
        }

        int RockDistance(Vector2Int cell)
        {
            var b = Layout.Bounds;
            return b.Contains(cell) ? rockDistance[cell.x - b.xMin, cell.y - b.yMin] : RockShown + 1;
        }

        // Each wall block takes its own shade, so a run of wall does not read as one repeated box; one stone through every
        // room (the owner, 2026-10-04: no per-room looks). Props keep their own colours. Rock away from the floor darkens.
        // Walls and rock darken away from the floor. Set with their tiles in one call (2026-10-11: four tilemap calls a
        // cell, after the tiles, took a good part of the load on the phone).
        // The forest's bare cells among the trees and how dark their ground is drawn (2026-11-24).
        readonly List<(Vector2Int, float)> bareGround = new List<(Vector2Int, float)>();

        // Where each forest tree or bush stands off its cell's middle (2026-11-24, ForestRules.Offset).
        readonly Dictionary<Vector2Int, Vector2> jitter = new Dictionary<Vector2Int, Vector2>();

        // What grows on a forest cell: an edge cell (touching the floor) or one deeper in, spaced from its neighbours.
        ForestGrowth Growth(Vector2Int at, bool edge)
        {
            bool Tree(Vector2Int c) => Layout.Get(c) == DungeonCell.Wall && !trail.Contains(c) &&
                                       ForestRules.Raw(TouchesOpen(c), PieceHash(c)) == ForestGrowth.Tree;
            return ForestRules.At(edge, PieceHash(at), Tree(at + Vector2Int.left), Tree(at + Vector2Int.down));
        }

        void SetShaded(Tilemap map, BoundsInt area, TileBase[] tiles)
        {
            var changes = new List<TileChangeData>(tiles.Length / 2);
            for (var y = 0; y < area.size.y; y++)
                for (var x = 0; x < area.size.x; x++)
                {
                    var tile = tiles[x + y * area.size.x];
                    if (tile == null)
                        continue;
                    var at = new Vector2Int(area.xMin + x, area.yMin + y);
                    var place = map == wallArt && jitter.TryGetValue(at, out var off) ? Matrix4x4.Translate(off) : Matrix4x4.identity;
                    changes.Add(new TileChangeData(new Vector3Int(at.x, at.y, 0), tile, WallTint(at), place));
                }
            map.SetTiles(changes.ToArray(), true);
        }

        Color WallTint(Vector2Int at)
        {
            if (Layout.Get(at) != DungeonCell.Wall || RockDistance(at) > RockShown)
                return Color.white;
            var shade = (0.9f + 0.1f * LightingRules.FloorShade(at * 3).g) * RockShade[RockDistance(at)];
            return new Color(shade, shade, shade, 1f);
        }

        // Made once beside the walls, drawn the same way (sorted with the characters), but blocking nothing: the enemy
        // manager bakes its nav grid from the walls alone.
        Tilemap PropTilemap() => props != null ? props : props = Overlay("Props");

        Tilemap Overlay(string name)
        {
            var go = new GameObject(name, typeof(Tilemap), typeof(TilemapRenderer), typeof(DecorTilemap));
            go.transform.SetParent(walls.transform.parent, false);
            go.transform.localPosition = walls.transform.localPosition;
            var map = go.GetComponent<Tilemap>();
            map.tileAnchor = walls.tileAnchor;
            map.orientation = walls.orientation;
            var from = walls.GetComponent<TilemapRenderer>();
            var to = go.GetComponent<TilemapRenderer>();
            to.sortingLayerID = from.sortingLayerID;
            to.sortingOrder = from.sortingOrder;
            to.mode = from.mode;
            to.sortOrder = from.sortOrder;
            to.sharedMaterial = from.sharedMaterial;
            return map;
        }

        // The wall cells a stairway is set into, drawn by the stairway itself.
        // The wall cells a stairway's doorway stands in: the one behind its floor cell and the one each side (2026-10-11,
        // the owner: "The stairs between levels are too small"; the piece is three cells wide, and WallStairs keeps the
        // wall straight there).
        bool IsStairsWall(Vector2Int cell) =>
            // The forest's way on is a gate standing on the path (2026-11-10): its trees are drawn as any others.
            !ForestLevel && Layout.StairsUpInto != Vector2Int.zero && InDoorway(cell, Layout.StairsUp + Layout.StairsUpInto, Layout.StairsUpInto) ||
            Layout.HasStairsDown && Layout.StairsDownInto != Vector2Int.zero && InDoorway(cell, Layout.StairsDown + Layout.StairsDownInto, Layout.StairsDownInto);

        static bool InDoorway(Vector2Int cell, Vector2Int middle, Vector2Int into)
        {
            var side = new Vector2Int(into.y, into.x);
            return cell == middle || cell == middle + side || cell == middle - side;
        }

        static int PieceHash(Vector2Int cell) => (int)(WallHash(cell.x, cell.y, 9) * 100000f);

        bool TouchesOpen(Vector2Int cell)
        {
            for (var dx = -1; dx <= 1; dx++)
                for (var dy = -1; dy <= 1; dy++)
                    if (IsOpenCell(cell.x + dx, cell.y + dy))
                        return true;
            return false;
        }

        // Floor for the low-wall rule: a prop stands on floor, so a wall in front of it is still a camera-side wall.
        bool IsOpenCell(int x, int y) => Layout.Get(x, y) == DungeonCell.Floor || Layout.Get(x, y) == DungeonCell.Prop;

        ElevationMap elevation;
        readonly HashSet<Vector2Int> shadowed = new HashSet<Vector2Int>();

        /// <summary>The shade of the floor right before a dais's face (2026-10-20).</summary>
        const float FaceShadow = 0.62f;

        bool NextToPit(Vector2Int cell)
        {
            for (var dx = -1; dx <= 1; dx++)
                for (var dy = -1; dy <= 1; dy++)
                    if (Layout.Sunken.Contains(new Vector2Int(cell.x + dx, cell.y + dy)))
                        return true;
            return false;
        }

        /// <summary>
        /// Draws every cell at its floor's height (2026-10-20: daises and pits; 2026-10-21: climbing levels, each hall a
        /// level up): ground, props and wall art go to copies of their tilemaps lifted <see cref="ElevationMap.LevelHeight"/>
        /// a level, a higher level's ground drawn over a lower one's; steps on the ground layers at their foot's level.
        /// Outside the caves every drop the camera sees (a cell higher than the cell at its -x or -y) gets dressed stone
        /// faces down to the lower one, a balustrade on top where a rim stands, and a shadow on the floor before it. The
        /// ground tilemap keeps its tiles for the nav grid but is no longer drawn.
        /// </summary>
        void Layer(List<(TileChangeData tile, int level)> steps)
        {
            var h = elevation.LevelHeight;
            var b = Layout.Bounds;
            // A flat level (every contract's, 2026-11-29) has nothing to lift: copying its ground, props and trees onto
            // level 0's tilemaps laid every tile a second time, about a second of the load on the iPhone 11.
            if (steps.Count == 0 && Flat(b))
                return;
            var faces = Layout.Theme != DungeonTheme.Cave;
            var grounds = new Dictionary<int, List<TileChangeData>>();
            var props = new Dictionary<int, List<TileChangeData>>();
            var arts = new Dictionary<int, List<TileChangeData>>();
            var stepsByLevel = new Dictionary<int, List<TileChangeData>>();
            var propMap = PropTilemap();
            void Add(Dictionary<int, List<TileChangeData>> into, int level, TileChangeData tile)
            {
                if (!into.TryGetValue(level, out var list))
                    into[level] = list = new List<TileChangeData>();
                list.Add(tile);
            }
            bool Drawn(Vector3Int at) => ground.GetTile(at) != null || wallArt.GetTile(at) != null;

            // Faces first, so the floor before them can be shaded as it is laid.
            for (var x = b.xMin; x < b.xMax && faces; x++)
                for (var y = b.yMin; y < b.yMax; y++)
                {
                    var cell = new Vector2Int(x, y);
                    var at = new Vector3Int(x, y, 0);
                    if (!Drawn(at) || Layout.Chasm.Contains(cell) || Layout.TerraceStairs.ContainsKey(cell))
                        continue;
                    var level = DrawLevel(cell);
                    var left = new Vector3Int(x - 1, y, 0);
                    var below = new Vector3Int(x, y - 1, 0);
                    // Steps before a cell rise to it: no drop there (2026-10-25, the owner: "The stairs now render with a
                    // wall"; a step counted at its foot put a face across the top of the flight).
                    var levelX = Drawn(left) ? FaceLevel(cell + Vector2Int.left) : level;
                    var levelY = Drawn(below) ? FaceLevel(cell + Vector2Int.down) : level;
                    var lowest = Mathf.Min(levelX, levelY);
                    if (lowest >= level)
                        continue;
                    var rim = Layout.Ledges.Contains(cell) && !NextToPit(cell);
                    for (var k = lowest; k < level; k++)
                    {
                        var name = ThemePieces.DaisEdge(levelX <= k, levelY <= k, rim && k == level - 1);
                        var piece = name != null ? DungeonArt.Piece(name) : null;
                        if (piece != null)
                            Add(arts, k, new TileChangeData(at, piece, Color.white, Matrix4x4.identity));
                    }
                    if (levelX < level)
                        shadowed.Add(cell + Vector2Int.left);
                    if (levelY < level)
                        shadowed.Add(cell + Vector2Int.down);
                }

            for (var x = b.xMin; x < b.xMax; x++)
                for (var y = b.yMin; y < b.yMax; y++)
                {
                    var cell = new Vector2Int(x, y);
                    var at = new Vector3Int(x, y, 0);
                    var level = DrawLevel(cell);
                    var tile = ground.GetTile(at);
                    if (tile != null)
                    {
                        var c = ground.GetColor(at);
                        if (shadowed.Contains(cell))
                            c = new Color(c.r * FaceShadow, c.g * FaceShadow, c.b * FaceShadow, c.a);
                        Add(grounds, level, new TileChangeData(at, tile, c, ground.GetTransformMatrix(at)));
                    }
                    tile = propMap.GetTile(at);
                    if (tile != null)
                        Add(props, level, new TileChangeData(at, tile, propMap.GetColor(at), propMap.GetTransformMatrix(at)));
                    tile = wallArt.GetTile(at);
                    if (tile != null)
                        Add(arts, level, new TileChangeData(at, tile, wallArt.GetColor(at), wallArt.GetTransformMatrix(at)));
                }
            foreach (var (tile, level) in steps)
                Add(stepsByLevel, level, tile);

            // The ground stays for the nav grid, undrawn; props and wall art move to their levels.
            ground.GetComponent<TilemapRenderer>().enabled = false;
            propMap.ClearAllTiles();
            wallArt.ClearAllTiles();
            foreach (var pair in grounds)
                GroundCopy("Ground " + pair.Key, pair.Key * h, pair.Key * 3).SetTiles(pair.Value.ToArray(), true);
            foreach (var pair in stepsByLevel)
                GroundCopy("Steps " + pair.Key, pair.Key * h, pair.Key * 3 + 2).SetTiles(pair.Value.ToArray(), true);
            foreach (var pair in props)
            {
                var map = pair.Key == 0 ? propMap : Overlay("Props " + pair.Key);
                if (pair.Key != 0)
                    map.transform.localPosition += new Vector3(0f, pair.Key * h, 0f);
                map.SetTiles(pair.Value.ToArray(), true);
            }
            foreach (var pair in arts)
            {
                var map = pair.Key == 0 ? wallArt : Overlay("Wall Art " + pair.Key);
                if (pair.Key != 0)
                    map.transform.localPosition += new Vector3(0f, pair.Key * h, 0f);
                map.SetTiles(pair.Value.ToArray(), true);
            }
        }

        bool Flat(RectInt bounds)
        {
            for (var x = bounds.xMin; x < bounds.xMax; x++)
                for (var y = bounds.yMin; y < bounds.yMax; y++)
                    if (DrawLevel(new Vector2Int(x, y)) != 0)
                        return false;
            return true;
        }

        // The level a neighbour shows a drop down to: a step's top (it climbs to the floor behind it), else its drawn level.
        int FaceLevel(Vector2Int cell)
        {
            if (Layout.TerraceStairs.TryGetValue(cell, out var down))
            {
                elevation.StepLevels(cell, down, out var top, out _);
                return top;
            }
            return DrawLevel(cell);
        }

        /// <summary>The level a cell is drawn at: its floor's; steps at their foot's; a rim at the highest floor beside it
        /// (outside the caves, whose ledges stand on the lower floor); a pillar standing on a dais one up.</summary>
        int DrawLevel(Vector2Int cell)
        {
            if (Layout.TerraceStairs.TryGetValue(cell, out var down))
            {
                elevation.StepLevels(cell, down, out _, out var foot);
                return foot;
            }
            var level = elevation.LevelOf(cell);
            if (Layout.Theme == DungeonTheme.Cave)
                return level;
            if (Layout.Ledges.Contains(cell))
            {
                var best = int.MinValue;
                for (var dx = -1; dx <= 1; dx++)
                    for (var dy = -1; dy <= 1; dy++)
                    {
                        var n = new Vector2Int(cell.x + dx, cell.y + dy);
                        var kind = Layout.Get(n);
                        if (kind != DungeonCell.Wall && kind != DungeonCell.Void)
                            best = Mathf.Max(best, elevation.LevelOf(n));
                    }
                return best == int.MinValue ? level : best;
            }
            if (Layout.FreeStanding.Contains(cell) && !Layout.Chasm.Contains(cell))
            {
                var open = 0;
                var up = 0;
                foreach (var side in RoomShape.Sides)
                    if (Layout.IsFloor(cell + side))
                    {
                        open++;
                        if (Layout.Raised.Contains(cell + side))
                            up++;
                    }
                if (open > 0 && up == open)
                    return level + 1;
            }
            return level;
        }

        static void MoveTiles(Tilemap from, Tilemap to, IEnumerable<Vector2Int> cells)
        {
            var moved = new List<TileChangeData>();
            foreach (var cell in cells)
            {
                var at = new Vector3Int(cell.x, cell.y, 0);
                var tile = from.GetTile(at);
                if (tile != null)
                    moved.Add(new TileChangeData(at, tile, from.GetColor(at), from.GetTransformMatrix(at)));
            }
            if (moved.Count == 0)
                return;
            to.SetTiles(moved.ToArray(), true);
            var cleared = new Vector3Int[moved.Count];
            for (var i = 0; i < cleared.Length; i++)
                cleared[i] = moved[i].position;
            from.SetTiles(cleared, new TileBase[cleared.Length]);
        }

        // A drawn-only copy of the ground tilemap, moved up the screen by lift and drawn order steps over it.
        Tilemap GroundCopy(string name, float lift, int order)
        {
            var go = new GameObject(name, typeof(Tilemap), typeof(TilemapRenderer), typeof(DecorTilemap));
            go.transform.SetParent(ground.transform.parent, false);
            go.transform.localPosition = ground.transform.localPosition + new Vector3(0f, lift, 0f);
            var map = go.GetComponent<Tilemap>();
            map.tileAnchor = ground.tileAnchor;
            map.orientation = ground.orientation;
            var from = ground.GetComponent<TilemapRenderer>();
            var to = go.GetComponent<TilemapRenderer>();
            to.sortingLayerID = from.sortingLayerID;
            to.sortingOrder = from.sortingOrder + order;
            to.mode = from.mode;
            to.sharedMaterial = from.sharedMaterial;
            return map;
        }

        static Vector3 CellWorld(Vector2Int cell)
        {
            var world = IsoMath.GroundToWorld(IsoMath.CellToGround(cell));
            return new Vector3(world.x, world.y, 0f);
        }

        void PlacePlayerAt(Vector2 ground)
        {
            var player = FindAnyObjectByType<PlayerController>();
            if (player == null)
                return;
            var world = IsoMath.GroundToWorld(ground);
            var position = new Vector3(world.x, world.y, 0f);
            player.transform.position = position;
            if (player.TryGetComponent<Rigidbody2D>(out var body))
                body.position = position;
        }

        void PlacePlayer(Vector2Int cell)
        {
            var player = FindAnyObjectByType<PlayerController>();
            if (player == null)
                return;

            var position = CellWorld(cell);
            player.transform.position = position;
            if (player.TryGetComponent<Rigidbody2D>(out var body))
                body.position = position;
        }

        bool ForestLevel => Layout.Theme == DungeonTheme.Cave && DungeonRules.Forest;

        // A level of the Rift Caves (2026-11-16): the caves when the level is not a forest.
        bool RiftLevel => Layout.Theme == DungeonTheme.Cave && !DungeonRules.Forest;

        // The forest's way on (2026-11-10, the owner: the gate "is covered by the forest and does not seem to lead to
        // anything. It just looks like an arch leading into a forest wall"): a trail cut into the trees where the exit
        // is, three cells wide and six deep, its ground bare path going off into the dark, the trees just in front of it
        // cleared so it shows. And the way in, the same where the stairs up would be: she arrives walking out of it
        // (the owner: "do 1", arriving to match leaving).
        sealed class Trail
        {
            public Vector2Int Mouth, Into;
            public int Length;
            public readonly List<Vector2Int> Cells = new List<Vector2Int>();
        }

        // Every trail's cells, for the drawing and the rock measure.
        readonly HashSet<Vector2Int> trail = new HashSet<Vector2Int>();
        Trail wayOn, wayIn;
        public const int TrailDepth = 6;

        void CutTrails()
        {
            var cell = Layout.StairsDown;
            var into = Layout.StairsDownInto;
            if (into == Vector2Int.zero && Layout.HasBossArena)
            {
                // A boss arena's way on: into the nearer of its far walls from where the way on stands.
                int Reach(Vector2Int dir)
                {
                    var k = 0;
                    while (k < 20 && Layout.IsFloor(cell + dir * (k + 1)))
                        k++;
                    return k;
                }
                into = Reach(Vector2Int.right) <= Reach(Vector2Int.up) ? Vector2Int.right : Vector2Int.up;
            }
            // Into the forest's deep edge, never a small patch of trees between clearings (2026-11-24, the owner: "They also
            // spawn in small forest patches which does not make sense"): the nearest edge with deep trees behind it.
            if (into != Vector2Int.zero)
            {
                (cell, into) = DeepEdge(cell, into, Layout.HasBossArena ? 8 : 14, null);
                Layout.StairsDown = cell;
                if (Layout.StairsDownInto != Vector2Int.zero)
                    Layout.StairsDownInto = into;
                wayOn = CutTrail(cell, into);
            }
            if (Layout.StairsUpInto != Vector2Int.zero)
            {
                var (up, upInto) = DeepEdge(Layout.StairsUp, Layout.StairsUpInto, 14, wayOn != null ? wayOn.Mouth : (Vector2Int?)null);
                Layout.StairsUp = up;
                Layout.StairsUpInto = upInto;
                wayIn = CutTrail(up, upInto);
            }
        }

        /// <summary>How deep the trees run from a floor cell's edge in a direction: the cells in before any floor shows
        /// in a band six wide (the trail's width and a margin), up to <paramref name="most"/>; past the map is trees.</summary>
        int TreesDeep(Vector2Int edge, Vector2Int into, int most)
        {
            var side = new Vector2Int(into.y, into.x);
            for (var k = 1; k <= most; k++)
                for (var s = -3; s <= 2; s++)
                    if (Layout.IsFloor(edge + into * k + side * s))
                        return k - 1;
            return most;
        }

        /// <summary>The floor cell near <paramref name="near"/>, and the way into the trees from it (away from the
        /// camera: +x or +y, or the way first given), with the deepest trees behind it: 12 deep counts as the forest's
        /// edge, then the nearer wins. Kept clear of <paramref name="avoid"/> (the other trail).</summary>
        (Vector2Int, Vector2Int) DeepEdge(Vector2Int near, Vector2Int into, int radius, Vector2Int? avoid)
        {
            const int Enough = 12;
            var ways = new[] { into, Vector2Int.right, Vector2Int.up };
            var best = (near, into);
            var bestScore = float.MinValue;
            for (var dy = -radius; dy <= radius; dy++)
                for (var dx = -radius; dx <= radius; dx++)
                {
                    var c = near + new Vector2Int(dx, dy);
                    if (!Layout.IsFloor(c))
                        continue;
                    if (avoid.HasValue && Mathf.Max(Mathf.Abs(c.x - avoid.Value.x), Mathf.Abs(c.y - avoid.Value.y)) < 12)
                        continue;
                    foreach (var way in ways)
                    {
                        if (way == Vector2Int.zero || Layout.IsFloor(c + way))
                            continue;
                        // A mouth with floor either side of it, not a pinched corner.
                        var side = new Vector2Int(way.y, way.x);
                        if (!Layout.IsFloor(c + side) || !Layout.IsFloor(c - side))
                            continue;
                        var deep = TreesDeep(c, way, Enough + 4);
                        var score = Mathf.Min(deep, Enough) * 10f - Mathf.Max(Mathf.Abs(dx), Mathf.Abs(dy)) + (way == into ? 0.5f : 0f);
                        if (score > bestScore)
                        {
                            bestScore = score;
                            best = (c, way);
                        }
                    }
                }
            return best;
        }

        Trail CutTrail(Vector2Int cell, Vector2Int into)
        {
            var mouth = cell;
            for (var k = 0; k < 20 && Layout.IsFloor(mouth + into); k++)
                mouth += into;
            var side = new Vector2Int(into.y, into.x);
            // Never through to open ground beyond (a thin band of trees between two clearings): three cells of trees
            // stay past its end, so it opens no way round.
            var depth = 0;
            while (depth < TrailDepth && Solid(depth + 1 + 3))
                depth++;
            // No floor from the second cell in to k (the first may be ragged edge).
            bool Solid(int k)
            {
                for (var j = 2; j <= k; j++)
                    for (var s = -3; s <= 2; s++)
                        if (Layout.IsFloor(mouth + into * j + side * s))
                            return false;
                return true;
            }
            var cut = new Trail { Mouth = mouth, Into = into, Length = depth };
            for (var k = 1; k <= depth; k++)
                for (var s = -2; s <= 1; s++)
                {
                    // The column on the camera's side (-2) only near the mouth, so its trees do not hide the trail.
                    if (s == -2 && k > 3)
                        continue;
                    var c = mouth + into * k + side * s;
                    if (Layout.Get(c) != DungeonCell.Wall)
                        continue;
                    Layout.Set(c.x, c.y, DungeonCell.Floor);
                    cut.Cells.Add(c);
                    trail.Add(c);
                    GroundRules.ForestTrail.Add(c);
                }
            if (cut.Cells.Count == 0)
                return null;
            // The trees in front of it (nearer the camera, below it on the screen) are bushes, so their crowns do not
            // cover it (2026-11-10: the first cut was hidden behind them).
            foreach (var t in cut.Cells)
                for (var dx = 0; dx <= TrailFrontReach; dx++)
                    for (var dy = 0; dx + dy <= TrailFrontReach; dy++)
                    {
                        var c = t - new Vector2Int(dx, dy);
                        if (dx + dy > 0 && Mathf.Abs(dx - dy) <= 3 && Layout.Get(c) == DungeonCell.Wall)
                            trailFront.Add(c);
                    }
            return cut;
        }

        void CloseWayIn(Trail cut)
        {
            var cells = new List<Vector3>();
            foreach (var c in cut.Cells)
            {
                var k = Vector2.Dot(c - cut.Mouth, cut.Into);
                if (k >= 1 && k <= 2)
                    cells.Add(CellWorld(c));
            }
            if (cells.Count == 0)
                return;
            var gate = new GameObject("Way In Closed").AddComponent<TrailGate>();
            gate.Init(cells, CellWorld(cut.Mouth), StickToward(cut.Mouth, cut.Into), TrailBush(cut.Mouth));
        }

        // Steps (x + y) down the screen from the trail its front bushes reach.
        const int TrailFrontReach = 7;
        readonly HashSet<Vector2Int> trailFront = new HashSet<Vector2Int>();

        string TrailBush(Vector2Int at) => "forest_bush_" + (1 + Mathf.Abs(PieceHash(at)) % 3);

        // A trail's ground darkening into the trees in flat steps (a dither read as a net over the path).
        void DarkenTrail(Trail cut, Transform parent)
        {
            foreach (var c in cut.Cells)
            {
                var k = Vector2.Dot(c - cut.Mouth, cut.Into);
                if (k < 2)
                    continue;
                var shade = Mathf.Min(0.95f, 0.15f + 0.2f * (k - 1));
                var dark = GroundMarker.NewSprite("Trail Dark", PixelMarks.Darkness(4), new Color(0.02f, 0.03f, 0.02f, shade), parent, 60);
                dark.transform.position = Elevation.World2(IsoMath.CellToGround(c));
            }
        }

        // The way on's look: its dark ground and a lantern signpost at the mouth on the camera's side pointing in.
        void DressTrail(Trail cut, GameObject exit)
        {
            DarkenTrail(cut, exit.transform);
            // The lantern signpost again, half as big again (2026-11-29, the owner, after the gate and a tree tunnel: "Go
            // back to the sign, make it bigger and see if you can make it so that it only renders in placers where it wont
            // be covered by other trees"): stood beside the trail's mouth where no tree in front of it reaches over it.
            var cell = SignCell(cut);
            // Its arrow points to the trail's way in from wherever it stands: right on the screen or left.
            var pointsRight = CellWorld(cut.Mouth + cut.Into).x >= CellWorld(cell).x;
            var postSprite = WorldArt.Get(pointsRight ? "exit_post_x" : "exit_post_y");
            if (postSprite == null)
                return;
            var post = new GameObject("Signpost", typeof(SpriteRenderer));
            post.transform.SetParent(exit.transform, false);
            post.transform.position = CellWorld(cell);
            var r = post.GetComponent<SpriteRenderer>();
            r.sprite = postSprite;
            r.sortingLayerName = GameSortingLayers.Entities;
            r.spriteSortPoint = SpriteSortPoint.Pivot;
            WorldArt.Lit(r);
            // Its lantern (at the post's left as drawn, its right mirrored): sparks, a pool of light, a glow on the ground.
            var lanternAt = (Vector2)post.transform.position + new Vector2(pointsRight ? -0.6f : 0.6f, 2.45f);
            Fires.Add(lanternAt, FireKind.Lantern);
            var holder = new GameObject("Lantern");
            holder.transform.SetParent(post.transform, false);
            holder.transform.position = lanternAt;
            var lantern = WorldLights.Add(holder.transform, new Color(1f, 0.78f, 0.4f), 1.4f, 0.3f, 5f, 0.9f);
            if (lantern != null)
                holder.AddComponent<FlickerLight>().Init(lantern, cut.Mouth.x * 1.3f);
            var glow = GroundMarker.NewSprite("Glow", PixelMarks.Glow(1.2f), new Color(1f, 0.78f, 0.38f, 0.5f), post.transform, 2);
            glow.transform.localPosition = Vector3.zero;
        }

        // How far (world units) a tree in front of the sign can stand below it and still reach over it, and how far to its
        // side its crown spreads.
        const float TreeReachUp = 3.4f, TreeReachAside = 1.4f;

        /// <summary>Where the way on's sign stands: of the floor cells beside the trail's mouth (out into the clearing up to
        /// four cells, up to four to either side, never on the trail), the nearest the mouth that no tree stands in front
        /// of near enough to cover it; the cell beside the mouth when every one is covered.</summary>
        Vector2Int SignCell(Trail cut)
        {
            var side = new Vector2Int(cut.Into.y, cut.Into.x);
            var best = cut.Mouth - cut.Into + side * 2;
            var bestScore = float.MaxValue;
            for (var k = 0; k <= 4; k++)
                for (var s = -4; s <= 4; s++)
                {
                    if (Mathf.Abs(s) < 2)
                        continue;
                    var c = cut.Mouth - cut.Into * k + side * s;
                    if (!Layout.IsFloor(c) || trail.Contains(c) || CoveredByTrees(c))
                        continue;
                    var score = k + Mathf.Abs(s) * 0.7f;
                    if (score < bestScore)
                    {
                        bestScore = score;
                        best = c;
                    }
                }
            return best;
        }

        // Whether a tree stands in front of a cell (lower on the screen) near enough to reach up over what stands there.
        bool CoveredByTrees(Vector2Int cell)
        {
            var at = CellWorld(cell);
            for (var dx = -8; dx <= 8; dx++)
                for (var dy = -8; dy <= 8; dy++)
                {
                    var t = cell + new Vector2Int(dx, dy);
                    if (Layout.IsFloor(t) || trail.Contains(t))
                        continue;
                    var tw = CellWorld(t);
                    var below = at.y - tw.y;
                    if (below > 0f && below < TreeReachUp && Mathf.Abs(tw.x - at.x) < TreeReachAside)
                        return true;
                }
            return false;
        }

        // The ground direction (as the stick gives it: screen x, y) a step along a trail takes.
        Vector2 StickToward(Vector2Int from, Vector2Int step) => ((Vector2)(CellWorld(from + step) - CellWorld(from))).normalized;

        void AddStairs(Transform parent, string objectName, Vector2Int cell, Vector2Int into, string scene, int depth, Arrival arriveBy)
        {
            var go = new GameObject(objectName, typeof(SpriteRenderer), typeof(CircleCollider2D));
            go.transform.SetParent(parent, false);
            go.transform.position = CellWorld(cell);
            SetLayer(go, GameLayers.Interactable);

            // The forest's way on, after a boss too (2026-11-10, the owner: the exits "do not look and often do not even
            // show as they are covered by forest. remake them", and after a boss "it does not make sense that you go down
            // stairs"; then the gate, "an arch leading into a forest wall"): a trail cut into the trees going off into
            // the dark (CutTrail), a lantern signpost at its mouth; walking in takes her on.
            if (ForestLevel && wayOn != null && arriveBy == Arrival.FromAbove)
            {
                // A cell in along the trail, across its width; she walks on into the dark as the screen fades.
                go.transform.position = CellWorld(wayOn.Mouth + wayOn.Into);
                var trailTrigger = go.GetComponent<CircleCollider2D>();
                trailTrigger.isTrigger = true;
                trailTrigger.radius = 0.9f;
                go.AddComponent<SceneExit>().Configure(scene, depth, arriveBy, StickToward(wayOn.Mouth, wayOn.Into));
                DressTrail(wayOn, go);
                return;
            }

            // A stairway set into a far wall (2026-10-10): its doorway drawn in the wall cell, standing and sorted like
            // the walls; walking into the cell before it takes her through.
            var down = objectName == "Stairs Down";
            var wallPiece = into == Vector2Int.zero ? null
                : WorldArt.Get($"stairs_{(down ? "down" : "up")}_{(into.x != 0 ? "x" : "y")}_{StairsTheme()}");
            if (wallPiece != null)
            {
                var doorway = new GameObject("Doorway", typeof(SpriteRenderer));
                doorway.transform.SetParent(go.transform, false);
                // Drawn at its wall's height in a climbing level (2026-10-21); the trigger stays on the ground plane.
                doorway.transform.position = CellWorld(cell + into) + new Vector3(0f, DrawLevel(cell + into) * elevation.LevelHeight, 0f);
                var doorwayRenderer = doorway.GetComponent<SpriteRenderer>();
                doorwayRenderer.sprite = wallPiece;
                doorwayRenderer.sortingLayerName = GameSortingLayers.Entities;
                doorwayRenderer.spriteSortPoint = SpriteSortPoint.Pivot;
                WorldArt.Lit(doorwayRenderer);
                // The gaol's doorway has a torch either side (gaol_art.py's doorway): sparks at each, mirrored for the
                // doorway into a +y wall.
                if (StairsTheme() == "gaol" || StairsTheme() == "library" || StairsTheme() == "cave")
                {
                    var flip = into.x != 0 ? 1f : -1f;
                    Fires.Add((Vector2)doorway.transform.position + new Vector2(-0.85f * flip, 1.6f), RiftLevel ? FireKind.Hellfire : FireKind.Torch);
                    Fires.Add((Vector2)doorway.transform.position + new Vector2(0.33f * flip, 1f), RiftLevel ? FireKind.Hellfire : FireKind.Torch);
                }
                var trigger = go.GetComponent<CircleCollider2D>();
                trigger.isTrigger = true;
                // The doorway is three cells wide; the trigger reaches the cells before its sides.
                trigger.radius = 0.75f;
                go.AddComponent<SceneExit>().Configure(scene, depth, arriveBy);
                return;
            }

            var spriteRenderer = go.GetComponent<SpriteRenderer>();
            // The modelled stairs (WorldArt) when imported: a shaft down, or a flight of steps up.
            var modelled = WorldArt.Get(objectName == "Stairs Down" ? "stairs_down" : "stairs_up");
            spriteRenderer.sprite = modelled != null ? modelled : stairsSprite;
            spriteRenderer.sortingLayerName = GameSortingLayers.Decals;
            if (modelled != null)
                WorldArt.Lit(spriteRenderer);

            var collider = go.GetComponent<CircleCollider2D>();
            collider.isTrigger = true;
            collider.radius = 0.4f;
            // Drawn at the floor's height; the trigger kept on the ground plane where she walks.
            var lift = Elevation.HeightAt(IsoMath.CellToGround(cell));
            go.transform.position += new Vector3(0f, lift, 0f);
            collider.offset = new Vector2(0f, -lift);

            go.AddComponent<SceneExit>().Configure(scene, depth, arriveBy);
        }

        void AddChest(Transform parent, int index, Vector2Int cell)
        {
            var go = new GameObject("Chest " + index, typeof(SpriteRenderer), typeof(CircleCollider2D));
            go.transform.SetParent(parent, false);
            go.transform.position = Elevation.World(IsoMath.CellToGround(cell));
            SetLayer(go, GameLayers.Interactable);

            var spriteRenderer = go.GetComponent<SpriteRenderer>();
            spriteRenderer.sortingLayerName = GameSortingLayers.Entities;
            spriteRenderer.spriteSortPoint = SpriteSortPoint.Pivot;

            var collider = go.GetComponent<CircleCollider2D>();
            collider.isTrigger = true;
            collider.radius = 0.5f;
            // Drawn at its floor's height; the trigger stays on the ground plane where she walks (2026-10-21, the owner:
            // "Can not interact with chest anymore").
            collider.offset = new Vector2(0f, -Elevation.HeightAt(IsoMath.CellToGround(cell)));

            var closed = WorldArt.Get("chest_closed");
            var opened = WorldArt.Get("chest_open");
            if (closed != null && opened != null)
                WorldArt.Lit(spriteRenderer);
            else
            {
                closed = chestClosedSprite;
                opened = chestOpenSprite;
            }
            go.AddComponent<Chest>().Configure(levelId + "/Chest " + index, Layout.EnemyLevel, spriteRenderer, closed, opened);
        }

        readonly HashSet<int> perchedRooms = new HashSet<int>();

        void AddPack(Transform parent, int index, PackPlacement placement)
        {
            // Pack names key the killed members, so they must be unique within the level and stable for its seed.
            var go = new GameObject("Pack " + index);
            go.transform.SetParent(parent, false);
            go.transform.position = CellWorld(placement.Cell);

            var pack = go.AddComponent<EnemyPack>();
            pack.WanderRadius = placement.Wander;
            // A balcony's hall: its first pack stands its archers and casters up there (2026-10-20).
            if (placement.Kind != PackKind.Elite && Layout.Balconies.TryGetValue(placement.Room, out var gallery) && perchedRooms.Add(placement.Room))
            {
                var spots = new List<Vector2>(gallery.Count);
                foreach (var cell in gallery)
                    spots.Add(IsoMath.CellToGround(cell));
                pack.Perch(spots);
            }
            if (placement.Kind == PackKind.Elite)
            {
                // The forest's elite packs are its own kinds raised to Elite, not the crypt's zombies (2026-11-03).
                var elite = DungeonRules.OwnRanks(depth)
                    ? Definition(PackComposition.Roll(depth, PackKind.Elite, 1, levelSeed, index)[0])?.Ranked(eliteEnemy) ?? eliteEnemy
                    : eliteEnemy;
                pack.Configure(elite, null, placement.Count, placement.Radius, Layout.EnemyLevel);
                return;
            }

            var members = PackComposition.Roll(depth, placement.Kind, placement.Count, levelSeed, index);
            var perSlot = new EnemyDefinition[members.Length];
            for (var i = 0; i < members.Length; i++)
                perSlot[i] = Definition(members[i]);
            if (placement.Kind == PackKind.WithChampion && perSlot.Length > 0)
                perSlot[0] = DungeonRules.OwnRanks(depth) && perSlot[0] != null ? perSlot[0].Ranked(championEnemy) : championEnemy;
            pack.Configure(perSlot, placement.Radius, Layout.EnemyLevel);
        }

        // The theme in a stairway piece's name: the gaol's own doorway when it is drawn (2026-11-14), else the crypt's.
        string StairsTheme() =>
            Layout.Theme == DungeonTheme.Cave ? (DungeonRules.Forest ? "forest" : "cave")
            : Layout.Theme == DungeonTheme.Prison && WorldArt.Get("stairs_down_x_gaol") != null ? "gaol"
            : Layout.Theme == DungeonTheme.Library && WorldArt.Get("stairs_down_x_library") != null ? "library" : "crypt";

        /// <summary>The definition a pack member uses here (for quest foes and the waves at a watch fire).</summary>
        public EnemyDefinition DefinitionOf(PackMember member) => Definition(member);

        /// <summary>A deep or quest definition by its asset's name (RiftHeart, BonePyre), or null.</summary>
        public EnemyDefinition DeepDefinition(string name) => Deep(name);

        // A pack member's definition by its name (the concept roster, 2026-10-13); a missing one falls back to the
        // zombie, so an older scene still fills its packs.
        EnemyDefinition Definition(PackMember member)
        {
            if (member == PackMember.None)
                return null;
            var definition = Deep(member.ToString());
            if (definition != null)
                return definition;
            // The plain enemy stands in without a word otherwise (found 2026-11-15: two forest bosses were shown as the
            // Cinder Warden and the Tidewife); Add Deep Roster puts the missing one in the scene's roster.
            if (missingKinds.Add(member))
                Debug.LogError($"[ARPG] No definition for {member} in the dungeon's deep roster; the plain enemy stands in. Run Tools > ARPG > Add Deep Roster.");
            return normalEnemy;
        }

        readonly HashSet<PackMember> missingKinds = new HashSet<PackMember>();

        /// <summary>A deep enemy or boss definition by its asset's name, or null.</summary>
        EnemyDefinition Deep(string name)
        {
            if (deepRoster == null)
                return null;
            foreach (var definition in deepRoster)
                if (definition != null && definition.name == name)
                    return definition;
            return null;
        }

        static void SetLayer(GameObject go, string layerName)
        {
            var layer = LayerMask.NameToLayer(layerName);
            if (layer >= 0)
                go.layer = layer;
        }
    }
}

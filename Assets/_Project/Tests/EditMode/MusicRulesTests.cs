using NUnit.Framework;

namespace ARPG.Tests
{
    /// <summary>Which music plays where (MusicRules).</summary>
    public class MusicRulesTests
    {
        [Test]
        public void TownDungeonAndBoss_EachHaveTheirTrack()
        {
            Assert.AreEqual(MusicTrack.Town, MusicRules.For(SceneTravel.TownScene, false));
            Assert.AreEqual(MusicTrack.Town, MusicRules.For(SceneTravel.TownScene, true), "no boss music in town");
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For(SceneTravel.DungeonScene, false));
            Assert.AreEqual(MusicTrack.Boss, MusicRules.For(SceneTravel.DungeonScene, true));
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For("Sandbox", false));
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For(SceneTravel.DungeonScene, false, true), "the Thornwood's own song");
            Assert.AreEqual(MusicTrack.Boss, MusicRules.For(SceneTravel.DungeonScene, true, true));
            Assert.AreEqual(MusicTrack.Town, MusicRules.For(SceneTravel.TownScene, false, true));
        }

        [Test]
        public void EachContractAndTheMenu_HaveTheirOwnTrack()
        {
            Assert.AreEqual(MusicTrack.Menu, MusicRules.For(SceneTravel.TownScene, false, true, 0, true));
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For(SceneTravel.DungeonScene, false, true, 30));
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For(SceneTravel.DungeonScene, false, false, 12));
            Assert.AreEqual(MusicTrack.Gaol, MusicRules.For(SceneTravel.DungeonScene, false, false, 13));
            Assert.AreEqual(MusicTrack.Gaol, MusicRules.For(SceneTravel.DungeonScene, false, false, 24));
            Assert.AreEqual(MusicTrack.Library, MusicRules.For(SceneTravel.DungeonScene, false, false, 25));
            Assert.AreEqual(MusicTrack.Rift, MusicRules.For(SceneTravel.DungeonScene, false, false, 48));
            Assert.AreEqual(MusicTrack.Boss, MusicRules.For(SceneTravel.DungeonScene, true, false, 40));
            Assert.AreEqual(MusicTrack.Thornwood, MusicRules.For("Sandbox", false, false, 20));
        }

        [Test]
        public void Paths_NameTheMusicFiles()
        {
            Assert.AreEqual("Audio/Music/town", MusicRules.ResourcePath(MusicTrack.Town));
            Assert.AreEqual("Audio/Music/boss", MusicRules.ResourcePath(MusicTrack.Boss));
            Assert.AreEqual("Audio/Music/rift", MusicRules.ResourcePath(MusicTrack.Rift));
            Assert.Less(MusicRules.FadeSeconds(MusicTrack.Boss), MusicRules.FadeSeconds(MusicTrack.Dungeon), "the fight's music comes in fast");
        }
    }
}

using UnityEngine;

namespace ARPG
{
    /// <summary>
    /// How near each timed boon is to firing (2026-11-26, the owner: "add timers for the boons that show when they will be
    /// fired. render the timer as a somewhat see trough bar rising trough the boon icon"): a skill learned as a boon by
    /// its cooldown, Thunder Arrow and Storm Quiver by the basic shots to their next, Rain of Arrows by how long she has
    /// stood. Read by <see cref="BoonBar"/> each frame.
    /// </summary>
    public partial class PlayerCombat
    {
        // Each skill's cooldown when it was last cast, so its charge is the share of that already run.
        float[] cooldownTotals;

        void RecordCooldown(int skillIndex)
        {
            if (cooldownTotals == null || cooldownTotals.Length != cooldowns.Length)
                cooldownTotals = new float[cooldowns.Length];
            cooldownTotals[skillIndex] = cooldowns[skillIndex];
        }

        /// <summary>Whether a boon fires on a timer or a count, so its icon shows one.</summary>
        public static bool IsTimed(TalentNode node) =>
            node != null && (!string.IsNullOrEmpty(node.Skill) || Timed(node.Effect) || Timed(node.Effect2));

        static bool Timed(PassiveEffect effect) =>
            effect == PassiveEffect.ThunderArrow || effect == PassiveEffect.StormQuiver || effect == PassiveEffect.RainOfArrows;

        /// <summary>How charged a boon is, 0 just fired to 1 ready, or -1 for a boon that fires on no timer.</summary>
        public float BoonCharge(TalentNode node)
        {
            if (node == null)
                return -1f;
            if (!string.IsNullOrEmpty(node.Skill) && skills != null && cooldowns != null)
            {
                for (var i = 0; i < skills.Length; i++)
                {
                    if (skills[i] == null || SkillId(i) != node.Skill)
                        continue;
                    var total = cooldownTotals != null && i < cooldownTotals.Length ? cooldownTotals[i] : 0f;
                    return total <= 0f ? 1f : Mathf.Clamp01(1f - cooldowns[i] / total);
                }
                return -1f;
            }
            return Charge(node.Effect) is var first && first >= 0f ? first : Charge(node.Effect2);
        }

        float Charge(PassiveEffect effect)
        {
            switch (effect)
            {
                case PassiveEffect.ThunderArrow:
                    return ShotsCharge(UniqueBoonRules.ThunderEvery);
                case PassiveEffect.StormQuiver:
                    return ShotsCharge(FunBoonRules.StormEvery);
                case PassiveEffect.RainOfArrows:
                    return Mathf.Clamp01(stillSeconds / FunBoonRules.RainAfterSeconds);
                default:
                    return -1f;
            }
        }

        // Every n-th basic shot fires it: empty right after, full when the next shot is the one.
        float ShotsCharge(int every) => every <= 1 ? 1f : (basicShotCount % every) / (float)(every - 1);
    }
}

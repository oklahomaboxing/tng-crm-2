using System;
using UnityEditor;
using UnityEngine;

namespace BoxingRPG.Career.Editor
{
    public static class CareerProgressChecks
    {
        // Also callable from Unity batch mode with -executeMethod BoxingRPG.Career.Editor.CareerProgressChecks.Run.
        [MenuItem("Tools/TNG RPG Career/Run progression checks")]
        public static void Run()
        {
            var p = new CareerProgress();
            Check(p.IsValid(), "Fresh career validates");
            Check(!p.CanStart("Fight", out _), "Untrained career cannot enter exhibition");
            Check(!p.CanStart("Unknown", out _), "Unknown activities rejected");
            p.CompleteFight(true);
            Check(!p.firstBoutComplete && p.wins == 0, "Locked fight cannot grant result");
            p.CompleteWork();
            Check(p.cash == 60 && p.shifts == 1 && p.fatigue == 20, "Work grants fixed payout and fatigue");
            p.CompleteDrill();
            Check(!p.CanStart("Fight", out _), "One drill is insufficient");
            p.CompleteDrill();
            Check(p.skill == 10 && p.drills == 2 && p.CanStart("Fight", out _), "Two drills and work unlock fight");
            p.fatigue = 80;
            Check(!p.CanStart("Work", out _) && !p.CanStart("Train", out _) && !p.CanStart("Fight", out _), "Fatigue blocks exertion");
            int cash = p.cash; p.CompleteWork();
            Check(p.cash == cash, "Blocked work cannot grant money");
            p.Rest(); Check(p.day == 2 && p.fatigue == 0, "Rest advances day and clears fatigue");
            p.CompleteFight(true); p.CompleteFight(true);
            Check(p.firstBoutComplete && p.wins == 1 && p.losses == 0 && p.IsValid(), "Repeated fight completion cannot duplicate result");
            var roundTrip = JsonUtility.FromJson<CareerProgress>(JsonUtility.ToJson(p));
            Check(roundTrip.IsValid() && roundTrip.wins == 1 && roundTrip.cash == 60, "Save round trip retains outcomes");
            roundTrip.version = 99; Check(!roundTrip.IsValid(), "Unknown save version rejected");
            roundTrip.version = 1; roundTrip.location = "BadLocation"; Check(!roundTrip.IsValid(), "Unknown location rejected");
            var losing = new CareerProgress(); losing.CompleteWork(); losing.CompleteDrill(); losing.CompleteDrill(); losing.CompleteFight(false);
            Check(losing.losses == 1 && losing.wins == 0 && losing.IsValid(), "Loss saves independently of a win");
            Debug.Log("TNG career progression checks passed (15 assertions).");
        }
        static void Check(bool condition, string message)
        { if (!condition) throw new InvalidOperationException("TNG career check failed: " + message); }
    }
}

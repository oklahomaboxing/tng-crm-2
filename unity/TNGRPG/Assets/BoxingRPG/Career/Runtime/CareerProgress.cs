using System;

namespace BoxingRPG.Career
{
    // Offline prototype save only. Never submit these balances as server-authoritative rewards.
    [Serializable]
    public sealed class CareerProgress
    {
        public int version = 1;
        public int day = 1;
        public int cash = 25;
        public int skill;
        public int fatigue;
        public int shifts;
        public int drills;
        public int wins;
        public int losses;
        public bool firstBoutComplete;
        public string location = "Street";

        public string Goal => shifts == 0 ? "Find the warehouse and complete your first shift."
            : drills < 2 ? "Enter TNG Boxing and complete two bag drills."
            : !firstBoutComplete ? "Rest if needed, then enter the arena for your first exhibition."
            : "Chapter one complete. Keep working and training for the next chapter.";

        public bool CanStart(string activity, out string reason)
        {
            reason = "";
            if (activity == "Rest") return true;
            if (fatigue > 75) { reason = "Rest at home before taking another activity."; return false; }
            if (activity == "Work" || activity == "Train") return true;
            if (activity == "Fight")
            {
                if (firstBoutComplete) { reason = "Your first exhibition is complete. More bouts arrive in a later chapter."; return false; }
                if (shifts < 1 || drills < 2) { reason = "Complete a work shift and two training drills first."; return false; }
                return true;
            }
            reason = "Unknown activity."; return false;
        }

        public void CompleteWork() { if (!CanStart("Work", out _)) return; cash += 35; shifts++; fatigue = Math.Min(100, fatigue + 20); }
        public void CompleteDrill() { if (!CanStart("Train", out _)) return; skill = Math.Min(100, skill + 5); drills++; fatigue = Math.Min(100, fatigue + 15); }
        public void CompleteFight(bool won)
        {
            if (!CanStart("Fight", out _)) return;
            firstBoutComplete = true; fatigue = Math.Min(100, fatigue + 25);
            if (won) wins++; else losses++;
            // Exhibition outcomes are deliberately separate from sanctioned records.
        }
        public void Rest() { day++; fatigue = 0; location = "Home"; }
        public bool IsValid()
        {
            return version == 1 && day > 0 && day < 100000 && cash >= 0 && cash < 10000000
                && skill >= 0 && skill <= 100 && fatigue >= 0 && fatigue <= 100
                && shifts >= 0 && shifts < 100000 && drills >= 0 && drills < 100000 && wins >= 0 && wins <= 1 && losses >= 0 && losses <= 1
                && wins + losses <= 1 && firstBoutComplete == (wins + losses == 1)
                && (location == "Street" || location == "Gym" || location == "Warehouse" || location == "Home" || location == "Arena");
        }
    }
}

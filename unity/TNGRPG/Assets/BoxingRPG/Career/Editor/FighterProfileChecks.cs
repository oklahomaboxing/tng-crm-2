using System;
using UnityEditor;
using UnityEngine;

namespace BoxingRPG.Career.Editor
{
    public static class FighterProfileChecks
    {
        [MenuItem("Tools/TNG Character Creator/Run profile checks")]
        public static void Run()
        {
            var profile = new FighterProfile { id = Guid.NewGuid().ToString("N"), boxerName = "Alex" };
            Check(profile.IsValid(), "Default named profile");
            profile.boxerName = "<Alex>"; Check(!profile.IsValid(), "Rich text rejected");
            profile.boxerName = " Alex "; Check(!profile.IsValid(), "Untrimmed names rejected");
            profile.boxerName = "A"; Check(!profile.IsValid(), "Short name rejected");
            profile.boxerName = "Alex\nSmith"; Check(!profile.IsValid(), "Control characters rejected");
            profile.boxerName = "Álex Smith"; Check(profile.IsValid(), "Unicode names supported");
            profile.heightCm = 201; Check(!profile.IsValid(), "Height limit"); profile.heightCm = 165;
            profile.stance = "Southpaw"; profile.job = "Courier"; Check(profile.IsValid(), "Supported choices");
            var copy = JsonUtility.FromJson<FighterProfile>(JsonUtility.ToJson(profile));
            Check(copy.IsValid() && copy.id == profile.id && copy.startLocationId == "tng-boxing", "Round trip retains identity and start");
            string key = FighterProfileStore.CareerSaveKey(profile);
            copy.id = Guid.NewGuid().ToString("N"); Check(key != FighterProfileStore.CareerSaveKey(copy), "Careers use different keys");
            profile.startLocationId = "downtown"; Check(!profile.IsValid(), "Only configured TNG start accepted");
            Check(CareerStartLocation.Latitude == 35.569092 && CareerStartLocation.Longitude == -97.664108, "User coordinates retained exactly");
            Debug.Log("TNG profile checks passed (12 assertions).");
        }
        static void Check(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
    }
}

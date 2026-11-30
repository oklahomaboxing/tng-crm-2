using System;
using UnityEngine;

namespace BoxingRPG.Career
{
    [Serializable]
    public sealed class FighterProfile
    {
        public int version = 1;
        public string startLocationId = "tng-boxing";
        public string id;
        public string boxerName;
        public string templateId = "david";
        public string stance = "Orthodox";
        public string job = "Warehouse";
        public int heightCm = 180;
        public bool IsValid()
        {
            if (startLocationId != CareerStartLocation.Id || version != 1 || !Guid.TryParseExact(id, "N", out _) || templateId != "david") return false;
            if (string.IsNullOrWhiteSpace(boxerName) || boxerName != boxerName.Trim() || boxerName.Length < 2 || boxerName.Length > 32) return false;
            foreach (char c in boxerName) if (char.IsControl(c) || c == '<' || c == '>') return false;
            return (stance == "Orthodox" || stance == "Southpaw") && (job == "Warehouse" || job == "Cafe" || job == "Courier") && heightCm >= 165 && heightCm <= 200;
        }
    }

    public static class CareerStartLocation
    {
        public const string Id = "tng-boxing";
        public const string Name = "TNG Boxing";
        public const double Latitude = 35.569092;
        public const double Longitude = -97.664108;
        // Ground elevation must be measured from the loaded city, not guessed from lat/lon.
    }

    public static class FighterProfileStore
    {
        const string Key = "TNG.CharacterCreator.Active.v1";
        public static FighterProfile Load()
        {
            try
            {
                var profile = JsonUtility.FromJson<FighterProfile>(PlayerPrefs.GetString(Key, ""));
                return profile != null && profile.IsValid() ? profile : null;
            }
            catch (Exception) { return null; }
        }
        public static void Save(FighterProfile profile)
        {
            if (profile == null || !profile.IsValid()) throw new ArgumentException("Invalid fighter profile.");
            PlayerPrefs.SetString(Key, JsonUtility.ToJson(profile)); PlayerPrefs.Save();
        }
        public static string CareerSaveKey(FighterProfile profile)
        {
            if (profile == null || !profile.IsValid()) throw new ArgumentException("Invalid fighter profile.");
            return "TNG.CareerReboot.Offline.v1." + profile.id;
        }
    }
}

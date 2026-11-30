using UnityEngine;

namespace BoxingRPG.Career
{
    public enum CareerPlace { Gym, Warehouse, Home, Arena }

    public sealed class CareerLocation : MonoBehaviour
    {
        public CareerPlace place;
        public string displayName;
        public Transform arrival;
        public float interactionDistance = 3.2f;
    }
}

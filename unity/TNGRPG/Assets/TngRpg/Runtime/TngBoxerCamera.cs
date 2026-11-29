using UnityEngine;

namespace TngRpg.Preview
{
    // Tracks the fighter root, not animated bones, to avoid punch-induced camera shake.
    [DisallowMultipleComponent]
    public sealed class TngBoxerCamera : MonoBehaviour
    {
        public Transform fighter;
        public Vector3 localFocus;
        public float fighterHeight = 1.9f;
        public float depthPadding = .2f;
        [Range(.35f,.85f)] public float verticalFill = .62f;
        [Range(.5f,.8f)] public float screenX = .7f;
        public float followSpeed = 12f;
        Camera gameCamera;
        bool positioned;

        void OnEnable() { gameCamera = GetComponent<Camera>(); positioned = false; }
        void LateUpdate() { Apply(!positioned); }
        public void Snap() { gameCamera = GetComponent<Camera>(); Apply(true); }
        void Apply(bool snap)
        {
            if (!fighter || !gameCamera) return;
            Vector3 front = Vector3.ProjectOnPlane(fighter.forward, Vector3.up);
            if (front.sqrMagnitude < .001f) front = Vector3.back;
            front.Normalize();
            Vector3 right = Vector3.Cross(Vector3.up, -front).normalized;
            Vector3 focus = fighter.TransformPoint(localFocus);
            float tangent = Mathf.Tan(gameCamera.fieldOfView * .5f * Mathf.Deg2Rad);
            float distance = Mathf.Max(1f, fighterHeight * .5f / (Mathf.Max(.01f,tangent) * Mathf.Clamp(verticalFill,.35f,.85f)) + Mathf.Max(0,depthPadding));
            Vector3 position = focus + front * distance + Vector3.up * .08f;
            // Offset the composition so the existing desktop punch controls don't cover the face.
            float offset = (screenX - .5f) * 2f * distance * tangent * gameCamera.aspect;
            Vector3 aim = focus - right * offset;
            Quaternion rotation = Quaternion.LookRotation(aim - position, Vector3.up);
            float blend = snap ? 1f : 1f - Mathf.Exp(-Mathf.Max(0,followSpeed) * Time.deltaTime);
            transform.position = Vector3.Lerp(transform.position, position, blend);
            transform.rotation = Quaternion.Slerp(transform.rotation, rotation, blend);
            positioned = true;
        }
    }
}

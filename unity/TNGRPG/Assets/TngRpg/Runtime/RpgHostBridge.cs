using System.Runtime.InteropServices;
using Newtonsoft.Json.Linq;
using UnityEngine;
namespace Tng.Rpg {
    public sealed class RpgHostBridge : MonoBehaviour {
        public RpgApiClient client;
#if UNITY_WEBGL && !UNITY_EDITOR
        [DllImport("__Internal")] static extern void TngRpgReady();
        [DllImport("__Internal")] static extern void TngRpgChanged();
#endif
        void Start() {
            gameObject.name="TngRpgBridge";
            if (!client) client=GetComponent<RpgApiClient>();
#if UNITY_WEBGL && !UNITY_EDITOR
            TngRpgReady();
#endif
        }
        // Called only by the jslib's same-origin, exact-parent message listener.
        public void ReceiveContext(string json) {
            var data=JObject.Parse(json);
            if (data.Value<string>("channel")!="tng-rpg-unity-v1") return;
            client.Configure(data.Value<string>("apiBase"),data.Value<string>("token"));
        }
        public static void NotifyStateChanged() {
#if UNITY_WEBGL && !UNITY_EDITOR
            TngRpgChanged();
#endif
        }
    }
}

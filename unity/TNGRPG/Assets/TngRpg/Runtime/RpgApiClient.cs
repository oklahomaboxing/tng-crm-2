using System;
using System.Collections;
using System.Text;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Networking;

namespace Tng.Rpg {
    // RPG-only credentials and commands. Never accepts operational TNGOS tokens.
    public sealed class RpgApiClient : MonoBehaviour {
        [SerializeField] string apiBase = "https://sea-lion-app-2-gxyfr.ondigitalocean.app/api/rpg";
        string token;
        JObject pending;
        string pendingKind;
        public JObject Snapshot { get; private set; }
        public JObject Catalog { get; private set; }
        public bool Busy { get; private set; }
        public bool SignedIn => !String.IsNullOrEmpty(token);
        public event Action<JObject> Changed;
        public event Action<string> Notice;

        public void Configure(string url, string gameToken) {
            Uri uri;
            if (!Uri.TryCreate(url, UriKind.Absolute, out uri) || !(uri.Scheme == "https" || (uri.Scheme == "http" && uri.IsLoopback)) || !uri.AbsolutePath.TrimEnd('/').EndsWith("/api/rpg")) {
                Report("A reviewed HTTPS RPG API URL or loopback development API is required."); return;
            }
            if (String.IsNullOrEmpty(gameToken) || !gameToken.StartsWith("rpg_", StringComparison.Ordinal)) { Report("Only an RPG session token is accepted."); return; }
            apiBase = url.TrimEnd('/'); token = gameToken; Refresh();
        }
        public void Login(string handle, string password) {
            if (Busy) return;
            StartCoroutine(Request("/auth/login", "POST", new JObject {{"handle",handle},{"password",password},{"consent",false}}, data => {
                token = data.Value<string>("token");
                if (String.IsNullOrEmpty(token) || !token.StartsWith("rpg_")) { token=null; Report("Invalid RPG session response."); return; }
                StartCoroutine(Load());
            }, false));
        }
        public void Refresh() { if (!Busy && SignedIn) StartCoroutine(Load()); }
        IEnumerator Load() {
            pending=null; pendingKind=null;
            yield return Request("/catalog", "GET", null, data => Catalog=data, false);
            if (SignedIn) yield return Request("/me", "GET", null, data => { Snapshot=data; Changed?.Invoke(data); }, true);
        }
        public void Command(string kind, string choice="", string mode="amateur") {
            if (Busy || Snapshot?["fighter"] == null || Snapshot["fighter"].Type == JTokenType.Null) return;
            if (pending != null && (pendingKind != kind || pending.Value<string>("choice") != choice || pending.Value<string>("mode") != mode)) {
                Report("Refresh your career before choosing another action after a connection failure."); return;
            }
            if (pending == null) {
                pendingKind=kind;
                pending=new JObject {{"version",Snapshot["fighter"].Value<int>("version")},{"request_id",Guid.NewGuid().ToString()},{"choice",choice},{"mode",mode}};
            }
            StartCoroutine(Request("/commands/"+kind, "POST", pending, data => {
                pending=null; pendingKind=null; Snapshot=data;
                Report(data["result"]?.Value<string>("notice") ?? "Career saved.");
                Changed?.Invoke(data);
#if UNITY_WEBGL && !UNITY_EDITOR
                RpgHostBridge.NotifyStateChanged();
#endif
            }, true));
        }
        IEnumerator Request(string path,string method,JObject body,Action<JObject> success,bool authenticated) {
            Busy=true;
            using (var req=new UnityWebRequest(apiBase+path,method)) {
                req.downloadHandler=new DownloadHandlerBuffer();
                if (body!=null) req.uploadHandler=new UploadHandlerRaw(Encoding.UTF8.GetBytes(body.ToString(Newtonsoft.Json.Formatting.None)));
                req.SetRequestHeader("Content-Type","application/json");
                if (authenticated && SignedIn) req.SetRequestHeader("Authorization","Bearer "+token);
                req.timeout=20; yield return req.SendWebRequest(); Busy=false;
                if (req.result != UnityWebRequest.Result.Success) {
                    if (req.responseCode==401) token=null;
                    string detail="Game connection failed. Refresh or retry the same action; rewards are idempotent.";
                    try { detail=JObject.Parse(req.downloadHandler.text).Value<string>("detail") ?? detail; } catch { }
                    if (req.responseCode>=400) { pending=null; pendingKind=null; }
                    Report(detail); yield break;
                }
                JObject data;
                try { data=JObject.Parse(req.downloadHandler.text); } catch { Report("Invalid game response."); yield break; }
                success?.Invoke(data);
            }
        }
        void Report(string text) { Notice?.Invoke(text); } // No tokens, passwords or response dumps in logs.
        void OnDestroy() { StopAllCoroutines(); token=null; pending=null; }
    }
}

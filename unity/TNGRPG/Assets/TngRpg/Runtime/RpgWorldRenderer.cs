using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;
namespace Tng.Rpg {
    // Requires approved authored/Unity AI prefabs. Deliberately creates no substitute boxers or primitive arena.
    public sealed class RpgWorldRenderer : MonoBehaviour {
        public RpgApiClient client;
        public event Action<string> AssetStatus;
        GameObject environment,player,opponent;
        string environmentName;
        int lastTurn=-1;
        readonly string[] actions={"jab","cross","lead_hook","rear_hook","uppercut","body","block","slip","counter","forward","backward","circle"};
        public string MissingAssets { get; private set; }
        void OnEnable() { if (!client) client=GetComponent<RpgApiClient>(); if (client) client.Changed+=Apply; }
        void OnDisable() { if (client) client.Changed-=Apply; }
        public void ShowEnvironment(string key) {
            if (Array.IndexOf(new[]{"District","TrainingGym","BoxingArena","LockerRoom"},key)<0) return;
            if (key==environmentName && environment) return;
            var prefab=Resources.Load<GameObject>("TngRpg/Environments/"+key);
            if (!prefab) { Report("Missing approved Unity AI environment: Resources/TngRpg/Environments/"+key+".prefab"); return; }
            if (environment) Destroy(environment); environment=Instantiate(prefab); environmentName=key; Report("");
        }
        void Apply(JObject snapshot) {
            var fight=snapshot["fight"] as JObject ?? snapshot["result"]?["completed_fight"] as JObject;
            if (fight==null) { ShowEnvironment("TrainingGym"); return; }
            ShowEnvironment("BoxingArena");
            player=Ensure(player,"PlayerFighter"); opponent=Ensure(opponent,"OpponentFighter");
            if (!player || !opponent) return;
            float distance=fight.Value<int>("distance")==1?1.15f:fight.Value<int>("distance")==2?1.8f:2.7f;
            player.transform.position=new Vector3(-distance/2,0,0); opponent.transform.position=new Vector3(distance/2,0,0);
            player.transform.rotation=Quaternion.LookRotation(Vector3.right); opponent.transform.rotation=Quaternion.LookRotation(Vector3.left);
            var turn=fight.Value<int>("total_turns");
            if (turn!=lastTurn) {
                Animate(player,fight["last"]?.Value<string>("player")); Animate(opponent,fight["last"]?.Value<string>("opponent")); lastTurn=turn;
            }
        }
        GameObject Ensure(GameObject current,string key) {
            if (current) return current;
            var prefab=Resources.Load<GameObject>("TngRpg/Fighters/"+key);
            if (!prefab) { Report("Missing approved rigged fighter: Resources/TngRpg/Fighters/"+key+".prefab. Use reviewed AI/authored assets; no placeholder character is generated."); return null; }
            return Instantiate(prefab);
        }
        void Animate(GameObject actor,string action) {
            var animator=actor.GetComponentInChildren<Animator>(); int id=Array.IndexOf(actions,action);
            if (!animator || !animator.runtimeAnimatorController || id<0) return;
            animator.applyRootMotion=false;animator.SetInteger("ActionId",id);animator.SetTrigger("Perform");
        }
        void Report(string text) { MissingAssets=text; AssetStatus?.Invoke(text); }
        void OnDestroy() { if(environment)Destroy(environment);if(player)Destroy(player);if(opponent)Destroy(opponent); }
    }
}

using System;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
namespace Tng.Rpg {
    public sealed class RpgRuntimeUI : MonoBehaviour {
        public RpgApiClient client;
        public RpgWorldRenderer world;
        RectTransform panel;
        Text title,status,assets;
        InputField handle,password;
        Font font;
        readonly string[] actions={"jab","cross","lead_hook","rear_hook","uppercut","body","block","slip","counter","forward","backward","circle"};
        void Start() {
            if (!client)client=GetComponent<RpgApiClient>();if(!world)world=GetComponent<RpgWorldRenderer>();
            font=Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            var canvasObject=new GameObject("TNG RPG HUD",typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
            var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceOverlay;
            var scaler=canvasObject.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1440,900);scaler.matchWidthOrHeight=.5f;
            var root=new GameObject("Controls",typeof(RectTransform),typeof(Image),typeof(VerticalLayoutGroup));root.transform.SetParent(canvasObject.transform,false);panel=root.GetComponent<RectTransform>();panel.anchorMin=new Vector2(0,0);panel.anchorMax=new Vector2(.34f,1);panel.offsetMin=new Vector2(15,15);panel.offsetMax=new Vector2(-10,-15);root.GetComponent<Image>().color=new Color(.035f,.04f,.065f,.94f);
            var viewport=new GameObject("HUD viewport",typeof(RectTransform),typeof(Image),typeof(Mask),typeof(ScrollRect));viewport.transform.SetParent(canvasObject.transform,false);var vr=viewport.GetComponent<RectTransform>();vr.anchorMin=new Vector2(0,0);vr.anchorMax=new Vector2(.34f,1);vr.offsetMin=new Vector2(15,15);vr.offsetMax=new Vector2(-10,-15);viewport.GetComponent<Image>().color=new Color(.035f,.04f,.065f,.94f);viewport.GetComponent<Mask>().showMaskGraphic=true;panel.SetParent(viewport.transform,false);panel.anchorMin=new Vector2(0,1);panel.anchorMax=new Vector2(1,1);panel.pivot=new Vector2(.5f,1);panel.offsetMin=Vector2.zero;panel.offsetMax=Vector2.zero;var fitter=root.AddComponent<ContentSizeFitter>();fitter.verticalFit=ContentSizeFitter.FitMode.PreferredSize;var scroll=viewport.GetComponent<ScrollRect>();scroll.viewport=vr;scroll.content=panel;scroll.horizontal=false;scroll.movementType=ScrollRect.MovementType.Clamped;
            var layout=root.GetComponent<VerticalLayoutGroup>();layout.padding=new RectOffset(20,20,20,20);layout.spacing=8;layout.childForceExpandHeight=false;layout.childControlHeight=true;layout.childControlWidth=true;
            title=MakeText("TNG RPG: EARNED NOT GIVEN",22,58);status=MakeText("RPG-only session. No gym or payment data.",12,58);assets=MakeText("Import approved Unity AI prefabs, then validate assets in Tools → TNG RPG.",12,95);
            handle=MakeInput("RPG handle",false);password=MakeInput("RPG password",true);MakeButton("Sign in to RPG",()=>{client.Login(handle.text,password.text);password.text="";});MakeButton("Refresh saved career",()=>client.Refresh());
            client.Notice+=Notice;client.Changed+=Changed;world.AssetStatus+=AssetStatus;
            if (!FindFirstObjectByType<EventSystem>())new GameObject("EventSystem",typeof(EventSystem),typeof(StandaloneInputModule));
            world.ShowEnvironment("TrainingGym");
        }
        Text MakeText(string value,int size,float height) {
            var go=new GameObject("Label",typeof(RectTransform),typeof(Text),typeof(LayoutElement));go.transform.SetParent(panel,false);var text=go.GetComponent<Text>();text.font=font;text.supportRichText=false;text.fontSize=size;text.text=value;text.color=Color.white;text.horizontalOverflow=HorizontalWrapMode.Wrap;text.verticalOverflow=VerticalWrapMode.Truncate;go.GetComponent<LayoutElement>().preferredHeight=height;go.GetComponent<LayoutElement>().minHeight=height;return text;
        }
        InputField MakeInput(string hint,bool secret) {
            var go=new GameObject(hint,typeof(RectTransform),typeof(Image),typeof(InputField),typeof(LayoutElement));go.transform.SetParent(panel,false);go.GetComponent<Image>().color=new Color(.15f,.17f,.22f);go.GetComponent<LayoutElement>().preferredHeight=38;go.GetComponent<LayoutElement>().minHeight=38;
            var textGo=new GameObject("Input text",typeof(RectTransform),typeof(Text));textGo.transform.SetParent(go.transform,false);var rect=textGo.GetComponent<RectTransform>();rect.anchorMin=Vector2.zero;rect.anchorMax=Vector2.one;rect.offsetMin=new Vector2(8,4);rect.offsetMax=new Vector2(-8,-4);
            var text=textGo.GetComponent<Text>();text.font=font;text.supportRichText=false;text.fontSize=14;text.color=Color.white;var field=go.GetComponent<InputField>();field.textComponent=text;field.characterLimit=secret?128:24;if(secret)field.contentType=InputField.ContentType.Password;return field;
        }
        void MakeButton(string label,UnityEngine.Events.UnityAction action) {
            var go=new GameObject(label,typeof(RectTransform),typeof(Image),typeof(Button),typeof(LayoutElement));go.transform.SetParent(panel,false);go.GetComponent<Image>().color=new Color(.55f,.08f,.18f);go.GetComponent<LayoutElement>().preferredHeight=33;go.GetComponent<LayoutElement>().minHeight=33;
            var textGo=new GameObject("Label",typeof(RectTransform),typeof(Text));textGo.transform.SetParent(go.transform,false);var rect=textGo.GetComponent<RectTransform>();rect.anchorMin=Vector2.zero;rect.anchorMax=Vector2.one;rect.offsetMin=Vector2.zero;rect.offsetMax=Vector2.zero;
            var text=textGo.GetComponent<Text>();text.font=font;text.supportRichText=false;text.fontSize=12;text.color=Color.white;text.text=label;text.alignment=TextAnchor.MiddleCenter;go.GetComponent<Button>().onClick.AddListener(()=>{if(!client.Busy)action();});
        }
        void Changed(JObject data) {
            // Rebuild dynamic controls while keeping the authored 3D environment separate.
            for(int i=panel.childCount-1;i>=7;i--)Destroy(panel.GetChild(i).gameObject);
            var hero=data["fighter"] as JObject;
            handle.gameObject.SetActive(!client.SignedIn);password.gameObject.SetActive(!client.SignedIn);
            if(hero==null){title.text="CREATE YOUR FIGHTER AT /rpg FIRST";return;}
            title.text=hero.Value<string>("name")+" / LVL "+hero.Value<int>("level");
            var fight=data["fight"] as JObject;
            if(fight!=null) {
                status.text="ROUND "+fight.Value<int>("round")+" / HP "+fight["player"].Value<float>("hp")+" / STAMINA "+fight["player"].Value<float>("stamina");
                // Scrollable host/browser UI remains the accessible fallback; this HUD focuses on arena commands.
                foreach(var command in actions){var key=command;MakeButton(key.Replace('_',' '),()=>client.Command("turn",key));}
            } else {
                status.text="Energy "+hero.Value<int>("energy")+" / Credits "+hero.Value<int>("credits")+" (fictional)";
                MakeButton("Virtual rest day",()=>client.Command("rest"));MakeButton("Train heavy bag",()=>client.Command("train","heavy_bag"));
                if(client.Catalog?["opponents"] is JArray opponents)foreach(JObject npc in opponents){if(npc.Value<int>("level")>hero.Value<int>("level")+5)continue;var id=npc.Value<string>("id");MakeButton("Bout: "+npc.Value<string>("name"),()=>client.Command("fight",id));}
            }
        }
        void Notice(string text){if(status)status.text=text;if(handle)handle.gameObject.SetActive(!client.SignedIn);if(password)password.gameObject.SetActive(!client.SignedIn);}
        void AssetStatus(string text){if(assets)assets.text=String.IsNullOrEmpty(text)?"Approved environment loaded.":text;}
        void OnDestroy(){if(client){client.Notice-=Notice;client.Changed-=Changed;}if(world)world.AssetStatus-=AssetStatus;}
    }
}

using System;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace BoxingRPG.Career
{
    // Self-contained chapter-one prototype: one input owner and one career state.
    public sealed class CareerGame : MonoBehaviour
    {
        public Transform player;
        public CharacterController controller;
        public Animator animator;
        public Camera viewCamera;
        public Transform streetSpawn;
        public Transform opponent;
        public CareerLocation[] locations;
        const string SaveKey = "TNG.CareerReboot.Offline.v1";
        CareerProgress progress;
        CareerLocation nearby;
        enum Activity { Explore, Work, Train, Fight }
        Activity activity;
        Vector3 exteriorPosition;
        Quaternion exteriorRotation;
        bool inside, focused = true, guard;
        int actions;
        float verticalSpeed, nextAction, animationEnd, opponentAttack, roundEnd;
        float health = 100, rivalHealth = 100, stamina = 100;
        bool hasFocus = true, appPaused;
        float suspendedAt;
        string message = "Welcome to TNG. Your career starts with showing up.";
        GUIStyle titleStyle, labelStyle, buttonStyle;
        float Scale => Mathf.Max(.4f, Mathf.Min(Screen.width / 1000f, Screen.height / 700f));
        bool Busy => activity != Activity.Explore;

        void Start()
        {
            progress = new CareerProgress();
            try
            {
                string json = PlayerPrefs.GetString(SaveKey, "");
                if (!string.IsNullOrEmpty(json))
                {
                    var saved = JsonUtility.FromJson<CareerProgress>(json);
                    if (saved != null && saved.IsValid()) progress = saved;
                    else message = "Invalid prototype save ignored. Starting a fresh career.";
                }
            }
            catch (Exception) { message = "Prototype save could not be read. Starting a fresh career."; }
            // Reload always lands safely outside; incomplete activities have no rewards.
            progress.location = "Street"; Warp(streetSpawn.position, streetSpawn.rotation);
            if (opponent) opponent.gameObject.SetActive(false);
            Save();
        }
        void Update()
        {
            if (progress == null || !player || !controller || !focused || Time.timeScale <= 0) return;
            float dt = Mathf.Min(Time.deltaTime, .05f);
            Vector2 move = Vector2.zero;
            bool interact = false, jab = false, cross = false, run = false;
            guard = false;
#if ENABLE_INPUT_SYSTEM
            var k = Keyboard.current;
            if (k != null)
            {
                move = new Vector2((k.dKey.isPressed || k.rightArrowKey.isPressed ? 1 : 0) - (k.aKey.isPressed || k.leftArrowKey.isPressed ? 1 : 0),
                    (k.wKey.isPressed || k.upArrowKey.isPressed ? 1 : 0) - (k.sKey.isPressed || k.downArrowKey.isPressed ? 1 : 0));
                interact = k.eKey.wasPressedThisFrame; jab = k.digit1Key.wasPressedThisFrame;
                cross = k.digit2Key.wasPressedThisFrame; guard = k.spaceKey.isPressed; run = k.leftShiftKey.isPressed;
            }
#elif ENABLE_LEGACY_INPUT_MANAGER
            move = new Vector2((Input.GetKey(KeyCode.D) || Input.GetKey(KeyCode.RightArrow) ? 1 : 0) - (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.LeftArrow) ? 1 : 0),
                (Input.GetKey(KeyCode.W) || Input.GetKey(KeyCode.UpArrow) ? 1 : 0) - (Input.GetKey(KeyCode.S) || Input.GetKey(KeyCode.DownArrow) ? 1 : 0));
            interact = Input.GetKeyDown(KeyCode.E); jab = Input.GetKeyDown(KeyCode.Alpha1); cross = Input.GetKeyDown(KeyCode.Alpha2);
            guard = Input.GetKey(KeyCode.Space); run = Input.GetKey(KeyCode.LeftShift);
#endif
            move += new Vector2((Held(new Rect(150, 565, 65, 55)) ? 1 : 0) - (Held(new Rect(10, 565, 65, 55)) ? 1 : 0),
                (Held(new Rect(80, 505, 65, 55)) ? 1 : 0) - (Held(new Rect(80, 625, 65, 55)) ? 1 : 0));
            guard |= Held(new Rect(810, 625, 175, 55));
            run |= Held(new Rect(230, 625, 100, 55));
            move = Vector2.ClampMagnitude(move, 1);
            if (activity == Activity.Work || activity == Activity.Train) move = Vector2.zero;
            var direction = new Vector3(move.x, 0, move.y);
            float speed = activity == Activity.Fight ? (guard ? 1.1f : 2.2f) : run ? 5f : 2.8f;
            verticalSpeed = controller.isGrounded && verticalSpeed < 0 ? -2 : Mathf.Max(-25, verticalSpeed - 20 * dt);
            controller.Move((direction * speed + Vector3.up * verticalSpeed) * dt);
            if (activity == Activity.Fight && opponent)
            {
                var facing = opponent.position - player.position; facing.y = 0;
                if (facing.sqrMagnitude > .01f) player.rotation = Quaternion.LookRotation(facing);
                stamina = Mathf.Min(100, stamina + dt * 12);
                if (Time.time >= opponentAttack)
                {
                    opponentAttack = Time.time + 1.6f;
                    if (Vector3.Distance(player.position, opponent.position) < 2.4f)
                        health = Mathf.Max(0, health - (guard ? 3 : 12));
                }
                // Visible prototype opponent approaches the player with bounded speed.
                Vector3 chase = player.position - opponent.position; chase.y = 0;
                if (chase.magnitude > 1.65f) opponent.position += chase.normalized * dt * 1.3f;
                if (health <= 0 || rivalHealth <= 0 || Time.time >= roundEnd) EndFight();
            }
            else if (direction.sqrMagnitude > .01f)
                player.rotation = Quaternion.Slerp(player.rotation, Quaternion.LookRotation(direction), dt * 12);
            if (animationEnd > 0 && Time.time >= animationEnd) { animationEnd = 0; Animate("Idle"); }
            FindNearby();
            if (interact) { if (Busy) Action(); else if (!inside && nearby) Enter(nearby); else if (inside) StartActivity(); }
            if (jab) Punch(false); if (cross) Punch(true);
            if (player.position.y < -10) { CancelActivity(); Leave(); }
        }
        void LateUpdate()
        {
            if (!player || !viewCamera) return;
            Vector3 focus = player.position + Vector3.up * 1.25f;
            Vector3 offset = activity == Activity.Fight ? new Vector3(0, 3.8f, -6.5f) : new Vector3(0, 4.5f, -7);
            viewCamera.transform.position = Vector3.Lerp(viewCamera.transform.position, focus + offset, 1 - Mathf.Exp(-10 * Time.unscaledDeltaTime));
            viewCamera.transform.LookAt(focus);
        }
        void FindNearby()
        {
            nearby = null; if (inside || Busy || locations == null) return;
            float nearest = float.PositiveInfinity;
            foreach (var location in locations)
            {
                if (!location) continue;
                float distance = Vector3.Distance(player.position, location.transform.position);
                if (distance < location.interactionDistance && distance < nearest) { nearest = distance; nearby = location; }
            }
        }
        void Enter(CareerLocation location)
        {
            if (!location.arrival || Busy || inside) return;
            exteriorPosition = player.position; exteriorRotation = player.rotation;
            inside = true; progress.location = location.place.ToString();
            Warp(location.arrival.position, location.arrival.rotation);
            message = "Entered " + location.displayName + ". Choose an activity or leave."; Save();
        }
        void Leave()
        {
            if (Busy) return;
            Warp(inside ? exteriorPosition : streetSpawn.position, inside ? exteriorRotation : streetSpawn.rotation);
            inside = false; progress.location = "Street"; message = "Back in the neighborhood."; Save();
        }
        void StartActivity()
        {
            if (!focused || !inside || Busy) return;
            string kind = progress.location == "Warehouse" ? "Work" : progress.location == "Gym" ? "Train" : progress.location == "Arena" ? "Fight" : "Rest";
            if (!progress.CanStart(kind, out var reason)) { message = reason; return; }
            if (kind == "Rest") { progress.Rest(); message = "A new day. Fatigue restored."; Save(); return; }
            actions = 0; nextAction = Time.time + .4f;
            if (kind == "Work") { activity = Activity.Work; message = "Sort five parcels. Press E or the task button for each one."; }
            else if (kind == "Train") { activity = Activity.Train; message = "Complete six controlled punches. Press 1, 2 or a punch button."; }
            else
            {
                activity = Activity.Fight; health = rivalHealth = stamina = 100; roundEnd = Time.time + 60;
                opponentAttack = Time.time + 2; opponent.position = player.position + Vector3.forward * 2;
                opponent.gameObject.SetActive(true); message = "60-second exhibition prototype. Move, jab, cross and hold guard.";
            }
        }
        void Action()
        {
            if (!focused || activity != Activity.Work || Time.time < nextAction) return;
            nextAction = Time.time + 1.2f; actions++;
            if (actions < 5) { message = "Parcels sorted: " + actions + "/5"; return; }
            progress.CompleteWork(); activity = Activity.Explore; message = "Shift complete: +$35 game money. Fatigue +20."; Save();
        }
        void Punch(bool cross)
        {
            if (!focused || (activity != Activity.Train && activity != Activity.Fight) || Time.time < nextAction) return;
            if (activity == Activity.Fight && stamina < 15) { message = "Recover stamina before punching."; return; }
            nextAction = Time.time + (cross ? .85f : .65f);
            Animate(cross ? "Cross" : "Head Jab"); animationEnd = nextAction;
            if (activity == Activity.Train)
            {
                actions++;
                if (actions < 6) message = "Controlled punches: " + actions + "/6";
                else { progress.CompleteDrill(); activity = Activity.Explore; message = "Drill complete: +5 skill. Fatigue +15."; Save(); }
            }
            else
            {
                stamina -= 15;
                bool hit = Vector3.Distance(player.position, opponent.position) < 2.5f;
                if (hit) rivalHealth = Mathf.Max(0, rivalHealth - (cross ? 16 : 10) - progress.skill * .1f);
                message = hit ? "Clean prototype hit." : "Out of range. Use your footwork.";
            }
        }
        void EndFight()
        {
            bool won = health > 0 && (rivalHealth <= 0 || health > rivalHealth);
            progress.CompleteFight(won); activity = Activity.Explore; opponent.gameObject.SetActive(false);
            message = won ? "Exhibition won. Chapter one complete!" : "Exhibition complete. Keep building your career.";
            Save();
        }
        void CancelActivity()
        {
            activity = Activity.Explore; guard = false; actions = 0;
            if (opponent) opponent.gameObject.SetActive(false);
            message = "Activity cancelled. No rewards granted.";
        }
        void Animate(string state)
        {
            if (!animator || !animator.isInitialized || !animator.runtimeAnimatorController) return;
            int hash = Animator.StringToHash("Base Layer." + state);
            if (animator.HasState(0, hash)) animator.CrossFadeInFixedTime(hash, .08f, 0, 0);
        }
        void Warp(Vector3 position, Quaternion rotation)
        {
            controller.enabled = false; player.SetPositionAndRotation(position, rotation); controller.enabled = true; verticalSpeed = 0;
        }
        void Save() { PlayerPrefs.SetString(SaveKey, JsonUtility.ToJson(progress)); PlayerPrefs.Save(); }
        void OnApplicationFocus(bool value) { hasFocus = value; RefreshFocus(); }
        void OnApplicationPause(bool value) { appPaused = value; RefreshFocus(); }
        void RefreshFocus()
        {
            bool next = hasFocus && !appPaused;
            if (next == focused) return;
            if (!next) suspendedAt = Time.time;
            else
            {
                float elapsed = Mathf.Max(0, Time.time - suspendedAt);
                roundEnd += elapsed; opponentAttack += elapsed; nextAction += elapsed;
                if (animationEnd > 0) animationEnd += elapsed;
            }
            focused = next; guard = false;
        }
        bool Held(Rect rect)
        {
            if (!focused) return false;
#if ENABLE_INPUT_SYSTEM
            var touch = Touchscreen.current;
            if (touch != null) foreach (var finger in touch.touches)
                if (finger.press.isPressed && Contains(rect, finger.position.ReadValue())) return true;
            var mouse = Mouse.current;
            return mouse != null && mouse.leftButton.isPressed && Contains(rect, mouse.position.ReadValue());
#elif ENABLE_LEGACY_INPUT_MANAGER
            foreach (var touch in Input.touches)
                if (touch.phase != TouchPhase.Ended && touch.phase != TouchPhase.Canceled && Contains(rect, touch.position)) return true;
            return Input.GetMouseButton(0) && Contains(rect, Input.mousePosition);
#else
            return false;
#endif
        }
        bool Contains(Rect rect, Vector2 position)
        {
            var point = new Vector2(position.x, Screen.height - position.y) / Scale;
            return rect.Contains(point);
        }
        void OnGUI()
        {
            if (progress == null) return;
            if (titleStyle == null)
            {
                titleStyle = new GUIStyle(GUI.skin.label) { fontSize = 25, fontStyle = FontStyle.Bold, wordWrap = true };
                labelStyle = new GUIStyle(GUI.skin.label) { fontSize = 17, wordWrap = true };
                buttonStyle = new GUIStyle(GUI.skin.button) { fontSize = 17, wordWrap = true };
            }
            Matrix4x4 previous = GUI.matrix; GUI.matrix = Matrix4x4.Scale(Vector3.one * Scale);
            GUI.Box(new Rect(8, 8, 984, 155), "");
            GUI.Label(new Rect(22, 16, 950, 38), "TNG RPG / EARNED NOT GIVEN", titleStyle);
            GUI.Label(new Rect(22, 55, 950, 30), "OFFLINE PROTOTYPE • Day " + progress.day + " • $" + progress.cash + " • Skill " + progress.skill + " • Fatigue " + progress.fatigue + " • " + progress.location, labelStyle);
            GUI.Label(new Rect(22, 90, 950, 62), progress.Goal + "\n" + message, labelStyle);
            GUI.Box(new Rect(730, 175, 260, 150), "NEIGHBORHOOD / N ↑");
            if (locations != null) foreach (var location in locations)
            {
                if (!location) continue;
                Vector3 p = location.transform.position;
                GUI.Label(new Rect(850 + p.x * 3 - 45, 245 - p.z * 2, 115, 25), location.displayName, labelStyle);
            }
            if (!inside) GUI.Label(new Rect(850 + player.position.x * 3, 245 - player.position.z * 2, 25, 25), "●", titleStyle);
            GUI.Label(new Rect(20, 175, 660, 55), "WASD / arrows: move • Shift: run • E: interact\n1: jab • 2: cross • Space: guard (during exhibition)", labelStyle);
            if (activity == Activity.Fight)
                GUI.Label(new Rect(22, 235, 670, 55), "YOU " + Mathf.CeilToInt(health) + " • RIVAL " + Mathf.CeilToInt(rivalHealth) + " • STAMINA " + Mathf.CeilToInt(stamina) + " • " + Mathf.Max(0, Mathf.CeilToInt(roundEnd - Time.time)) + "s" + (guard ? " • GUARD" : ""), labelStyle);
            if (!inside && nearby && GUI.Button(new Rect(350, 340, 300, 65), "Enter " + nearby.displayName + " [E]", buttonStyle)) Enter(nearby);
            if (inside && !Busy)
            {
                string text = progress.location == "Warehouse" ? "Start work shift" : progress.location == "Gym" ? "Start bag drill" : progress.location == "Arena" ? "Start exhibition" : "Rest until tomorrow";
                if (GUI.Button(new Rect(350, 340, 300, 65), text + " [E]", buttonStyle)) StartActivity();
                if (GUI.Button(new Rect(350, 410, 300, 55), "Return to street", buttonStyle)) Leave();
            }
            if (activity == Activity.Work && GUI.Button(new Rect(350, 340, 300, 65), "Sort parcel [E] " + actions + "/5", buttonStyle)) Action();
            if (Busy && GUI.Button(new Rect(350, 415, 300, 50), "Cancel activity (no reward)", buttonStyle)) CancelActivity();
            GUI.Box(new Rect(80, 505, 65, 55), "↑"); GUI.Box(new Rect(10, 565, 65, 55), "←");
            GUI.Box(new Rect(150, 565, 65, 55), "→"); GUI.Box(new Rect(80, 625, 65, 55), "↓"); GUI.Box(new Rect(230, 625, 100, 55), "RUN");
            if (activity == Activity.Train || activity == Activity.Fight)
            {
                if (GUI.Button(new Rect(730, 565, 120, 55), "JAB / 1", buttonStyle)) Punch(false);
                if (GUI.Button(new Rect(860, 565, 125, 55), "CROSS / 2", buttonStyle)) Punch(true);
                if (activity == Activity.Fight) GUI.Box(new Rect(810, 625, 175, 55), "HOLD GUARD");
            }
            GUI.matrix = previous;
        }
    }
}

# CLAUDE.md — LUCID notes (Claude Code)

Project rules live in `AGENTS.md` (no git commit, no stash, back up before editing, Blueprint first, `[LUCID]` log prefix, no fog).
In this environment the project is at `D:\RAINBOWGATE`, the Unreal MCP is `http://127.0.0.1:8000/mcp` (server `unreal-mcp`), and git is not on PATH
(`C:\Users\blaxk\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe`).

## BP_WhaleCutscene rework (2026-12-09)

Method: Blueprint only, edited over MCP (`BlueprintTools.write_graph_dsl` + `ObjectTools.set_properties`). No C++, and no changes to meshes or animations (SM_Aqua_* untouched).

- Asset: `/Game/LUCID/Aquarium/BP_WhaleCutscene`
- Placed instance: `BP_WhaleCutscene_C_UAID_BCFCE7F1B56B781C03_2103210523` at (100325, 35424, 6926), with trigger `TRG_WhaleDeck`

### Backups (for reverting)

- `Saved/Backup/BP_WhaleCutscene_20261209_102822/` holds the original uasset plus `dsl/*.txt` with the DSL of all 22 original graphs.
- `Saved/Backup/WhaleCutscene_ExternalActor_20261209_112612/` holds the placed-actor package as it was before saving.
- To revert, close the editor and copy the uassets back; you can also paste the graph DSL back with `write_graph_dsl`.
- Original values before the change:
  - LoopSpeed 250, BobAmplitude 70
  - CamHoldEnd 1.0, CamEnd 8.5, CamSpringOmega 6
  - ShakeStrength 0.35, ShakeFrequency 9, ShakeDuration 0.9
  - ValidationIgnoreActors = [Abyss_Layer_4, Water_Sim_Local]
  - Everything else is in the backup uasset.

### How it works

- **Path data:** `UserConstructionScript` → `BuildPathFromArrays` builds both splines from instance-editable arrays.
  - `LoopPoints` makes a closed loop; `IntroPoints` makes the intro, whose last point snaps to `LoopPoints[LoopJoinIndex]` (C1).
  - The C1 tangent is the loop's own tangent, so position, direction and speed all match at the seam.
- **Intro timing:** `TickIntro` maps time to distance with a monotone PCHIP through the keys `IntroShotTimes` / `IntroShotDistFrac`.
  - Distance is clamped to never decrease, with a minimum of `MinSwimSpeed`.
  - After the intro, `TickLoop` blends speed from `JoinSpeed` to `LoopSpeed` over `LoopSpeedBlendTime` using smoothstep.
- **Frame step:** Dt is clamped to `MaxStepDt` (0.04) so hitches don't make the whale jump.
- **Rotation:** follows the spline tangent (head first), with a slight bank (`BankMax` 4°). Rotation smoothing is a shortest-path rotator lerp.
- **Camera:** `UpdateCamera` uses quaternion slerp with a rate limit (`CamMaxRate` 60°/s) and acceleration limit (`CamMaxAccel`).
  - Pitch is clamped to ±`CamPitchLimit` (80°); roll is 0.
  - Before `CamHoldEnd` and after `CamReturnStart` the target is StartRotation.
  - The camera ends when it is back within `CamEndTolerance`, and input is then unlocked.
- **FOV and shake:** FOV rises by `FOVBoost` 10 during the overhead pass (`FOVInStart` / `FOVOutStart`). Shake is a decaying sine (`ShakeStrength` 0.25).
- **Mouth:** blends with FInterpToConstant over `MouthOpenTime`–`MouthCloseTime` (2.0–6.8 s, 0.9 s blend). The pose never restarts.
- **Debug output** (Output Log, `[LUCID]` prefix):
  - `VALIDATE` is the box sweep every 50 uu with clearance `SafetyClearance` 200, checked against `ValidationIgnoreActors` (2 original actors + 246 Fish).
  - `PF` is per-frame, in the player's frame; `XING` marks a walkway crossing; `STATS` prints every 10 s.
  - `LogFrames` turns the per-frame logs on or off.

### Current values (instance and CDO)

- `IntroPoints` (world, 16 points):
  - (102600,33350,5150) (102050,33400,5350) (101600,33500,5680) (101300,33640,6080)
  - (101100,33800,6560) (100900,34000,7100) (100850,34300,7650) (100840,34650,8000)
  - (100830,35050,8150) (100825,35550,8280) (100800,36150,8230) (100650,36780,7950)
  - (100230,37200,7380) (99550,37420,6880) (98750,37650,6640) (97850,37900,6670) → C1
- Intro shape and timing:
  - `IntroStartTangent` (-550, 0, 150); `IntroJoinTangentLen` 900.
  - `IntroShotTimes` [0, 1, 4.5, 6.3, 8.5, 12]; `IntroShotDistFrac` [0, .0422, .2721, .4669, .6291, 1].
- Loop: `LoopPoints` = the original 48-point loop scaled ×0.98 in XY about (99355, 35424). Z is unchanged (6250–8050).
  - `LoopJoinIndex` 5, so C1 = (97129, 37805, 6773).
  - Length 22201 uu; `LoopSpeed` 205, giving about 108 s per lap.
- Camera: `CamHoldEnd` 0.8, `CamReturnStart` 11.0, `CamEnd` 16 (hard cap), `CamMaxRate` 60, `CamMaxAccel` 90, `CamSpringOmega` 3, `CamLookAhead` 400.
- Other: `BobAmplitude` 0, `MinSwimSpeed` 60, `LoopSpeedBlendTime` 8, `WhaleRotSmoothSpeed` 4.

### Verification results (PIE, starting at the trigger)

- Compile: no errors or warnings. `VALIDATE`: 657 boxes, 0 hits, minGap ≥ 200.
- Loop geometry: min radius 3D 1835, horizontal 2223; pitch ±24.5°. Intro: max pitch 63.5°.
- Overhead pass at t≈6.2 s: relative to the player, x ≈ +550 along the walkway and z ≈ +1388. The whale's belly clears the tunnel top by about 780.
- Cutscene ends at t=13.56 s: the camera is back at StartRotation and movement/look input are unlocked (mi=false, li=false).
  - Max camera rate 60.1°/s, max pitch 64.5°, roll 0, no yaw jumps.
- Over 170 s: min dot(vel, head) 0.96; min speed 204; max step 46 uu/frame; max turn 1.35°/frame; seam turn 0.85°/frame.
  - Walkway crossings: +2 / −2. Passes: A 3, B 2. Dips below walkway level: 3.

### Camera pitch fix (2026-12-09, second pass)

- **Problem:** the real player pawn is `BP_HandHeldCamera_Pawn` (from TheRainbowGateGameMode).
  - Its camera chain is Capsule → `SpringArmHandHeldFame` → Anim_Camera_Forward → CameraLocation → FirstPersonCamera.
  - That chain does not use control-rotation pitch; only yaw follows the controller. So `SetControlRotation` turned the view left and right but never up or down.
- **Fix** (Blueprint only; the pawn itself is not edited):
  - New functions in BP_WhaleCutscene: `ViewPitchPre` / `ViewPitchPost`, called from `PostTick` around `UpdateCamera`.
  - When the cutscene starts:
    - Cast the player to BP_HandHeldCamera_Pawn and store the arm's original RelativeRotation and the original control rotation.
    - Take the actual view pitch from the PlayerCameraManager as StartRot pitch.
    - Compute `ViewPitchOffset` = view pitch − arm pitch.
  - Every frame: set the arm's RelativeRotation pitch to CamOut.pitch − offset.
  - When the camera ends: restore the arm's RelativeRotation and the control rotation.
  - Turn it off with `bDrivePawnViewPitch` (Camera category, default true). If the player is a different pawn, it falls back to control rotation only.
- **Debug log:** `[LUCID] VIEWPITCH ...` at start and end; `[LUCID] VP t= want= view=` every frame while `bLogFrames` is on.
- **PIE result** (pawn moved into the trigger after a 3 s warmup):
  - Actual view pitch −25.8° to +64.5°; it follows the target within ≤ 3.2° (spring arm rotation lag).
  - Roll ≤ 0.44°. Peak view rate 83°/s (this includes the handheld sway; the commanded camera is capped at 60°/s).
  - At the end the view returns to the starting pitch (−1.0° vs −1.2°). 0 Accessed None errors in WhaleCutscene.
- **Backup** before this change: `Saved/Backup/BP_WhaleCutscene_ViewPitch_20261209_114147/`.

### Player lock + loop speed (2026-12-10)

- **Backup** before this change: `Saved/Backup/BP_WhaleCutscene_LockSpeed_20261210_171100/` (uasset, actor package, `dsl/*.txt` for all 27 graphs).
- **Why the old lock failed:** `BP_HandHeldCamera_Pawn`'s Move Forward/Right call `AddMovementInput` with **bForce=true**, which ignores `SetIgnoreMoveInput`. Vertical Look writes the spring arm rotation directly, which ignores `SetIgnoreLookInput`. HorrorEngine (child actor) has its own input bindings (crouch, lean, use, run, jump).
- **Where the lock lives** (all in BP_WhaleCutscene; the pawn is not edited):
  - `LockPlayer` (called from StartCutscene) does all of the following:
    - SetIgnoreMove/LookInput(true) and DisableInput on the pawn and HorrorEngine.
    - On the CMC: StopMovementImmediately, ConsumeMovementInputVector, StopJumping, and tick off (the original tick state is saved).
    - HaltSprint, and Sprinting/PressingSprint set to false.
    - AddTickPrerequisiteActor via `EnsureTickOrder`, so the lock applies on the trigger frame.
  - `EnforceLock` runs every frame from PostTick while `bPlayerLocked`: it re-zeros velocity and input and re-asserts the ignore flags.
  - `UnlockPlayer` → `UnlockHEInput` + `UnlockPawn` (called from EndCutscene). It sets the ignore flags to false, re-enables input and restores the CMC tick.
  - Fail-safes:
    - Watchdog `LockMaxSeconds` (25 s).
    - Auto-release if the pawn becomes invalid.
    - `EventEndPlay` → `FailSafeRelease`.
  - Sprint is cleared rather than restored, so the player must press sprint again.
- **Loop speed:**
  - `LoopSpeed` = **874** (Loop category, editable). This is the measured intro average (10.47k uu / 12 s); it was 205.
  - `LoopSpeedBlendTime` = 1.5 s, the ease from join speed to LoopSpeed (it was 8).
  - The loop is still distance-based (TickLoop).
- **Rotation in the loop:** new `LoopRotSmoothSpeed` = 12 (Breach category). It is used only when State==3. The intro still uses `WhaleRotSmoothSpeed` 4.
  - At 874 uu/s, smoothing 4 lagged the tangent by about 12°. That let the mesh box come within 200 of SM_Aqua_Hall (106 hits). With 12 there are 0 hits.
- **Anim rate:** unchanged, `clamp(speed/AnimRefSpeed 300, 0.6, 1.8)`. In the loop it sits at 1.8 (the cap); lower `AnimRateMax` / raise `AnimRefSpeed` if the swim looks fast.
- **Debug/test (CDO defaults):**
  - `DebugMoveTest` 0 = off, 1 = teleport into the trigger and force input every frame, 2 = run into the trigger.
  - `SpeedLog` → `[LUCID] SPD`. `RuntimeClearance` → `[LUCID] RTCLEAR` (an actual-pose box sweep every 50 uu for `SpeedLogSeconds` 65). Both only run while `bLogFrames` is on.
  - Log analyzer used: the scratchpad `analyze.ps1` (not kept in the repo).
- **PIE note:** use `PlayMode_InEditorFloating`. In-viewport PIE throttles to about 3 fps when the editor isn't foreground.
- **Saving:** the placed actor package stores no overrides for whale variables, so all values come from the BP CDO (saved).

### Natural rise + spaced whale calls (2026-12-18) — BP saved

- **Backup** before this change: `Saved/Backup/BP_WhaleCutscene_Feel_20261218_170558/` (BP uasset, the whale sound wave uasset, CLAUDE.md, `dsl/*.txt` for all 38 graphs). DSL source of the new graphs: `Saved/SWB_work/whale_feel_v1.txt`.
- **Rise timing:** the old 6 keys gave a surge at 4.5 s (≈540 uu/s²), braking at 6 s, a dip to ~706 at 7.3 s, then a re-accel to 1111 at the join and a brake to 874 in the loop.
  - New `IntroShotTimes` [0,1,2,3,4,5,6,6.3,7,8,9,10,11,12] / `IntroShotDistFrac` [0,.03639,.0834,.14748,.23049,.32967,.43769,.47033,.54549,.64831,.74384,.83234,.91656,1].
  - The profile: 360 → smooth surge to a 1143 peak at ~5.9 s (overhead pass) → long glide → 874 by 11 s, which equals `LoopSpeed`, so the join has no speed change. Overhead pass position kept (D(6.3) within 36 uu of before; z peak 8286 at 6.5 s as before).
  - PIE: max accel 242 uu/s² (0.25 s average), max jerk 332, loop 874 steady. CAM end 13.6 s, max cam rate 60.1. RTCLEAR 973 boxes, 0 hits, gap ≥ 300.
  - Designer script (scratchpad, not kept): smoothstep rise to a peak at `tp`, cosine ease to `Vend` by `tc`, solved for D(12) = L and D(6.3) = 0.4669 L.
- **Tail beat** (`UpdateWhaleAnim`): rate = clamp(speed/`AnimRefSpeed` 760) × clamp(1 + smoothed accel/`AnimAccelRef` 250, `AnimGlideMult` 0.7, `AnimThrustMax` 1.5), eased with `AnimRateSmooth` 1.5. `AnimRateMin` 0.5, `AnimRateMax` 1.8.
  - Result: strong strokes while surging up (rate 0.5 → 1.78), glide over the top (1.77 → 0.91), cruise 1.15 in the loop (one beat ≈ 2.9 s; Swim clip is 3.33 s). Before: stuck at 1.8 from 2.5 s on.
- **Whale calls:** the sound is one 53 s wav (`Whales-_-Sound-Effect-…_25810064`, cue without attenuation) with 8 calls about 6 s apart, played once at the cutscene start. Now it is played as single calls:
  - Call windows measured with the cooked amplitude envelope (`EnvProbe`, `bDbgEnvProbe`; needs `bEnableAmplitudeEnvelopeAnalysis` on the wave in memory — it is set back to false, the wave asset is not saved).
  - `VoiceCallStarts` [0, 8.4, 14.5, 21.6, 27.8, 36.9, 47.8], `VoiceCallLens` [3.8, 5, 2, 5.4, 3.2, 4.2, 5.6], `VoiceCallVol` [1, 1.2, 1.2, 0.8, 1.1, 1.2, 0.5] (the 47.8 call is ~2–4× louder than the rest).
  - First call `VoiceFirstCall` 3 at `VoiceFirstDelay` 3.6 s (its two peaks land at ~3.8 s and ~6.3 s, the overhead pass). Then a random other call every len + `VoiceGapMin` 14 … `VoiceGapMax` 24 s, fade in `VoiceFadeInTime` 0.25, fade out `VoiceFadeOutTime` 0.9.
  - Volume × smoothstep fade by player distance `VoiceFadeNear` 4000 … `VoiceFadeFar` 12000 (the cue has no attenuation, so without this it would be heard everywhere); beyond that the call is skipped. `bVoiceSchedule` false = old full clip.
  - Graphs: `StartWhaleVoice` (from StartCutscene), `VoiceTick` (PostTick), `PlayVoiceCall`, `VoiceFadeInNow`, `VoiceStop`. Log `[LUCID] VOICE`.
  - PIE: calls at +3.6 s, then 26.1 / 22.4 / 25.7 / 18.2 s apart (was ~6 s).
  - **DSL gotcha:** `Audio|Components|Audio|FadeIn/FadeOut` resolve to SynthComponent in write_graph_dsl. VoiceFadeInNow / VoiceStop were built with `create_node` + `declaring_class /Script/Engine.AudioComponent` + `connect_pins`; don't rewrite them with write_graph_dsl.

### Natural turning (2026-12-19) — BP saved

- **Backup** before this change: `Saved/Backup/BP_WhaleCutscene_Turn_20261219/` (BP uasset, CLAUDE.md, `dsl/` = ApplyWhaleCenterPose, RuntimeClearance, StartCutscene). DSL source: `Saved/SWB_work/whale_turn_v1.txt`.
- **Problem (user video, 12-18):** the body turned "stiff, like a car" at the overhead roll-over and the nose-down at ~10 s. The old rotation lerped (speed 4) to the spline tangent at the centre, so it copied the path's uneven curvature: the rate went 1 → 31 → 62 → 17 → 57 °/s in pulses (max ang. accel ~170–230 °/s²), and bank was capped at 4°.
- **New `NaturalTurn`** (called from `ApplyWhaleCenterPose` when `bNaturalTurn`, in state 1, and in state 3 when `bNaturalTurnLoop`; the path itself is unchanged):
  - Target direction = chord from tail to head along the path: P(U + lead + `TurnBodyHalf`) − P(U + lead − TurnBodyHalf), lead = `TurnLeadTime` × speed. U is a unified distance (intro, then loop past the join, `NatU`/`NatPrevLoop`), so the chord runs smoothly across the join. Helper `PathPointAt` (NatQ → NatP).
  - The body direction `NatFwd` is turned by a critically damped angular spring (`TurnOmega` 2.5, `TurnDamping` 1, caps `TurnMaxRate` 45 °/s, `TurnMaxAccel` 90 °/s²); angular velocity `NatW` has no roll component.
  - Bank = turn rate about the body up axis × `TurnBankGain` 0.35, clamped ±`TurnBankMax` 15, eased with `TurnBankSmooth` 3.
  - Off: `bNaturalTurn` false = old lerp (`WhaleRotSmoothSpeed` / `LoopRotSmoothSpeed`).
- Offline design: `natsim.py` (scratchpad, not kept) replays the logged path; the chosen values cut max rate 65 → 37 °/s and head/tail off-path 507 → 342 uu in the intro.
- **PIE (DebugMoveTest 1):** rate rises smoothly 9 → 17 → 34–37 (overhead roll-over) → 25 → 17 °/s, max ang. accel 29 °/s² (0.2 s avg; was 170), no stop/spike, join 22 → 21 °/s. Pitch peaks +60 / −36 (was +63 / −43: the body now lies along the chord). Bank −6…+9°.
  - `RuntimeClearance` now sweeps intro + loop: 1169 boxes, 0 hits, gap ≥ 200. CAM end 13.6 s, unlock OK, no BP errors.
- Log: `[LUCID] TURN t= st= roll= rate= turn= pitch=` (when `bLogFrames`).

### Smooth cutscene start (2026-12-19) — BP saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_CamStart_20261219/` (BP uasset, CLAUDE.md, `dsl/` = UpdateCamera, PostTick, LockPlayer, EnforceLock). DSL source of the new graph: `Saved/SWB_work/whale_camstart_v1.txt`.
- **Problem:** on entering the trigger the player stopped dead, the view froze for `CamHoldEnd` 0.8 s, then started turning.
- **Fix:**
  - `CamHoldEnd` 0.8 → **0**: the camera turns toward the whale from the first frame.
  - Ease-in: in `UpdateCamera` the camera's angular accel = `CamMaxAccel` × smoothstep(CamElapsed / `CamStartEase` 0.6), with a floor of 0.1, so the turn starts gently instead of with a step in acceleration.
  - New `LockGlide` (first in PostTick): while unlocked it stores the pawn's horizontal velocity (`GlideV`). For `LockGlideTime` 0.5 s after the lock it moves the pawn by GlideV·(1−u)² (swept), so the player slows to a stop instead of halting (≈ v·T/3, 35 uu at walk speed).
  - **DSL gotchas found while doing this:**
    - read_graph_dsl prints `(CallFunction|UpdateCamera)` in PostTick as `(Class|HorrorEngine|UpdateCamera)`, and `EndCutscene` as `(Default|EndCutscene)` (which resolves to Cutscene_Manager).
    - Write `CallFunction|…` instead, and replace `Math|Vector|vector±*vector` with `+ - *` and `FInterpTo_Constant` with `FInterptoConstant` before writing back.
    - Bool getters read back as `(|GetbX)`; write them as `Variables|<Category>|GetX`.
- **PIE (DebugMoveTest 2, walking into the trigger):** cam rate 0.4 → 2.7 → 12.6 → 29 → 47 → 60 °/s over 0–1.0 s, then eases back to ~7 °/s by 1.8 s and follows the whale. Player glided 35 uu. CAM end 13.65 s, unlock OK, no BP errors.

### Sound first → look → slow grand rise (2026-12-19) — BP + ATT_Whale_Call saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_Reveal_20261219/` (BP uasset, CLAUDE.md, `whale_feel_v1_before.txt`).
- **Request:** hear the whale first, have the player look toward the sound, then see the whale rise up grandly. The rise still felt unnatural.
- **Sequence now** (times from the trigger):

  | Time | What happens |
  |---|---|
  | 0.15 s | First call (`VoiceFirstDelay` 0.15, call 3) |
  | 0.45 s | Camera starts turning toward the whale/sound (`CamHoldEnd` 0.45, `CamStartEase` 1.0); on it by ~1.8 s |
  | 0–2.5 s | Whale lurks deep, creeping at 70 |
  | 2.5–10.5 s | Slow smoothstep rise to a 1041 peak |
  | 10.8 s | Overhead pass |
  | → 16.7 s | Glides down to 874 (= `LoopSpeed`), then joins the loop |

  - Max accel 182 uu/s² (was 242), peak 1041 (was 1143). Intro is 16.7 s (was 12).
- **New keys:**
  - `IntroShotTimes` [0..16 step 1, 16.714].
  - `IntroShotDistFrac` [0,.00667,.01335,.0202,.03112,.05244,.0885,.14148,.21136,.29599,.39103,.49008,.58787,.68199,.77147,.85694,.94045,1].
  - Designer: scratchpad `design2.py` (args Tp=2.5, v0=70, R=8; overhead D/L 0.47033 kept).
- **Overhead-relative timings shifted +4.5 s:**

  | Variable | Old | New |
  |---|---|---|
  | `FOVInStart` | 4 | 8.5 |
  | `FOVOutStart` | 7.4 | 11.9 |
  | `ShakeStartTime` | 4.5 | 9.0 |
  | `MouthOpenTime` | 2 | 6.5 |
  | `MouthCloseTime` | 6.8 | 11.3 |
  | `CamReturnStart` | 11 | 15.7 |
  | `CamEnd` | 16 | 20.7 |

- **3D whale calls:**
  - New `ATT_Whale_Call` (`/Game/LUCID/Aquarium`, duplicated from ATT_SWB_Room): spatialize on, distance attenuation and LPF off, stereo spread 600, reverb 2000–12000. Volume by distance is still the BP's `VoiceFadeNear/Far`.
  - New BP var `WhaleCallAttenuation` (Refs) is passed to SpawnSoundAttached in `PlayVoiceCall`, so the call comes from the whale's direction.
- **PIE (DebugMoveTest 2):**
  - Call at 0.15 s. Camera 0.5 → 52 °/s at 1.5 s → on the whale (off-axis 4°) by 2 s.
  - Speed 70 until 2.5 s, then 87/154/285/456/638/807/941/1015/1045 every 0.5–1 s. Whale z peak +1385 above the player at 11.0 s.
  - Intro done 16.72 s, join 874.7. CAM end 18.35 s, unlock OK.
  - RTCLEAR intro+loop 1159 boxes, 0 hits. Calls ~20–25 s apart. No BP errors.

### Second whale call when the whale is seen rising (2026-12-19) — BP saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_RevealCall_20261219/` (BP uasset, CLAUDE.md, `whale_feel_v1_before.txt`).
- **Request:** the user confirmed the "sound first" opening, and wanted another call when the player sees the whale rising.
- **How it works:**
  - `VoiceTick` plays call `VoiceRevealCall` (6, the big 5.6 s call) at `VoiceRevealTime` 8.0 s after the cutscene start, once (`bVoiceRevealDone`). Volume is × `VoiceRevealVolMul` 1.5 via runtime `VoiceVolMul` (reset to 1 after; also reset in `StartWhaleVoice`).
  - If a call is still playing, it is faded out first. The random schedule restarts after it (len + 14–24 s).
  - Off: `bVoiceRevealCallOn` false.
- **PIE:** calls at 0.15 s (call 3) and 8.0 s (reveal; the whale crosses player height at 8.5 s, overhead at 10.8 s, the call runs to 13.6 s). The next random call came 24.7 s later. No BP errors.
- `VoiceVolMul` is not instance-editable (set_properties on the instance fails); it is initialised in StartWhaleVoice instead.

### Camera searches for the sound + handheld sway (2026-12-19) — BP saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_CamSearch_20261219/` (BP uasset, CLAUDE.md, `dsl/UpdateCamera.txt`). DSL source of the new graph: `Saved/SWB_work/whale_camsearch_v1.txt`.
- **Request:** while the first call plays the camera sat still. The user wanted it to look left/right a little as if searching for the sound, come back, then turn left to find the whale, with a slight natural sway.
- **New `CamSearch`** (PostTick, before UpdateCamera):
  - `CamSearchRot` = StartRot + right glance `CamSearchRightYaw` 18 (sin² bump `CamSearchT0` 0.35 → `CamSearchMid` 1.6, pitch +`CamSearchPitchAmp` 3), then left glance −`CamSearchLeftYaw` 12 (Mid → `CamSearchT1` 2.9, pitch −1.5), centre until `CamSearchEnd` 3.1. After that the target is the whale (old logic).
  - Sway: `CamSwayY/P` = `CamSwayAmp` 0.8° × (sum of 2 sines, 0.21/0.47 Hz yaw, 0.33/0.71 Hz pitch ×0.7). It fades in over 0.8 s and out over 1.5 s from `CamReturnStart`, so the end pose is exact.
- **UpdateCamera patches:** the target selects CamSearchRot while `bCamSearchOn` and CamElapsed < CamSearchEnd; CamOut adds CamSwayP/Y. Also `CamHoldEnd` 0, `CamStartEase` 0.4.
- **PIE** (with 14/9; the follower lag gives ~70% of the keyed angle, hence 18/12 now):
  - Camera yaw +10° at 1.2 s → −6° at 2.4 s → −2.6° at 3.0 s, then a decisive left turn at up to 59 °/s, on the whale by 4.4 s (off-axis ~3°).
  - CAM end 18.38 s, max cam rate 60.2, no BP errors.
- Off: `bCamSearchOn` false / `CamSwayAmp` 0.

### Search shot cut, immediate turn + immediate rise (2026-12-19) — BP saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_NoSearch_20261219/` (BP uasset, CLAUDE.md).
- **Request:** drop the look-around shot. On entering, turn left to the whale right away, and the whale rises right away.
- **Values:**
  - `bCamSearchOn` false (graph kept), `CamHoldEnd` 0, `CamStartEase` 0.4. The sway (`CamSwayAmp` 0.8) stays.
  - The 2.5 s lurk is removed. Rise from 120 uu/s at t=0, smoothstep to a 1035 peak at 8 s, overhead 8.3 s, glide to 874 by 13.2 s, join at 14.23 s (`design2.py 0 120 8`).
  - `IntroShotTimes` [0..14, 14.228]; `IntroShotDistFrac` [0,.01272,.03243,.06423,.11122,.1744,.25275,.34321,.44067,.53895,.63469,.72625,.81344,.89761,.98095,1].
  - Overhead-relative timings −2.5 s:

    | Variable | Old | New |
    |---|---|---|
    | `FOVInStart` | 8.5 | 6.0 |
    | `FOVOutStart` | 11.9 | 9.4 |
    | `ShakeStartTime` | 9.0 | 6.5 |
    | `MouthOpenTime` | 6.5 | 4.0 |
    | `MouthCloseTime` | 11.3 | 8.8 |
    | `CamReturnStart` | 15.7 | 13.2 |
    | `CamEnd` | 20.7 | 18.2 |
    | `VoiceRevealTime` | 8.0 | 5.5 |

- **PIE:**
  - First call at 0.15 s. The camera turns left at once: rate 19 → 56 → 60 °/s at 0.4–1.0 s, on the whale (off-axis 1.3°) at 1.4 s.
  - Whale speed 129 → 258 (2 s) → 569 (4 s) → 880 (6 s, at player height) → 1029 (8 s); z peak +1332 at 8 s.
  - Reveal call at 5.5 s. Intro done 14.25 s (join 876). CAM end 15.83 s, unlock OK, no BP errors.

### Whale voice IsValid guard + longer lock watchdog (2026-12-21) — BP saved

- **Backup:** `Saved/Backup/BP_WhaleCutscene_VoiceFix_20261221/` (BP uasset, CLAUDE.md).
- **Bug:** at the reveal call, `VoiceStop` faded out `WhaleAudio` after the component was destroyed. This raised "Blueprint Runtime Error … AudioComponent_1 is not valid (pending kill)"; the fade was skipped and nothing else broke.
- **Fix:** `VoiceStop` and `VoiceFadeInNow` now run FadeOut / FadeIn only through a `Utilities|IsValid` macro on WhaleAudio.
  - Added with `create_node` + `break_pins` / `connect_pins`; the FadeOut / FadeIn nodes (AudioComponent) were kept.
  - Still don't rewrite these two graphs with write_graph_dsl.
- **`LockMaxSeconds` 25 → 45** (CDO + instance):
  - The watchdog counts unclamped game time, but the camera timeline uses Dt clamped to 0.04. At low fps the watchdog can fire before the camera ends.
  - In one PIE run the editor fell to about 3–5 fps: the watchdog fired at lock 25 s while camera time was only 6.8 s.
  - In a normal run the camera ended at 15.9 s with lock time 23.9 s.
- **PIE (DebugMoveTest 2, then reset to 0):** reveal call at 5.5 s faded out the still-playing call, with 0 errors. CAM end 15.87 s, unlock OK, and later calls 21–26 s apart.

### Start marker hidden in the game (2026-12-27) — BP saved

- **Backup:** `Saved/Backup/WhaleStartCutscene_20261227/` (BP uasset, the cube's actor package, CLAUDE.md).
- **Request:** hide the user's marker cube `WhaleStartCutscene` (100349, 35422, 6857) and turn off its collision in the game. It did **not** stop the cutscene from starting: the trigger edge (x 100157) comes before the cube, so the player is locked in front of it. It was in view there and in the way afterwards.
- **How it works:** the placed cube is not edited; it stays visible in the editor.
  - `EventBeginPlay` starts a looping 0.5 s timer on the new function `HideMarkerTick`.
  - The function does one short line trace (`MarkerTraceA` → `MarkerTraceB`). If the hit actor's name contains `MarkerName`, it hides that actor and turns its collision off. The timer keeps running because World Partition can load the cube later, or again.
  - Off: `HideStartMarker` false (category `WhaleCutscene|Marker`). If the cube is moved, update the two trace points.
- **PIE (real W key):** compile 0/0. `[LUCID] MARKER WhaleStartCutscene hidden, collision off` appeared 0.7 s after the whale was ready, and the cube's `bHidden` read true. The cutscene ran as before (intro done 14.24 s, CAM end 15.77 s, unlock OK).
- **The figure on the cube (same day, second request: "hide the figure too"):** the `Player` SkeletalMeshActor `…UAID_BCFCE7F1B56BBCFA02_1077599635` at the same spot stopped the player at x 100310 after the cutscene. It is now hidden with its collision off in the same way.
  - `HideMarkerTick` first calls the new function `HideFigureTick`. Its own values: `HideStartFigure`, `FigureName`, `FigureTraceA` → `FigureTraceB` (same category).
  - Backup: `Saved/Backup/WhaleStartFigure_20261227_144322/`. No sequence or other asset that was searched refers to the figure (files over 12 MB, or 6 MB outside `Content/LUCID`, were skipped).
  - PIE (real W key): compile 0/0. Both `MARKER` lines appeared before the player reached the trigger. The cutscene ran as before (intro done 14.25 s, CAM end 15.88 s, unlock OK). The player then walked from x 100162 to x 100756 in 3 s of W, straight through the spot; 30 traces across it hit nothing. No Blueprint runtime errors.
### Assumptions and caveats

- The ceiling is taken to be the water surface (z 9306), and the whale is not checked above it.
- Fish: the old 246 greybox Fish actors were removed on 2026-12-21 (see below); the whale's `ValidationIgnoreActors` is now [] on the instance.
- The path is shaped for the existing geometry, so neither roll nor scaling was needed.
- No other cutscene trigger was found along the walk to TRG_WhaleDeck. A real keyboard walk from the tunnel entrance was not tested; only the trigger and the input restore were checked.

## Aquarium fish schools — real fish replace Fish_001..246 (2026-12-21) — BP saved, level NOT saved

- **Backup:** `Saved/Backup/AquaFish_20261221/`. Holds:
  - `ExternalActors/`: the 247 greybox fish actor packages (Fish_001..246 + the stray `SM_Fish_Greybox`, which was kept in the level).
  - `oldfish.json` (labels and transforms), CLAUDE.md, BP_WhaleCutscene.uasset.
- **Level changes (unsaved: the user must save the level):**
  - The 246 `Fish_###` StaticMeshActors (SM_Fish_Greybox) were deleted.
  - Placed `AquaFishSchools` (BP_AquaFishSchools) at (99355, 35424, 6000), outliner folder `Aquarium/Fish`.
  - Whale instance `ValidationIgnoreActors` was set to [] (the 246 fish refs; the other 2 entries were already None).
- **Asset:** `/Game/LUCID/Aquarium/BP_AquaFishSchools` (Actor). DSL source: `Saved/SWB_work/fish_v1.txt` + `fish_v2.txt` (v2 wins), macro form; var cache `varmap_fish.json`.
- **Meshes:** the pack's vertex-animated static meshes `/Game/FishForSchoolSystemV2/Meshes/<Species>/SM_*_VA`; the swim is in the material, so there is no skeletal or anim cost. The SK_/Anim_ assets are not used.
  - Species order (`SpMesh` / `SpScale`): Bonito 1.55, Clownfish 4.0, ClownTrigger 1.55, Cod 1.85, Cowfish 1.55, ElephantFish 1.6, Flagtail 1.4, MoorishIdol 2.0, Perch 1.5, SergeantBaker 1.55, SplendidDotty 4.6.
- **How it works:**
  - One InstancedStaticMeshComponent per school (13 ISMs, 129 fish), no collision, no shadows (`bFishShadows`), cull at `CullEnd` 15000.
  - Each school swims a closed tilted ellipse: `SchCenter`, `SchRad` (a, b, zAmp), `SchWaves`, `SchYaw`, `SchSpeed` (signed, uu/s). It runs all the time from BeginPlay, not tied to the whale.
  - Every frame the **ISM component** is moved along the loop (1 transform per school). Each fish's local offset (spread `SchSpread` + sway `WanderAmp` 60 / `WanderAlong` 80, yaw ±`WanderYaw` 8, pitch ±`WanderPitch` 4) is batch-updated only every `WanderFrames` 3 frames. Beyond `WanderNearDist` 5000 from the player it uses `FarWanderFrames` 8, and when the ISM was not rendered it uses ×`HiddenWanderMul` 4.
  - **Whale avoidance:** whale = the BP_WhaleCutscene's whale mesh (bounds centre, smoothed direction), treated as a capsule (`WhaleHalfLen` 750).
    - A school within `WhaleSoftRadius` 1400 + its reach switches to per-fish mode (`SchoolAvoid`). Each fish is pushed out of the capsule with VInterpTo (`AvoidSpeed` 2.5), rate-limited by `AvoidMaxRate` 1600 uu/s and capped at `AvoidMax` 1400.
    - There is a hard floor at `WhaleHardRadius` 650. Fish turn toward their actual motion (`TurnRate` 5), and the school returns to cheap mode once the push has decayed.
  - **Tunnel:** `BuildTunnelGrid` line-traces SM_Aqua_Tunnel (complex) at BeginPlay into a 70×31 grid of 150 uu cells (`GridOrigin` 93800, 31600; 286 tunnel cells). It also logs a `MAP` when `bDbgMap` is on.
    - `TunnelPush` sends a displaced fish that enters a tunnel cell (±`TunnelMargin` 200) within z `TunZLo` 6700 … `TunZHi` 7240 back out vertically, on the side its school's base point is on, so it never crosses through the tunnel.
- **Schools** (13; centre, a/b/zAmp, speed): see `SchCenter` etc. on the CDO.
  - On 12-21, Dotty_S → (101600, 35600, 6130), Flagtail → (98400, 34950, 7750) and Elephant → (98800, 34500, 5050) were moved off the whale's **intro** path (they were 60–450 from it).
  - Offline check script: scratchpad `relo2.py` (not kept). It uses the whale intro + loop points and the tunnel MAP.
- **Debug (all off on CDO and instance):**
  - `bValidate`: sphere traces along every school path at BeginPlay, logs `VALIDATE`.
  - `bLogPerf`: every `PerfLogSeconds`, logs `perf`: avgMs/maxMs of the BP tick, avoidSchoolFrames, minWhaleGap, hardPush, tunPush, clrHits.
  - `bDbgClear`: every 0.2 s, line traces each displaced fish from its base, logs `CLR HIT`.
  - `bDbgMap`. Log prefix `[LUCID] FISH`.
- **PIE (whale DebugMoveTest 2, then reset to 0):**
  - Compile 0/0 (warnings as errors). `VALIDATE` 0 hits on all 13 schools.
  - Through the intro, rise and loop: minWhaleGap 868 (fish to whale axis), hardPush 0, clrHits 0, tunPush 18.
  - BP tick about 0.5–1.0 ms avg for 129 fish, ≤ 3 ms max in normal frames. An earlier per-fish-every-frame version cost 4 ms; spikes of 5–6 ms only appeared in editor hitch frames.
  - No BP runtime errors. The whale cutscene ran as before (intro done 14.23 s, CAM end 15.8 s).
- **Caveats:**
  - Not checked by eye. The VA swim phase may look in sync inside a school, and scales were picked from mesh lengths (Clownfish 11 uu and Dotty 8 uu are ×4–4.6).
  - Schools near the surface (ClownTrig, Cowfish, Bonito_H) and the big Bonito_D ring still pass within ~550–900 of the whale's path, so they scatter when it passes (by design: no hard pushes).
  - The level must be saved by the user, or the deletions and the new actor are lost.
### Schools along the tunnel glass, near + far (2026-12-21, v3) — BP saved

- **Backup:** `Saved/Backup/AquaFish_Glass_20261221/` (BP uasset, CLAUDE.md, fish_v2.txt). DSL: `Saved/SWB_work/fish_v3.txt` (read after v1 + v2).
- **Glass shape** (complex traces, `DbgGlassMap` / `DbgGlassSide`, `bDbgGlassMap`):
  - West vault x 94,400–98,300: full glass, walls at y 35,189 / 35,658, roof top z ≈ 7,155 (frame up to 7,189).
  - East strip x 98,400–103,000 and the N–S leg (walls x 103,106 / 103,542, y 31,924–35,100): only a low glass strip at the walls (z ≈ 6,850–6,900); from above the first hit is the floor at about 6,810 (no roof).
  - The deck bulge x 99,950–100,700 reaches y 34,980–35,870.
  - The whale loop crosses over the vault at x ≈ 95,400, z 7,975.
- **6 new schools** (indices 13–18; 59 fish, total 188 in 19 ISMs). Each loop's near side runs about 200–300 from the glass and its far side about 600–750 from it:

  | # | School | Species | n | Centre | a / b / zAmp |
  |---|---|---|---|---|---|
  | 13 | VaultOver | MoorishIdol | 9 | (97050, 35424, 7480) | 1150 / 330 / 40 |
  | 14 | VaultS | Flagtail | 10 | (96300, 34640, 6980) | 1700 / 260 / 90 |
  | 15 | VaultN | Clownfish | 14 | (96700, 36270, 6950) | 1500 / 250 / 70 |
  | 16 | LegE | SplendidDotty | 14 | (104050, 33500, 6920) | 1300 / 120 / 70, yaw 90 |
  | 17 | LegW | Cowfish | 6 | (102560, 33300, 6950) | 1200 / 250 / 80, yaw 90 |
  | 18 | EastS | ClownTrigger | 6 | (101950, 34650, 6930) | 750 / 240 / 60 |

  - VaultOver passes just over the roof; the other five run beside the walls.
  - The old Flagtail school (index 4) was raised to z 7950 to make room above the vault.
- **Glass-safe whale push:** `TunZHi` 7240 → 7200, `TunnelMargin` 200 → 100.
  - A fish from a school beside the glass (its base inside the tunnel height band) is no longer snapped up or down.
  - `TunShrink` / `TunTry` keep 50 / 25 / 0 % of the sideways push and turn the rest into vertical motion away from the whale, so a fish caught between the whale and the glass still escapes.
  - Schools above or below the glass keep the side-preserving vertical snap.
- **PIE (whale DebugMoveTest 2, then reset to 0):**
  - Compile 0/0. `VALIDATE` 0 hits on all 19 schools, after moving the new ones out by 80–150 from the first try (the frame sticks out past the glass).
  - 3 runs: hardPush 0 (an earlier run without TunTry had 7 hard pushes and a closest gap of 578), minWhaleGap 850–1,117, clrHits 0. The whale cutscene was unchanged (intro done 14.24 s, CAM end 15.85 s).
  - BP tick about 0.9–1.6 ms average for 188 fish.
  - The editor sometimes slowed as a whole (dt pinned at 0.05). In those frames the same fish work measured 7–20 ms; the `SPIKE` log showed only 1–3 schools were avoiding the whale at the time.
- **Found during this test:** BP_WhaleCutscene `VoiceStop` called FadeOut on `WhaleAudio` after the component was destroyed ("pending kill"). Fixed the same day; see "Whale voice IsValid guard" below.
- **DSL gotchas found:**
  - BreakHitResult must bind named outputs (`(bind (hb hi htm hd hl hip hn hin hpm ha) (Collision|BreakHitResult h))`).
  - `GetAccurateRealTime` returns (int Seconds, double PartialSeconds), so time it in two small functions.
  - `AssetTools.read_file` fails above about 80 KB.
  - `SceneTools.trace_world` uses simple collision and misses the tunnel.

## SheepWolfBeat — the sheep wakes and runs, then the wolf appears (2026-12-13)

Method: Blueprint only, edited over MCP. The whale cutscene was not touched. Since v2 (below), player **movement** is locked during the wake-up and jump; looking around is never locked.

- Asset: `/Game/LUCID/HouseGB/SheepWolfBeat/BP_SheepWolfBeat`, plus `M_SWB_WolfEye` (unlit, `EyeColor` × `Glow` → emissive).
- Placed instance: `SWB_SheepWolfBeat` (`BP_SheepWolfBeat_C_UAID_BCFCE7F1B56BCD1D03_1957686541`) at (182500, 1000, 450).
  - Outliner folder: `HouseGB/Gameplay/SheepWolfBeat`.
- New TargetPoints in the same folder:
  - `SWB_TP_DetourA` (183830, −420, 800) and `SWB_TP_DetourB` (183830, −720, 800) route around the barricade at GBT_TP_SheepRun_05.
  - `SWB_TP_Vanish` (183500, −3350, 800) is where the sheep disappears.
- Backup and original transforms: `Saved/Backup/SheepWolfBeat_20261213_031831/`.
  - Holds `original_state.md` and the original CLAUDE.md.
  - **Existing actors are not edited in the editor.** The sheep, the CutSceneWakeUpSheep cube, the wolf and 8 existing lights are changed only at runtime.

### Actors used (actual names)

- Sheep `Anim_Sheep_Lie_sleep_loop`: the original actor, not duplicated. Only anims from `/Game/Sheep/Animations` are used.
- Start: the `CutSceneWakeUpSheep` cube (it has no logic of its own).
  - The BP has its own `StartTrigger` box at the cube's position, (181400, 3362, 560), extent (110, 70, 110).
  - At runtime the cube is hidden and its collision is turned off, because it blocks the doorway.
- Wolf: `eurasian_wolfCarnivora_idle_B2` (scale 4, its existing idle anim). Hidden until the reveal, then moved to WolfSpawn.
- `PathTargets`, in order:
  - GB_TP_SheepRun_01 → 02 → 03 → 04
  - GBT_TP_SheepRun_00 → 01 → 02 → 03 → 04
  - SWB_TP_DetourA → DetourB
  - GBT_TP_SheepRun_06
  - GBT_TP_WolfExit → GBT_TP_WolfSpawn → SWB_TP_Vanish
- Naming: the 6 points named in the brief are really two series, `GB_TP_SheepRun_00..04` and `GBT_TP_SheepRun_00..06`. "GB_TP_SheepRun_03" is (183500, 3400). GBT_TP_SheepRun_05 is skipped because it sits in the barricade.
- `GB_TRG_SheepWake` (an old TriggerBox with no logic) is left alone and not used.
- Anim_Sheep_Jump_Run_RM (a standing preview sheep in the tunnel at 183385, −1070) is listed in `HideActors`, so it is hidden and its collision turned off at runtime.

### How it works (states)

| State | What happens |
|---|---|
| 0 | Waiting for the trigger (`bPlayOnce`) |
| 1 | Lie_sleep_end |
| 2 | Lie_loop1 for `StartlePause` |
| 3 | Lie_end |
| 4 | Turn in place with Walk_F_IP toward the route |
| 7 | Jump off the sofa with Jump_F_IP (v2) |
| 5 | Run |
| 6 | Wait on flat ground, turned to face the player (v2) |
| 8 | Arrived |
| 9 | Wolf cue |
| 11 | Flicker |
| 12 | Wolf reveal |
| 13 | Wolf turns to face the player |

- **Animation:** an AnimBP cannot be created over MCP (it opens a blocking modal), so the BP uses `PlaySlotAnimationAsDynamicMontage("DefaultSlot")` + `SetAnimation(firstMontage)`.
  - Each new clip crossfades in over `AnimBlendTime` before the previous one ends.
  - Play rate = clamp(speed / `AnimRunRefSpeed`, `AnimRateMin`, `AnimRateMax`). Walk uses `AnimWalkRefSpeed`.
- **Speed:** `SheepSpeed` = the player's real max speed × `SpeedMultiplier`.
  - The player's max is the largest of: the CMC MaxWalkSpeed, BP_HandHeldCamera_Pawn's Run/Walk Speed, and `PlayerSpeedFallback`.
  - Measured: run 500, so the sheep runs at 575.
- **Wait:** if `Lead` > `MaxLeadDistance`, the sheep decelerates, idles and turns its head back by `LookBackFraction`. It resumes when `Lead` < `ResumeDistance`. There is no timeout.
  - `Lead` = max(straight-line distance, S − PlayerS).
  - Once S ≥ WolfSpawnS − 100, `Lead` is forced to 0, so the sheep runs straight into the dark.
- **Path and ground:**
  - The spline is built from the TPs, with fillets at the corners (`CornerCut`).
  - Ground: a line trace each frame, ignoring the sheep, wolf, player and HideActors. Pitch comes from front/back traces.
  - A step down > 8 + 0.7·v·dt counts as a fall and uses `Gravity`.
- **Vanish:** after ARRIVE, the sheep is hidden when `EstimateLux` < `VanishLuxThreshold` or the player can't see it.
- **Wolf reveal:** happens only if the player is within `WolfRevealDistance`, the wolf is inside `WolfRevealViewAngle`, and line of sight is clear.
  - Order: flicker `L_Flicker` at `FlickerToggleTimes` (2 blinks, then off) → `WolfDelayAfterFlicker` → unhide the wolf facing the player.
  - Then: eyes on (sphere meshes on the bones `Head_Eyeball_L/R`), growl `Angry_Wolf_Growl_Cue` at `GrowlVolume`, and `OnWolfAppeared` fires.
  - Rim light and eye glow fade in over `WolfFadeTime`.
- **Lights** (all inside the BP; 7 lights, 2 cast shadows):

  | Light | Intensity |
  |---|---|
  | L_SofaWarm (spot, shadow) | 8 |
  | L_HallCool | 3 |
  | L_LandingCold | 2 |
  | L_RoomCold | 1.2 |
  | L_Flicker | 2 |
  | L_DeepDark | 0.5 |
  | L_WolfRim (spot, shadow) | 0 → 3 |

  - Existing lights listed in `DimLights` are faded to their original value × `DimMultipliers` over `DimFadeTime` after the start:

    | Light | Multiplier |
    |---|---|
    | GB_PL_12 | 0.6 |
    | GB_PL_13 | 0.4 |
    | GBT_PL_00 | 0.25 |
    | GBT_PL_01 | 0.2 |
    | GBT_PL_02 | 0.12 |
    | GBT_PL_03 | 0.1 |
    | GBT_PL_06 | 0.05 |
    | PointLight15 | 0.2 |

  - The PPV `PP_DarkZone` (inside the PPZone box, priority 10) limits auto exposure to 0.5–3.0. No fog.
- **Sound:** no music. The growl is an existing asset. The project has no sheep footstep or breathing sounds, so those are skipped.

### Tunable variables (categories `SheepWolf|Refs/Tuning/Anim/Wolf/Lights/Debug`)

`SpeedMultiplier` 1.15, `MaxLeadDistance` 1200, `ResumeDistance` 700, `WolfRevealDistance` 2000, `WolfRevealViewAngle` 30,
`StartlePause` 0.5, `SheepAccel` 700, `SheepDecel` 900, `TurnRate` 150, `CornerCut` 140, `AnimRunRefSpeed` **300**, `AnimWalkRefSpeed` **160**,
`RunGaitSpeed` 170, `AnimRateMax` 2.2, `AnimBlendTime` 0.25, `VanishLuxThreshold` 0.05, `FlickerToggleTimes` [0, .1, .18, .4, .48],
`WolfDelayAfterFlicker` 0.8, `WolfFadeTime` 2.5, the light intensities and colors (Sofa/Cold/DeepDark), `WolfEyeGlow` 40, `GrowlVolume` 0.45.

### Debug

- Log prefix `[LUCID] SWB`. Main tags:
  - Setup: `INIT`, `PATH`, `PATHCP`, `VALIDATE`.
  - Run: `START`, `STATE`, `ANIM` (pop), `SPD`, `INPUT`, `WAIT`/`RESUME`, `FALL`/`LAND`, `RTHIT`.
  - Feet: `FOOT2`, and `FS` (local hoof position per frame).
  - End: `ARRIVE`, `CHECKPOINT`, `SUMMARY`, `VANISH`, `WOLFCUE`, `FLICKER`, `WOLF`, `WOLFDONE`.
- `DebugMode` (instance value 0):
  - 1: teleport the player to (181300, 3800) in the corridor, walk into the trigger, walk out and back in to test play-once, then stand still.
  - 2: same as 1, then follow the spline after `DebugStandSeconds`.
- PIE: `StartPIE` with `startTransform` (181300, 3800, 545), yaw −90, `PlayMode_InEditorFloating`. The editor ran at about 9–17 fps.
- Frame step: Dt = min(DeltaSeconds, 0.1), so the animation and the movement stay in sync at low fps.
- Foot-slide check: use the `FS` logs (local hoof Y vs montage position). The Run_F_IP stance is about −300 uu/s at rate 1, which is why the reference speed is 300. Walk_F_IP is about −162.

### PIE results (DebugMode 2)

- Compile: 0 errors/warnings (`warnings_as_errors`).
- Pre-run capsule check: 172 samples, 1 hit (the sheep's own start inside the sofa mesh), noGround 0.
- Trigger: fires once. Re-entering logs `TRIGGER re-entry ignored`.
- `INPUT`: ignored 0/97 times.
- Speed: ratio 1.15 in every `SPD` line (575/500).
- Wait/resume: 6 waits (lead 1200–1229) and 6 resumes (lead 688–697). The longest wait, 10.5 s, was while the player stood still.
- `RTHIT` (box sweep every 50 uu, bottom 30 uu above the feet): 0/171.
- Checkpoint XY error:
  - GB_TP_SheepRun_03: 59 (the corner fillet).
  - GBT_TP_SheepRun_03: 2–23.
  - GBT_TP_WolfSpawn: 1.6–17.
- Pops: max 0.14 at the wake blend, steady ≤ 0.03.
- Feet: hoof stance speed in the run is −5.5 / +1.4 uu/s (< 1% slide).
- Sequence: ARRIVE → VANISH (lux 0.001, in darkness) → WOLFCUE (dist 850–990, dot 0.9999) → FLICKER ×5 toggles → WOLF + growl → WOLFDONE.
- No light warnings in the log.

### Caveats

- Between GBT_TP_SheepRun_03 (platform at z 950) and 04 (floor at 730) the level has a 220 uu drop.
  - The sheep falls with gravity (`FALL`/`LAND`). The player has to drop there too.
- The sofa is 45 uu above the floor; since v2 the sheep jumps down with Jump_F_IP.
- Below 80 uu/s the walk rate is clamped to 0.5, so a little foot slide is possible during the brief slowdown.
- Not tested: walking with a real keyboard/mouse; all tests used DebugMode.
- Some legacy variables are unused (LuxLights, EyeMID_L/R, RotSmooth, …) and can be deleted.
- After `set_variable_category`, DSL getters/setters for the categorized variables become `Variables|SheepWolf|<Cat>|GetX` (they used to be `Variables|Default|...`).

### v2: movement lock, sofa jump, flat-ground waits facing the player (2026-12-13, afternoon)

- **Backup** before this change: `Saved/Backup/SheepWolfBeat_v2_20261213/` (BP uasset, actor package, CLAUDE.md, `dsl/*.txt` for all 34 graphs).
- **DSL source** of the new and rewritten graphs: `Saved/SWB_work/swb_v2.txt`. It uses my macro form (`$Var`, `set!`, `log`, `call`), so it is not raw DSL. `varmap.json` there maps variable names to DSL ids.
- New graphs: `AnalyzePath`, `FindFlatStop`, `LogWait`, `StartJump`, `TickJump`, `LockMove`, `UnlockMove`, `EnforceMoveLock`.
- Rewritten graphs: `Init`, `TryTrigger`, `TickBeat`, `StepState`, `TickTurn`, `TickRun`, `UpdateRunAnim`, `PlayClip` (clip 7 = `AnimJump`), `ApplySheepPose`, `FootMetric`, `DebugDrive`.
- **Movement lock** (`bLockMoveDuringIntro`, default true):
  - `LockMove` runs on the trigger frame: CMC `StopMovementImmediately` + `DisableMovement` (MOVE_None).
  - `EnforceMoveLock` re-applies both every frame. This also beats the pawn's `AddMovementInput(bForce=true)`.
  - Release: when State reaches `MoveUnlockState` (5, the start of the run; state 7, the jump, doesn't count), or after the watchdog `MoveLockMaxSeconds` (20). Release calls `SetMovementMode(Walking)`.
  - Look is untouched: no `SetIgnoreLookInput` and no `DisableInput`, and HorrorEngine is not touched.
  - Why it is not locked for the whole sequence: the chase and the wait/resume logic need the player to move.
- **Jump** (`AnimJump` = Anim_Sheep_Jump_F_IP, 2.0 s):
  - `AnalyzePath` samples ground every 25 uu along the spline into `GSamp`. `JumpS` is the first drop of more than 20 within `JumpMaxStartDist` (here 50: the sofa edge).
  - TickTurn → StartJump → TickJump. TickJump is driven by the montage position (`JumpU`, monotonic).
  - Forward motion: `JumpKeyT` [0, .33, .5, .62, 1.25, 1.42, 1.6] → `JumpKeyX` [0, 22, 32, 53, 163, 187.5, 204.5].
  - Height phases:
    - Push from `JumpPushTime` (.5) to `JumpTakeoffTime` (.62) raises the body by `JumpPushRise` (20).
    - Airborne until `JumpLandTime` (1.25) follows a parabola (`JumpGravity` 980), ending `JumpContactAbove` (22) above the landing ground, where the front hooves touch.
    - It settles to the floor by `JumpSettleTime` (1.42).
    - At `JumpExitTime` (1.6) the state goes to 5 at `JumpExitSpeed` (100).
  - All these keys come from FS hoof data recorded at JumpRate 0.25.
- **Flat waits:**
  - `FlatOK[i]` = every sample within ±`FlatHalfLength` (75) differs by ≤ `FlatTolerance` (5), and the sample is past the landing point.
  - When `Lead` > MaxLead, `FindFlatStop` picks the first flat sample beyond the braking distance v²/2·decel (and before WolfSpawnS − 100).
  - The sheep brakes along sqrt(2·decel·Δ) and enters state 6 there. If the player catches up first (`WAITSEEK cancel`), the seek is dropped.
- **Facing the player (state 6):**
  - With hysteresis (`FaceTurnStart` 20° / `FaceTurnStop` 6°), the sheep turns in place toward the player using Walk_F_IP at `TurnWalkRate` 0.8, and plays Idle once aligned.
  - On resume it first turns back to the path; speed is gated until it is within `ResumeAlignAngle` (30°). This gate is used only after a wait.
  - `LookBackFraction` is no longer used.
- **Ground:**
  - All ground traces start from the unlifted base ground `GzBase`, so there is no feedback.
  - In states 5/6, ground = centre + up to 25 uu of the lift toward avg(front, back). This raises the body slightly at the foot of stairs (tunnel mouth y≈1790) and cleared the one RTHIT.
  - Pitch is forced to 0 in states ≤ 4. Before this, the drop at the sofa edge tilted the sheep about 30° nose-down while it turned.
- **New logs:** `FLAT`, `MOVELOCK on/off`, `LOCK` (every 0.5 s: `pv`, `moved`, view `yawDelta`), `JUMP start/end`, `WAITSEEK`, `WAIT … flatDz75 flatOK`, `FACE`.
- **PIE (DebugMode 2, set only on the PIE actor; the saved instance stays at 0):**
  - Compile: 0 errors / 0 warnings. No Blueprint runtime errors in the final run.
  - Lock: player `moved` 0.0 and `pv` 0 for the whole lock, even with forced movement input. Over the same time the camera view yaw swung −33° to +42°, so looking still works.
  - Unlock happened at the start of the run.
  - Jump: z 495 → 450, S 0 → 204.5. While planted, the back hooves stay on the sofa (world dY ≤ 0.3/frame).
  - Front hooves on landing: world Y fixed at 201.4 for 0.15 s, Z 456–457.7 (floor + 6). Heading error at the end 0.45°.
  - Waits: 4 waits at S 924/3056/4924/6913, all with `flatOK` and `flatDz75` ≤ 0.00001 (ground 450/450/730/730).
  - Facing: the sheep turns about 165° in about 1.3 s; the facing error at resume is ≤ 10°.
  - RTHIT 0/171. Checkpoints: GB_03 60.8, GBT_03 3.1, WolfSpawn 7.6.
  - Sequence completes through WOLFDONE.
- **v2 caveats:**
  - The lock is tested with DebugMode forced input and view yaw. A real mouse and keyboard was not tested.
  - `AddControllerYawInput` called from another actor has no effect in PIE, so the test drives `SetControlRotation`.
  - Unused new variables: `JumpApex`, `JumpLandMargin` (replaced by the key arrays), `LookBackFraction`.
  - The jump assumes a flat landing; the landing ground is traced at `JumpLandS`.

### v3: hand-off to the user's WolfHunt cutscene → chase → killcam (2026-12-13, evening)

- **Backup** before this change: `Saved/Backup/SheepWolfBeat_v3_20261213_162928/` (BP uasset, actor package, CLAUDE.md, pre-v3 DSL).
- **DSL source:** `Saved/SWB_work/swb_v3_add.txt` (macro form, appended after swb_v2.txt; later definitions win).
- **Chain (existing user systems, none of them edited):**
  1. The sheep runs to the dark end and holds (state 8, `TickHold`) at a flat spot just before WolfSpawn, turning to face the player.
     - With `bWolfHuntHandoff` on, the old vanish / flicker / in-BP wolf reveal no longer runs, and `eurasian_wolf…` stays hidden.
  2. The player crosses `CutSceneWolfComing` (CrocSeq box at y −1574). It calls `BP_PlayerSequence_WolfComing.ForcePlaySequenceWithPlayer` → `WolfHunt`.
  3. Its `StartSetupSequence` dispatcher → our `HuntStartEvt` → `HuntStart`:
     - hides the sheep and turns its collision off; unhides BP_WolfChaser2; releases our move lock; State 15.
     - This happens on the same frame as WolfHunt frame 381, where the dummy SpotLight/5/6 are at 0, so the swap happens in the blackout.
  4. Its `CompleteSequence` dispatcher → `HuntDoneEvt` → `HuntDone`:
     - snaps the wolf back to its last pose in the sequence (WolfHunt restores state, which would otherwise send it to −2775);
     - calls `BP_ChaserBase.StartChase`, but only if the chaser has no TriggerSequence of its own.
  5. The chase and the catch are the programmer's BP_ChaserBase: MoveToActor, catch at 450 → KillcamWolf_Chaser → LoadLatestCheckpoint.
- **References** are found lazily from EventTick every 0.5 s, because World Partition begins BP_WolfChaser2 after us:
  - `FindHuntRefs` takes the nearest BP_PlayerSequence to `HuntSeqPoint` and the nearest BP_ChaserBase to `ChaserPoint`, within `HuntSearchRadius` 600.
  - Or set `HuntSeq` / `ChaserWolf` (Refs) directly.
  - The chaser is hidden from BeginPlay until the hunt (`bHideChaserUntilHunt`).
- **New tunables:**
  - Wolf category: `bWolfHuntHandoff`, `bHideChaserUntilHunt`, `bStartChaseAfterHunt`, `bKeepWolfAtSeqEnd` (all true), `HuntSeqPoint`, `ChaserPoint`, `HuntSearchRadius`.
  - Debug category: `DbgRunBackSeconds` 3.
  - `DebugMode 3` = mode 2, then keep walking through the trigger, run back +Y after WolfHunt, and stand still to be caught.
- **NavMesh (level change):** the chase failed with `MoveToActor failed (no path)` because the only NavMeshBoundsVolume in the level is at (41950,56900).
  - Added `SWB_NavBounds_HouseTunnel`: a NavMeshBoundsVolume at (183000,500,850), scale (35,50,6.5), bounds x 179500–186500, y −4500–5500, z 200–1500.
  - It is in the outliner folder `HouseGB/Gameplay/SheepWolfBeat`, and its package is `__ExternalActors__/LUCID/Level/LUCID/7/JS/S3FPN9FOYD7HADTG9RLH71`.
  - RecastNavMesh is Dynamic, so it builds at runtime. To revert, delete this actor.
- **Logs:**
  - `HUNTREF` (refs found, bound), `HOLD`, `HUNT start`, `HUNTT` (wolf/player distance, chasing, caught).
  - `HUNT done`, `HUNT wolf kept at sequence end pose`, `HUNT StartChase called`.
  - Plus the programmer's `[WOLF]` / `[CHASER]` / `[SEQDBG]` lines.
- **PIE (DebugMode 3 on the PIE actor):**
  - Compile: 0 errors / 0 warnings.
  - Refs bound at t=0.0.
  - HUNT start on WolfHunt start: the sheep is hidden at y −2045, and the wolf appears at its sequence start (−2809).
  - HUNT done: the wolf is kept at −2126 (not −2775); StartChase → chasing=true; the wolf moves on the new NavMesh.
  - Caught at dist 473 about 1.4 s later → `[WOLF] Killcam start` → `KillcamFinished` → `LoadLastSave`.
  - No Accessed None errors.
- **v3 caveats:**
  - WolfHunt ends with the wolf 591 from the player and `catchDistance` is 450, so a player who doesn't react is caught in about 1.4 s.
  - The chaser's `chaseSpeed` is 280 and the player's run is 500, so a running player outpaces the wolf. Both are the programmer's or the sequence's values; tune them on BP_WolfChaser2 / WolfHunt.
  - In PIE the checkpoint load went to VOIDROOM (the last save on this machine). A checkpoint before the house is needed if the respawn should be nearby.
  - **Accidental resave:** the editor's "Choose Files to Save" dialog (Ctrl+Alt+Shift+S over SlateInspector) blocked MCP, then saved every dirty package:
    - CrocSeq, BP_PlayerSequence, BP_ChaserBase, BP_WolfChaser;
    - the actor packages of BP_WolfChaser2 (7/BR/RN7Y…) and another BP_WolfChaser (8/E1/3MC4…).
    - These had been marked dirty only by read-only graph/sequencer inspection; nothing in them was edited. Don't use that shortcut again.

### v4: hold in the light, turn anims, door align, intro sway (2026-12-13, night) — done, BP saved 18:56

- **Crash history:** the editor crashed from running out of memory (`Ran out of memory ... paging file is too small`, 18:06 local, inside `write_graph_dsl`).
- **18:31:** the editor was reopened and **every** package in Restore Packages was accepted. That wrote three autosaves into Content:
  - `BP_SheepWolfBeat` (Auto3: the run6 graphs plus the new variables; compiles 0/0).
  - The SWB actor package.
  - `BP_HandHeldCamera_Pawn` (Auto1). This one was dirty from a read. **Corrected on 12-27:** the content was not unchanged, the read had deleted its Event Tick (see "Camera sway" in the PlayerBody section).
  - The pawn file before the crash was the 12-10 save, which was already different from git HEAD. Those exact bytes aren't backed up.
- **Backup** before v4: `Saved/Backup/SheepWolfBeat_v4_20261213_173642/` (BP, actor package, CLAUDE.md, DSL).
- **DSL source:** `Saved/SWB_work/swb_v4_add.txt` (macro form; read after swb_v2 + swb_v3_add). Expander template: `Saved/SWB_work/expander_v4.py`.
- **What v4 does** (my reading of the request):
  - Hunt hold point `HuntHoldPoint` (183500, −2050, 730), under dummy SpotLight5 where the player can see it. `ComputeEndS` uses the flat sample nearest to it.
  - The sheep turns to face the player there. In the WolfHunt blackout the sheep is swapped for the wolf, and the wolf walks out of the dark (WolfHunt's own keys −2809 → −2126).
  - Turn anims (`bUseTurnAnims`): Turn_L/R_IP (90°, rate ×1–1.3 for small turns) and Turn180_L/R_IP (≥ `Turn180Threshold` 120). Used in waits, in the resume turn-back, and in the final hold.
    - Clips 8–11 in PlayClip. Yaw follows the montage u inside [`TurnYawU0`, `TurnYawU1`] with ease `TurnEase`. Assumed +yaw = right turn.
  - Door align (`bDoorAlign`): on trigger, the player is moved to `DoorStandPoint` (181380, 3360) over `DoorAlignTime` 0.9 s with smootherstep, and yaw turns to face the sheep over `DoorLookTime` 1.1 s (pitch not driven). The sheep wakes after `DoorWakeDelay` 0.45 s.
  - Intro sway (`bIntroCamShake`): the pawn's `SetCameraShake` = current base + `IntroShakeExtra` 0.45 while locked or aligning, faded in/out over 0.6 / 1.5 s, then restored to the base before the chase.
- **PIE run6 (DebugMode 3) before the crash:** compile 0/0.
  - DOOR: (181300, 3444) → (181380, 3360) in 1.14 s; camYaw 19.7 vs want 22.1.
  - SHAKE: base 0.5 → back to 0.5 at t 6.6.
  - HUNTREF endS 7275, hold at y −2045.6 (4.4 from the target), flat.
  - 11 turns, all with turn anims; final heading exact; 165–180° turns used Turn180.
  - Hunt → chase → killcam still works.
- **Turn tuning** (from the `TS` hoof logs): `TurnYawU0` 0.04 / `TurnYawU1` 0.875 / `TurnEase` 0.2 (0 = linear yaw, 1 = smoothstep).
  - The idle blend-out is started separately from the end of the yaw (`bTurnBlendOut`).
- **`HoldNoWaitDist`** 700: no wait stop within 700 of the hold point, so the sheep runs straight to the hold.
- **Hold light `L_HoldKey`** (new SpotLightComponent in the BP; Lights category):
  - Why: at the hold the only light was L_Flicker + L_DeepDark (EstimateLux 0.036, below the 0.05 "dark" threshold).
  - `SetupHoldLight` (called from Init) places it at `HuntHoldPoint + HoldLightOffset` (0, 245, 420) = (183500, −1805, 1150), aimed at the hold point + 50 z.
  - Settings: Candelas, `HoldLightIntensity` 14, `HoldLightRadius` 900, cone 34/10, source radius 15, shadows on, `ColdLightColor`. All of it is set at runtime, so the instance's component values don't matter.
  - On only while the hunt hand-off is active; `HuntStart` sets it to 0 on the WolfHunt blackout frame.
  - EstimateLux at the hold 0.036 → 0.644 (about 37% of the sofa key at the start).
- **PIE run8 (DebugMode 3, final):** compile 0/0, no Blueprint runtime errors.
  - DOOR: done at (181380, 3360) in 1.13 s. camYaw 12–20° vs want 22° when the align ends; the handheld camera lag catches up afterwards.
  - SHAKE: 0.5 → 0.95 → back to 0.5 at t 6.6 (before the chase).
  - Waits at S 1001 / 2399 / 4261 / 5674, all flatOK. Every face/resume turn used a turn anim (Turn180 for 140–180°, Turn_L for 20°).
  - ARRIVE at S 7275 (y −2045.6), then Turn180_R 169°. Faces the player (≤ 9.6° off) under L_HoldKey until HUNT start at t 51.1.
  - Then HUNT done → wolf kept at −2126 → StartChase → catch → killcam.
  - Planted-hoof slide in turns: 3.54 → 1.72 uu/frame (summed 1010 → 381); max planted step 7 uu in a low-fps frame.
- **Saved:** only `BP_SheepWolfBeat` (18:56).
  - The SWB actor package wasn't saved. Its L_HoldKey component was set to match the template, field by field, and new vars are at CDO values.
  - Logs: `HOLDLIGHT`, `TURN start/end`, `TS` (per-frame hoof world positions), `DOOR`, `SHAKE`, `HOLD … lux`.
- **v4 caveats:**
  - Assumed turn clips: Turn_L/R = 90°, Turn180 = 180°, +yaw = right turn. The hoof data agree (slide is lowest with this mapping).
  - The door assist turns yaw only; pitch is left to the player.
  - Not tested with a real keyboard/mouse (DebugMode drives input).
  - If the hold looks too bright or too dim, tune `HoldLightIntensity` / `HoldLightOffset` on the instance.

### v5: scripted waits at two marked points (2026-12-15) — done, BP saved 18:55

- **Backup** before v5: `Saved/Backup/SheepWolfBeat_v5_20261215_183118/` (BP, actor package, CLAUDE.md, dsl/).
- **DSL source:** `Saved/SWB_work/swb_v5_add.txt` (macro form, read after v2 + v3_add + v4_add; later definitions win).
- **The request:** the sheep waits only at the user's two marks.
  - Wait 1 at `GB_TRG_ChaseEnd`; it runs on when the player reaches that trigger.
  - Wait 2 at `SWB_TP_DetourB`; when the player reaches `GBT_TP_SheepRun_03`, it runs DetourB → `SWB_TP_Vanish`.
- **How it works** (`bScriptedWaits`, Tuning, default true):
  - The lead-distance waits (`MaxLeadDistance` / `ResumeDistance` / FindFlatStop) are off; `ScriptedSeek` replaces them.
  - Wait i stops at the flat path sample nearest wait point i, plus `WaitAheadDist[i]`. The flat search covers ±16 samples.
  - The sheep faces the player there with the v4 turn anims.
  - **Release:** if `WaitReleaseRadius[i]` is 0, the player must be inside the release box + (20, 20, 90). Otherwise the player must be within that 2D radius and within 300 in Z.
  - The release also fires if the player has passed the release point on the path while within `WaitPassGate` 800.
  - On release the sheep turns back to the path at `ReleaseTurnRate` 1.35× (Turn180 clip), then runs.
  - If the player reaches the release point before the sheep arrives, that wait is skipped (`SWAIT skip`).
  - **Hunt hold** (v4 `TickHold` at `HuntHoldPoint`) is off in this mode. `EndS` = path end (Vanish), then TickEnd hides the sheep (`VANISH`, state 16 = idle, waiting for HuntStart).
    - WolfHunt / chase / killcam are unchanged.
    - L_HoldKey still lights the corridor near DetourB→hold; tune or zero `HoldLightIntensity` if unwanted.
- **Point data — two layers:**
  1. CDO fallback vectors (saved in the BP, always used when the instance has no ref):
     - `WaitPointLocs` [(183500,1900,560) ChaseEnd, (183830,−720,800) DetourB]
     - `WaitReleaseLocs` [(183500,1900,560) ChaseEnd, (183500,760,1000) GBT_TP_SheepRun_03]
     - `WaitReleaseExtents` [(128,128,128), (0,0,0)]
  2. Instance actor refs `WaitPoints` / `WaitReleasePoints` (Refs). When set and valid, they override per index (actor location, actor bounds).
     - **The instance arrays are set in the editor but the SWB actor package could not be saved over MCP ("Asset does not exist")**, so they live only until the user saves the level.
     - Either way the run is identical (run11 used only the fallback, run12 the refs; same stopS/releaseS).
  - If a mark is moved in the level, update `WaitPointLocs` / `WaitReleaseLocs` on the BP (or set the refs and save the level).
- **Other tunables:** `WaitAheadDist` [200, 0] (wait 1 stands 200 past the ChaseEnd centre, so the player entering the box doesn't walk into the sheep), `WaitReleaseRadius` [0, 250], `WaitPassGate` 800, `ReleaseTurnRate` 1.35. Debug: `DbgFollowScale` (DebugMode follow input scale, 1.0).
- **Computed** (logged at Init): stopS 3200 (y 1886, floor 450) and 5850 (DetourB, floor 730); releaseS 3175 / 4325.
- **New graphs:** ComputeScriptedWaits, TickScriptedWaits, ScriptedSeek, OnWaitResume, ResolveWaitPoint, ResolveWaitRel. Rewritten: TickRun, TickEnd, ComputeEndS, Init, StartTurnAnim, DebugDrive.
- **Logs:** `SWAIT i` / `SWREL i` (Init), `WAITSEEK scripted`, `WAIT`, `SWREL hit` (inside/near/passed), `SWAIT resume`, `SWAIT skip|passed`.
- **PIE run10/11** (DebugMode 3, DbgFollowScale 0.55 on the PIE actor):
  - Compile 0/0. Exactly 2 waits, both flatOK.
  - Wait 1 at S 3198 → `SWREL hit` inside the ChaseEnd box (player y 2035–2048) → Turn180 → resume (sheep 98–129 from the player).
  - Wait 2 at S 5848 (DetourB) → `SWREL hit` near SheepRun_03 (player y 1007) → resume.
  - ARRIVE at Vanish (y −3349.5) → VANISH lux 0.001, not visible → HUNT start → done → StartChase → killcam.
  - Turn slide 0.95 uu/frame (max planted step 2.2). No BP runtime errors.
  - RTHIT 3 is the same as v4: the box sweep touches CutSceneWolfComing's `Plane` (the sequence trigger), not a wall.
- **v5 caveats:**
  - Not tested with a real keyboard/mouse.
  - With DbgFollowScale 1 (fast follow) the player can reach SheepRun_03 while the sheep is still braking for wait 2, so the wait is skipped (run9). This is the intended "player already there" rule.
  - The wolf-reveal path (state 9) is not used in hunt mode; state 16 waits for WolfHunt.

### v6: AAA wolf reveal from darkness + wait-1 release at GB_TP_SheepRun_03 (2026-12-15, evening) — done, WolfHunt saved 19:23, BP 19:25

- **Backup** before v6: `Saved/Backup/SheepWolfBeat_v6_20261215_191329/`.
  - Contains BP, **WolfHunt.uasset**, CLAUDE.md, and dsl/.
  - `WolfHunt_original_keys.json` holds every WolfHunt key and range changed below.
- **DSL source:** `Saved/SWB_work/swb_v6_add.txt` (read after v2..v5).
- **Wait-1 release (user request):**
  - The sheep still waits at GB_TRG_ChaseEnd (+200 ahead).
  - It is released when the player is within 250 (2D) of **GB_TP_SheepRun_03** (183500, 3400, 500; TargetPoint `…1149807506`), or has passed it on the path within 800. releaseS = 1725.
  - If the player reaches GB_03 before the sheep stops, the wait is skipped.
  - Wait 2 is unchanged (DetourB, released at GBT_TP_SheepRun_03).
  - CDO: `WaitReleaseLocs[0]` = (183500, 3400, 500), `WaitReleaseExtents[0]` = 0, `WaitReleaseRadius` = [250, 250].
- **Refs vs CDO locations (new):**
  - An instance actor ref in `WaitPoints` / `WaitReleasePoints` is used only if it is within `WaitRefTolerance` (400, 2D) of the CDO location for that index. Otherwise the CDO point is used and `SWAIT|SWREL ref mismatch` is logged.
  - Why: the SWB actor package was saved at 19:02 (by the user) with v5 refs (release 0 = ChaseEnd), and MCP still can't save it.
  - **The CDO vectors are the source of truth;** move them if a mark moves.
- **Wolf reveal: the WolfHunt sequence was edited** (`/Game/Fab/Spider_V3/WolfHunt`, 60 fps, playback 381–859):
  - **Light intensity tracks** (linear keys, cd). All sections are now **KeepState**, so the lights stay as left after the cutscene and don't pop back to 1000.

    | Light | Position | Keys (frame:cd) |
    |---|---|---|
    | SpotLight6 (far) | y −2510 | 381:1000, 392:1000, 394:120, 397:850, 401:60, 404:700, 409:0 |
    | SpotLight5 (mid, wolf end) | y −2068 | 381:1000, 412:1000, 414:150, 418:900, 423:0, 427:500, 431:0; then return 610:0, 612:90, 615:0, 628:0, 630:160, 634:40, 640:220, 646:120, 660:300 |
    | SpotLight (near camera) | y −1395 | 381:1000, 436:1000, 438:200, 441:950, 446:80, 452:650, 455:0 |

    - Original: all three 381:0 → 390:1000 (a 0.15 s blink), project-default completion.
  - **BP_WolfChaser2 Location.Y:** 381:−2809 (linear), 530:−2809, 732:−2126 (auto). Original: 381:−2809 → 583:−2126.
  - **Walk section** (walk_A1 ×0.6): 381–588 → **530–737**, ease-in 20 frames (8000 ticks).
  - **Howl section** (idle_B_howling ×0.5): 538–859 → **687–859** (its weight fade at 838–858 is unchanged).
  - **Player VO** `P_Fuck_Cue` audio section: 416–793 → **515–892**, after the growl.
  - Not touched: the camera, the player body, other audio, the playback range.
- **BP side** (`bDarkReveal`, Wolf category, default true; false = old behaviour, instant unhide at HuntStart):
  - `RevealSetup` (at HuntStart):
    - Finds the three SpotLights within 300 of `RevealLightLocs` [near, mid, far] → `RevealLights`.
    - Places `L_WolfRim` at `HuntRimLoc` (183560, −2600, 1300), aimed at `HuntRimAim` (183503, −2126, 880): Candelas, radius 1100, cone 28/8, cold colour.
    - Attaches `WolfEyeL/R` (glow 0, hidden) to the chaser's CharacterMesh0 bones `Head_Eyeball_L/R`. The mesh is eurasian_wolf ×4, the same skeleton as the BP eyes.
  - `RevealTick` (every frame in state 15):
    - Until dark, L_HoldKey / L_Flicker / L_DeepDark and the DimLights within `HuntDarkRadius` 1400 of the aim follow the near light (k = I/1000).
    - **The wolf is unhidden only when all three lights < `RevealDarkBelow` (1 cd) and `LuxAtWolf` < `RevealLuxMax` (0.05).** Fallback: `RevealFallbackTime` 3.5 s.
    - The eyes fade in after `WolfEyeDelay` 0.35 s over `WolfEyeFadeTime` 1.1 s (smoothstep × `WolfEyeGlow` 40). Growl (`GrowlSound`, `GrowlVolume`) after `WolfGrowlDelay` 0.9 s.
    - Rim = `HuntRimIntensity` 60 × (mid light / `RevealReturnRef` 300). It fades out over `HuntRimFadeOut` 1.2 s after HuntDone. The eyes stay on during the chase.
  - `LuxAtWolf` / `LuxAdd`: the same estimate as EstimateLux (no cone), at the wolf + 60 z. Includes BP lights, DimLights and RevealLights.
  - Logs: `REVEAL light/setup/dark/wolf shown/eyes on/growl`, `RVL` (every 0.1 s for 14 s: the three intensities, eyes, rim, luxAtWolf, wolf pos).
- **PIE run13** (DebugMode 3, DbgFollowScale 0.55 on the PIE actor):
  - Compile 0/0. Wait 1 released by GB_03 (player y 3389, sheep 1536 away) → resume; wait 2 OK.
  - HUNT start t0. Lights die: far 0.24–0.5 s, mid by 0.9 s, near by 1.26 s.
  - **REVEAL wolf shown at 1.26 s with lights 0 0 0 and luxAtWolf 0.0**, at (183503, −2809). It was hidden before that while the lights were on (lux 14.2 at t0).
  - Eyes 1.62–2.76 s, growl 2.16 s. The walk starts at about 2.5 s.
  - The mid light flickers from 4.16 s and settles at 300 by 4.7 s, while the wolf is at y −2474 → −2315 (lux 2.7 → 6.8). Rim 0 → 60. The wolf stops at −2126 at 5.86 s.
  - Done at 7.96 s → wolf kept at −2126 → StartChase → killcam. No BP errors.
  - The only warnings were `BP_WaterSim_V2_Local` divide-by-zero (not ours).
- **v6 caveats:**
  - The reveal was verified by logs and the lux estimate (cone ignored, GI and auto-exposure not modelled). Not checked by eye.
  - Exposure is bounded by PP_DarkZone (0.5–3.0).
  - Not tested with a real keyboard. The howl timing and the VO shift are by design, not measured.
  - Revert the sequence: copy `WolfHunt.uasset` back from the backup with the editor closed, or re-key from `WolfHunt_original_keys.json`.

### v7: wait-2 release moved to GBT_TP_SheepRun_04 (2026-12-15, night) — done, BP saved 19:44

- **Backup** before v7: `Saved/Backup/SheepWolfBeat_v7_20261215_193253/` (BP and CLAUDE.md).
- **DSL source:** `Saved/SWB_work/swb_v7_add.txt` (only `TickScriptedWaits`; read after v2..v6).
- **The request:** the sheep still waits at SWB_TP_DetourB, but it runs off only when the player reaches **GBT_TP_SheepRun_04** (183500, 450, 780; TargetPoint `…1429957650`, the floor below the 220 uu drop). Before this it was GBT_TP_SheepRun_03 (the upper platform).
- **Changes:**
  - CDO `WaitReleaseLocs[1]` = (183500, 450, 780). releaseS 4325 → 4625.
  - New `WaitReleaseMaxDz` (Tuning, 100): the player must be within this height of the release point for "near" and "passed" (it was a hardcoded 300, which let GBT_04 fire while the player still stood on the platform 260 above it).
  - `WaitRefTolerance` 400 → 150, because GBT_03 is only 310 from GBT_04. The stale saved ref (GBT_03) is now rejected with `SWREL ref mismatch idx=1`.
  - Instance `WaitReleasePoints` set to [GB_03, GBT_04] in the editor (unsaved; the CDO fallback gives the same result either way).
  - `SWREL hit` now logs `dz`.
- **PIE (DebugMode 3, DbgFollowScale 0.55):**
  - Compile 0/0. Stale-ref check: mismatch logged, GBT_04 used.
  - run14 (Dz 300): wait 2 released at player y 699, z 1040, still on the platform → too early, hence `WaitReleaseMaxDz`.
  - run16 (Dz 100): wait 1 released at GB_03 as before. Wait 2 released as the player dropped down to GBT_04 (y 619, z 879, dz 99), sheep 1298 away → Turn180 → run → ARRIVE → VANISH → HUNT → dark reveal (lights 0 0 0, lux 0) → StartChase → killcam. No BP errors.
- **v7 caveats:** not tested with a real keyboard. If the release should fire only once the player has landed, lower `WaitReleaseMaxDz` to about 60.

### v8: liminal set (ideas 1+2+3+4+5+6+8) + wolf size restore (2026-12-16) — done, BP saved 16:5x (WolfHunt/audio saved by the user 16:31)

- **Backup** before v8: `Saved/Backup/SheepWolfBeat_v8_20261216_152121/` (BP, WolfHunt.uasset, CLAUDE.md, dsl/).
  - `WolfHunt_v7_state.json` there holds every WolfHunt key, range and active flag changed below.
- **DSL source:** `Saved/SWB_work/swb_v8_add.txt` (read after v2..v7).
- **Sounds (synthesized, no music):** `Saved/SWB_work/liminal_synth.cs` → wavs in `Saved/SWB_work/audio_src/` → auto-imported to `/Game/LUCID/HouseGB/SheepWolfBeat/Audio/`:
  - `S_SWB_FluoHum` (4 s loop, bLooping, PlayWhenSilent), `S_SWB_RelayOff`, `S_SWB_LightOn`, `S_SWB_Hoof_01..04`, `S_SWB_BreathBehind`, `S_SWB_Claws` (unused).
  - Attenuation: `ATT_SWB_Hum` (inner 120, falloff 1300, linear) and `ATT_SWB_Room` (inner 150, falloff 3000, natural) — duplicates of HorrorEngine ATT_General.
  - Swap any of them via the `SheepWolf|Liminal` variables (`LimHumSound`, `LimRelaySound`, `LimLightOnSound`, `LimHoofSounds`, `LimBreathSound`).
- **WolfHunt re-key** (frames, 60 fps, t = (f−381)/60):
  - Lights (constant keys, KeepState): C/SpotLight6 381:1000 → 417:0, 759:300 762:30 764:300, 837:0. B/SpotLight5 381:1000 → 453:0, 891:220 894:25 896:220, 951:0, 993:300 996:40 998:300 (stays). A/SpotLight 381:1000 → 489:0.
  - Wolf Location.Y (constant): 381:−2809, 861:−2400, 969:−2126 — it only moves while all lights are 0.
  - Walk section deactivated (bIsActive false; wolf idles via ABP). Howl 1053–1225 (weight keys 1204:1 → 1224:0). VO P_Fuck_Cue 789–1166. Playback 381–1225. Visibility section 0–1300.
  - **Muted for silence (bIsActive false, reversible):** master audio `_5` (Slow_Cinematic_Horror_Build_Up), `_1` (Spider_Scene_Cue), and SFX_Spider_Monster_03 binding section. Jacket foley kept. Re-enable with set_properties `bIsActive true` on those sections.
- **BP (bLiminal, default true):**
  1. Edge look: wait index 2 at (183500, −2750, 730) (`WaitPointLocs[2]`), min hold `WaitMinHold[2]` 2.6 s; released by player within 1650 (dz ≤ 100) or by HuntStart. Then walks at `LimExitSpeed` 90 (walk clip).
     - Hooves every stride (48 walk / 85 run) from wait 2 on. While walking out, the sheep is hidden when EstimateLux < VanishLuxThreshold **and** > `LimSwallowDist` 450 from every RevealLight (EstimateLux ignores the dummy spotlights), or at full dark after HuntStart; then `LimHoofGhostSteps` 3 ghost hooves continue along its heading and stop.
  2. Hum: 3 looping hums at RevealLightLocs from wait-2 release; cut (StopDelayed 0.06) at HuntStart.
  3. Relay clicks: RelayOff when a RevealLight drops > 50 → < 1, LightOn when it rises < 1 → > 50 (`LimClicks`, from RevealTick).
  4. Dead silence: eyes off (`bLimEyes` false), growl at `LimGrowlTime` 10.6 s after HuntStart.
  5. Wolf seen only still: logs `LIM wolf moved in dark` / `LIM MOVELIT` (must be 0).
  6. Behind lights: from `LimBehindStart` 2.9 s, DimLights outside `HuntDarkRadius` of the aim and within `LimBehindMaxDist` of the player drop to × `LimBehindMult` 0.35 with a relay click, spreading at `LimBehindSpeed` 2500 uu/s.
  8. Breath: `S_SWB_BreathBehind` at 3.0 s, 180 behind the camera, 40 below.
- **Wolf size restore:** the chaser was ×4 on 12-15 (eye z ≈ 1015) but ×1 on 12-16 (eye z ≈ 803). The placed BP_WolfChaser2 has no scale override any more (lost around the 12-15 20:00 merge that replaced BP_WolfChaser with the teammate's version).
  - Fix without touching others' assets: `ApplyChaserScale` sets the chaser CharacterMesh0 RelativeScale3D to `ChaserMeshScale` (Wolf category, 4; 0 = leave as is) once refs bind. Log `WOLFSCALE`.
- **Logs:** `LIM hum start/stop`, `LIM click on/off i=`, `LIM swallowed`, `LIM sheep hidden`, `LIM hoof ghost`, `LIM behind off`, `LIM breath`, `LIM wolf moved in dark`, `LIM MOVELIT`, `LIM WSZ` (chaser mesh bounds every 0.25 s from HuntStart), `WOLFSCALE`.
- **PIE (DebugMode 3, DbgFollowScale 0.55):** compile 0/0, no SWB warnings/errors.
  - Waits 0/1 as v7; wait 2 held 12.1 s, walked out, swallowed at lux 0.016 / lampDist 450 (y −2884), 3 ghost hooves.
  - HuntStart: hum stop; clicks off far 0.63 s, mid 1.22 s, near 1.82 s → wolf shown in full dark (lux 0); breath 3.0 s; behind lights 3.2–4.9 s.
  - Light-on beats at 6.3 (wolf −2809), 8.5 (−2400), 10.2 (−2126); wolf moved only in the dark (2 moves, 0 MOVELIT). Growl 10.6. Done 14.07 s → StartChase → killcam → LoadLastSave.
  - WOLFSCALE 1 → 4; eye z 1013.7 (same as 12-15). Mesh bounds ext ≈ (263, 441, 404).
- **v8 caveats:** sounds are synthetic and not checked by ear; visuals not checked by eye. Not tested with a real keyboard. The instance overrides of `ChaserMeshScale` etc. need a level save by the user to persist (CDO values already work).

### v9: giant-wolf gait fix, head-straight idle, ridge stalk → chase → cliff jump → wolf vanish (2026-12-16/17) — BP saved

- **Backup** before v9: `Saved/Backup/SheepWolfBeat_v9_20261216_181410/` (BP, CLAUDE.md, dsl/).
- **DSL source:** `Saved/SWB_work/swb_v9_add.txt` (read after v2..v8). Clip measurements: `Saved/SWB_work/v9_measurements.md` (raw `probe_wg*.txt`).
- **Crash history:** the editor died twice (12-16 OOM inside `write_graph_dsl` of DebugDrive; 12-17 GPU "D3D Device Removed", VRAM 6.8/7.1 GB with an anim editor tab open). The BP was rebuilt from autosave + source; DebugDrive is no longer rewritten (new `DebugRidge` / `GaitProbe` gated from TickBeat).
- **Why the wolf looked like it sprinted:** BS_WolfChaser_Locomotion (teammate's) is tuned for a ×1 wolf (gallop at 280); the chaser mesh is ×4.
  - Measured planted-paw speed at rate 1 (×1 → ×4): walk_A1 65 → 260, trot_A1 125 → 500, canter_A1 368 → 1470, gallop_A2 592 → 2370.
  - So at player run speed (500) the giant wolf trots at rate 1.
- **Head turned in idle:** every idle clip holds the head sideways (idle_A1 27°, idle_B1 17° the other way, others swing). Walk/trot/canter/gallop are straight (±5°).
  - `WolfHeadFix` (every frame after HuntStart, `bWolfHeadFix`): measures head yaw from the `Head_Eyeball_L/R` bones vs the mesh, and while the wolf is standing (hunt, or speed < 40) turns the chaser **mesh component's** RelativeRotation yaw by −headYaw (smoothed `WolfHeadFixSpeed` 2/s, max `WolfHeadFixMax` 35°), so the face points along the actor's facing. Moving → offset returns to 0. Runtime only; no asset edited.
  - Idle clip is now `idle_B1` (smaller twist; matches idle_B_howling and walk_B_end).
- **Ridge chase (`bRidgeChase`, replaces BP_ChaserBase.StartChase after WolfHunt):** the wolf is driven by SWB (CMC DisableMovement, `SetActorLocationAndRotation` along the trail of positions the player actually ran; no NavMesh needed; ground traced with GroundAt, pitch from front/back probes).
  - Gait: `RdGait` picks walk/trot/canter/gallop from speed (thresholds = √(refA·refB)·scale, ±8% hysteresis) with rate = speed/(ref·scale) clamped `WolfRateMin` 0.45…`WolfRateMax` 1.6. Refs `WolfRefWalk/Trot/Canter/Gallop` 65/125/368/592 (×1 values; scale from `ChaserMeshScale`).
  - Phase 1 **stalk:** keeps `StalkGap` 1100 behind (walk/trot only, max 650); if the player stands still > `StalkCreepDelay` 4 s it creeps in at 260 and can catch.
  - After the player has covered `RidgeChaseStartTrail` 3000: phase 2 brakes, then **roar** (idle_B_howling ×`RoarRate` + growl) for `RoarTime`, then phase 3 **chase**: rubber-band to `ChaseGap` 800 (min 350, max 1250, trot floor), a surge to 560 every ~5–7 s, teammate's ChaseFXStart/UpdateChaseFX/Stop (chase music/breath). Catch at `WolfCatchDist` 520 → `BPChaserBase.Caught` → their killcam → checkpoint.
  - **Cliff jump** uses the team's CloudRidge marks (positions copied into CDO vectors): entering `CL_TRG_JumpCutscene` box (`RidgeJumpTrigLoc/Ext`) → player movement off, run-up to `CL_TP_JumpTakeoff`, arc (apex 230, 0.95 s) to `CL_TP_JumpLand`, land dip, walk to `CL_TP_PlayerAfterJump`, look back. The wolf skids (gallop_A_end) to `CL_TP_WolfHowl` at the edge, howls (Wolf_Howling_Cue), view blends to `CL_CAM_WolfHowl`; then a black blink (0.15 s out, 0.35 hold) — the wolf is hidden/collision off — view returns, fade in, player free.
- **Debug:** `bDbgGaitProbe` (teleport + play `DbgProbeAnims` clip by clip, logs `WG` bone offsets), `bDbgRidge` (after HuntDone drive the player along `DbgRidgeRoute` at `DbgRidgeRunSpeed` 500 — the pawn's plain walk is 200). Logs: `RDSTART`, `RDPHASE brake/roar/chase`, `RD` (0.25 s), `RDANIM`, `RDCATCH`, `RDJ start/takeoff/land/lookback/blink out/done`, `RDW skid/at edge`, `RDGONE`, `HEADFIX`.
- **PIE (DebugMode 3 + bDbgRidge, run at 500):** compile 0/0, no SWB runtime errors.
  - HEADFIX: hunt idle raw −27.5° → mesh offset +27.5°, face-to-player error 1–2° (was 27°). Stalk idle_B1 → offset −14…−16°.
  - Stalk gap 591–1101 (walk/trot); chase gap 607–1701, mostly trot at rate 0.45–1.4, canter on surges; no catch at 500.
  - Jump at t 34.7 s of the ridge; wolf at edge 1.7 from the mark; RDGONE; player freed at CL_TP_PlayerAfterJump.
  - Walking player (200) was caught ~4 s into the chase (intended: the player must run).
- **v9 caveats:** not checked by eye or ear; not tested with a real keyboard. Sounds are reused (howl, growl, jump/land voice). Only `CL_TRG_JumpCutscene` is used from the team's triggers; their other CL_ triggers have no logic. SWB/chaser are spatially loaded — they stayed loaded across the ridge in PIE. The trot→canter band 800–926 plays trot slightly fast.
- **v9b (2026-12-17, evening): smooth chase, head fix off.**
  - The user fixed `idle_A1` in the animation itself (head now −3°). `bWolfHeadFix` = false (code kept), `AnimWolfIdle` = idle_A1 again. idle_B1 / the howl clips still hold the head turned (−17° / rest pose).
  - **Why it stuttered and slid:** the wolf's position was snapped onto the player's 40 uu trail polyline every frame while the body yaw turned separately (rate-limited), so it crabbed sideways at corners; speed chased a jittery player-speed estimate (gain 1.5), and gaits flipped back and forth.
  - `RdMoveWolf` is now a steering model: a carrot advances along the trail at the wolf's speed (`RdWS` / `RdRefPos`); the wolf turns toward the trail point `WolfLookAhead` 450 ahead (proportional `WolfTurnGain` 5, capped by `WolfTurnRate` and lateral accel `WolfMaxLatAccel` 1800) and **moves along its own heading**, with a small pull to the carrot (`WolfTrackGain` 1.5). Target speed is low-passed (`WolfSpeedSmooth` 1.5/s; skipped in the jump phase); player-speed estimate `WolfPSpdSmooth` 2/s; `ChaseGain` 0.9.
  - Gait: minimum `WolfGaitMinTime` 0.8 s per gait (except to/from idle); play rate eased with `WolfRateSmooth` 5 (set directly on a new clip). `WolfRefTrot` 135 (front paws 493, hind 586 in place → compromise).
  - Edge: the last stretch goes straight at `CL_TP_WolfHowl` with braking from the real distance (it used to orbit and overshoot); the jump sequence no longer waits forever for the wolf (falls back after lookback + stare + 4 s).
  - Catch now also needs the trail gap < `WolfCatchDist` + 150 (switchbacks made the straight-line distance < 520 while the wolf was 580 behind on the path). `ChaseSurgeGap` 650.
  - **PIE (DebugMode 3 + bDbgRidge, player 500):** compile 0/0, no SWB errors. Crab angle (move dir vs body) p50 0.5°, p95 9° (was up to ~60° at corners). Speed spikes > 1500 uu/s²: 1 (the final stop at 195 uu/s at the edge, during the skid clip). Yaw rate p95 50°/s. Chase gap 698–2297, no catch at 500. Flat-ground planted front paw drift p50 75 uu/s at ~500 (≈15%). Edge stop 6 uu from the mark; RDGONE; player freed.

### v10: relentless chase — no stalk, walking or standing gets caught (2026-12-18) — done, BP saved

- **Request:** the wolf walked after the player, stopped when the player stopped, and early on a walking player could escape. It is a chase scene: the player must sprint for their life.
- **Cause (from the user's real play log 12-18):** phase 1 "stalk" lasted until the player had covered 3000 uu (~15 s at a walk). It held 1100 back, matched the player's speed (so it stopped when they stopped) and only crept in after 4 s idle. Then brake + roar stood still ~2 s. In chase the rubber band held 800 behind at any player speed.
- **Backup** before v10: `Saved/Backup/SheepWolfBeat_v10_20261218_105015/` (BP, CLAUDE.md, `dsl/` = RidgeStart, RidgeTick, RdChase, RdGait before v10).
- **DSL source:** `Saved/SWB_work/swb_v10_add.txt` (read after v2..v9; the expander now skips `;` comment lines). Rewritten graphs: RidgeStart, RdChase, RdGait, RidgeTick.
- **How it works (`bRelentless`, Ridge category, default true; false = v9 stalk → roar → chase):**
  - RidgeStart goes straight to phase 3 (WolfHunt already ends on the howl). The wolf stands for `ChaseStartDelay` 1.2 s (idle), then launches (`RDLAUNCH`, ChaseFXStart).
  - Target gap `RdGapT` shrinks from `ChaseGapStart` 750 to `ChaseGapEnd` 650 over `ChaseGapShrinkTime` 20 s. Surges pull it in by `ChaseSurgeDrop` 120 (not below `ChaseSurgeGapMin` 620).
  - Speed target = player speed + ChaseGain·(gapE − target), clamped `ChaseMinSpeed` 350…`ChaseMaxSpeed` 1250. **gapE = min(trail gap, straight 2D distance)**, so on switchbacks the wolf doesn't close inside the catch radius while still "far" on the trail (in the first v10 run a sprinter was caught at trail gap 701 / straight 516).
  - **Lunge:** after `ChaseLungeGrace` 2 s, if the player's smoothed speed < `ChaseLungePv` 300 (walking/standing) and gapE < `ChaseLungeGap` 1000, the speed target is at least `ChaseLungeSpeed` 650 (`RDLUNGE`).
  - Catch also fires when the player is **in front of the wolf** (dot(wolf heading, to player) > `WolfCatchFrontDot` 0.5) within WolfCatchDist 520 and |dz| < 350, even if the trail gap is longer (a player running back past the wolf).
  - RdGait: idle only before launch; after launch the chase gait floor (`ChaseMinGait` trot) holds.
- **Player numbers (pawn CDO, read only):** Run Speed 500, Walk Speed 250, Stamina 500, Stamina_DrainRate 0.1, RechargeRate 1, RechargeDelay 3. The real sprint in the user's log was ~427 uu/s, walk 200.
- **PIE (DebugMode 3 + bDbgRidge):** compile 0/0, no Accessed None / runtime errors.
  - Standing still: launch 1.2 s → caught at 1.69 s.
  - Walking (200): lunge → caught at 3.3 s (2.1 s after launch).
  - Sprinting (debug drive, measured 450–780 uu/s on the ridge): never caught; straight gap ~600–870 (avg 690), trot rate 1.0–1.5; reached `CL_TRG_JumpCutscene` at 29.2 s → jump → RDGONE → player freed.
- **Logs:** `RDSTART relentless=`, `RDLAUNCH`, `RDLUNGE`, `RDSURGE`; `RD` now has `gapE`, `gapT`, `d2`, `front`.
- **v10 caveats:**
  - Not tested with a real keyboard. The debug drive ran faster than the user's real 427 sprint; the controller follows the player's speed, so a 427 sprinter should hold the same gap, but this is not measured.
  - The rubber band means a sprinter never gains distance; any slowdown below ~300 for > ~1–2 s is a catch. Stamina was not measured in play. If it runs out before the jump (~30 s of sprint), raise `ChaseGapEnd` or lower `ChaseLungeSpeed`.
  - At 700–800 uu/s the wolf is still in trot at rate ~1.5 (the trot→canter switch is at ~960). It may look busy; lower `WolfRateMax` or move the canter switch if so.
  - Reaction window after WolfHunt: the wolf starts 591 away (catch 520), so a player who doesn't move within ~1.5 s is caught. Raise `ChaseStartDelay` to be kinder.
  - Instance values were set with set_properties but the actor package isn't saved; the CDO holds the same values.


## CloudRidge sheep CL_Sheep_00..06: faster than the player + cliff jump with jump anim (2026-12-17) — done, BP saved

Method: Blueprint only, over MCP. Asset `/Game/LUCID/CloudRidge/BP_CL_Sheep` (the team's BP; the 7 placed instances in outliner `CloudRidge/Sheep` were not moved or duplicated, no mesh/anim asset edited).

- **Backup** before this change: `Saved/Backup/CL_Sheep_Jump_20261217_225146/` (BP uasset as on disk 22:48 — git already showed it modified —, CLAUDE.md, `dsl_EventGraph.txt` / `dsl_UserConstructionScript.txt` = the original graphs, `clsheep_paths.json`).
  - Revert: close the editor and copy the uasset back, or paste `dsl_EventGraph.txt` back with `write_graph_dsl` (the original logic was only an EventTick).
- **DSL source:** `Saved/SWB_work/clsheep_v1.txt` (macro form; `$Var`, `set!`, `call`, `log`). Id cache `varmap_cls.json`. Tail data `clsheep_taildata.json`, obstacle samples `clsheep_obs.json`.
- **Original behaviour (kept):** state 0 waits for player x > `ScareX` (186500) → Delay → StartleAnim → run along the instance's own `Path` spline with weave (`Weave`, `Phase`) → idle. Reset when the player goes back below ScareX−1500. Per-instance MaxSpeed/Delay/Phase still used.
- **Speed:** target = player top speed (CMC MaxWalkSpeed, min `PlayerSpeedFallback` 500) × `SpeedMul` 1.12 × clamp(MaxSpeed/860, 1±`SpeedVar` 0.05) → 532–588 at player 500 (1.06–1.18×). `RunAccel` 1100, `StopDecel` 700 (brakes to the stop point).
- **Path tail (runtime, CDO arrays):** the team's splines ended on the plateau before the cliff. `BuildTail` matches the spline end to `TailEndRef[i]` (≤250), removes `TailCut[i]` end points and appends `TailPts[TailOfs[i]..TailOfs[i+1])` (world, traced ground z) — lanes across the gap and stop points:
  - s0 (198950,−2245), s2 (198960,−2080), s3 (199000,−1470), s5 (199000,−2445) stop beside the landing; s1 (200150,−1620), s4 (200150,−2120), s6 (200350,−1850) run on through the rock corridor toward the door.
  - Lanes y: s0 −2180, s1 −1730, s2 −2060, s3 −1280 (north of SM_CL_Sign), s4 −1950, s5 −2300, s6 −1840.
- **Jump:** `SM_CL_GapFence` (x 197634–197646, 105 tall, whole width) stands at the edge, so the sheep leap fence + gap in one jump, like the player's cutscene jump (apex 230, 0.95 s).
  - Takeoff/landing = first path crossing of `JumpTakeoffX` 197400 / `JumpLandX` 198480 (searched in BuildTail). Air time `JumpAirTime` 1.2 s → ~905–925 uu/s; speed bursts to that over `JumpRunup` 500 before takeoff.
  - Arc: z = path z + 4·`JumpApex`(200)·u(1−u); pitch = atan of the arc slope × `JumpPitchScale` 0.35. `bAir` is re-tested after the step, so a low-fps frame never poses past the landing.
  - **Anim:** `AnimJump` = Anim_Sheep_Jump_Run_IP, scrubbed by distance (montage rate 0, `MontageSetPosition`): run-in part until takeoff at clip `JumpClipTakeoff` 0.47 s, air part stretched over the air time up to `JumpClipLand` 1.24 s, then landing part at run speed until `JumpClipRunAt` 1.8 s → back to run. Clip times measured from hoof bones (probe: front hooves leave ~0.32–0.47, touch down ~1.18–1.24).
- **Run/walk/idle anims:** montage crossfades (`PlaySlotAnimationasDynamicMontage` on DefaultSlot, single-node instance). Run_F_IP rate = speed/`RunAnimRef` 295 (stance speed measured −266…−300 uu/s at rate 1), clamp 0.5–2.4; Walk_F_IP below `WalkRunSwitch` 150 (ref 53); `AnimEndIdle` Idle_2 at the stop. The old rate (speed/650) made the feet slide.
- **Separation (`bSeparate`, no sheep runs through another):** CL_Sheep_04 and 06 share a long stretch of path (x 190000–194700) and 04 is faster; before this it ran through 06 (2.7 uu apart).
  - Each sheep reads the others' SkeletalMeshComponent (position; mesh right vector = body forward) and their speed from movement since its last frame (a BP can't read its own vars on another instance in DSL).
  - Other ahead within `SepDist` 320 and lateral < `SepLat` 140 (`SepLatStill` 70 if it is standing): speed cap = its along-track speed + `SepGain` 2.5·(gap − `SepMin` 200). Crossing/head-on: only the sheep with the larger spawn key (x+0.001y) yields.
- **Ground:** line trace snap within `GroundSnapTol` 60 of the path z; box sweep `RtCheck` every 50 uu (`RtBoxHalf` 55,22,28, bottom 30 above the feet) logs `RTHIT`.
- **Logs** `[LUCID] CLS`: `TAIL` (match, jump distances, takeoff/land points), `ANIMINIT`, `ANIM`, `TAKEOFF`, `LAND` (air time, clip time), `STOP` (rtHits, sepF = frames capped by separation), `RTHIT`, `RESET`, `TRIG`; per frame `F` when `bLogFrames`.
- **Debug:** `bDbgProbe` (plays `DbgProbeClips` at `ProbeRate` and logs hoof bones, `P`), `bDbgDrive` (on one sheep: drives the player along `DbgRoute` at `DbgRunSpeed` 500, logs `DBG`). Both false on the CDO/instances; set them only on PIE actors.
- **PIE (player driven along the ridge at 500; 5 runs, the last two at ~5–10 fps):** compile 0/0 (warnings as errors), no Blueprint runtime errors.
  - All 7 `TAIL` matched (dEnd ≤ 0.52). Takeoff x 197401–197441, landing x 198482–198554 on ground (z 2530), air 1.19–1.27 s, apex z 2730 (fence top 2635).
  - `RTHIT` 0 for all 7 (≈220–290 sweeps each, fence included). All 7 reached their stop points.
  - Cruise speed / player: 1.15, 1.07, 1.17, 1.06, 1.12, 1.18, 1.06 (s0..s6). Run anim rate 1.8–2.0.
  - Closest two sheep: 142.6 uu centre-to-centre (04 following 06, ~26 uu nose-to-tail); sepF 04: 86–193 frames.
- **Caveats:**
  - Not checked by eye; not tested with a real keyboard (bDbgDrive drives input). The run anim at rate ~2 and the 0.3 s burst before takeoff (to ~910 uu/s, rate capped 2.4) may look busy.
  - The first ~0.3 s after the startle still snaps the yaw from the placed facing onto the path (RInterp 6 — same as the original).
  - Instance values were set on all 7 placed sheep with set_properties, but the actor packages can't be saved over MCP. The CDO holds the same values, so it works either way; save the level to keep the instance copies.
  - The tail data is tied to the current spline ends (`TailEndRef`); if someone edits a sheep's Path end by more than 250 uu, `TAIL nomatch` is logged and that sheep runs its original path without the jump.
  - Removed unused vars from the first draft: JumpMode, JumpStartLead, JumpStartTakeoffFrac, JumpLandRate, JumpLandRunTime, AnimJumpStart/Air/Land, JumpRate, LandT, WPos, WFwd, SepCone, TailJF.

## SharkChase — pick up the fish → shark rams the glass twice → chase to the slide (2026-12-24) — saved (v2 below)

Method: Blueprint only, over MCP. No team BP, mesh, anim or placed actor was edited; the existing actors are changed only at runtime.

- **Assets** (all new, `/Game/LUCID/Aquarium/SharkChase/`):
  - `BP_SharkChase` (parent HorrorEngine `Use`).
  - `M_SC_BreakGlass` (cracks + hole).
  - `Audio/S_SC_{Riser1,Riser2,Boom,Crack,Shatter,WaterRush,Klaxon,Fish}`: synthesized, no music.
- **Placed actor:** `SharkChase` at (101815, 25843, 5727), outliner folder `Aquarium/SharkChase`. Saved in the level by the user on 12-24.
- **Found at runtime, not edited:**
  - The nearest BP_SharkChaser to `SharkHome`: hidden, collision off, driven by this BP.
  - `SM_Fish_Greybox`: adopted as `FishMesh`.
  - `SM_Shark_CatwalkGlass`: found with a trace, gets a dynamic `M_SC_BreakGlass`.
- **Backup:** `Saved/Backup/SharkChase_20261224_010246/` (CLAUDE.md + SaveGames). To revert, delete the `SharkChase` actor and the asset folder.
- **Source:**
  - Graphs: `Saved/SWB_work/shark_v1.txt` (macro form). Values and paths: `shark_bake.py` → `shark_cdo.json`.
  - Expander: `expand_local.py`, run with the engine's Python (`D:\UE_5.8\Engine\Binaries\ThirdParty\Python3\Win64\python.exe`). Id cache: `varmap_shark.json`.
  - Glass shader: `glass_hlsl.txt`. Sounds: `shark_synth.cs`.

### Sequence (cutscene time CT, seconds)

| CT | What happens |
|---|---|
| before | The fish has a soft pulsing light, and a dim shark swims past far behind the glass once (`bForeshadow`) |
| 0 | LMB or E while aiming at the fish: input locked, the hand lifts the fish and turns it |
| 1.4 | The shark appears far away; the camera notices it at 3.1 |
| 4.6 | BOOM 1: glass cracks, the player is pushed back and drops the fish |
| 5.6–8.3 | The shark swims out and turns; the cracks spread twice |
| 10.4 | BOOM 2: the glass shatters, shards, water rush, red alarm |
| 10.8–11.4 | The shark bites through the hole, then the camera turns to the escape route |
| 12.3 | Input is given back → chase |

- **Chase** (about 21 s at the real sprint, 427 uu/s): glass tunnel → cage walkway (the shark swims outside and rams the bars at route 5474 and 6704) → stairs → slide. At `EndS` 11000 the shark slams into the slide mouth and the scene ends.
- **Rubber band:** the shark's distance along its own path follows the player's route distance minus `GapS`/`GapV` (`ChaseGain` 1.6, speed `MinV` 380 … `MaxV` 1200).
- **Catch rule:** a player who keeps running is never caught. It needs player speed < `SlowPv` 300 for about 1.5–2 s (`SlowT` pulls the gap in). Then the team's killcam plays.
- **Retry:** `bRetryInPlace` true restarts at the start of the chase, not at the last save. False = the team's checkpoint load.

### Pick-up (works around HorrorEngine)

- HorrorEngine's `UpdateUseIcon` never sets `UseableValid` for this actor, although an identical trace hits `PickBox`. The cause was not found. So `AimCheck` (called from IdleTick) does its own test:
  - fish within `PickReach` 215, and the look ray passes within `PickRadius` 50 of the fish (minimum dot `PickCone` 0.5).
  - While aimed it shows HE's use icon (`SetUseableValid`), brightens the fish, and accepts `LeftMouseButton` or `E`.
  - It pauses HE's `UpdateUseIcon` timer while aimed and resumes it afterwards. Without that the icon blinked 10 times a second.
- `EventUse` → `OnPick` is kept as well; OnPick ignores a second call.

### Tunables (categories `SharkChase|…`, CDO = instance)

- Difficulty: `GapS`/`GapV`, `ChaseGain`, `MaxV`, `SlowPv`, `SlowMax` 3.5, `CatchGrace` 1.6, `RamQ`/`RamP`.
- Look: `FishIdle` 0.3, `FsLight` 7, `AlarmInt` 60, `BoomFlash` 50, `FaceLight` 90, `ExitLight` 60, `CamT`/`CamMode`/`CamOm`.
- Sound: `VolBoom` 1, `VolAlarm` 0.35, `VolRush` 0.6, `VolRiser` 0.7, `VolVo` 1, `VolFx` 0.8.
- Switches: `bAlarm`, `bForeshadow`, `bRetryInPlace`, `bPlayOnce`. Lock watchdog: `LockMax` 40 s.
- The cutscene keys, `EvT` and the baked shark path belong together: change them in `shark_bake.py`, not by hand.

### Debug (all off on CDO and instance)

- `DbgMode`: 1 = auto pick, then run the route at `DbgSpeed`; 2 = same with the pawn's real sprint, logs stamina; 3 = aims at the fish and waits for a real click, then runs; 5 = side view of the shark; 9 + `bDbgProbe` = world and path traces.
- `DbgStopS` = route distance where the test player stops (0 = stands still until caught, runs after the retry). `bDbgLookBack`, `DbgShotEvery`, `bLogFrames`.
- Log prefix `[LUCID] SHARK`; the log file is `Saved/Logs/LUCID.log`. Helpers: `Saved/SWB_work/runlog.ps1`, `sheet.ps1`.

### PIE results

- Compile 0/0 (warnings as errors); no Blueprint runtime errors in the final runs.
- **Real mouse click** (sent into the PIE window): picks the fish from straight on and from an angle right at the ledge. Icon resets while aimed: 57 before the fix, 0 after.
- **BOOM:** the jaw is within about 70 uu of the glass both times (x 101859–101890, glass 101821).
- **Real sprint:** 427 uu/s, stamina stayed 500 the whole way, escaped at 21.4 s, never caught.
- **Standing still:** caught about 2.5 s after control returns → killcam → retry → ran to the end. **Walking (230 uu/s):** caught after about 3 s → retry OK.
- **Path probe** (sphere 130 along both baked paths): the only hits are the glass at the hole, as intended.
- **Smoothness:** frame time p50 21 ms, p95 27 ms. Camera turn p95 71°/s; peak 243°/s for a moment at 11.7 s (the turn to the escape route).

### Caveats

- Not tested with a person on keyboard and mouse: the click was real, but the running was driven by the debug mode. Sounds are synthetic and not checked by ear.
- An existing `BP_ChaserStartTrigger` at (38718, 60283, 190), far from this scene, has this same BP_SharkChaser as its `TargetChaser`. If the player walks through it before the aquarium, it would start the team's chase on the hidden shark. Not tested, not changed.
- The user's own static shark `Shark_Swim_3` stands beside the cage and is visible during the chase, so two sharks can be seen at once.
- Seen in passing: BP_WhaleCutscene `VALIDATE` now reports 61 hits near (101445, 33560, 5856) on the intro path. The level geometry changed since 12-21; not touched here.

### v2: continuous dive, chase inside the cage, steady speed, full sound (2026-12-24, afternoon) — BP + audio saved

**v2 replaces the v1 sequence times, rubber band, catch rule and sound values above.** Pick-up, retry and the debug basics are unchanged.

- **Backup** before v2: `Saved/Backup/SharkChase_v2_20261224_123439/` (asset folder, CLAUDE.md, all source files).
- **Source:** `Saved/SWB_work/shark_v2.txt` (read after `shark_v1.txt`; later definitions win), `shark_bake.py` → `shark_cdo.json`, `shark_v2_extra.json` (sound refs and volumes), `shark_synth2.cs` (sounds).
- **Level:** the user saved the placed actor on 12-24 at 02:38 (`__ExternalActors__/LUCID/Level/LUCID/A/P2/YXFCJZ5PKGRFI97E0QQJ92.uasset`). It stores no variable overrides, so it takes the v2 values from the BP CDO, whether or not the level is saved again.

**What the user asked for, and what was done**

| Request | Cause | Fix |
|---|---|---|
| Mesh was lowered in BP_SharkChaser, parts poke through the glass | v1 assumed the old mesh offset; the bite clip also pushes the snout 40–100 past the glass | `MeshZ` is read from the mesh at runtime, so all shark positions are the mesh origin. `GlassGuard` measures the jaw bone every frame and holds the snout at `GlassX` + 3 until the glass breaks |
| Shark should come into SM_Shark_Cage | v1 path ran outside the cage | New path inside tunnel → cage → stairs, scale 1.05 → 0.95 in the cage (`ScaleTube` / `ScaleCage`) |
| Shark sometimes stopped following | v1 speed followed the player's speed down to 0 | Speed = `CruiseV` 430 + `CruiseGain` 0.35 × (gap − `CruiseGap` 1000), limited to 400–560 |
| Shark despawned and teleported at pick-up | v1 hid it and started a new path | It is always there: patrols behind the glass, dives below the sill, comes back up from the deep |
| Full sound | | 33 new synthesized sounds + 3 existing roar recordings |

**Sequence** (CT, seconds)

| CT | What happens |
|---|---|
| before | The shark circles outside the glass (`PatC`, `PatR`, `PatSpeed` 640) |
| 0–2.6 | Pick-up. The shark dives on from where it is, in the direction it was swimming (`DvP1` = position + 1.5 s × velocity, limited to `DiveMin`/`DiveMax`), and is out of sight by about 1.7 |
| 2.6–4.8 | Hidden below the sill; the offset to the baked path fades out over `DiveDec` 1.9 s |
| 5.6 | BOOM 1 |
| 11.4 | BOOM 2, glass breaks |
| 13.3 | Input back → chase |

- **Chase:** `ChaseGrace` 1.2 s start delay. Rams at route label 2960 / 5150 / 7250. At the slide the shark slams and thrashes, and is hidden only once the player is far away.
- **Catch:** jaw closer than `CatchJaw` 235, or gap < `CatchGap` 560.
- `MaxDtChase` 0.2: in the chase the time step may be larger than in the cutscene, so the shark does not fall behind at low fps.

**Sound** (`Audio/S_SC_*`, attenuation `ATT_SC_Shark`: inner 450, falloff 5200)

- Before: underwater ambience, distant groans, a whoosh when the shark passes.
- Cutscene: dive, two risers timed to the booms, glass stress and cracks, two different impacts, ear ringing, water blast, glass debris, heartbeat.
- Chase: low pulse bed, body rush, tail strokes, roars (synth + crocodile recordings), jaw snaps, metal scrape and clangs in the cage, final slam.
- Volumes: `VolBoom` 0.92, `VolRiser` 0.85, `VolFx` 0.8, `VolShark` 1, `VolAmb` 0.6, `VolGroan` 0.7, `VolHeart` 0.6, `VolBed` 0.55, `VolScrape` 0.7.
- No longer used: `S_SC_Boom`, `S_SC_Crack`, `S_SC_Riser1`, `S_SC_Riser2` (kept).

**Debug added** (all off on CDO and instance)

- `DbgMode` 6 = cutscene seen from the side at the glass (`DbgCam`).
- `bLogSnd` logs sound events.
- `bDbgRec` records the game's mix to `Saved/BouncedWavFiles/shark_mix.wav`. The game window must be in front, or the file is silent.

**PIE results**

- Compile 0/0 with warnings as errors. No runtime errors from this BP; the only warnings are `BP_WaterSim_V2_Local` divide-by-zero.
- Glass: snout at x 101824 at both booms (glass 101821), checked in the log and in side-view screenshots.
- Continuity: no position jumps in the cutscene in any run; the shark leaves the patrol at about its patrol speed.
- Dive turn rate: picking up while the shark passed the glass made it spin at 540°/s. After the fix the simulated maximum in view is 54°/s over 36 patrol phases. One PIE run at that phase confirmed it (peak 231°/s, at 3.5 s, out of sight).
- Real sprint (427): shark 427–519 after the first 3 s, gap 992–1254, never caught, escaped at 24.4 s.
- Walking (230): caught at 3.6 s; the shark never went below 400 after launch. Standing still, after a real mouse click: caught at 2.0 s (with the earlier 0.9 s grace) → killcam → retry → ran to the end.
- Mix: samples at full scale 5330 → 7 in the whole scene.
- Frame time p50 18 ms, p95 24 ms.

**v2 caveats**

- The mix was measured, not listened to. Nobody has played it on a keyboard yet.
- Clearance in the cage and at the tunnel wall is tight: the tail tip can come 4–16 past the bars or the wall in the worst part of a swing (calculated). Not visible in the screenshots.
- Low fps in the cutscene (frames over 0.05 s) stretches the picture but not the sound, so a riser can end before its boom.

### v3: Final set, glass that really breaks, real-time cutscene (2026-12-26) — BP + 5 new assets saved, level not saved by Claude

**v3 replaces the v1/v2 glass, route, ram positions and shard code.** Pick-up, retry, catch rule and chase speed are unchanged.

- **Request:** the user put the Final set in the level and moved the `SharkChase` actor a little. The new glass did not break any more; make the cutscene better and more rounded.
- **Backup** before v3: `Saved/Backup/SharkChase_v3_20261226_125300/` (asset folder, source files, placed actor, CLAUDE.md, `water_ps_before_foam.txt`).
- **Source:** `Saved/SWB_work/shark_v3.txt` (read after v1 + v2; later definitions win), `shark_bake.py` → `shark_cdo.json` (128 values), `shark_v3_extra.json`, `shatter_mesh.py` → `mesh_src/*.fbx`, shaders `shatter_ps.txt`, `shatter_vs.txt`, `water_ps.txt`.

**Glass**

- Cause: v1/v2 painted cracks and a hole on the old `SM_Shark_CatwalkGlass` with a material. The Final set has separate panels (`SHK_Glass_08..11` along the tunnel).
- `FindGlass` finds the 4 panels at runtime (first bay centre `PanP0`, spacing `PanLen` 518.333). When a panel first cracks, the real one is hidden and a pre-cut copy (`Pan0..Pan3`) appears in the same place. The set's own actors are not edited.
- New assets in `/Game/LUCID/Aquarium/SharkChase/`:
  - `SM_SC_ShatterA` (97 pieces), `SM_SC_ShatterB` (93 pieces), `SM_SC_WaterFall`.
  - `M_SC_Shatter`: cracks grow with `CrackR`; pieces inside `HoleR1/HoleR2` fly out, fall and lie flat on the floor (vertex shader, no physics). Cracks fade with distance; flying pieces fade within 150 of the camera.
  - `M_SC_Water`: fine streaks and foam, soft edges.
- `M_SC_BreakGlass` and the ISM shards of v1 are no longer used (kept).

| Time | Glass |
|---|---|
| BOOM 1 (CT 5.6) | Panel 0 cracks, spreading at 6.6 / 7.7 / 8.5 |
| BOOM 2 (CT 11.4) | Panel 0 shatters (hole 330), panel 1 cracks, water pours in |
| Chase + 0.45 s | The hole widens to 520 as the shark pushes through |
| Chase + 0.57 / 0.73 s | Panels 2 and 3 crack beside the runner |
| Chase + 1.07 s | Panel 3 bursts ahead on the right, with water |

**Other changes**

- The camera, dive, attack path and chase route were rebuilt for the new actor position and set (bay centre y 26088, glass x 101829). The route follows the tunnel bend, then cage, stairs, slide. Rams at labels 4081 / 5831 / 7181, `EndS` 10512.
- **Real-time cutscene:** `CutTick` now splits a slow frame into up to 6 steps (`CutStep`, step ≤ `MaxDt` 0.05, total ≤ `MaxDtChase` 0.2). This fixes the v2 caveat where low fps stretched the picture but not the sound. It also keeps the 40 s lock watchdog from being reached at low fps (it was at 34 s in one slow run, now 13.3 s).
- The glass sounds during the first second of the chase were lowered (shatter, ram, debris, cracks, roar), because their sum was well over full scale.

**Tunables:** Glass category: `CrackGlow` 0.17, `WaterGlow` 0.15, `HoleSide` 560, `WidenT` 0.45, `ShardPower` 950. New debug value `DbgCmds` (console commands run at the `DbgShotCT` times instead of screenshots).

**PIE results**

- Compile 0/0 with warnings as errors; no Blueprint runtime errors.
- Real mouse click (posted to the PIE window) picks the fish at the new spot.
- Sprint 427: escaped at 23.0–23.3 s, gap ≥ 978. Walking 230: caught at 4.2 s. Standing still: caught at 2.0 s → retry → escaped at 23.3 s.
- Real clock against cutscene time: BOOM 1 5.61 / 5.61, BOOM 2 11.40 / 11.40, chase start 13.40 / 13.31, with frames of 150–165 ms at the end.
- Jaw stops at the glass at BOOM 1 (x 101832, glass 101829). No clipping seen in the look-back screenshots for the tunnel, bend and cage.

**v3 caveats**

- Not played by a person, and not listened to. The game mix was **not** recorded this time (that needs the game window in front); the level of the new sounds was only calculated from the source files, with stand-ins for the metal ram, splash and hit sounds.
- The whole editor sometimes drops to 6–8 fps for 10–30 s while PIE runs, also before the scene starts. The slow frames are CPU time spread over everything (HorrorEngine timers, fish schools, editor UI, Mass); GPU stayed at 12–18 ms. **Cause found on 12-27:** the laptop (ROG Strix, on mains) is in the "Silent" power mode. After about 10 s of load the CPU drops from ~180% to 23% of its base speed. It is not the game. Not measured in a packaged build.
- Clearances are tight (calculated): stairs 3, cage side 12, tunnel opening 19, bend wall 32. The stairs were not checked in a look-back run.
- The user's static `Shark_Swim_3` still stands beside the cage, so two sharks can be seen during the chase.
- The fish is still the greybox mesh.
- If the glass panels are moved, update `PanP0` / `PanLen` and re-run `shark_bake.py`.

### v4: red blinking floor lamps, bite sounds, side lunge at the bars, stagger (2026-12-26, afternoon) — BP + MI_SC_LensRed saved

**v4 replaces the v3 ram positions, bite timing and the "`Shark_Swim_3` still stands beside the cage" caveat.** Cutscene, glass, chase speed and catch rule are unchanged.

- **Request:** floor lights red and blinking during the chase, bite and teeth sounds, a shark that lunges at the player but is stopped by the bars where `Shark_Swim_3` stands, and the player staggers on the impact.
- **Backup** before v4: `Saved/Backup/SharkChase_v4_20261226_142805/`.
- **Source:** `Saved/SWB_work/shark_v4.txt` (read after v1..v3; later definitions win), `shark_v4_extra.json` (values), `shark_v4_vars.json` (new variables), `shark_synth3.cs` → `audio_src_shark4/`.
- All existing actors are changed at runtime only, and put back at the end of the scene (`FLOOR lamps back to normal`, `LUNGE shark back at`).

**Floor lamps** (Floor category, `bRedFloor`)

- `FindFloor` collects the point lights `SHK_Light_*` (22) and the lamp meshes (20) inside `FloorBoxC` / `FloorBoxE`. Lamps with `MI_SHK_LensDead` stay dark.
- The lamps stutter at the first boom, turn red from the broken glass outward (`FloorSpread` 3500 uu/s), then flash as a wave that runs toward the exit, in time with the alarm (`AlarmHz` 1.1, `FloorWave` 1400).
- Lens slot 1 is swapped for the new `MI_SC_LensRed`. The steel housing (slot 0) also has a "Color" parameter, so don't tint by parameter name on the whole mesh.
- `FloorRed` is (1, .13, 0): with less green it looks pink under the blue scene grading. `FloorHi` 10, `LensHi` 7.

**Bites**

- The jaw opening was measured from the bones: widest at 0.82 s of the bite clip (`BiteOpenT`), closed at 1.06 s (`BiteSnapT`). The chomp sound has its contact 0.10 s in, so it starts that much earlier.
- `BiteEvery` 1.7 → 1.3: the chasing shark bites more often.

**Side lunge** (Lunge category, `bLunge`)

- `Shark_Swim_3` is found near `LngFind`. It is moved to a waiting circle in the dark while the screen is covered in the cutscene, and charges when the runner is `LngLead` 560 from the zone.
- It slams the bars with its jaws shutting on the impact, at its own placed position, bites 4 more times in 2.5 s (`LngHold`, `LngEvery`) with sparks, then swims off along the outside.
- The first ram of the chasing shark was moved into the cage (route 4081 → 4731) so the two hits don't fall together.

**Stagger** (Stagger category, `bStagger`)

- The player is pushed up to `StgPush` 95 away from the hit (swept, so not through the bars), sways back, and is slowed to `StgSlow` 0.55 for 0.9 s. The view rolls 8°, turns 5° and dips 12. The player keeps control the whole time.
- Full strength at the lunge, 0.55 / 0.6 at rams 2 and 3 (`RamStag`).
- The chasing shark eases off meanwhile (`StgEase` 0.72), so a stagger never causes an unfair catch.

**Debug added:** `DbgShotA` / `DbgShotB` (screenshots only in this route range), `DbgYawOfs` (turns the test camera), `JAW` log (with `bLogFrames`).

**PIE results**

- Compile 0/0 with warnings as errors; no Blueprint runtime errors.
- Sprint: never caught in 5 full runs, escaped at 21.6–23.8 s, smallest gap 936. Lunge hit 510–670 from the player each time.
- Walking 230: caught at 4.1 s. Stopping inside the cage: caught → retry → the lunge plays again → ran to the end.
- Lamps and `Shark_Swim_3` were back to normal after the scene.

**The 7 new sounds are in use (2026-12-27) — BP + sounds saved 12:20**

- `S_SC_Chomp1-3`, `S_SC_Gnash1-2`, `S_SC_Lunge`, `S_SC_Stumble` are imported and set in `SndChomps`, `SndGnashes`, `SndLunge`, `SndStumble` (CDO; the placed actor file stores no sound overrides). Before that, older sounds stood in.
- Backup before the change: `Saved/Backup/SharkChase_v4snd_20261227_122021/`.
- What had held up the import was Unreal's question "7 changes to source content files … import them?" (`bPromptBeforeAutoImporting`), not the window being in the background. It can be answered over MCP: SlateInspector `Click` on "Import" only gives the button focus, then `PressKey` Enter presses it. Read the text and the file count first.
- PIE, one sprint run: compile 0/0, no errors from this BP. Escaped at 23.5 s, smallest gap 953. The chasing shark's bites logged from chase start to the slide, lunge hit + 5 bar bites, lamps and shark restored.

**v4 caveats**

- Port 8000 can belong to another open project (it was BouncyBuddies on 12-26). Check which project the running editor has before using the MCP.
- Not played by a person and not listened to. The summed level at the impact was only calculated, with stand-ins for the metal and voice recordings: about 0.5 ms over full scale.
- The lunge shark uses the placed actor's position. If `Shark_Swim_3` is moved more than a little, check that the head still fits between two cage ribs.

### v5: the scene under water (2026-12-28) — BP saved

- The tunnel is now flooded and the player swims. `bFlood`, `FloodK` 0.75, `FloodEyeZ` 5762, source `shark_v5.txt`: see "PlayerSwim" at the end of this file.

## PlayerBody — visible first-person body on BP_HandHeldCamera_Pawn (2026-12-27) — saved

Method: Blueprint only, over MCP. Request: put the `Player` skeletal mesh on the pawn, retarget `BS_Idle_Walk_Run` to it, keep the pawn's camera turn and camera shake, and never show the mesh from inside when looking down.

- **Backup** (before any change): `Saved/Backup/PlayerBody_20261227_123614/` (the pawn uasset, CLAUDE.md). To revert: close the editor, copy the pawn uasset back, delete `/Game/LUCID/PlayerBody/`.
- **Pawn change** (`/Game/HandHeldCameraSystem/Blueprints/BP_HandHeldCamera_Pawn`): three components were added. No pawn graph and no existing component was changed.

  | Component | What it is |
  |---|---|
  | `PlayerBodyMesh` | Player mesh, `ABP_PlayerBody`, scale 0.94, yaw −90, no collision, no shadow. The head and neck are hidden (`HideBone` neck_01) |
  | `PlayerBodyShadow` | the same body with a head, hidden from the owner; only its shadow is seen |
  | `PlayerBody` | the logic (`BP_PlayerBody`, an actor component) |

- **`CharacterMesh0` must stay empty and unrotated.** The pawn's Move Forward/Right take their direction from it. With a −90 yaw on it, W walked sideways.
- **Assets** in `/Game/LUCID/PlayerBody/`:
  - `Loco/`: 22 clips and blend spaces retargeted from `ABP_Unarmed` (the owner of `BS_Idle_Walk_Run`) with the existing retargeter `Characters/Player/AtcivationMocapToPlayer`. The mannequin assets are untouched.
  - `ABP_PlayerBody`, `ABP_PlayerBodyShadow`, `BP_PlayerBody`.
  - `BP_PB_RetargetTool` / `BP_PB_RetargetTask`: helpers for retargeting more clips. Not used by the game.
- **Source:** `Saved/SWB_work/body_v1.txt` (macro form), `body_vars.json`, id cache `varmap_body.json`, expander `expand_body.py` → `body_codes/`.

### How it works

- The body follows the camera; nothing is ever written to the camera, so the turn feel and the shake are the pawn's own.
- `ReadCamera` reads the spring arm end (before the handheld shake), `SolvePose` works out the pose, `PlaceBody` puts the neck `NeckBack` 8 behind and about 20 below the camera.
- **Looking down:** the body moves back by up to `LookFwd` 11.
- **Turning on the spot:** the feet stay planted until the view is `TurnStart` 55° away, then the body steps round. While walking it faces the view.
- **Crouch:** read from the capsule and camera height (`CrouchDrop` 81, `CrouchBend` 68). Also handles lean, stairs and slopes (a foot trace per leg).
- **Slides** (`BP_ES_EscapeSlide`, `BP_PL_HelixSlide`): they lower the camera component itself by 60, not through the arm. The body sees that offset and sits down (`SitA`, `SitBack` 14, `SitReach` 62), then stands up at the end.
- **Cutscenes:** the body hides when the view target is not the pawn (WolfHunt), and comes back afterwards.
- `ABP_PlayerBody`: the template's own update event is **disconnected**. It overwrote speed, direction and falling every frame. `PushAnim` sends all of them.
- **Switches** (`PlayerBody|Tuning`): `bEnabled`, `bShadow`, `bShadowOffWithLamp` (default false; the camera flashlight is not blocked by the shadow head).

### Debug (all off on the CDO and on the pawn)

- `DbgMode` 1 = drives the pawn through the `Dbg…` arrays (time, yaw speed, pitch, speed, capsule height, lean, direction, side view); 2 = holds the pawn at `DbgHold` until `DbgDelay`, then only takes screenshots (`bDbgShots`, `DbgShotAt`).
- `bLogFrames` → `[LUCID] BODY F / B`: body parts relative to the camera, and foot positions.
- Helpers in `Saved/SWB_work`: `keydrive.ps1` (sends real keys to the PIE window), `bodylog.ps1`, `keylog.ps1`, `camstat.ps1`, `slip.ps1` (planted-foot slip).

### PIE results

- Compile 0/0 for `BP_PlayerBody` and both anim blueprints (warnings as errors); the pawn compiles. No Blueprint runtime errors from the body.
- **Clipping:** in 14 poses (stand, walk, run, strafe, back, lean both ways, crouch, crouch-walk, turn, jump) the nearest body part stays ≥ 20 from the camera. On the slide the smallest distance was 17.
- **Look-down limit:** the pawn clamps the pitch to −55° every frame, about −56° with the sway. The collar opening is not visible at −60°; it starts to show at −65°.
- **Camera A/B** (body off and on, same drive): the spread of pitch, yaw, roll and position is the same within 0.1°. This test missed that the sway was already dead in both runs (see "Camera sway" below).
- **Planted-foot slip:** run (427) 129 → 31 uu/s, walk (200) 37 → 20 uu/s, after disconnecting the template update. Newer numbers are in "Camera sway" below.
- Scenes with the body: whale cutscene, shark chase (staggers, stairs), the whole escape slide to the end, WolfHunt (body hidden 6.3–19.1 s, then back).

### Caveats

- Not played by a person with a mouse. W/A/S/D and Ctrl were sent as real keys; Q, E, Space and Shift had no effect when sent that way, so lean, jump and sprint were tested with the debug drive.
- The team's `BP_PL_HelixSlide` was not run. It lowers the camera the same way as the escape slide.
- The anim driver fix came after the whale, shark and wolf runs. The poses, the walk and the slide were tested again afterwards; those three scenes were not.
- If someone raises the look-down limit past −60°, the open collar will be visible: raise `LookFwd` or keep the limit.
- If the player reaches `CutSceneWolfComing` without having started the sheep scene (only by skipping), BP_SheepWolfBeat ends WolfHunt with the wolf at (0, 0, 0). Seen in a test that started in the tunnel; not changed.
- The user's marker cube `WhaleStartCutscene` and the `Player` figure on it stand in the middle of `TRG_WhaleDeck`. Both are now hidden in the game with collision off; see "Start marker hidden in the game" in the BP_WhaleCutscene section.

### Camera sway restored, walk/run matched to the real speed (2026-12-27, afternoon) — pawn + BP_PlayerBody saved 15:14

- **Backup** before this change: `Saved/Backup/PlayerBody_Gait_20261227_145533/` (pawn, BP_PlayerBody, both anim blueprints, the blend space, CLAUDE.md, `src/`).
- **Request:** the pawn's camera no longer swayed; relate the animation to the walking speed; check that the right run pose is used.

**Camera sway**

- Cause: the `Event Tick` node was missing from the pawn's EventGraph, so the whole collapsed "Event Tick" graph never ran: sway speed, camera zoom, footstep volume, stamina, breathing.
- Fix: a new Event Tick node connected to that collapsed graph (`K2Node_Composite_15`). Nothing else in the pawn was changed. Compared with the 12-18 file, nothing else is missing.
- It was lost twice on this machine: 12-13 (restored by a teammate in commit 225c15191) and 12-24 at about 02:04–02:18. It is also missing in commit a7bec495b.
- **Why:** the MCP tool `read_graph_dsl`. The collapsed graph is itself called "Event Tick". To look up default values, the tool creates a node of that name and then removes it, and for an event that is the real node. This comes from reading the tool's code and matches the times; it was not repeated as a test.
- **Rules:**
  - Never use `read_graph_dsl`, `get_node_type_pins` or `write_graph_dsl` on `BP_HandHeldCamera_Pawn`. Use `find_nodes` + `get_node_infos`.
  - After any save of the pawn, check that the file still contains `ReceiveTick`.

**Walk and run**

- Before: walking at 200 showed about 2/3 of the walk mixed with idle, and running at 427 showed a mix of walk and run. The clips always played at normal speed.
- Now `PushAnim` picks the pose from the real speed: full walk up to `RunFrom` 230, full run from `RunTo` 380, a blend between.
- The play rate = real speed / the speed the clip was made for (`WalkRef` 248, `RunRef` 505, measured), limited to `RateMin` 0.6 … `RateMax` 1.35 and eased with `RateK` 8. Below `RateMin` the stride gets shorter instead.
- The rate is set with `GlobalAnimRateScale` on `PlayerBodyMesh`; it is 1 in the air and on the slide. The run clips are the Jog set from `BS_Idle_Walk_Run`.
- `StrideScale` is no longer used.
- Log: `BODY F` now has `run=` and `rate=`. New helper: `Saved/SWB_work/gait.ps1` (speed, clip ground speed, foot slip per segment).

**PIE results**

- Compile 0/0 for BP_PlayerBody (warnings as errors); the pawn compiles; no Blueprint runtime errors.
- Sway (standard deviation): standing pitch 0.07°, roll 0.05°; walking 0.8° / 0.6°; running 1.2° / 1.0°. Before the fix all three were 0.04–0.08°.
- Planted-foot slip in uu/s: walk 4–18 in all directions, slow walk (84) 13, run 15–45. The clip's ground speed is within about 10% of the real speed.
- Body clearance with the sway on: the nearest body part stays ≥ 20.7 from the camera, also when looking down at −55° in walk, run, crouch, lean and backward run.
- Shark chase with the real sprint: escaped at 20.8 s, smallest gap 979. Stamina 100 → 55, so a full sprint lasts about 44 s.

**Caveats**

- Not played by a person. Movement came from the debug drive and the shark's sprint test, not from a real keyboard.
- The wolf chase was not run again. Its ~30 s sprint should use about 70 of the 100 stamina (calculated). At 0 the pawn drops to a walk for 3 s.
- With the CPU throttled (see the SharkChase v3 caveats) PIE runs at about 5 fps, so foot-slip samples were taken in short runs.

### Natural hands, crouch and sneak in the style of Outlast (2026-12-28) — pawn, BP_PlayerBody and ABP_PlayerBody saved 05:29

- **Request:** the hands looked unnatural when crouching and looking down, and worse when walking crouched. The user wants a feel like Outlast.
- **Backup** before this change: `Saved/Backup/PlayerBody_Hands_20261228_045837/` (pawn, the PlayerBody assets, CLAUDE.md, `src/`).
- **Cause:** the project has no crouch-walk clip, so the arms still played the standing clips under a bent torso. Crouched, the hands hung about 10 above the floor with straight fingers and the right palm turned up. While sneaking, the normal arm swing made them pop in and out at the screen edges.

**How it works**

- Crouched, both hands are placed by IK (`SolveHands` / `HandOne` in `BP_PlayerBody`, called at the end of `PushAnim`):
  - Still: they hang loosely in front of the knees and move a little with the breathing.
  - Walking: they come up in a careful guard, palms down.
  - The swing is driven by the real foot positions (each hand goes with the opposite foot), so it follows the walking speed.
  - When the view turns, the hands trail slightly behind.
- Fingers are relaxed in every pose and close to a loose fist when running. Standing and running also got more elbow bend.
- `HandA` blends the IK in with the crouch. It is 0 when standing, in the air and on the slide.
- `ABP_PlayerBody` got new nodes before the foot IK: two arm IKs, two hand rotations and 28 finger rotations. New inputs: `HandPosL/R`, `ElbowL/R`, `HandRotL/R`, `FingRot`, `HandA`.

**Tunables** (`PlayerBody|Hands`; the pawn's component holds the same values as the CDO, so change both)

| Variable | Value | Meaning |
|---|---|---|
| `HandIdleL` / `HandIdleR` | (17,14,−45) / (10,15,−42) | hand position when still: forward, outward, up from the eye |
| `HandWalkL` / `HandWalkR` | (19,16,−37) / (15,17,−34) | the same while sneaking |
| `HandSwing` | (6,−2,3.5) | size of the swing |
| `FingIdle` / `FingWalk`, `ThumbIdle` / `ThumbWalk` | | where the fingers and the thumb side point: forward, inward, up |
| `FingStand` / `FingCrouch` / `FingRun` | 26 / 40 / 52 | finger curl in degrees |
| `WalkElbow` / `RunElbow` | 8 / 24 | extra elbow bend when standing |
| `HandLag`, `HandBreath`, `HandK` | 0.018, 0.9, 10 | trailing on turns, breathing, swing smoothing |

**Debug:** `bLogHand` + `HandBones` log hand bone axes (`BODY H`). Helpers in `Saved/SWB_work`: `hands.ps1` (contact sheet of a run), `zoom.ps1` (close-ups), `handstat.py` (range, speed and nearest body part per segment). The crouch key is a toggle; at low fps a 200 ms key press was missed.

**PIE results**

- Compile 0/0 (warnings as errors) for BP_PlayerBody and both anim blueprints; the pawn compiles; no Blueprint runtime errors.
- Real keys: crouch, then W. The hands come up, swing with the steps and settle again after stopping.
- Sneaking at 30 fps: the hands move ≤ 1.7 uu per frame, and the swing follows the opposite foot (correlation 0.81).
- 14 poses looking down (stand, walk, run, crouch still, forward, back, both sides, both leans, turning): the nearest body part stays ≥ 27 from the camera.
- Slide: the seated hands are within 2 of the earlier positions, so that pose is unchanged.

**Caveats**

- Not played by a person. "Like Outlast" was judged from screenshots, not from motion at full frame rate; the last pose test ran at about 5 fps because of the CPU throttling.
- The hands do not react to walls or objects; they pass through a wall that is closer than about 40.
- The whale, shark and wolf scenes were not run again.

### Crouch clips from the Game Animation Sample (2026-12-28, afternoon) — pawn, BP_PlayerBody, ABP_PlayerBody and `Crouch/` saved 14:50

**This replaces the crouch part of "Natural hands, crouch and sneak" above** (the `hand…`, `FingCrouch` and `Thumb…` values there are the old ones). Standing, running, jump and slide are unchanged.

- **Request:** the user added a Crouch pack (`/Game/Characters/UEFN_Mannequin/Animations/Crouch`) and asked to pick the usable poses and retarget them.
- **Backup:** `Saved/Backup/PlayerBody_Crouch_20261228_141830/` (PlayerBody folder, pawn, CLAUDE.md, `src/`).
- **Retargeted** to `/Game/LUCID/PlayerBody/Crouch/` with the existing `Characters/Player/Retatget/SKM_UEFN_MannequinToPlayer` (source clips not edited; notifies and curves stripped from my copies):
  - `PB_M_Neutral_Crouch_Idle_Loop` and `PB_M_Neutral_Crouch_Loop_{F,FL,FR,LL,RL,B,BL,BR}`, blended in `PB_BS_Crouch` (direction −180…180, speed 0 = idle, 300 = walk).
  - Not used: stand↔crouch transitions (2.5 s, the pawn crouches much faster), starts/stops/pivots and turn-in-place (made for motion matching), `LR`/`RR` (their shoulders are turned differently from F/B), Relaxed (slower style).
- **How it works:**
  - `ABP_PlayerBody`: the crouch blend space is mixed over the normal pose by `CrouchClipA`; `CrouchY` / `CrouchDir` pick the clip.
  - The clip's neck is 90–97 above the floor, but the crouched camera is only about 71. `SolvePose` lowers the pelvis and bends the torso further (`CrBendI/W`, `CrNeckUp`, `CrNeckBack`) so the neck stays behind the camera.
  - The clips hold the right shoulder 15–25° back; `CrTwistI/W` turns the spine back so both arms reach forward.
  - The play rate follows the real speed: `CrFwdRef` 200, `CrSideRef` 178, `CrBackRef` 160 (measured from the clips).
  - The hands are still placed by IK in front of the knees, but their swing is now the clip's own (`ik_hand_l/r`, copied before the extra bend, times `HandClipG`). `HDvA` lets it in only once the crouch is reached.
  - `ThumbRot` (variable on `ABP_PlayerBody`, pitch 22) closes the thumb; without it the hands looked like claws.
- **Values** (CDO = pawn component): `HandIdleL` (13,12,−42), `HandIdleR` (9,13,−40), `HandWalkL` (15,15,−36), `HandWalkR` (12,16,−34), `ThumbIdle` (.25,.9,.35), `ThumbWalk` (.1,.85,.45), `FingCrouch` 6.
- **Switch:** `bCrouchClip` false = no crouch clips, but the hand values stay the new ones; for the exact old look use the backup.
- **Retarget helper:** `BP_PB_RetargetTask` can now do a list (`AssetsIn`), log bone poses (`bProbe`) and strip notifies and curves (`StripIn`).
- While test screenshots are on (`bDbgShots`), motion blur is off (`ShowFlag.MotionBlur`); it is restored only when a `DbgMode` 1 run reaches `DBG DONE`.

**PIE results**

- Compile 0/0 (warnings as errors) for BP_PlayerBody and both anim blueprints; the pawn compiles; no Blueprint runtime errors in any run; `ReceiveTick` still in the pawn.
- Crouch-walk at 200, six directions: clip ground speed 193–198, planted-foot slip 8–14 uu/s.
- Nearest bone to the camera: 20–31 in most crouch poses, 19 in one of the two leans (the left upper arm, behind the camera). Nothing cut open in the screenshots.
- Real CTRL, W and D keys: crouch, sneak, strafe, stand up. Stand, walk, run, jump, lean and the escape slide were run again and look as before.

**Caveats**

- Not played by a person. The hands were judged from still pictures, not in motion.
- The thumb, palm, finger and still-hand values were changed last; the foot-slip, slide and stand/run checks were made before that. They only act through the crouch hand blend.
- The whale, shark and wolf scenes were not run again.
- **The pack import overwrote files that were already in the project:** 879 clips in `UEFN_Mannequin/Animations`, plus its meshes, rigs, textures and `Blueprints` (`AnimNotifies`, `Data`, cameras). They show as modified in git. Nothing in LUCID was changed by it. Not reverted; check it with the team before committing.

### Crouch arms straight from the clip (2026-12-28, 15:16) — pawn, BP_PlayerBody and ABP_PlayerBody saved

**This replaces the hand part of the section above** (IK hands in front of the knees, `ThumbRot`, `HandClipG`, finger values).

- **Request:** the user showed `PB_BS_Crouch` and asked for exactly those arms in the crouch: hanging naturally, not held up in front.
- **Backup:** `Saved/Backup/PlayerBody_ClipArms_20261228_150003/`.
- **How it works:**
  - `HandIK` 0 switches the hand IK, hand rotation and thumb rotation off; `FingCrouch` 0 leaves the clip's own fingers.
  - `PushAnim` undoes the extra torso bend, the chest turn and the side lean on the upper arms, so the arms keep the direction the clip gives them.
  - The torso in the game bends about 60° more than in the clip (the crouched camera is only 71 above the floor, the clip's neck is at 90). The shoulders are therefore lower, so the elbows bend a little more to keep the fingers off the floor: `CrArmBack` 18, `CrForeUp` 37.
  - Standing still, the right knee points outward under the right shoulder. That arm hangs in front of the knee: `CrArmBackR` −12, `CrForeUpR` 24. While walking both arms use the same values.
  - Leaning (Q/E): the elbow on the low side bends more.
  - `ABP_PlayerBody`: new inputs `ArmRotR` / `ForeRotR` for the right arm.
- **In first person the hands are at the sides and behind the camera, so they are normally not visible while crouched**, as in the clip. To get the earlier hands in view again: `HandIK` 1, `FingCrouch` 6 (they were tuned with these; not tested together with the new arm values).
- **PIE:** compile 0/0, no Blueprint runtime errors, real CTRL + W keys OK.
  - Seen from both sides and the front: arms clear of the knees, wrists 21–26 above the floor when still, 13 or more while sneaking.
  - Looking down at −55° in every direction, both leans, turning, standing up and down: nothing cut open; nearest body part 19 or more from the camera.
  - Standing, walking and the escape slide look as before.
- **Caveats:** not played by a person; judged from still pictures. Lean was tested at ±40. Whale, shark and wolf scenes were not run again.

### Crouch turning without the shoulders in view, feet planted on the floor (2026-12-28, 15:55) — pawn, BP_PlayerBody and ABP_PlayerBody saved

- **Request:** while crouched, turning left/right still showed the mesh in front of the camera (user screenshot); and check whether the feet touch the floor.
- **Backup:** `Saved/Backup/PlayerBody_CrouchTurn_20261228_152033/`.
- **Cause of the mesh in view:** the body was allowed to lag up to 80° behind the view (`TurnMax`). Crouched, the shoulders are only 16 below the camera, so a fast turn put one of them in front of it. Earlier tests turned at 130°/s, too slow to show it.
- **Body yaw:** crouched, the body always follows the view (`CrFollowK` 11, never more than `CrTurnMax` 30° behind). Standing: `TurnStart` 55 → 30, `TurnMax` 80 → 40.
- **Feet** (new functions `FootPlant`, `FootOneL/R`, `FootStep`; category `PlayerBody|Feet`):
  - Standing still or crouched still, each foot is fixed in the world. It steps when the body has turned `StepYaw` 36° or moved `StepDist` 13 away from it; one foot after the other (they may overlap in very fast turns), the one on the side of the turn first. `StepTime` 0.22, `StepLift` 5. When the view rests, both feet settle into the clip's pose.
  - Off while walking, in the air and on the slides (`PlW` 0): there the clip moves the feet as before. Switch: `bFootPlant`.
  - `ABP_PlayerBody`: new inputs `FootRotL` / `FootRotR` on the two ik_foot nodes (rotation additive).
- **Sole height** (close-ups with the camera 1.5 above the floor): the crouched idle was exact. Standing, walking and running had the toes about 2 in the floor and the heel up: `StFootZ` 1.1, `StFootPit` 3.8°. Sneaking was about 1 too low: `CrFootZW` 1. A flat foot has the ball bone 4.4 above the floor.
- **Order of calculation:** the two body meshes now tick after `BP_PlayerBody` (tick prerequisites in `SetupBody`), so the pose on screen uses this frame's values. Before, it was one frame late, and planted feet would have slid.
- **Neck when starting to sneak:** it jumped forward for about 0.1 s. Now `CrNeckFF` 16 is taken off in the same frame, `CrNeckGap` 16.5 keeps the neck below the camera, `CrBlend` 1500 = 0.2 s from idle to walk, and the crouched clip speed comes from the camera speed.
- **Debug:** with `bLogFrames` and bone names in `HandBones`, `BODY S` logs what was really on screen (camera space / world). `Saved/SWB_work/shownstat.py` prints per segment: how far neck, shoulders and forearms are out of view, foot slip, steps, foot height. `DbgCamR` / `DbgCamH` = distance / height of the side camera, `DbgFz` = foot height per segment.

**PIE results**

- Compile 0/0 (warnings as errors) for BP_PlayerBody and both anim blueprints; the pawn compiles; no Blueprint runtime errors; real CTRL + W keys OK; `ReceiveTick` still in the pawn.
- Crouched, looking down at −55°, turning at up to 500°/s: still, sneaking in all directions, with lean, standing up and down: no neck or shoulder in the picture.
- Planted feet move ≤ 0.1 per frame while the body turns; feet on the floor: ball 4.1–4.9 standing, walking and running.
- Stairs in the sheep house: each foot stands on its own step. The escape slide looks as before.

**Caveats**

- Not played by a person; the turns were driven by the debug mode, not by a real mouse.
- Seen only from outside: at the start of sneaking or in a fast turn a knee can dip into the floor for a few frames (hips are low because of the 71 camera height).
- Standing and looking straight down while turning, the player sees their own chest at the bottom edge (closed surface).
- Whale, shark and wolf scenes were not run again.

## PlayerSwim — the aquarium tunnel is flooded, the player swims through it (2026-12-28, night)

Method: Blueprint only, over MCP. Request: entering the `SM_Shark_CatwalkGlass` zone switches to swimming in every direction, with the user's own swim clips, feel like GTA VI / Far Cry, "imagine the whole zone is flooded".

- **Backup** (before any change): `Saved/Backup/PlayerSwim_20261228_201314/` (PlayerBody folder, pawn, BP_SharkChase, CLAUDE.md, `src/`).
- **To switch it off:** `bEnabled` false on the placed `SwimZone` actor. To remove it: delete that actor.
- **Placed actor:** `SwimZone` at (101315, 27500, 5950), outliner folder `Aquarium/Swim`, `bIsSpatiallyLoaded` false. **The user must save the level**, a new actor cannot be saved over MCP.
- **Assets** in `/Game/LUCID/PlayerBody/Swim/` (the user's source clips there are not edited):
  - `BP_SwimZone` (all the logic), `BP_SwimPre` (small helper component, see below).
  - `PB/`: the three clips retargeted to the Player skeleton. `PB_Swimming_Anim` and `PB_Treading_Water_Anim` are used, `PB_Swimming_To_Edge_Anim` is not.
  - `M_SW_Surface`, `M_SW_Underwater`, `M_SW_Bubble`, `M_SW_Speck`, `MPC_SW` (shared parameters).
  - `Audio/S_SW_*`: 12 synthesized sounds, no music.
- **Changed:** `BP_PlayerBody` and `ABP_PlayerBody` (swim pose, hands), three values on the pawn's `PlayerBody` component, `BP_SharkChase` (see "Shark scene"). The pawn's graphs were not touched.
- **Source:** `Saved/SWB_work/swim_v1.txt` (macro form), `swim_vars.json`, `expand_swim.py` → `swim_codes/`; body part in `body_v1.txt`; shaders `sw_wave.txt`, `sw_surf.txt`, `sw_under.txt`; sounds `swim_synth.cs`; shark part `shark_v5.txt`.

### How it works

- **Water:** 11 boxes (`BoxC` / `BoxE`, world centre and half size): stair foot and lobby, door, glass tunnel, bend, cage, walkway, steps up to the slide. Box 0 has an open surface at z 5996, half way down the red stairs. The boxes are also the soft limit where the set has no collision (tunnel roof, cage).
- **In:** wading down the stairs; swimming starts when the water is `SwimDepth` 115 deep. **Out:** up the stairs, when it is shallower than `ExitDepth` 95 and the head is near the surface.
- **Controls:** the pawn's own keys, nothing rebound. W swims where the player looks (also straight up and down), A / D / S strafe and back, Space up, Ctrl or C down, the run key (Left Shift, or the pawn's `SprintKey`) swims fast. The run key is read directly: the pawn itself only starts to sprint on the ground (`CanRun` needs IsMovingOnGround), and its stamina is not used under water.
- **Movement** (`SwimMove`): the capsule shrinks to 30 around the head (`SwimHH`), movement mode Flying. Speed 260 (`SwimSpeed`), fast 435 (`SprintSpeed`); the measured average is about 235 and 345, because every stroke pushes and glides (`ThrustAmp`) and turning costs speed. Soft start (`SwimAcc`), long glide after letting go (`SwimGlide`), slow sinking when still, a plunge at the start, a current that pulls toward the slide mouth.
- **Camera:** the pawn's spring arm keeps its own feel. `BP_SwimPre` ticks before the PlayerController and removes the pawn's −55 / +80 pitch limit while swimming (now ±84). On top: bank in turns, a small bob with each kick, the pawn's camera shake at a low level.
- **Body:** breast stroke while moving, treading water when still (`SwMove` blends). Hands follow keys around the camera in time with the stroke (`HpT`, `HpP`), so they are seen in first person.
- **Tick order:** PlayerController → `SwimZone` → movement component → camera arm → `BP_PlayerBody` → body mesh. Never make the zone wait for the pawn: the pawn waits for its movement component, so that is a loop. Unreal then drops one of the links (log: "would form a cycle"), the pawn's own input moved the player at 880 uu/s.
- **Look:** no fog. `M_SW_Underwater` is a post process that only bends, tints and darkens: slow wobble, red lost with distance, light net on near surfaces, water line across the lens, water running off after surfacing. Around the camera: floating dust, bubbles on breathing and plunging, a dim light that only reaches the player's body (lighting channel 1).
- **Sound** (2D): under-water loop, plunge, surfacing, arm pull, kick, breath bubbles. Volumes `VolSw` 0.8, `VolAmb` 0.55.
- **Hand-over:** when a cutscene locks the player the zone holds still and gives the camera away; when `BP_PL_HelixSlide` takes the player at the slide mouth, swimming ends by itself.

### Shark scene (`BP_SharkChase`, `shark_v5.txt`)

- `StartScene` checks whether the player is swimming (`bFlood`). Then the cutscene keeps the eye at `FloodEyeZ` 5762 (same height as standing), the shark's chase speed is × `FloodK` 0.75 (300–420 instead of 400–560), and no waterfall is shown through the broken glass.
- Not flooded: everything as in v4.

### Debug (all off on the CDO and on the placed actor; set only on the PIE actor)

- `bLogFrames` → `[LUCID] SWIM F` per frame. Other tags: `READY`, `START`, `END <why>`, `ROUTE`, `SEG`.
- `DbgMode` 1 = drives the player: segments `DbgDur` / `DbgIn` / `DbgYawV` / `DbgPit` / `DbgSpr`, or along `DbgRoute`; `DbgAng` > 0 = seen from outside; `bDbgShots`, `DbgShotEvery`; starts `DbgDelay` s after swimming begins.
- Helpers in `Saved/SWB_work`: `swimrun.ps1` (waits for the run, prints a summary), `swimkeys.ps1` (real keys to the PIE window, one line per input state), `shiftkey.ps1` (holds Shift; a posted Shift message alone is released in the same frame), `sheet.ps1` (contact sheet).

### Good to know when editing

- After adding a component to `BP_SwimZone`, an already placed actor keeps it empty: remove `SwimZone` and place it again.
- Water materials read `MPC_SW`, because `SetScalarParameterValue` in the DSL means the collection version.
- If the tunnel is moved, change `BoxC` / `BoxE` / `SurfC` / `SurfE` (CDO and placed actor).

### PIE results

- Compile 0/0 (warnings as errors) for BP_SwimZone and BP_SharkChase; no Blueprint runtime errors in any run.
- **Real keys:** walked down the stairs into the water, W / A / S / D, Space, Ctrl and Shift all work (normal max 242, fast max 356), back up the stairs and out. Ctrl in the water does not leave the player crouched; crouch and walking on land work as before.
- **Whole route** (tunnel, bend, cage, walkway, steps, slide): the slide takes over and runs normally.
- **Shark scene under water** (test drive along the route, fast): picked up with a real mouse click, both booms at 5.6 / 11.4 s, never caught, escaped. With `FloodK` 0.8 the smallest gap at about 5 fps was 691 and the jaw came within 254 (catch 235), so it was lowered to 0.75. The fast run was not repeated with 0.75.
- Normal speed, not fast: caught after 4.6 and 5.2 s → killcam → retry starts under water. Standing still: caught after 2.2 s (with 0.8).
- **Turning 300–500°/s**, looking from −80° to +70°, in all directions: no neck, shoulder or open mesh in the pictures.

### Caveats

- Not played by a person: keys and the click were sent to the PIE window, looking around was driven by the debug mode. The feel was judged from pictures and numbers.
- Nobody has listened to the sounds, and the mix with the shark scene was not measured.
- The laptop throttles its CPU after a while (about 5 fps in PIE, see SharkChase v3). At that rate the swimmer is about 15% slower.
- The water is always there, also before the fish is picked up and before the glass breaks.
- In the first seconds of the chase the hands can cross the lower edge of the picture; their colour follows the red alarm light.

## WolfChase — the rail-cart ride with the wolf, reworked (2026-12-31) — BP + sounds saved

Method: Blueprint only, over MCP. Asset `/Game/LUCID/WolfChase/BP_WC_Chase` (placed as `WC_ChaseController`). Its EventGraph (825 nodes) was not touched; the functions it calls were rewritten and new ones added.

- **Request:** a fiercer chase, no overlapping characters, the wolf never through the camera, and a real fall off the cart when the player dies.
- **Backup:** `Saved/Backup/WolfChase_Feel_20261231_145445/` (BP, placed actor, CLAUDE.md). To revert: close the editor and copy the BP back.
- **Source** (`Saved/SWB_work`): `wolf_v1.txt` (macro form), `wolf_data.py` (variables and values), `expand_wolf.py` → `wolf_codes/`, sounds `wolf_synth.cs`.
- **The level does not have to be saved:** all values are on the CDO. The placed actor holds the same values in the editor only.

### What happens

| Beat | What the player sees | Key |
|---|---|---|
| 1 | The cart won't start, the wolf comes from behind; too slow = it leaps and rams the player | mash SPACE |
| 2 | It comes up close behind, no contact | none |
| 3 | Runs alongside and leans in; bites once only if the key is missed | A / D |
| 4 | Dives into a side tunnel, bursts out ahead | A / D |
| 5 | Front paws up on the back of the cart | mash SPACE |
| 6 | Second ambush | A / D |
| 7 | Low barrier, then it leaps over the player | C |
| 8 | Last lunge, then the gate slams down on it and it goes quiet | A / D |

- **Misses:** the first one = nearly thrown off, hangs on. The second = thrown off, then killed on the track (see "Death = fall, get up …" below). Then the ride restarts just before the beat where they died (`BackD`).
- **No overlap:** the player body (`BP_PlayerBody`) is off during the ride and comes back at the end. The tunnel wolf and the sheep scene's wolf are stopped and hidden when the player boards (`TakeOver`, `StopSheep`).
- **Camera guard** (`Guard`): every frame the wolf's bones are measured against the camera, and the wolf is pushed out to `GKeep` 55. Off: `bGuard`.
- **Cart lamp** (`LampTick`): the `Lantern` fades and flutters while the wolf stands on the track ahead. At full power the wolf looked white. `LanB` 900, `LanFar` 2600, `LanMin` 0.05.
- **Sound:** 9 new synthesized sounds `Audio/S_WC_*`, no music added. `VolAll` 0.62, `VolLoop` 1.3.

### Tunables (`Wolf|…`)

`RideV` 1350, `BoostV` 1700, `ClingV` 950, `QSlow` 0.55 (slow motion while a key is asked), `BeatW` (time per key), `MashN` 10, `BeatD` (where the beats are), `BackD` (retry points), `ShakeAmt` 1, `FovSpeed` 12, `FaceInt` 20 (light on the jaws at the bite).

### Good to know when editing

- **Never rewrite the function `AcVol` with write_graph_dsl.** In the DSL, `SetVolumeMultiplier` on an AudioComponent becomes a plain variable setter that a playing sound ignores. AcVol was wired by hand.
- `BP_SwimZone` uses the same setter for its under-water loop (`swim_v1.txt` line 522). It is started at volume 0.001, so it probably stays almost silent. Read from the source only, not tested, not changed.
- New components on the placed actor keep class defaults, so `WolfInit` sets the FaceLight at runtime.
- The original functions AmbWolf, MakeBar, Caught, ResetRun, WolfAnim and EasePitch are not called any more. They were left in.

### Debug (all off on the CDO and the placed actor; set on the PIE actor only)

- `LogFrames` (per frame), `AutoPlay`, `DbgBeat` (start at a beat), `DbgFail` (beat to miss, 99 = all), `DbgWrong` (miss by a wrong key), `DbgRec` (records the mix to `Saved/BouncedWavFiles/wolf_mix.wav`), `DbgProbe`. `bLog` stays on: a few `[LUCID] WC` lines per ride.
- Helpers: `wckeys.ps1` (real keys to the PIE window; `-Miss '3,4'`, `-NoStart`), `wcrec.ps1` / `wcsheet.ps1` (pictures), `wclog.ps1`, `wcsmooth.py`, `wcmix.py`.

### PIE results

- Compile 0/0 (warnings as errors), no Blueprint runtime errors from this BP in any run.
- Real keys, whole ride: all beats, gate, end. Misses: hang, fall, retry, and on to the end.
- Never pressing anything at beat 1: hit at 13 s, thrown off at 19 s, back on the cart.
- From the sheep scene (driven by its debug mode): the wolf's chase stopped at boarding, one wolf on screen.
- After the last change (the lamp) the ride was run in two parts: start to beat 6, and beat 6 to the end.
- During the ride the wolf's place after the guard is ≥ 55 from the camera. At the death bite the jaws are pushed out by up to 66 in one frame, about 0.1 s before the black.
- Mix: ride about −21 dB, hits −11 to −14 dB, gate −15 dB, 63 samples at full scale in the whole ride.

### Caveats

- Not played by a person, and nobody has listened to the sounds.
- When the laptop throttles (about 6 fps) the ride runs in slow motion, because the time step is capped at 0.05 s; the sounds do not slow down.
- The gate, side tunnels and barrier are the set's own places. If they are moved, change `BeatD`, `SlamD` and the `Amb…` values.

### Death = fall, get up, then the KillcamWolf_Chaser pair (2026-12-31, evening) — BP saved

**This replaces the old end of the fall** ("the wolf turns, comes back and bites, black").

- **Request:** use the KillcamWolf_Chaser poses when the player falls off the cart, although they start from standing.
- **Backup:** `Saved/Backup/WolfChase_Killcam_20261231_165912/`.
- The sequence itself is not played or edited. Its two paired clips (`Anim_Wolf_Killcam_UE5`, `Anim_Player_Killcam_UE5`) run on this BP's own `WolfSK` and `HeroRider`.
- **Timeline** (seconds after being thrown off; about 8 s to the retry, was 5.7):

  | Time | What happens |
  |---|---|
  | 0–2.1 | Falls, bounces, rolls. The wolf runs past and turns round |
  | 2.1–3.5 (`KcRise`, `KcAt`) | The player pushes up to standing, swaying; the wolf walks back in front |
  | 3.5 | The pair starts: step back, pounce (+0.5), on the back (+1.1), mauled (+2.05) |
  | 6.9 (`KcBlack` 3.42) | Hard cut to black, then the retry |

- **Camera:** the head of the player clip, baked into `KcHP` / `KcHR` (every 0.025 s, in the wolf's space) by `wolf_data.py` from `kc_cam.json`. The clip's neck bends past straight up during the fall, so pitch is limited to 58, and yaw and roll are bridged there. Roll × `KcRoll` 0.6. While mauled it sits 10 further from the muzzle than the clip's head.
- `KcWolf` / `KcBody` place the wolf and the body; the body is visible from +0.28 s, its head is hidden. The camera guard does not push during the pair (it would break the match).
- **Tunables** (`Wolf|Kill`): `KcLight` 6 (light on the wolf's face), `KcDist` 419 (fixed by the clips), `KcPast` 800, `KcEye` 152, `KcEv` (times of the hits, sounds in `KcHit`).
- **Off:** `bKillcam` false = the old bite ending.
- `DbgProbe` now plays the pair beside the cart and logs the bones (`PW`, `PP`). Check script: `kc_chk.py` (camera speed and wolf distance per death), `kc_mix.py` (sound level).
- **PIE:** compile 0/0, no Blueprint runtime errors. Tested deaths at beats 1, 4, 5, 6, 7 (low barrier) and 8 (at the gate), the switch off, and retry → end of the ride. Beat 1 with real keys, the others with the debug drive.
  - No wolf mesh cut open in the pictures. Closest during the mauling: about 7 between the camera and the estimated head surface.
- **Caveats:** not played by a person, sounds not listened to. Beats 4–7 were run before the last camera smoothing; beats 1 and 8 after it.

### Bites only on a failed key, ram at the first shot, slower gaits (2027-01-01) — BP saved

**This replaces the bites, feints, cling pose and gait values of the sections above.**

- **Request:** the wolf snapped all the time. It should bite only when the player fails a key, once. First shot failed = it rams the player. Animations slower, to fit its size.
- **Backup:** `Saved/Backup/WolfChase_BiteOnFail_20270101_130841/` (BP, CLAUDE.md, source files).
- **Bite:** the function `Bite` may only be called after a fail (`BeatFail`, `WmAmb` while `MsD` > 0) and by the old death ending. The jaws shut `BiteHit` 0.31 s after the call, which is also when the hit lands. Log: `[LUCID] WC BITE beat=`.
  - Beats 3 and 8: bite from the side. Beats 4 and 6: bite in passing; with the wrong key the wolf leaps into the player instead, no bite. Beat 7: the barrier hits, no bite.
  - Beat 5: bites inside the paws clip (1.84 open → 2.11 shut), so there is no clip change. Switching to `eurasian_wolf_attack` there put the chest through the camera.
  - The mauling in the killcam (after the second miss) is unchanged.
- **Ram** (`WmRam`, wolf mode 18, beat 1): the leap in `Anim_Wolf_Killcam_UE5` (clip time 0.26 → 1.12), started at `RamFrom` −800, hit at clip time `RamHitU` 0.78 with the root at `RamTo` −580. The wolf then stands still for 3 s, so the second ram comes about 5 s after the first.
- **Cling** (mode 2): same clip held around `ClingU` 1.68 ± `ClingUA` 0.16: front paws up, growling, no snapping. `ClingX` −728.
- **Slower gaits:** `gallop_A2` and `canter_A2` (longer strides) instead of A1, times `AnimSlow` 0.85 (1 = feet match the ground exactly; lower = slower, feet slide a little). Gallop about 1.5 strides/s, was about 2.1. `WRate` = fixed rates for bite, howl, skid, stand. A gait is kept at least `GaitHold` 0.5 s.
- **Checks:** `wcgait.py` prints clip rates, strides per second and the number of bites of the last ride.
- **PIE:** compile 0/0, no Blueprint runtime errors. All keys right = 0 bites. One bite per miss at beats 3, 4, 5, 6, 8; wrong key at 3 and 4; ram twice → fall → killcam with real keys; whole ride with real keys, missing beat 4. Mix: 4 samples at full scale (before the last bite changes).
- **Caveats:** not played by a person, sounds not listened to. During a side bite the legs hold the clip's standing lunge, because the project has no running bite.

### The wolf turns round before the killcam with its own turn clip (2027-01-01, afternoon) — BP + clips saved 14:55

**This replaces the wolf's way back in "Death = fall, get up …" above** (times 0–3.5 s there) and `KcRise` / `KcAt`.

- **Request:** the wolf should come into the killcam more naturally, with a Turn animation if there is one, and not look as if it floats.
- **Backup:** `Saved/Backup/WolfChase_KillTurn_20270101_141712/`.
- **Cause:** it was never above the floor. The body was spun 180° on one point in 0.75 s while the walk/run clips kept playing, so the paws slid.
- The project has no wolf Turn clip (only other skeletons). Two were made from the wolf's own trot and the first frame of `Anim_Wolf_Killcam_UE5`: `/Game/LUCID/WolfChase/Anim/A_WC_WolfTurn_L` and `_R` (2.625 s, 48 fps). The team's clips are not edited.
- **What it does:** runs past, brakes, crouches, comes round with the head first and the spine bent, walks up and stops exactly in the first pose of the killcam pair.
- **Timeline:** thrown off 0, turn starts 1.5, killcam `KcAt` 4.125 (was 3.5), player pushes up from `KcRise` 2.2. Retry about 0.6 s later than before.

**How it works**

- `KtSim` (from `Die`) runs the fall ahead in one go, so the place where the player comes to rest (`KtA`) is known at once. `WmTurn` leads the wolf past it at `KtV0` 860.
- `KtStart` starts the clip. From then on the place and heading come from `KtL` / `KtR` (made together with the clip), set by `KtWolf`. **Clip and arrays belong together:** never change one alone, and don't change the clip's play rate.
- `KtSt` = times of the step sounds.
- **Room:** the turn needs `KtRoom` 900 of open floor ahead. Near the dividing walls (19900–22400 and 31850–33600 along the track) and the foot of the slope (38000) the player is thrown less far forward (`KtDiv`, `KtDivE`; log `TURN room`). If the set is moved, change these values.
- **View:** while getting up the player looks at the wolf: `KtLook` 0.85 (share of the angle), `KtLookP` −13.
- **Off:** `bKillTurn` false = the old spin (then also set `KcAt` 3.5, `KcRise` 2.1).

**Making the clips again** (`Saved/SWB_work`, engine Python)

- `wolf_turn.py` (path, steps, crouch, bend at the top of the file) → `wolf_turn.json`; prints how far each paw moves while down. `wolf_pack.py` → `wolf_clip/`. `wolfrig.py`, `wolf_poses.txt` = the source poses.
- `/Game/LUCID/WolfChase/Tools/BP_WC_AnimTask` writes the keys into a clip: put the text parts into `WStr` and the rest into the `W…` arrays on its CDO, place `BP_WC_AnimTool` in the level, set `bRun`, remove it again. The arrays are emptied after use. The frame rate must be a multiple of the source clip's 24.
- Then `wolf_data.py` for the arrays of the BP.

**Debug** (off): `DbgTurnCam` = upright view of the turn from the player's place; together with `DbgProbe` it logs everything that stands on the track (`MAP`). `kt_chk.py` = paw slip in the game, from the `KT` log lines (`LogFrames`).

**PIE results**

- Compile 0/0 (warnings as errors); no Blueprint runtime errors.
- Deaths at beats 1 (real keys), 4, 5, 6, 7 (slope) and 8, both clips: a paw that is down moves ≤ 0.9 uu, at 20–64 fps. On the slope the paws are about 2–7 above the floor, on flat ground 0–6.
- In the killcam the wolf stays ≥ 154 from the camera until the pounce. Real keys: retry at beat 1 and on.
- Before `KtRoom` the wolf walked through the dividing wall at beats 4 and 6; gone in the pictures.

**Caveats**

- Not played by a person; judged from pictures and numbers, not in motion. Step sounds not listened to.
- Beat 3 was not tried as a death.

### Cart stays on the rails, new mash shot, signal lamps at the ambush (2027-01-01, late afternoon) — BP saved

**This replaces the lane movement, the cling shot (beat 5) and the ambush staging (beats 4, 6) of the sections above**, and the values of `BeatD`, `BeatW`, `BackD`.

- **Request:** the cart left the rails in some shots; the SPACE shot with the wolf clinging to the cart looked funny; at the A/D ambush the player could not tell which way to press.
- **Backup:** `Saved/Backup/WolfChase_RailMashDodge_20270101_150421/`.

**Rails**

- Cause: the old cart slid sideways on a spring. The set has parallel lines (−200, 0, +200) and two real forks (17505 and 29500 along the track, 2195 long), but no track joining the lines anywhere else.
- `RailX` now gives the cart's line from the distance alone: it follows the two forks and five new crossovers. The cart turns with the track (`LnYaw`).
- `RailBuild` lays the missing crossover rails at the start of the ride (660 cube pieces in one instanced mesh, material `MI_SE_Metal`). Runtime only, the set is not edited.
- `XoA` / `XoB` = start / end of each crossover, `FkD` / `FkL` = the forks, `ChD` = last distance at which a beat may choose its line. If the set's track is moved, change these.
- `SwHit`: clack, sparks and a jolt when the cart passes the points.
- A new obstacle entry in `KtDiv` / `KtDivE` (41650–42500: the centre line is blocked there).

**Mash shot (beat 5)**

- The wolf no longer climbs on the cart. It hunts right behind it with its normal gait. The time running out brings it closer (`RrFar` −960 … `RrNear` −590), every press pushes it back (`ClPv`).
- Success: it falls back into the dark. Failure: one bite from behind (`BiteRr`).
- `RrLight` 11 = light on its face.

**Ambush (beats 4, 6)**

- The wolf already stands on its line before the key appears. It only comes out of the side passage when that is on its own side, so it never crosses the free line.
- Two hanging signal lamps (`SigOn`): red over the wolf's line, green over the free one. `SgInt` 46 (light), `SgGlow` 0.9 (lens; higher = looks white), `SgSide`, `SgZ`, `SgBack`.
- The camera looks straight at the fork. Only the right key is shown, on the side to go to (`PrX`; also at beats 3 and 8).
- The cart slows to `ForkV` 1000 before the fork.

**Checks:** `KtMap` (with `DbgProbe` + `DbgTurnCam`) now logs the rails; `railcols.py` turns that into rail positions.

**PIE results**

- Compile 0/0 (warnings as errors), no Blueprint runtime errors.
- Real keys, whole ride, all right: 0 bites, through the gate to the end. Real keys with beats 3 and 6 missed: one bite each, fall, killcam, retry, end.
- Debug drive: no key at 3, 4, 5; wrong key at 3, 4, 6, 7, 8; deaths at 4, 5, 6, 7, 8. The cart was on −200 / 0 / +200 (within 3) at the end of every set of points.
- After the last change (the key ring no longer jumps to the middle while it fades) only beat 4 to the gate was run.

**Caveats**

- Not played by a person; judged from pictures and numbers. Sounds not listened to, mix not measured again.
- Beat 1 (ram, death) was not run again; its code was not changed.

### Every miss = a ram off the cart, then the killcam; the wolf threatens at the ambush (2027-01-01, evening) — BP + threat clip saved

**This replaces the bites, the "first miss = hang on" rule at beats 3, 4, 5, 6, 8, and the still pose at the ambush.**

- **Request:** the wolf should threaten while it waits at the A/D fork. All bite shots become ram shots that throw the player off the cart; the bite itself only comes in the killcam.
- **Backups:** `Saved/Backup/WolfChase_ThreatBite_20270101_161143/` (before all of this), `Saved/Backup/WolfChase_RamAll_20270101_171526/` (sources before the rams).

**Threat pose** (beats 4, 6, wolf mode 7)

- New clip `/Game/LUCID/WolfChase/Anim/A_WC_WolfThreat` (3 s loop): roars with the head shaking, lifts a paw and slams it down, crouches, roars again. Made by `wolf_threat.py`, written with `BP_WC_AnimTask`. Clip id 9, rate `WRate[9]` 1.4. No team clip was edited.

**Rams** (`bRamAll` true, category `Wolf|Ram`; functions `RamGo` and `WmRam`, wolf mode 18, `RmK` = kind)

| Beat | `RmK` | What happens |
|---|---|---|
| 3, 8 (beside the cart) | 1 | Drops back a little, leaps in at `RamYaw` 32 degrees, player thrown off on the other side |
| 4, 6 (ambush) | 2 | No key or wrong key: the cart goes onto the wolf's line, it leaps head-on. Short black-out at the hit; behind it the wolf is moved to the other side |
| 5 (SPACE) | 0 | Gathers itself behind the cart and leaps, like the first shot |
| 1 (start) | -1 | Unchanged: first ram = hit, second = thrown off |
| 7 (barrier) | none | Unchanged: the barrier hits, first time = hangs on |

- One ram at beats 3, 4, 5, 6, 8 = off the cart at once (rule in `Miss`). To give a second chance again, change that condition.
- The leap is the one in `Anim_Wolf_Killcam_UE5`. `RamUb` 0.34 / `RamUs` 0.3 = clip time where it starts from behind / from the side (lower = longer wind-up). `RamLeap` 220 = length of the head-on leap.
- Beat 5 now starts at 21700 (`BeatD`), its retry point is 20600 (`BackD`).
- **Kept but switched off:** `bGrip` (the wolf bites the player's arm and shakes it, `Gb...` values, `M_WC_Blood`, `MI_WC_Blood`). To see it: `bRamAll` false and `bGrip` true. Both false = the older quick bites.

**PIE results**

- Compile 0/0 (warnings as errors), no Blueprint runtime errors.
- Ram, fall, killcam and retry seen at beats 3, 4 (no key); 5, 6, 8 tested up to the killcam, 6 and 8 with the wrong key. 0 bites logged in all of them.
- Real keys: beat 3 missed: ram, fall, killcam, back on the cart. Beat 1 never pressed: two rams, fall, retry. All keys right up to beat 7: no ram, no bite.
- Beat 7 to the gate and beat 8 to the end of the ride, all right, with the debug drive.

**Caveats**

- Not played by a person; judged from pictures and the log. Sounds not listened to, mix not measured again.
- One mistake now costs about 10 s (fall, killcam, retry), so the ride is harder than before.

### The rams of the 15:45 version at every former bite (2027-01-01, night) — BP saved

**This replaces the ram poses of the section above** (diagonal side ram, head-on ram with the killcam leap). Still valid from there: the threat pose, one ram = off the cart → killcam, beats 1 and 7 unchanged.

- **Request:** use the rams of the "rails / mash / signal lamps" version (saved 15:45) and put them wherever that version still had a bite.
- **Backup:** `Saved/Backup/WolfChase_RamOld_20270101_180210/`.

| Beat | Ram now |
|---|---|
| 3, 8 (beside the cart) | The wolf falls back behind the cart and does the same straight chest leap as the first shot |
| 5 (SPACE) | The same leap from behind |
| 4, 6 (ambush) | The flying leap from the front (wolf mode 9, gallop leap), for no key as well as the wrong key |

- At beats 3, 5 and 8 the player is thrown off as in the first shot; at 3 and 8 away from the wolf's side.
- **Different from 15:45 at the ambush:** there the leap went over the ducking player without touching. Now the player does not duck, the leap is lower (`RamLeapH` 150, was `LeapH` 285) and the chest hits at `RamHitD` 540 before the wolf's place. About 0.1 s black hides the wolf passing over the player (`RmH`, `RmL`, `RmP0` in `Die` / `WmTurn`).
- **Values:** `RamYaw` 0, `RamUb` 0.26, `RamUs` 0.14 (lower = longer wind-up). `bRamHead` true = the head-on ram of the section above instead of the flying leap.
- **PIE:** compile 0/0 (warnings as errors), no Blueprint runtime errors, no bites logged.
  - Debug drive: misses at 3, 4, 5, 8 and the wrong key at 6, each up to the killcam; retry seen at 5.
  - Real keys: beat 4 missed: ram, fall, killcam, back on the cart, twice. First shot never mashed: two rams, fall, killcam, retry. Whole ride all right: no ram, no bite, done at 40.4 s.
- **Caveats:** not played by a person, judged from pictures and the log; sounds not listened to.

### Side slam beside the cart, two hits to fall (2027-01-01, late night) — BP saved

**This replaces two things of the sections above:** "one ram = off the cart", and the chest leap from behind at beats 3 and 8.

- **Request:** the wolf should ram from the side, and it should take two hits to fall, as before.
- **Backup:** `Saved/Backup/WolfChase_SideRam_20270101_185943/`.
- **Rule** (`Miss`): first miss = nearly thrown off, hangs on, the ride goes on. Second miss in the same run = thrown off, killcam, retry (the count starts again). `bRamOnce` true = one ram is enough.
- **The start shot counts on its own** (fixed 2027-01-01, 19:3x, `St1`): `Misses` goes back to 0 when the cart starts. Before, a ram during the SPACE start was carried over, so the first A/D miss after it already threw the player off (seen in the user's own play log). Two rams during the start still mean a fall. Backup: `Saved/Backup/WolfChase_TwoMiss_20270101_192702/`. Real keys: start ram, beat 3 missed = hangs on, beat 4 missed = fall; never mashing = two rams, fall, retry.

| Beat | Ram | After a first hit |
|---|---|---|
| 3, 8 (beside the cart) | New `WmSlam` (mode 10): swings out, slams in sideways with the shoulder | bounces off and drops back |
| 5 (SPACE) | Chest leap from behind, unchanged | lands and drops back (mode 16) |
| 4, 6 (ambush) | Flying leap from the front, unchanged | presses on the player for `RamPress` 0.15 s, then bounds over (`RamOverH` 330) |

- **Side slam values:** `RmT1` 0.24 (wind-up), `RmT2` 0.46 (hit, s after the miss), `RmSo` 330 / `RmSi` 184 (distance to the side at the wind-up / at the hit; smaller = closer), `RmSx` 70 (forward shift).
- After a first hit at beat 5 the wolf may start for the second ambush out of mode 16 (`St2`), and the cart gets no boost. Otherwise it was still behind the cart when the A/D key came up.
- **PIE:** compile 0/0 (warnings as errors), no Blueprint runtime errors, no bites logged.
  - Debug drive: first hit at 3, 4, 5, 6, 7, 8; second hit (fall, killcam) at 4, 6, 8; fall at 5 and 7 too.
  - Real keys: beats 3 and 5 missed: hang, fall, killcam, back on the cart; beat 5 missed once more: hang, then beats 6-8 right. Whole ride all right: no ram, done at 40.5 s.
- **Caveats:** not played by a person, judged from pictures and the log; sounds not listened to.

### Climbing aboard, no more warp to the ambush, head follows the player, sparks and props (2027-01-01, 21:27) — BP, anim blueprint, clip, effects and 2 sounds saved

**This replaces the way the wolf gets to the ambush (beats 4, 6).** Beats, misses, rams and the killcam are unchanged.

- **Request:** a cool animation for getting on the cart; the wolf sometimes vanished and then popped up ahead; its head should follow the player at the ambush; Niagara sparks and set dressing.
- **Backup:** `Saved/Backup/WolfChase_Board_20270101_194141/`.

**Boarding** (`BoardGo` / `BoardTick` / `BoardHit` / `BoardBody`, off: `bBoard` false)

- Walk up, left hand takes the pump, foot up, right hand follows, look up into the tunnel, then SPACE. Own clip `Anim/A_WC_Board`, made by `board_make.py` (also writes the eye path `board_cam.json`). Clip and eye path belong together. `BdRate` .72 = speed.
- While the cart stands its lamp only glows (`LanIdle` .08), otherwise the SPACE ring is hard to read. `FaceLight` is set to 0 in `WolfInit`; its class default lit the whole cart white.
- New steps, growl and a little wind while the wolf walks up to the standing cart (`ApVol` 1.6). Before, that part was silent for about 7 s.

**Overtaking** (`WmOvt` mode 5, `WmCome` mode 6)

- The wolf now passes the cart in plain view, runs ahead, turns with the `A_WC_WolfTurn` clip and stands under the red lamp. It is never moved while it can be seen.
- It passes on the side it is already running on; crossing behind the cart filled the screen with fur. `OvNear` 300 = smallest distance to the side, `OvMax` 2700 = top speed.

**Head** (`HeadLook`, off: `bHeadLook` false)

- `Anim/ABP_WC_Wolf` turns neck and head toward the camera in the standing modes. `HdMax` 72, `HdSp` 5.

**Effects and props**

- `FX/NS_WC_Sparks`, `NS_WC_Grind`, `NS_WC_Dust`, `NS_WC_Debris`, `M_WC_Dust`, `M_WC_Rubble`; sounds `S_WC_Zap`, `S_WC_Smash` (`fx_synth.cs`). Off: `bFx` false.
- Sparks at the wheels, at hits and at the gate; torn cables that spit sparks (`CbD`, `CbS`); dust and rubble from the ceiling (`CeilMin` / `CeilMax`).
- Sparks are kept `FxMin` 520 from the eye and the flash is turned down close by (`FxNear`), otherwise they look like white blades.
- 18 barrels and crates (`PpD` / `PpY` / `PpK`) that the wolf knocks over while overtaking. Built at runtime, the set is not edited. Off: `bProps` false.

**Helpers:** `wcrec.ps1 -Start '<regex>'` waits for a log line. Read `wolf_mix.wav` only after the log says `WC done`.

**PIE results**

- Compile 0/0 (warnings as errors), no Blueprint runtime errors from this BP.
- Real keys, all right: to the end, 0 bites. That ride was before the last changes (dust, passing side, sparks, lamp, approach sound).
- Real keys after the passing-side fix: beats 4 and 6 missed = hang, fall, killcam, back on the cart, then to the end. Late at the start and beat 3 or 4 missed = hang, then to the end. Debug drive: wrong key at 6.
- Mix: 4 samples at full scale in the whole ride. `ApVol` was raised from 1 to 1.6 after that recording.

**Caveats:** not played by a person, sounds not listened to. The laptop dropped to a few fps in some runs, so motion was judged from pictures.
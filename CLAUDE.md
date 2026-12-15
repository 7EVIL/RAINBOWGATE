# CLAUDE.md — LUCID notes (Claude Code)

Project rules live in `AGENTS.md` (no git commit, no stash, back up before editing, Blueprint first, `[LUCID]` log prefix, no fog).
In this environment the project is at `D:\RAINBOWGATE`, the Unreal MCP is `http://127.0.0.1:8000/mcp` (server `unreal-mcp`), and git is not on PATH
(`C:\Users\blaxk\AppData\Local\GitHubDesktop\app-3.7.1\resources\app\git\cmd\git.exe`).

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

### Assumptions and caveats

- The ceiling is taken to be the water surface (z 9306), and the whale is not checked above it.
- Fish (246 actors) are excluded from the validation sweep.
- The path is shaped for the existing geometry, so neither roll nor scaling was needed.
- No other cutscene trigger was found along the walk to TRG_WhaleDeck. A real keyboard walk from the tunnel entrance was not tested; only the trigger and the input restore were checked.

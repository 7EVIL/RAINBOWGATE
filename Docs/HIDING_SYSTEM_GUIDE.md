# RainbowGate — Locker Hiding System Guide

คู่มือสำหรับทีมดีไซน์และจัดฉากในการปรับค่า, วางตู้ซ่อน, และทดสอบระบบ Locker Hiding ใน `RainbowGate` (UE 5.8.3)

> **หมายเหตุ:** พารามิเตอร์ทั้งหมดของระบบซ่อนตู้ (ระยะ, โอกาส, ดาเมจ, ความเร็วประตู, มุมกล้อง, เสียง, แอนิเมชัน, UI) ออกแบบมาให้ปรับผ่าน **`DA_RBGHideConfig_Default`** และ Blueprint ได้ทั้งหมดโดยไม่ต้องแก้โค้ด

---

## 1. Asset หลักของระบบ (`Content/Game/Hiding/`)

| Asset | หน้าที่ |
|---|---|
| `DA_RBGHideConfig_Default` | **DataAsset กลาง** สำหรับปรับค่าทั้งหมดของระบบ (เปิด/ปิดระบบ, Case A/B/C, ดาเมจ, เสียง, แอนิเมชัน, กล้อง) |
| `BP_RBGLockerHideSpot` | Blueprint ตู้ซ่อนที่นำไปวางในฉากได้ทันที (มีจุด `PlayerInsidePoint`, `PlayerExitPoint`, `AIStandPoint`, และ `DoorPivot`) |
| `WBP_LockerSlitOverlay` | UI Overlay ตอนซ่อนอยู่ในตู้ (เปลี่ยนภาพ/ดีไซน์ได้เลย) |

---

## 2. การปรับค่าผ่าน `DA_RBGHideConfig_Default`

เปิด `/Game/Game/Hiding/DA_RBGHideConfig_Default` เพื่อปรับค่าต่างๆ:

- **Master Toggle**
  - `bEnableLockerHidingSystem`: เปิด/ปิดระบบซ่อนตู้ทั้งเกม
- **Interaction & Camera**
  - ระยะตรวจจับตู้ (`InteractTraceDistance`), ความเร็วในการเข้า/ออกตู้, มุมหันกล้องซ้าย-ขวา/ก้ม-เงยตอนอยู่ในตู้ (`InsideViewYawLimit`, `InsideViewPitchLimit`)
  - ความเร็วและมุมเปิดประตูตู้ (`LockerDoorOpenAngle`, `LockerDoorSwingSpeed`)
- **AI Cases (ทำงานกับ `Enemy_Pawn` และ `Enemy_Pawn_Moon`)**
  - **Case A (ไล่ใกล้ + เห็นผู้เล่นเข้าตู้):** AI เดินมาหน้าตู้ (`AIStandPoint`), เปิดประตู, ดึงผู้เล่นออก
  - **Case B (ไล่ใกล้ + ไม่เห็นตอนเข้าตู้):** AI ไปจุดที่เห็นล่าสุดแล้วสุ่มเดินเปิดเช็กตู้ในรัศมีโดยไม่ซ้ำใบเดิม (ผู้เล่นแอบออกหนีได้ระหว่าง AI เช็กใบอื่น; จะล็อกเฉพาะตอน AI กำลังเปิดใบที่ผู้เล่นซ่อนอยู่)
  - **Case C (เดินตรวจปกติ ไม่ได้ไล่):** มีโอกาสสุ่มแวะเปิดเช็กตู้ใกล้เคียงเป็นระยะ
- **Pull-Out Outcome (ตอนโดนดึงออกจากตู้)**
  - `PullOutDamage` (ค่าเริ่มต้น `50.0`): ดาเมจที่ผู้เล่นโดนเมื่อถูกลากออก
  - `PullOutOutcome` (`DamageOrKillOnLethal` เป็นค่าเริ่มต้น): ถ้าเลือดเหลือ `<= 0` จะเข้า Kill/Killcam ทันที; ถ้ารอด AI จะกลับมาไล่ต่อ
  - `CaseCFoundOutcome` (`PullOutImmediately` เป็นค่าเริ่มต้น): พฤติกรรมเมื่อ AI เจอผู้เล่นระหว่างสุ่มเช็กแบบ Case C
- **Audio / Animation / FX**
  - เปลี่ยน Sound Cue / Montage / Camera Shake / Overlay Widget ได้โดยตรงในหมวด Assets ของ DataAsset

---

## 3. การวางตู้เพิ่มในฉาก

1. ลาก `Content/Game/Hiding/BP_RBGLockerHideSpot` ลงในเลเวล
2. หันหน้าตู้ให้ลูกศร `PlayerExitPoint` และ `AIStandPoint` หันออกทางด้านหน้าตู้บนพื้นที่ที่มี NavMesh
3. ตู้จะลงทะเบียนกับระบบอัตโนมัติเมื่อเริ่มเกม (ไม่ต้องลิงก์ reference ด้วยมือ)

---

## 4. การควบคุมและการทดสอบใน PIE (`Level_WP_WP`)

- **เข้า / ออกตู้:** เล็งไปที่ตู้ในระยะแล้วกด **คลิกซ้าย (`LMB`)** หรือปุ่ม **`E`**
- **Console Commands (เปิดด้วยปุ่ม `~` ระหว่างเล่น PIE):**
  - `rbg.Hide.GoTest` — วาร์ปเข้าห้องทดสอบ `DEV_LockerHideTestZone` (อยู่ในโซนลับของ `Level_WP_WP`)
  - `rbg.Hide.WarpAI` — เรียก/ย้าย `Enemy_Pawn_Moon` เข้ามาในห้องทดสอบ
  - `rbg.Hide.Enable 0` / `1` — ปิด/เปิดระบบซ่อนตู้ชั่วคราวระหว่างเทสต์
  - `rbg.Hide.Debug 0` / `1` — เปิด/ปิดข้อความ debug ของระบบ
# How to measure your daily readings

> **Research prototype.** Not clinically validated and not medical advice. The alert limits in this app are placeholders that have not been clinically reviewed. Follow your discharge summary and your doctor's instructions first. **In an emergency, contact emergency services.**

## General rules (all readings)
- Measure **once a day, at the same time**, ideally at your check-in time.
- Sit quietly for **5 minutes** first. Do not measure straight after exercise, a hot drink, a bath, smoking or a heavy meal.
- Use your own device and follow its manual. Record the number the device shows.
- **If you could not measure, tap "Not measured". Do not guess or copy yesterday's number.**
- If a reading looks wrong, rest 1 minute and measure once more. Record the second reading.
- The app can only restate your discharge instructions. It cannot tell you to change your medicines.

## Temperature (`temp_c`, in °C)
1. Wait 30 minutes after eating, drinking hot or cold drinks, or exercise.
2. Use the same thermometer and the same method every day (mouth, ear or forehead). Clean it before use.
3. Wait for the beep and record the value in °C. If your thermometer shows °F, switch it to °C or convert before entering.

## Heart rate (`heart_rate`, beats per minute)
1. Use the pulse shown by your blood pressure monitor or finger oximeter while resting.
2. Without a device: place two fingers on the inside of your wrist, count beats for 30 seconds, and multiply by 2.

## Oxygen level (`spo2`, in %)
1. Rest your hand on a table at chest height. Keep it warm and still.
2. Remove nail polish or artificial nails from the finger you use.
3. Clip the oximeter on, wait until the number is steady (about 30 seconds), and record it.
4. If the reading will not settle, warm your hand and try again.

## Blood pressure (`systolic` / `diastolic`, in mmHg)
1. Sit with your back supported, feet flat, and your arm resting at heart level.
2. Put the cuff on your bare upper arm as shown in the device manual.
3. Do not talk or move during the reading.
4. Record the **top number as `systolic`** and the **bottom number as `diastolic`**.
5. Use the same arm every day.

## Breathing rate (`resp_rate`, breaths per minute)
1. Sit at rest. Ask someone to count, or count quietly without trying to change your breathing.
2. Count how many times your chest rises in **60 seconds**. One rise and fall is one breath.

## Weight (`weight_kg`, in kg)
1. Weigh yourself in the **morning**, after using the toilet and before eating or drinking.
2. Use the same scale on a flat hard floor, in similar light clothing.
3. Record in kg to one decimal place.

## What the app does with your readings
| Reading | Limits used by the app (placeholders) |
|---|---|
| `temp_c` | 38.0 °C or above: amber |
| `heart_rate` | below 50 or 100 and above: amber; 130 and above: red |
| `spo2` | below 94: amber; below 90: red |
| `systolic` | below 100: amber; below 90: red |
| `resp_rate` | 21 and above: amber; 25 and above: red |
| `diastolic` | shown and trended only |
| `weight_kg` | Heart failure plans only: gain of 2 kg or more over 3 days: amber |
| Missing readings | No readings for 2 or more days in a row: amber |

Source of truth: `docs/vitals_reference.csv` and `docs/safety_rules.csv`.

- **Red**: the app shows "Contact your doctor or emergency services now" and alerts the care team.
- **Amber**: the app asks you to call your clinic and alerts the care team.
- Your readings are shared with your care team only as described in the app's privacy notice.
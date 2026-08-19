# 🏃 Subway Surfer Body Control

**Play Subway Surfers with your body.** Your webcam watches you and presses the arrow keys for you.

| You do this | Game does this |
|---|---|
| 🦘 Jump | Jump |
| 🧎 Crouch | Roll |
| 👈 Step left | Move left |
| 👉 Step right | Move right |

No game modding. It just presses real arrow keys — so it also works for **Temple Run**, **Crossy Road**, and any arrow-key game.

---

## ⚡ Get it running (3 steps, ~5 minutes)

### Step 1 — Install Python

Skip this if you already have Python.

| | |
|---|---|
| **Windows** | [Download Python](https://www.python.org/downloads/) → run the installer → ✅ **tick "Add python.exe to PATH"** (very important) |
| **Mac** | [Download Python](https://www.python.org/downloads/) → run the installer |

> Python **3.10 – 3.13** all work.

### Step 2 — Download this project

Click the green **`< > Code`** button at the top of this page → **Download ZIP** → unzip it.

<sup>Or if you know git: `git clone https://github.com/Jaideep2k/subway-surfer-body-control.git`</sup>

### Step 3 — Run it

| | |
|---|---|
| **Windows** | Double-click **`run.bat`** |
| **Mac** | Open the folder in Terminal and run `bash run.sh` |

That's it. The first run downloads what it needs (2–3 min). After that it starts instantly.

> 💡 Windows may show *"Windows protected your PC"* → click **More info** → **Run anyway**. That's just because the file isn't signed.

---

## 🎮 How to play

1. Open the game — **[Subway Surfers on Poki](https://poki.com/en/g/subway-surfers)** (free, in your browser).
2. **Click on the game once** so it has keyboard focus. ← *the #1 reason it "doesn't work"*
3. Start the run.
4. Stand **~2.5 metres back** so your **whole body** is in the camera, and **hold still for 1 second** while it calibrates.
5. Go.

**Keys:** `Q` = quit · `C` = recalibrate

---

## 😩 Not working?

| Problem | Fix |
|---|---|
| Camera window opens, but the game ignores me | Click on the game window once, then jump. The script types into whatever window is in front. |
| Still nothing | Some browser games use WASD. Run `run.bat wasd` (Windows) or `bash run.sh wasd` (Mac). |
| Nothing at all, even on a text box | Windows blocks it. Close the window, **right-click `run.bat` → Run as administrator**. |
| It triggers when I'm standing still | Move further back so your full body is in frame, then press `C` to recalibrate. |
| Nothing happens when I jump | Jump higher, or lower `JUMP_T` in `main.py` (see below). |
| `python is not recognized` | Python isn't on PATH. Reinstall it and tick **"Add python.exe to PATH"**. |
| Black camera window | Another app is using the webcam (Zoom, Teams, OBS). Close it. |
| Wrong camera | Windows: `set CAM=1` then `run.bat`. Mac: `CAM=1 bash run.sh`. |

**Want to check if keys are being sent at all?** Run `run.bat test` (Windows) or `bash run.sh test` (Mac), then click on [keycode.info](https://keycode.info) — you'll see the arrows fire.

---

## 🎚️ Make it easier / harder

Open `main.py` in any text editor ([VS Code](https://code.visualstudio.com/) is the nice one) and change these numbers near the top:

| Setting | What it does | Lower = |
|---|---|---|
| `JUMP_T` | how high you must jump | easier to jump |
| `DUCK_T` | how low you must crouch | easier to roll |
| `LANE_ENTER` | how far you step sideways | easier to switch lanes |
| `COOLDOWN` | pause between jumps | faster reactions |

Want to see the tracking without it pressing keys? `set SEND_KEYS=0` then `run.bat`.

---

## 🔧 Prefer the terminal?

```bash
git clone https://github.com/Jaideep2k/subway-surfer-body-control.git
cd subway-surfer-body-control
pip install -r requirements.txt
python main.py
```

---

## 🧠 How it works

[MediaPipe](https://ai.google.dev/edge/mediapipe) finds 33 body points in each webcam frame. The script tracks your **hip centre**:

- Hip rises past a threshold → **Up arrow**
- Hip drops → **Down arrow**
- Hip moves sideways past a threshold → **Left / Right arrow**

Every threshold is measured as a fraction of **your own torso and shoulder width**, so it works whether you're tall, short, close, or far. Lane changes use hysteresis (separate enter/exit thresholds), so one hop = exactly one keypress instead of a stuttering mess.

**Files:** `main.py` (the game logic) · `tracker.py` (MediaPipe wrapper that works on both old and new versions)

---

## 📄 License

MIT — do whatever you want with it.

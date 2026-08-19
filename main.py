"""
SUBWAY SURFER BODY CONTROL — play the real game with your body.
Open Subway Surfers (poki.com browser version or BlueStacks), click the game
window once so it has keyboard focus, run this, stand ~2.5m back.

  step LEFT / RIGHT  -> lane change (Left / Right arrow)
  JUMP               -> Up arrow
  CROUCH             -> Down arrow (roll)

Stand still for a second at start — it calibrates your neutral position.
Keys: q quit | c recalibrate
Env: CAM (index or video path) | HEADLESS=1 | MAX_FRAMES=N | SEND_KEYS=0 (demo,
     no keystrokes sent)
"""
import os
import time

import cv2
import numpy as np
import tracker

W, H = 1280, 720

CALIB_FRAMES = 40        # frames of standing still to lock the baseline
JUMP_T = 0.32            # hip rise (fraction of torso length) that = jump
DUCK_T = 0.30            # hip drop (fraction of torso length) that = crouch
NEUTRAL_T = 0.15         # must come back within this band to re-arm jump/duck
LANE_ENTER = 0.60        # sideways offset (fraction of shoulder width) to
LANE_EXIT = 0.40         #   enter / leave a side lane (hysteresis)
COOLDOWN = 0.35          # min seconds between two vertical actions
LOST_RESET = 2.0         # seconds without a body -> recalibrate

# --- keyboard output (guarded: works everywhere, sends keys where it can) ---
# Games/browsers are picky about synthetic keys. The reliable recipe on
# Windows is native SendInput with SCAN CODES + the EXTENDED flag for arrow
# keys (without it the scancode maps to the NUMPAD arrows, which browsers
# ignore / NumLock turns into digits — the classic "script presses but game
# does nothing" bug). We do that via ctypes, no extra packages needed.
# KEYS=wasd remaps to W/A/S/D (Poki games accept both) if arrows still fail.
import sys

SEND_KEYS = os.environ.get("SEND_KEYS", "1") != "0"
KEY_HOLD = float(os.environ.get("KEY_HOLD", "0.10"))   # seconds key stays down
USE_WASD = os.environ.get("KEYS", "arrows").lower() == "wasd"

_kb, _kb_name = None, "DEMO (no keys)"

if SEND_KEYS and sys.platform == "win32":
    import ctypes

    _SC = {  # PC/AT scan codes; arrows need the extended-key flag
        "up": (0x48, True), "down": (0x50, True),
        "left": (0x4B, True), "right": (0x4D, True),
        "w": (0x11, False), "a": (0x1E, False),
        "s": (0x1F, False), "d": (0x20, False),
    }
    _KEYEVENTF_SCANCODE, _KEYEVENTF_EXTENDED, _KEYEVENTF_KEYUP = 0x8, 0x1, 0x2
    _ULP = ctypes.POINTER(ctypes.c_ulong)

    class _KI(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("dwExtraInfo", _ULP)]

    class _IU(ctypes.Union):
        _fields_ = [("ki", _KI), ("pad", ctypes.c_ubyte * 32)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("u", _IU)]

    _VK = {"up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
           "w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44}

    def _send(key, up, mode):
        """mode 'scan' = scancode events (games), 'vk' = virtual-key events
        (what a normal keyboard driver produces — browsers always take it)."""
        sc, ext = _SC[key]
        if mode == "scan":
            flags = _KEYEVENTF_SCANCODE | (_KEYEVENTF_EXTENDED if ext else 0)
            vk = 0
        else:
            flags = _KEYEVENTF_EXTENDED if ext else 0
            vk, sc = _VK[key], sc                  # both filled: max compat
        if up:
            flags |= _KEYEVENTF_KEYUP
        inp = _INPUT(type=1)                       # INPUT_KEYBOARD
        inp.u.ki = _KI(vk, sc, flags, 0, None)
        n = ctypes.windll.user32.SendInput(1, ctypes.byref(inp),
                                           ctypes.sizeof(_INPUT))
        if n != 1:                                 # 0 = Windows blocked it
            print("[warn] SendInput BLOCKED (close this terminal and "
                  "re-open it as Administrator)", flush=True)

    class _WinKeys:
        mode = os.environ.get("KEYMODE", "vk")     # 'vk' default: most compat

        def keyDown(self, k):
            _send(k, up=False, mode=self.mode)

        def keyUp(self, k):
            _send(k, up=True, mode=self.mode)

    _kb = _WinKeys()
    _kb_name = f"LIVE KEYS (SendInput/{_kb.mode})"
elif SEND_KEYS:
    try:
        import pydirectinput as _kb
        _kb.PAUSE = 0
        _kb_name = "LIVE KEYS (directinput)"
    except Exception:
        try:
            import pyautogui as _kb
            _kb.PAUSE = 0
            _kb_name = "LIVE KEYS (pyautogui)"
        except Exception:
            _kb = None

_REMAP = {"up": "w", "down": "s", "left": "a", "right": "d"}


def press(key):
    """Send an arrow (or WASD) key to the focused window; log to stdout."""
    print(f"[action] {key.upper()}  t={time.time():.2f}", flush=True)
    if _kb is None:
        return
    if USE_WASD:
        key = _REMAP.get(key, key)
    try:
        _kb.keyDown(key)
        time.sleep(KEY_HOLD)
        _kb.keyUp(key)
    except Exception:
        pass


def body_state(lm):
    """(hip_center x, y, torso length, shoulder width) or None if not visible."""
    need = (11, 12, 23, 24)                      # shoulders + hips
    for i in need:
        if (getattr(lm[i], "visibility", 1) or 1) < 0.5:
            return None
    sx = (lm[11].x + lm[12].x) / 2
    sy = (lm[11].y + lm[12].y) / 2
    hx = (lm[23].x + lm[24].x) / 2
    hy = (lm[23].y + lm[24].y) / 2
    torso = float(np.hypot(hx - sx, hy - sy))
    shoulder_w = float(abs(lm[11].x - lm[12].x))
    if torso < 1e-4 or shoulder_w < 1e-4:
        return None
    return hx, hy, torso, shoulder_w


def glow(frame, draw_fn):
    """House-style glow: draw on black, blur, additive blend."""
    overlay = np.zeros_like(frame)
    draw_fn(overlay)
    frame[:] = cv2.add(frame, cv2.GaussianBlur(overlay, (0, 0), 9))
    frame[:] = cv2.add(frame, overlay)


def big_text(frame, text, y, color=(255, 255, 255), scale=2.0):
    size = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, scale, 5)[0]
    cv2.putText(frame, text, ((W - size[0]) // 2, y),
                cv2.FONT_HERSHEY_DUPLEX, scale, (0, 0, 0), 12)
    cv2.putText(frame, text, ((W - size[0]) // 2, y),
                cv2.FONT_HERSHEY_DUPLEX, scale, color, 5)


def key_test():
    """`python main.py test` — no camera. Gives you 5s to click the game
    (or keycode.info), then fires arrows with BOTH injection modes, labeled,
    so you can see which one lands. Ctrl+C stops early."""
    print(f"[test] backend: {_kb_name} | hold {KEY_HOLD}s | "
          f"{'WASD' if USE_WASD else 'arrows'}", flush=True)
    for i in (5, 4, 3, 2, 1):
        print(f"[test] click the TARGET WINDOW now... {i}", flush=True)
        time.sleep(1)
    modes = ["vk", "scan"] if hasattr(_kb, "mode") else [None]
    for mode in modes:
        if mode:
            _kb.mode = mode
            print(f"[test] --- mode: {mode} ---", flush=True)
        for k in ("up", "down", "left", "right") * 2:
            press(k)
            time.sleep(0.8)
    print("[test] done. Tell Claude which mode showed keys.", flush=True)


def main():
    src = os.environ.get("CAM", "0")
    cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, H)
    headless = bool(os.environ.get("HEADLESS"))
    max_frames = int(os.environ.get("MAX_FRAMES", 0))
    frames = 0

    calib = []               # (hx, hy) samples during calibration
    base_x = base_y = None   # neutral hip position
    lane = 0                 # -1 left, 0 center, +1 right (as you see yourself)
    armed = True             # vertical trigger re-armed (back in neutral band)
    last_vert = 0.0
    last_seen = time.time()
    flash = None             # (text, color, until)

    with tracker.Pose(min_detection_confidence=0.6,
                      min_tracking_confidence=0.5) as pose:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)               # mirror view
            frame = cv2.resize(frame, (W, H))
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            now = time.time()

            state = None
            if res.pose_landmarks:
                tracker.draw_pose(frame, res.pose_landmarks,
                                  color=(60, 200, 255))
                state = body_state(res.pose_landmarks.landmark)

            if state is None:
                if now - last_seen > LOST_RESET and base_x is not None:
                    print("[info] body lost - recalibrating", flush=True)
                    calib, base_x, base_y, lane = [], None, None, 0
                big_text(frame, "STAND BACK - FULL BODY IN FRAME",
                         H // 2, (0, 240, 255), 1.3)
            else:
                last_seen = now
                hx, hy, torso, shoulder_w = state

                if base_x is None:                       # --- calibrating ---
                    calib.append((hx, hy))
                    done = len(calib) / CALIB_FRAMES
                    if len(calib) >= CALIB_FRAMES:
                        xs, ys = zip(*calib)
                        base_x, base_y = float(np.median(xs)), float(np.median(ys))
                        print(f"[info] calibrated base=({base_x:.3f},{base_y:.3f})",
                              flush=True)
                        flash = ("GO!", (120, 255, 120), now + 1.0)
                    big_text(frame, "STAND STILL - CALIBRATING",
                             H // 2 - 40, (0, 240, 255), 1.5)
                    bw = int((W - 400) * min(1.0, done))
                    cv2.rectangle(frame, (200, H // 2 + 20),
                                  (200 + bw, H // 2 + 50), (0, 240, 255), -1)
                else:                                    # --- playing ---
                    dy = (base_y - hy) / torso           # + = you went UP
                    dx = (hx - base_x) / shoulder_w      # + = you moved right

                    # vertical: jump / duck with re-arm + cooldown
                    if abs(dy) < NEUTRAL_T:
                        armed = True
                    if armed and now - last_vert > COOLDOWN:
                        if dy > JUMP_T:
                            press("up")
                            flash = ("JUMP!", (120, 255, 160), now + 0.5)
                            armed, last_vert = False, now
                        elif dy < -DUCK_T:
                            press("down")
                            flash = ("ROLL!", (80, 170, 255), now + 0.5)
                            armed, last_vert = False, now

                    # lanes: 3 zones with hysteresis, one keypress per hop
                    target = lane
                    if lane == 0:
                        if dx > LANE_ENTER:
                            target = 1
                        elif dx < -LANE_ENTER:
                            target = -1
                    else:
                        if abs(dx) < LANE_EXIT:
                            target = 0
                        elif dx > LANE_ENTER:
                            target = 1
                        elif dx < -LANE_ENTER:
                            target = -1
                    while target != lane:
                        step = 1 if target > lane else -1
                        press("right" if step > 0 else "left")
                        flash = ("RIGHT >" if step > 0 else "< LEFT",
                                 (0, 240, 255), now + 0.5)
                        lane += step

                    # HUD: lane boxes
                    def hud(ov):
                        bw2, bh, gap = 110, 60, 14
                        x0 = W // 2 - (3 * bw2 + 2 * gap) // 2
                        for i, ln in enumerate((-1, 0, 1)):
                            x = x0 + i * (bw2 + gap)
                            col = (0, 240, 255) if ln == lane else (70, 70, 70)
                            th = -1 if ln == lane else 2
                            cv2.rectangle(ov, (x, H - bh - 20),
                                          (x + bw2, H - 20), col, th)
                    glow(frame, hud)

            if flash and now < flash[2]:
                big_text(frame, flash[0], H // 3, flash[1], 3.0)
            elif flash and now >= flash[2]:
                flash = None

            if base_x is not None:
                mode = _kb_name
                cv2.putText(frame, f"{mode}  |  focus the game window",
                            (20, 40), cv2.FONT_HERSHEY_DUPLEX, 0.8,
                            (200, 200, 200), 2)

            if not headless:
                cv2.imshow("Subway Surfer Body Control", frame)
                k = cv2.waitKey(1) & 0xFF
                if k == ord('q'):
                    break
                if k == ord('c'):
                    calib, base_x, base_y, lane = [], None, None, 0
            frames += 1
            if max_frames and frames >= max_frames:
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    argv = [a.lower() for a in sys.argv[1:]]
    if "wasd" in argv:
        USE_WASD = True
    if "vk" in argv and hasattr(_kb, "mode"):
        _kb.mode = "vk"
    if "scan" in argv and hasattr(_kb, "mode"):
        _kb.mode = "scan"
    if "test" in argv or os.environ.get("TEST_KEYS"):
        key_test()
    else:
        main()

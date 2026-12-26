import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import time

import cv2
import numpy as np

# --- Settings you can customise ---
VIDEO_NAME = "input.mp4"
AUDIO_FILE = ""                   # Leave "" to use the video's own audio, or set e.g. "song.mp3"
ENABLE_AUDIO = True               # Requires FFmpeg (ffplay) on PATH; falls back silently if missing
AUDIO_OFFSET = 0.0                # Small positive seconds (e.g. 0.15) if audio trails behind video

CHARS = " .':,;~-=+*!?#%@$&8BWM"  # Auto-sorted by real ink density
COLS = 180                        # Higher = sharper eyes (try 140 to 220)
CELL_W = 8                        # Character cell width in pixels
CELL_H = 10                       # Slightly taller than CELL_W for crisp scanlines
ROTATE = 0                        # 0, 90, 180, or 270
AUTO_CROP = True                  # Strips top/bottom black bars automatically
FIT_MODE = "fit"                  # "fit" keeps full frame, "fill" fills edge-to-edge
COLOR_MODES = ["warm", "original", "white", "green"]
START_COLOR = "warm"              # Matches the warm cream/gold look
LOOP = True
FULLSCREEN_ON_START = True
WINDOW_NAME = "Live ASCII Player"

# Clarity / tone tuning
BLACK_LEVEL = 8                   # Keeps background & shadows jet black
GAMMA = 0.72                      # Lower = brighter midtones
GAIN = 1.25                       # Overall brightness multiplier
GLOW_FLOOR = 0.28                 # Subtle luminous fill behind brightest glyphs (0.0 to 0.45)


class AudioPlayer:
    def __init__(self, audio_path: Path, enabled: bool = True) -> None:
        self.path = audio_path
        self.ffplay = shutil.which("ffplay")
        self.muted = not enabled
        self.proc: subprocess.Popen[bytes] | None = None
        if enabled and self.ffplay is None:
            print("Audio skipped: 'ffplay' not found on PATH (install FFmpeg to enable sound).")

    def start(self, offset: float = 0.0) -> None:
        self.stop()
        if self.muted or self.ffplay is None or not self.path.exists():
            return

        start_sec = max(0.0, offset + AUDIO_OFFSET)
        cmd = [
            self.ffplay,
            "-nodisp",
            "-vn",
            "-sn",
            "-autoexit",
            "-loglevel",
            "quiet",
        ]
        if start_sec > 0.01:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        cmd.append(str(self.path))

        creationflags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        )
        try:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except OSError:
            self.proc = None

    def stop(self) -> None:
        if self.proc is None:
            return
        if self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=0.5)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    self.proc.kill()
                except OSError:
                    pass
        self.proc = None


def get_screen_size() -> tuple[int, int]:
    try:
        windll = getattr(ctypes, "windll", None)
        if windll is not None:
            user32 = windll.user32
            try:
                user32.SetProcessDPIAware()
            except Exception:
                pass
            w = int(user32.GetSystemMetrics(0))
            h = int(user32.GetSystemMetrics(1))
            if w > 0 and h > 0:
                return w, h
    except Exception:
        pass
    return 1920, 1080


def bring_to_front(
    window_name: str, screen_w: int, screen_h: int, fullscreen: bool = True
) -> None:
    if os.name != "nt":
        return
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return

    user32 = windll.user32
    kernel32 = windll.kernel32

    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    ]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.BOOL,
    ]
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.SetActiveWindow.argtypes = [wintypes.HWND]
    user32.SetActiveWindow.restype = wintypes.HWND
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    hwnd = user32.FindWindowW(None, window_name)
    if not hwnd:
        return

    sw_restore = 9
    sw_show = 5
    swp_showwindow = 0x0040
    swp_nomove = 0x0002
    swp_nosize = 0x0001
    hwnd_topmost = wintypes.HWND(-1)
    hwnd_notopmost = wintypes.HWND(-2)

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, sw_restore)
    else:
        user32.ShowWindow(hwnd, sw_show)

    fg_hwnd = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
    win_tid = user32.GetWindowThreadProcessId(hwnd, None)
    cur_tid = kernel32.GetCurrentThreadId()

    attached_fg = False
    attached_win = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if win_tid and win_tid != cur_tid:
            attached_win = bool(user32.AttachThreadInput(cur_tid, win_tid, True))

        if fullscreen:
            user32.SetWindowPos(
                hwnd, hwnd_topmost, 0, 0, screen_w, screen_h, swp_showwindow
            )
        else:
            user32.SetWindowPos(
                hwnd,
                hwnd_notopmost,
                0,
                0,
                0,
                0,
                swp_nomove | swp_nosize | swp_showwindow,
            )

        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetActiveWindow(hwnd)
    finally:
        if attached_win:
            user32.AttachThreadInput(cur_tid, win_tid, False)
        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)


def rotate_frame(frame: np.ndarray, deg: int) -> np.ndarray:
    if deg == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if deg == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    if deg == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return frame


def detect_content_box(
    cap: cv2.VideoCapture, rotate_deg: int, pad_ratio: float = 0.03
) -> tuple[int, int, int, int]:
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total > 0:
        sample_count = min(10, total)
        indices = np.linspace(0, total - 1, sample_count, dtype=int)
    else:
        indices = None

    active_rows = None
    active_cols = None
    rw, rh = 0, 0

    if indices is not None:
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if not ok:
                continue
            frame = rotate_frame(frame, rotate_deg)
            rh, rw = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            r_mask = (gray > 18).mean(axis=1) > 0.015
            c_mask = (gray > 18).mean(axis=0) > 0.015
            active_rows = r_mask if active_rows is None else (active_rows | r_mask)
            active_cols = c_mask if active_cols is None else (active_cols | c_mask)
    else:
        for _ in range(10):
            ok, frame = cap.read()
            if not ok:
                break
            frame = rotate_frame(frame, rotate_deg)
            rh, rw = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            r_mask = (gray > 18).mean(axis=1) > 0.015
            c_mask = (gray > 18).mean(axis=0) > 0.015
            active_rows = r_mask if active_rows is None else (active_rows | r_mask)
            active_cols = c_mask if active_cols is None else (active_cols | c_mask)

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    if rw == 0 or rh == 0:
        return 0, 0, 0, 0

    if active_rows is None or active_cols is None or not active_rows.any() or not active_cols.any():
        return 0, 0, rw, rh

    ys = np.where(active_rows)[0]
    xs = np.where(active_cols)[0]
    y1, y2 = int(ys[0]), int(ys[-1]) + 1
    x1, x2 = int(xs[0]), int(xs[-1]) + 1

    pad_y = int((y2 - y1) * pad_ratio)
    pad_x = int((x2 - x1) * pad_ratio)
    y1 = max(0, y1 - pad_y)
    y2 = min(rh, y2 + pad_y)
    x1 = max(0, x1 - pad_x)
    x2 = min(rw, x2 + pad_x)

    if (y2 - y1) < rh * 0.1 or (x2 - x1) < rw * 0.1:
        return 0, 0, rw, rh

    return x1, y1, x2, y2


def build_glyphs(chars: str, cell_w: int, cell_h: int) -> np.ndarray:
    font = cv2.FONT_HERSHEY_DUPLEX
    thickness = 1
    font_scale = (cell_h * 0.78) / 22.0

    non_space = []
    seen = {" "}
    for ch in chars:
        if ch in seen:
            continue
        seen.add(ch)
        tile = np.zeros((cell_h, cell_w), dtype=np.uint8)
        (tw, th), _ = cv2.getTextSize(ch, font, font_scale, thickness)
        x = (cell_w - tw) // 2
        y = (cell_h + th) // 2
        cv2.putText(tile, ch, (x, y), font, font_scale, (255,), thickness, cv2.LINE_AA)
        peak = int(tile.max())
        if peak > 0:
            tile = np.clip(tile.astype(np.float32) * (255.0 / peak), 0, 255).astype(np.uint8)
        non_space.append((int(tile.sum()), tile))

    non_space.sort(key=lambda item: item[0])
    tiles = [np.zeros((cell_h, cell_w), dtype=np.uint8)] + [t for _, t in non_space]

    max_rank = max(1, len(tiles) - 1)
    for rank in range(1, len(tiles)):
        t = rank / max_rank
        bg_floor = GLOW_FLOOR * (t ** 1.6) * 255.0
        tiles[rank] = np.maximum(tiles[rank], int(bg_floor))

    return np.stack(tiles, axis=0).astype(np.uint16)


def build_enhance_lut() -> np.ndarray:
    x = np.arange(256, dtype=np.float32)
    norm = np.clip((x - BLACK_LEVEL) / max(1.0, 255.0 - BLACK_LEVEL), 0.0, 1.0)
    y = np.clip((norm ** GAMMA) * GAIN * 255.0, 0.0, 255.0)
    return y.astype(np.uint8)


def build_tint_lut(bgr_weights: tuple[float, float, float]) -> np.ndarray:
    ramp = np.arange(256, dtype=np.float32)[:, None]
    weights = np.array(bgr_weights, dtype=np.float32)[None, :]
    return np.clip(ramp * weights, 0.0, 255.0).astype(np.uint8)


def compute_layout(
    x1: int, y1: int, x2: int, y2: int, screen_w: int, screen_h: int
) -> tuple[int, int, int, int, int, int, int, int, int, int]:
    crop_w = x2 - x1
    crop_h = y2 - y1

    if FIT_MODE == "fill":
        target_ar = screen_w / screen_h
        cur_ar = crop_w / crop_h
        if cur_ar > target_ar:
            new_w = int(crop_h * target_ar)
            dx = (crop_w - new_w) // 2
            x1 += dx
            x2 = x1 + new_w
        else:
            new_h = int(crop_w / target_ar)
            dy = (crop_h - new_h) // 2
            y1 += dy
            y2 = y1 + new_h
        crop_w = x2 - x1
        crop_h = y2 - y1

    crop_ar = crop_w / crop_h
    fit_scale_box = min(screen_w / crop_w, screen_h / crop_h)
    box_w = int(crop_w * fit_scale_box)
    box_h = int(crop_h * fit_scale_box)

    cols = max(40, min(COLS, max(40, box_w // CELL_W)))
    rows = max(20, round(cols * (CELL_W / CELL_H) / crop_ar))
    max_rows = max(20, box_h // CELL_H)
    if rows > max_rows:
        rows = max_rows
        cols = max(20, round(rows * (CELL_H / CELL_W) * crop_ar))

    raw_w = cols * CELL_W
    raw_h = rows * CELL_H
    fit_scale = min(screen_w / raw_w, screen_h / raw_h)
    disp_w = min(screen_w, int(round(raw_w * fit_scale)))
    disp_h = min(screen_h, int(round(raw_h * fit_scale)))
    x_off = (screen_w - disp_w) // 2
    y_off = (screen_h - disp_h) // 2

    return x1, y1, x2, y2, cols, rows, disp_w, disp_h, x_off, y_off


def render_frame(
    frame: np.ndarray,
    crop_box: tuple[int, int, int, int],
    grid: tuple[int, int],
    placement: tuple[int, int, int, int],
    glyphs: np.ndarray,
    enhance_lut: np.ndarray,
    tint_luts: dict[str, np.ndarray],
    color_mode: str,
    screen_canvas: np.ndarray,
) -> np.ndarray:
    x1, y1, x2, y2 = crop_box
    cols, rows = grid
    disp_w, disp_h, x_off, y_off = placement

    cropped = frame[y1:y2, x1:x2]
    small = cv2.resize(cropped, (cols, rows), interpolation=cv2.INTER_AREA)
    enh = cv2.LUT(small, enhance_lut)
    gray = cv2.cvtColor(enh, cv2.COLOR_BGR2GRAY)
    gray_u8 = gray.astype(np.uint8, copy=False)

    idx = (gray_u8.astype(np.int32) * (len(glyphs) - 1)) // 255
    color_frame = enh if color_mode == "original" else tint_luts[color_mode][gray_u8]

    masks = glyphs[idx]
    canvas = ((masks[..., None] * color_frame[:, :, None, None, :].astype(np.uint16)) >> 8).astype(
        np.uint8
    )
    ascii_img = canvas.transpose(0, 2, 1, 3, 4).reshape(rows * CELL_H, cols * CELL_W, 3)
    resized = cv2.resize(ascii_img, (disp_w, disp_h), interpolation=cv2.INTER_LINEAR)

    screen_canvas[y_off : y_off + disp_h, x_off : x_off + disp_w] = resized
    return screen_canvas


def main() -> None:
    video_path = Path(__file__).with_name(VIDEO_NAME)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"Cannot open video: {video_path}")
        return

    if AUDIO_FILE:
        audio_path = Path(__file__).with_name(AUDIO_FILE)
        if not audio_path.exists():
            print(f"Audio file not found: {audio_path.name} (using {VIDEO_NAME} audio)")
            audio_path = video_path
    else:
        audio_path = video_path

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0 or fps != fps:
        fps = 30.0

    if AUTO_CROP:
        x1, y1, x2, y2 = detect_content_box(cap, ROTATE)
    else:
        ok, sample = cap.read()
        if not ok:
            print("Could not read video frame.")
            cap.release()
            return
        sample = rotate_frame(sample, ROTATE)
        sh, sw = sample.shape[:2]
        x1, y1, x2, y2 = 0, 0, sw, sh
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    if x2 <= x1 or y2 <= y1:
        print("Could not determine video dimensions.")
        cap.release()
        return

    screen_w, screen_h = get_screen_size()
    x1, y1, x2, y2, cols, rows, disp_w, disp_h, x_off, y_off = compute_layout(
        x1, y1, x2, y2, screen_w, screen_h
    )

    crop_box = (x1, y1, x2, y2)
    grid = (cols, rows)
    placement = (disp_w, disp_h, x_off, y_off)

    glyphs = build_glyphs(CHARS, CELL_W, CELL_H)
    enhance_lut = build_enhance_lut()
    tint_luts = {
        "warm": build_tint_lut((0.64, 0.90, 1.00)),
        "white": build_tint_lut((0.96, 0.97, 0.98)),
        "green": build_tint_lut((0.25, 1.00, 0.30)),
    }
    screen_canvas = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
    audio = AudioPlayer(audio_path, enabled=ENABLE_AUDIO)

    color_idx = COLOR_MODES.index(START_COLOR) if START_COLOR in COLOR_MODES else 0
    is_fullscreen = FULLSCREEN_ON_START
    paused = False
    paused_elapsed = 0.0

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    if is_fullscreen:
        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)
    else:
        cv2.resizeWindow(WINDOW_NAME, int(screen_w * 0.78), int(screen_h * 0.78))

    try:
        start_time = time.perf_counter()
        frame_idx = 0
        last_frame = None
        first_shown = False

        while True:
            if not paused:
                if first_shown:
                    elapsed = time.perf_counter() - start_time
                    expected_idx = int(elapsed * fps)
                    if expected_idx > frame_idx:
                        ended = False
                        while frame_idx < expected_idx:
                            if not cap.grab():
                                ended = True
                                break
                            frame_idx += 1
                        if ended:
                            if not LOOP:
                                break
                            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            start_time = time.perf_counter()
                            frame_idx = 0
                            audio.start(0.0)
                            continue

                ok, frame = cap.read()
                if not ok:
                    if not LOOP:
                        break
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    start_time = time.perf_counter()
                    frame_idx = 0
                    audio.start(0.0)
                    continue

                last_frame = rotate_frame(frame, ROTATE)
                out = render_frame(
                    last_frame,
                    crop_box,
                    grid,
                    placement,
                    glyphs,
                    enhance_lut,
                    tint_luts,
                    COLOR_MODES[color_idx],
                    screen_canvas,
                )
                cv2.imshow(WINDOW_NAME, out)
                if not first_shown:
                    first_shown = True
                    cv2.waitKey(1)
                    if is_fullscreen:
                        cv2.setWindowProperty(
                            WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN
                        )
                        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1)
                    bring_to_front(WINDOW_NAME, screen_w, screen_h, fullscreen=is_fullscreen)
                    start_time = time.perf_counter()
                    audio.start(0.0)

                frame_idx += 1
                target_time = start_time + frame_idx / fps
                wait_ms = max(1, int((target_time - time.perf_counter()) * 1000))
            else:
                wait_ms = 30

            key = cv2.waitKey(wait_ms) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                return
            if key == ord(" "):
                paused = not paused
                if paused:
                    paused_elapsed = time.perf_counter() - start_time
                    audio.stop()
                else:
                    start_time = time.perf_counter() - paused_elapsed
                    audio.start(paused_elapsed)
            elif key in (ord("m"), ord("M")):
                audio.muted = not audio.muted
                if audio.muted:
                    audio.stop()
                elif not paused:
                    audio.start(time.perf_counter() - start_time)
            elif key in (ord("f"), ord("F")):
                is_fullscreen = not is_fullscreen
                mode = cv2.WINDOW_FULLSCREEN if is_fullscreen else cv2.WINDOW_NORMAL
                cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, mode)
                cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_TOPMOST, 1 if is_fullscreen else 0)
                if not is_fullscreen:
                    cv2.resizeWindow(WINDOW_NAME, int(screen_w * 0.78), int(screen_h * 0.78))
                bring_to_front(WINDOW_NAME, screen_w, screen_h, fullscreen=is_fullscreen)
            elif key in (ord("c"), ord("C")):
                color_idx = (color_idx + 1) % len(COLOR_MODES)
                if paused and last_frame is not None:
                    out = render_frame(
                        last_frame,
                        crop_box,
                        grid,
                        placement,
                        glyphs,
                        enhance_lut,
                        tint_luts,
                        COLOR_MODES[color_idx],
                        screen_canvas,
                    )
                    cv2.imshow(WINDOW_NAME, out)
            elif key in (ord("r"), ord("R")):
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                start_time = time.perf_counter()
                frame_idx = 0
                paused = False
                audio.start(0.0)

            if first_shown and cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                return
    finally:
        audio.stop()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
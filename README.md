# Live ASCII Video Player

A real-time, full-screen ASCII video player built in Python using OpenCV and NumPy—with optional synced audio (embedded or from a separate file). Designed for crisp live playback and clean screen recordings on Windows.

## Features

- **Instant full-screen launch** matched to your display resolution, with Windows foreground-focus handling so the window pops straight over VS Code without clicking the taskbar
- **Synced audio playback** using the video's own track or a separate audio file (`.mp3`, `.wav`, `.m4a`, etc.) via `ffplay`, with automatic silent fallback if FFmpeg isn't installed
- **Frame catch-up timing** so visuals stay locked in sync with audio
- **Automatic black-bar cropping** that detects and removes baked-in letterboxing so the subject fills the screen properly
- **Density-sorted glyph ramp** with gamma, black-level, gain, and subtle scanline glow tuning for crisp midtones and deep blacks
- **Live colour switching** between warm cream/gold, original video colours, white, and classic green

## Requirements

- **Python 3.9 or newer** _(tested on Windows with Python 3.14.7)_
- **Required packages:** `opencv-python` and `numpy`
- **Optional (for audio):** FFmpeg (`ffplay` on `PATH`) — not needed for silent playback

## Setup & Run

1. Place your video in this folder and rename it to `input.mp4` _(or change `VIDEO_NAME` at the top of `live_ascii.py`)_.
2. _(Optional)_ If your video is silent and you want a separate track, drop it in this folder and set `AUDIO_FILE` (e.g., `"song.mp3"`). Leave `AUDIO_FILE = ""` to use the video's embedded audio.
3. Install dependencies:

   ```bat
   python -m pip install -r requirements.txt
   ```

4. _(Optional)_ Install FFmpeg on Windows if you want sound:

   ```bat
   winget install ffmpeg
   ```

   Fully close and reopen VS Code after installing so it picks up the updated `PATH`.

5. Run the player:

   ```bat
   cls && python live_ascii.py
   ```

   You can also click VS Code's **Run (▶)** button directly.

### Audio behaviour notes

- If `input.mp4` has no audio track and `AUDIO_FILE = ""`, it simply plays silently with no error.
- If `AUDIO_FILE` points to a missing filename, it prints a quick notice and falls back to `input.mp4`'s audio instead of crashing.
- With `LOOP = True`, the audio restarts from `AUDIO_OFFSET` on every video loop—set `LOOP = False` if your track is longer than the video and you want one straight playthrough.

## Controls

| Key         | Action                                                       |
| :---------- | :----------------------------------------------------------- |
| `F`         | Toggle full-screen / windowed mode                           |
| `C`         | Cycle colour modes (`warm` → `original` → `white` → `green`) |
| `M`         | Mute / unmute audio                                          |
| `Space`     | Pause / resume (video and audio together)                    |
| `R`         | Restart from the beginning                                   |
| `Esc` / `Q` | Close the window, stop audio, and return to VS Code          |

## Customisation

All key settings sit at the top of `live_ascii.py`:

| Setting        | Default                    | Purpose                                                                        |
| :------------- | :------------------------- | :----------------------------------------------------------------------------- |
| `VIDEO_NAME`   | `"input.mp4"`              | Video file in the same folder as the script                                    |
| `AUDIO_FILE`   | `""`                       | Separate audio filename (e.g., `"song.mp3"`), or `""` to use the video's audio |
| `ENABLE_AUDIO` | `True`                     | Set `False` to always play silently                                            |
| `AUDIO_OFFSET` | `0.0`                      | Seconds to skip into the audio track for beat/sync alignment                   |
| `CHARS`        | `" .':,;~-=+*!?#%@$&8BWM"` | Character set (auto-sorted by rendered ink density)                            |
| `COLS`         | `180`                      | Characters per row (`140`–`220`; lower slightly if playback lags)              |
| `AUTO_CROP`    | `True`                     | Automatically trims top/bottom black letterbox bars                            |
| `FIT_MODE`     | `"fit"`                    | `"fit"` keeps the full frame; `"fill"` crops to fill edge-to-edge              |
| `START_COLOR`  | `"warm"`                   | Starting palette: `"warm"`, `"original"`, `"white"`, or `"green"`              |
| `ROTATE`       | `0`                        | Rotate video (`0`, `90`, `180`, or `270`)                                      |
| `LOOP`         | `True`                     | Replay continuously until you press `Esc` or `Q`                               |
| `BLACK_LEVEL`  | `8`                        | Keeps dark areas and shadows crisp black                                       |
| `GAMMA`        | `0.72`                     | Lower values brighten midtones                                                 |
| `GAIN`         | `1.25`                     | Overall brightness multiplier                                                  |
| `GLOW_FLOOR`   | `0.28`                     | Subtle scanline fill behind brighter characters (`0.0` for pure characters)    |

_Tip for screen recordings:_ Add `input("Press Enter to start...")` right above `cv2.namedWindow(...)` in `main()` so Python finishes preloading first and launches the window the exact instant you hit Enter.

## Troubleshooting

- **`Cannot open video`:** Confirm `input.mp4` is in the same folder as `live_ascii.py` (or matches `VIDEO_NAME`).
- **No sound / `'ffplay' not found on PATH`:** Install FFmpeg and fully restart VS Code so `PATH` refreshes. Check with `ffplay -version`.
- **Audio file not found:** Check the exact filename and extension (Windows Explorer hides extensions like `.mp3` by default)—run `dir` in the terminal to verify.
- **`ModuleNotFoundError`:** Install packages with `python -m pip install -r requirements.txt` so they match the Python interpreter running the script.
- **Window opens behind VS Code:** Make sure VS Code isn't running as Administrator while Python runs normally, and close any previous player window with `Esc` or `Q` before starting a new run.

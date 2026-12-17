"""
timelapse.py — Stitch a day's worth of captured frames into a timelapse video.

Run this once per day, either manually or via a scheduled task.
Produces one H.264 MP4 per day in the output/timelapse/ directory.
Run with --convert-existing once to re-encode older MPEG-4 Part 2 videos.
Cleans up processed frames to manage disk space.
"""

import cv2
import os
import subprocess
import sys
import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

OUTPUT_PATH = Path(os.getenv("OUTPUT_PATH", "output/latest.jpg"))
FRAMES_DIR = OUTPUT_PATH.parent / "frames"
TIMELAPSE_DIR = OUTPUT_PATH.parent / "timelapse"
FPS = int(os.getenv("TIMELAPSE_FPS", 10))
KEEP_FRAMES_DAYS = int(os.getenv("KEEP_FRAMES_DAYS", 2))


def get_frames_for_date(date: datetime.date) -> list[Path]:
    """
    Return all saved frames for a given date, sorted chronologically.

    Args:
        date: The date to get frames for.

    Returns:
        List of Path objects sorted oldest to newest.
    """
    if not FRAMES_DIR.exists():
        return []

    prefix = date.strftime("%Y%m%d_")
    frames = sorted([
        f for f in FRAMES_DIR.iterdir()
        if f.name.startswith(prefix) and f.suffix == ".jpg"
    ])
    return frames


def generate_timelapse(date: datetime.date) -> Path | None:
    """
    Generate a timelapse video for a given date.

    Args:
        date: The date to generate a timelapse for.

    Returns:
        Path to the generated video, or None if no frames found.
    """
    frames = get_frames_for_date(date)

    if not frames:
        print(f"No frames found for {date}")
        return None

    print(f"Found {len(frames)} frames for {date}")

    # Read first frame to get dimensions
    first = cv2.imread(str(frames[0]))
    if first is None:
        print(f"Could not read first frame: {frames[0]}")
        return None

    h, w = first.shape[:2]

    TIMELAPSE_DIR.mkdir(parents=True, exist_ok=True)
    output_path = TIMELAPSE_DIR / f"{date.strftime('%Y%m%d')}.mp4"

    # OpenCV can only write MPEG-4 Part 2 ("mp4v"), which Chrome and other
    # Chromium browsers won't play. Write that to a temp file, then convert.
    tmp_path = output_path.with_suffix(".tmp.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(tmp_path), fourcc, FPS, (w, h))

    for frame_path in frames:
        frame = cv2.imread(str(frame_path))
        if frame is not None:
            writer.write(frame)

    writer.release()
    to_h264(tmp_path, output_path)
    tmp_path.unlink()
    print(f"Timelapse saved to {output_path}")
    print(f"Duration: {len(frames) / FPS:.1f} seconds at {FPS} fps")
    return output_path


def to_h264(src: Path, dest: Path) -> None:
    """
    Re-encode a video as H.264 in an MP4 every browser plays: yuv420p pixels,
    even dimensions, and the index at the front so playback starts at once.
    """
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-movflags", "+faststart", "-an", str(dest),
        ],
        check=True,
    )


def video_codec(path: Path) -> str:
    """Return the codec name of a video's first stream, e.g. "h264" or "mpeg4"."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def convert_existing() -> None:
    """One-off: re-encode any older MPEG-4 Part 2 timelapses as H.264, in place."""
    converted = 0
    for video in sorted(TIMELAPSE_DIR.glob("*.mp4")):
        if video.name.endswith(".tmp.mp4") or video_codec(video) == "h264":
            continue
        tmp = video.with_suffix(".tmp.mp4")
        to_h264(video, tmp)
        tmp.replace(video)
        converted += 1
        print(f"Converted {video.name}")
    print(f"Converted {converted} timelapse(s)")


def cleanup_old_frames(keep_days: int = 2):
    """
    Delete frames older than keep_days to manage disk space.

    Args:
        keep_days: Number of days of frames to keep.
    """
    if not FRAMES_DIR.exists():
        return

    cutoff = datetime.date.today() - datetime.timedelta(days=keep_days)
    deleted = 0

    for frame in FRAMES_DIR.iterdir():
        if frame.suffix != ".jpg":
            continue
        try:
            frame_date_str = frame.name[:8]
            frame_date = datetime.datetime.strptime(frame_date_str, "%Y%m%d").date()
            if frame_date < cutoff:
                frame.unlink()
                deleted += 1
        except (ValueError, IndexError):
            pass

    if deleted:
        print(f"Cleaned up {deleted} frames older than {cutoff}")


def main():
    # Default to yesterday — run this script at the start of each new day
    if len(sys.argv) > 1 and sys.argv[1] == "--convert-existing":
        convert_existing()
        return
    if len(sys.argv) > 1:
        target_date = datetime.date.fromisoformat(sys.argv[1])
    else:
        target_date = datetime.date.today() - datetime.timedelta(days=1)

    print(f"Generating timelapse for {target_date}")
    generate_timelapse(target_date)
    cleanup_old_frames(KEEP_FRAMES_DAYS)


if __name__ == "__main__":
    main()

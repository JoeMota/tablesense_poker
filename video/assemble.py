"""Assemble the silent demo MP4 (1280x720, 25 fps) from the cards and the live clip, timed to video_script.md."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(HERE, "cards")
LIVE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "live_clip.mp4")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "TableSense_Poker_demo_silent.mp4")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

TIMELINE = [  # (card or LIVE, seconds) -> 0:00 ... 5:00
    ("c00_title", 10), ("c01_arch", 22), ("LIVE", 75), ("c10_semibluff", 35), ("c11_fold", 20),
    ("c20_chart", 33), ("c50_live", 22), ("c30_fail1", 20), ("c31_fail2", 28), ("c40_bets", 20), ("c60_end", 15),
]


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main():
    seg_dir = os.path.join(HERE, "segs"); os.makedirs(seg_dir, exist_ok=True)
    segs, t = [], 0
    for i, (name, dur) in enumerate(TIMELINE):
        out = os.path.join(seg_dir, f"{i:02d}.mp4")
        stamp = f"{t // 60}:{t % 60:02d}"
        clock = (f"drawtext=fontfile={FONT}:text='{stamp}':x=w-tw-14:y=h-th-10:fontsize=16:fontcolor=white@0.55")
        if name == "LIVE":
            run(["ffmpeg", "-y", "-i", LIVE, "-t", str(dur), "-vf",
                 "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0b3d2e,fps=25," + clock,
                 "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "22", out])
        else:
            run(["ffmpeg", "-y", "-loop", "1", "-i", os.path.join(C, name + ".png"), "-t", str(dur), "-vf",
                 "fps=25,format=yuv420p," + clock, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-tune", "stillimage", out])
        segs.append(out); t += dur
    lst = os.path.join(seg_dir, "list.txt")
    open(lst, "w").write("".join(f"file '{s}'\n" for s in segs))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", OUT])
    print(OUT, t, "s")


if __name__ == "__main__":
    main()

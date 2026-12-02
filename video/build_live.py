"""Build the labeled live clip from the 8 cut segments of the real 247freepoker.com recording.
Layout: 922x720 game recording on the left, a 358 px side panel with large-print narration on the right."""
import os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); L = os.path.join(H, "live"); O = os.path.join(L, "out")
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
# (segment, speed, real start s, real end s, color, panel lines)
SEGS = [
 ("A", "2x", 125, 170, "0x7CFC00", ["HAND 2 - WIN", "3s2s, checked down", "", "Code fast path:", "free cards, then a", "cheap river call.", "Three of a kind:", "WINS $28"]),
 (3, "2x", 188, 216, "orange", ["HAND 3 - FLOP", "A2 on Ts 4s 5h", "", "Close call flagged.", "Asking Qwen 2.5 3B", "(Ollama, CPU only)", "with our tools."]),
 "GAP:Hand 3:5 min 7 s:compare_options, bluff_analysis,|submit_decision:Qwen folds: 17% equity vs 31% price",
 (4, "1.5x", 512, 534, "0x7CFC00", ["HAND 3 - GOOD FOLD", "", "Qwen decided:", "FOLD", "17% equity vs 31% price", "call EV -4.5, raise -11", "Saved chips: lost only 2"]),
 ("C", "1.5x", 575, 612, "0x7CFC00", ["HAND 5 - VALUE RAISE", "AsQs preflop", "", "Code: top 4% hand,", "raise for value.", "", "Flop: nut flush draw,", "calls with good odds."]),
 (5, "1x", 622, 630, "orange", ["HAND 5 - TURN", "AsQs on 2d 9s 3s Jd", "", "Semi-bluff spot:", "fold chance 24%,", "EV bluff +64 vs +48.", "Asking Qwen..."]),
 "GAP:Hand 5:7 min 52 s:Qwen is still thinking, so the agent's|own bluff engine takes over (fallback):Semi-bluff BET 51",
 ("F", "1.5x", 1100, 1124, "0x7CFC00", ["HAND 5 - BLUFF WINS", "", "Bluff engine bets 51", "(semi-bluff, nut draw).", "Last player folds:", "WINS +109", "stack 973 -> 1,127", "", "Recovered from a slow", "model answer."]),
]
def mmss(s): return f"{s//60}:{s%60:02d}"
def esc(t): return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’")
def run(c):
    r = subprocess.run(c, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode: print(r.stderr[-1500:]); raise SystemExit(1)
outs = []
for i, s in enumerate(SEGS):
    out = os.path.join(O, f"{i:02d}.mp4"); outs.append(out)
    if isinstance(s, str):
        _, hand, dur, tools, res = s.split(":", 4)
        t1, t2 = tools.split("|")
        f = [f"drawtext=expansion=none:fontfile={FB}:text='{esc(hand)} - Qwen 2.5 3B is thinking':x=(w-tw)/2:y=180:fontsize=40:fontcolor=orange",
             f"drawtext=expansion=none:fontfile={FB}:text='{esc(dur)} of real time cut':x=(w-tw)/2:y=260:fontsize=56:fontcolor=white",
             f"drawtext=expansion=none:fontfile={FR}:text='(4 vCPU, no GPU - the game waits on our turn)':x=(w-tw)/2:y=340:fontsize=26:fontcolor=white@0.8",
             f"drawtext=expansion=none:fontfile={FR}:text='{esc(("Tools it called: " if t1.startswith("compare") else "") + t1)}':x=(w-tw)/2:y=420:fontsize=28:fontcolor=0x99aadd",
             f"drawtext=expansion=none:fontfile={FR}:text='{esc(t2)}':x=(w-tw)/2:y=460:fontsize=28:fontcolor=0x99aadd",
             f"drawtext=expansion=none:fontfile={FB}:text='{esc(res)}':x=(w-tw)/2:y=540:fontsize=34:fontcolor=0x7CFC00" if True else
             f"drawtext=expansion=none:fontfile={FB}:text='{esc(res)}':x=(w-tw)/2:y=540:fontsize=34:fontcolor=0xFF6B6B"]
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0b1f17:s=1280x720:r=25:d=3.5", "-vf", ",".join(f),
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", out])
        continue
    n, sp, a, b, col, lines = s
    f = ["fps=25", "pad=1280:720:0:0:color=0x0b1f17",
         f"drawbox=x=922:y=0:w=358:h=720:color=0x0b1f17:t=fill",
         f"drawbox=x=0:y=0:w=922:h=42:color=0x000000@0.88:t=fill",
         f"drawtext=expansion=none:fontfile={FB}:text='{esc(f"REAL GAME   {sp} speed   (real time {mmss(a)} to {mmss(b)})")}':x=12:y=10:fontsize=20:fontcolor=yellow"]
    y = 40
    for j, ln in enumerate(lines):
        if not ln: y += 22; continue
        big = j == 0 or ln.startswith(("FOLD", "CALL", "WINS"))
        f.append(f"drawtext=expansion=none:fontfile={FB if big else FR}:text='{esc(ln)}':x=940:y={y}:fontsize={(26 if len(ln)>16 else 30) if big else 24}:fontcolor={col if big else 'white'}")
        y += 46 if big else 36
    f.append(f"drawtext=expansion=none:fontfile={FR}:text='Recorded by the agent (Playwright)':x=940:y=670:fontsize=16:fontcolor=white@0.5")
    run(["ffmpeg", "-y", "-i", os.path.join(L, f"seg{n}.mp4"), "-vf", ",".join(f), "-an",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", out])
lst = os.path.join(O, "list.txt"); open(lst, "w").write("".join(f"file '{o}'\n" for o in outs))
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(H, "live_clip.mp4")])
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(H, "live_clip.mp4")], capture_output=True, text=True).stdout)

"""Build the labeled live clip from the 8 cut segments of the real 247freepoker.com recording.
Layout: 922x720 game recording on the left, a 358 px side panel with large-print narration on the right."""
import os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); L = os.path.join(H, "live"); O = os.path.join(L, "out")
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
# (segment, speed, real start s, real end s, color, panel lines)
SEGS = [
 (1, "2x", 83, 97, "white", ["LIVE GAME", "247freepoker.com", "play money, 4 computer", "opponents", "", "Agent reads the canvas,", "decides, clicks.", "Hand 1"]),
 (2, "3x", 136, 170, "white", ["LIVE GAME", "", "Hands 1-2: easy spots.", "Code fast path decides", "in ~0.1 s (no model).", "", "Caption at the bottom =", "the agent's live reasoning"]),
 (3, "2x", 188, 216, "orange", ["HAND 3 - FLOP", "A2 on Ts 4s 5h", "", "Close call flagged.", "Asking Qwen 2.5 3B", "(Ollama, CPU only)", "with tools."]),
 "GAP:Hand 3:5 min 7 s:compare_options, bluff_analysis,|submit_decision:Model submitted FOLD",
 (4, "1.5x", 512, 534, "0x7CFC00", ["HAND 3 - RESULT", "", "Small model decided:", "FOLD (same as code)", "17% equity vs 31% price", "(compare_options: call", "EV -4.5, raise EV -11)"]),
 (5, "1x", 622, 630, "orange", ["HAND 5 - TURN", "AsQs on 2d 9s 3s Jd", "nut flush draw", "", "Semi-bluff spot flagged.", "Code would bet 51.", "Asking Qwen..."]),
 "GAP:Hand 5:7 min 52 s:compare_options, bluff_analysis,|opponent_profile:Model never called submit_decision",
 (6, "1.5x", 1094, 1106, "0xFF6B6B", ["FAILURE HANDLED", "", "Model answer invalid", "(no submit_decision)", "-> falls back to code:", "semi-bluff BET 51", "", "Game keeps going."]),
 (7, "1.5x", 1150, 1160, "orange", ["HAND 7 - FLOP", "9s6c on 4s 9c 7h", "top pair, weak kicker", "", "Close call:", "36% vs 36% price.", "Asking Qwen..."]),
 "GAP:Hand 7:5 min 11 s:compare_options, bluff_analysis,|opponent_profile, submit_decision:Model submitted CALL",
 (8, "1x", 1462, 1472, "0x7CFC00", ["HAND 7 - RESULT", "", "Small model decided:", "CALL (same as code)", "call EV +0.1 > fold 0", "4 tool calls,", "3,919 tokens in"]),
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
             f"drawtext=expansion=none:fontfile={FR}:text='Tools it called\\: {esc(t1)}':x=(w-tw)/2:y=420:fontsize=28:fontcolor=0x99aadd",
             f"drawtext=expansion=none:fontfile={FR}:text='{esc(t2)}':x=(w-tw)/2:y=460:fontsize=28:fontcolor=0x99aadd",
             f"drawtext=expansion=none:fontfile={FB}:text='{esc(res)}':x=(w-tw)/2:y=540:fontsize=34:fontcolor=0x7CFC00" if "never" not in res else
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
        big = j == 0 or ln.startswith(("FOLD", "CALL"))
        f.append(f"drawtext=expansion=none:fontfile={FB if big else FR}:text='{esc(ln)}':x=940:y={y}:fontsize={(26 if len(ln)>16 else 30) if big else 24}:fontcolor={col if big else 'white'}")
        y += 46 if big else 36
    f.append(f"drawtext=expansion=none:fontfile={FR}:text='Recorded by the agent (Playwright)':x=940:y=670:fontsize=16:fontcolor=white@0.5")
    run(["ffmpeg", "-y", "-i", os.path.join(L, f"seg{n}.mp4"), "-vf", ",".join(f), "-an",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", out])
lst = os.path.join(O, "list.txt"); open(lst, "w").write("".join(f"file '{o}'\n" for o in outs))
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(H, "live_clip.mp4")])
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(H, "live_clip.mp4")], capture_output=True, text=True).stdout)

"""drop.py SONG [max_seconds] — print the 3 strongest drops (time where the next 2 s are much louder than the last 2 s)."""
import sys, subprocess, array, math

song, limit = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 120
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', song, '-t', str(limit), '-ac', '1', '-ar', '8000', '-f', 's16le', '-'],
                     capture_output=True, check=True).stdout
a = array.array('h', raw)
w = 400  # 50 ms
e = [math.sqrt(sum(x * x for x in a[i:i + w]) / w) + 1 for i in range(0, len(a) - w, w)]
W = 40  # 2 s
scores = []
for i in range(W + 140, len(e) - W):  # need >= 7 s of intro before the drop
    before, after = sum(e[i - W:i]) / W, sum(e[i:i + W]) / W
    if e[i] > 1.5 * e[i - 1]:  # sharp onset
        scores.append((after / before * min(after / 8000, 1), i * 0.05))
picked = []
for s, t in sorted(scores, reverse=True):
    if all(abs(t - p) > 5 for _, p in picked):
        picked.append((s, t))
    if len(picked) == 3:
        break
for s, t in picked:
    # beat = median gap between sharp loud onsets in the 6 s after the drop (rough; make.py cuts on real onsets)
    i0 = int(t / 0.05)
    on = [i for i in range(i0 + 1, min(i0 + 120, len(e))) if e[i] > 1.4 * e[i - 1] and e[i] > 5000]
    on = [o for k, o in enumerate(on) if k == 0 or o - on[k - 1] > 4]  # merge onsets < 0.2 s apart
    gaps = sorted((b - a) * 0.05 for a, b in zip(on, on[1:]))
    print(f'{t:.2f}s  score {s:.2f}  beat~{gaps[len(gaps) // 2] if gaps else 0:.2f}s')
assert picked, 'no drop found'

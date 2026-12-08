"""Build one beat-synced 9:16 meme reel from pictures/clips, a song and a few lines of text.
Five styles so a feed doesn't feel samey.

python make.py spec.json
spec = {
  "out": "out/reel.mp4",
  "style": "aura" | "sad" | "meme" | "rapid" | "ramp",
  "panels": [{"src": "toji#4", "lines": ["ME BEFORE THE GYM"], "dur": 3.5}, ...],   # "*" line = red/accent
  "cuts": ["toji#13", "clip.mp4", ...],      # sources after the drop (cycled/flipped if the style needs more)
  "music": "song.mp3", "drop": 31.95         # song time where the cuts start
}
Styles:
  aura  - laxy text bar, drop impact frame, ~1.6 s cuts with shake/RGB split/glow, phonk
  sad   - B&W letterbox, italic lowercase subtitles, slow dissolves, no drop, sad/lofi song
  meme  - classic white top-caption meme, smash zoom + boom on the punchline, quick plain cuts
  rapid - short hook, then 10+ cuts on every kick with flips/flashes, ends on a white flash
  ramp  - big one-word-at-a-time kinetic text, cuts that speed up, slam ending
All non-sad cuts snap to real onsets detected in the song after the drop.
Paths like "hero#4" = picture number 4 (sorted) in folder "hero" under "image_dir" (see the numbers on sheet.py contact sheets).
Optional spec keys: "image_dir" (base folder for "name#n" paths), "sfx": {"boom": ..., "hit": ..., "whoosh": ...}
(sound-effect files; any that are missing are simply skipped), "fonts": {"bold": ..., "italic": ..., "impact": ...}.
Relative paths are relative to the spec file.
"""
import json, subprocess, sys, os, tempfile, array, math

FPS = 30
VID = ('.mp4', '.mov', '.mkv', '.webm')
RED = '0xE5141B'
DEFAULT_FONTS = {'bold': 'C:/Windows/Fonts/arialbd.ttf', 'italic': 'C:/Windows/Fonts/georgiai.ttf',
                 'impact': 'C:/Windows/Fonts/impact.ttf'}
IMAGE_DIR = '.'
SFX = {}
F_BOLD = F_ITAL = F_IMPACT = ''


def ff_font(path):
    """ffmpeg drawtext needs the drive colon escaped."""
    return path.replace('\\', '/').replace(':', '\\:')


def configure(spec):
    global IMAGE_DIR, SFX, F_BOLD, F_ITAL, F_IMPACT
    IMAGE_DIR = spec.get('image_dir', '.')
    SFX = {k: v for k, v in spec.get('sfx', {}).items() if v and os.path.exists(v)}
    fonts = {**DEFAULT_FONTS, **spec.get('fonts', {})}
    F_BOLD, F_ITAL, F_IMPACT = (ff_font(fonts[k]) for k in ('bold', 'italic', 'impact'))


# min seconds between cuts after the drop (each snaps to the next real onset)
GAPS = {'aura': [1.5] * 4, 'meme': [1.0] * 3, 'rapid': [0.38] * 12, 'ramp': [1.6, 1.2, 0.9, 0.6, 0.45, 0.45, 0.45, 0.45, 2.0]}


def resolve(path):
    if '#' not in path:
        return path
    d, n = path.split('#')
    d = d if os.path.isabs(d) else os.path.join(IMAGE_DIR, d)
    fs = sorted(f for f in os.listdir(d) if f.lower().endswith(('.jpg', '.png', '.webp')))
    return os.path.join(d, fs[int(n)])


def onset_cuts(music, drop, gaps):
    """Durations (s) of len(gaps) cuts starting at the drop, each ending on an onset >= its min gap."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(drop), '-i', music, '-t', '16', '-ac', '1', '-ar', '8000',
                          '-f', 's16le', '-'], capture_output=True, check=True).stdout
    a = array.array('h', raw); w = 160  # 20 ms
    e = [math.sqrt(sum(x * x for x in a[i:i + w]) / w) + 1 for i in range(0, len(a) - w, w)]
    peak = max(e)
    on = [i * 0.02 for i in range(3, len(e)) if e[i] > 1.35 * sum(e[i - 3:i]) / 3 and e[i] > 0.35 * peak]
    out, t = [], 0.0
    for g in gaps:
        nxt = next((o for o in on if o >= t + g), None)
        nxt = nxt if nxt is not None and nxt <= t + 2 * g else t + g  # no onset close enough: keep the gap
        out.append(nxt - t); t = nxt
    return out


def base(path, size, frames, i, z, flip=False):
    """Input args + chain giving a WxH stream of exactly `frames` frames."""
    path, (W, H) = resolve(path), size
    if path.lower().endswith(VID):
        args = ['-ss', '1.0', '-t', str(frames / FPS + 0.5), '-i', path]
        chain = f"[{i}:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    else:
        args = ['-loop', '1', '-framerate', str(FPS), '-i', path]
        chain = (f"[{i}:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                 f"zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={W}x{H}:fps={FPS}")
    chain += ',hflip' if flip else ''
    return args, chain + f",trim=end_frame={frames},setpts=PTS-STARTPTS,setsar=1,format=yuv420p"


def tfile(text, tmp, tag):
    p = os.path.join(tmp, tag + '.txt'); open(p, 'w', encoding='utf-8').write(text)
    return p.replace('\\', '/').replace(':', '\\:')


def dt(font, t, size, color, x, y, extra=''):
    return f",drawtext=fontfile='{font}':textfile='{t}':expansion=none:fontsize={size}:fontcolor={color}:x={x}:y={y}{extra}"


def panel_chain(style, p, pi, i, frames, tmp):
    """One text panel (setup / punchline) as a 1080x1080 stream."""
    lines = p['lines']
    if style == 'meme':  # white caption header above the picture
        head = 72 * len(lines) + 56
        z = "1+0.04*on/%d" % frames if pi == 0 else "1+0.35*min(on/5,1)"  # punchline = smash zoom
        a, ch = base(p['src'], (1080, 1080 - head), frames, i, z)
        if pi > 0:
            ch += ",crop=iw-40:ih-40:20+18*sin(n*2.7)*exp(-n/5):20+18*cos(n*3.3)*exp(-n/5),scale=1080:%d" % (1080 - head)
        ch += f",pad=1080:1080:0:{head}:white"
        for k, ln in enumerate(lines):
            ch += dt(F_BOLD, tfile(ln.lstrip('*'), tmp, f'p{pi}_{k}'), 58, RED if ln[0] == '*' else 'black', '(w-tw)/2', 30 + 72 * k)
        return a, ch
    if style == 'sad':
        a, ch = base(p['src'], (1080, 1080), frames, i, f"1.08-0.08*on/{frames}" if pi % 2 else f"1+0.08*on/{frames}")
        y0 = 1080 - 150 - 58 * len(lines)
        for k, ln in enumerate(lines):
            ch += dt(F_ITAL, tfile(ln.lstrip('*').lower(), tmp, f'p{pi}_{k}'), 54, 'white', '(w-tw)/2', y0 + 58 * k,
                     ":shadowcolor=black@0.8:shadowx=2:shadowy=2:alpha='min(1,max(0,(t-0.3)/0.5))'")
        return a, ch
    if style == 'ramp':  # dark blurred picture, one huge word per slot
        a, ch = base(p['src'], (1080, 1080), frames, i, f"1+0.1*on/{frames}")
        ch += ",boxblur=4,eq=brightness=-0.22"
        words = [(w, ln[0] == '*') for ln in lines for w in ln.lstrip('*').split()]
        slot = frames / FPS / len(words)
        for k, (wd, red) in enumerate(words):
            ch += dt(F_IMPACT, tfile(wd, tmp, f'p{pi}_{k}'), 150, RED if red else 'white', '(w-tw)/2', '(h-th)/2',
                     f":borderw=6:bordercolor=black:enable='between(t,{k * slot:.3f},{(k + 1) * slot:.3f})'")
        return a, ch
    # aura / rapid: laxy white bar
    z = f"1+0.07*on/{frames}" if pi == 0 else f"1+0.10*exp(-on/4)+0.05*on/{frames}"
    a, ch = base(p['src'], (1080, 1080), frames, i, z)
    bar_h = 62 * len(lines) + 30; y0 = 1080 - 160 - bar_h
    ch += f",drawbox=x=0:y={y0}:w=1080:h={bar_h}:color=white@0.97:t=fill:enable='gte(t,0.12)'"
    for k, ln in enumerate(lines):
        ch += dt(F_BOLD, tfile(ln.lstrip('*'), tmp, f'p{pi}_{k}'), 52, RED if ln[0] == '*' else 'black', '(w-tw)/2',
                 y0 + 18 + 62 * k, ":alpha='min(1,max(0,(t-0.12)/0.15))'")
    return a, ch


def cut_chain(style, src, ci, i, frames, flip):
    if style == 'sad':
        return base(src, (1080, 1080), frames, i, f"1.1-0.1*on/{frames}" if ci % 2 else f"1+0.1*on/{frames}", flip)
    if style == 'meme':
        return base(src, (1080, 1080), frames, i, f"1+0.12*exp(-on/3)+0.03*on/{frames}", flip)
    a, ch = base(src, (1080, 1080), frames, i, f"1+0.16*exp(-on/4)+0.05*on/{max(frames, 1)}", flip)
    amp = 22 if style == 'rapid' else 38
    ch += (f",scale=1160:1160,crop=1080:1080:x='40+{amp}*sin(n*2.3)*exp(-n/6)':y='40+{amp}*cos(n*3.1)*exp(-n/6)',"
           f"rgbashift=rh=-14:bh=14:enable='lt(n,{3 if style == 'rapid' else 5})'")
    if style != 'rapid':
        ch += ",split[g1][g2];[g2]gblur=sigma=18[g3];[g1][g3]blend=all_mode=screen:all_opacity=0.28"
    if style == 'rapid':
        ch += ",eq=brightness=0.3:enable='lt(n,2)'"
    if ci == 0:  # the drop
        ch += ",negate=enable='lt(n,2)',eq=brightness=0.45:enable='between(n,2,3)',eq=brightness=0.2:enable='between(n,4,5)'"
    return a, ch + ",format=yuv420p"


def main(spec):
    style = spec.get('style', 'aura')
    if 'panels' not in spec:
        spec['panels'] = [{'src': spec['hero'], 'lines': spec['lines'], 'dur': spec.get('intro', 7.0)}]
    pan_f = [round(p['dur'] * FPS) for p in spec['panels']]
    if style == 'sad':
        cut_s = [spec.get('cut_dur', 2.4)] * len(spec['cuts'])
    else:
        cut_s = onset_cuts(spec['music'], spec['drop'], GAPS[style])
    cut_f = [max(6, round(s * FPS)) for s in cut_s]
    srcs = [(spec['cuts'][k % len(spec['cuts'])], (k // len(spec['cuts'])) % 2 == 1) for k in range(len(cut_f))]

    tmp = tempfile.mkdtemp()
    args, chains, labels, durs, i = [], [], [], [], 0
    for pi, (p, f) in enumerate(zip(spec['panels'], pan_f)):
        a, ch = panel_chain(style, p, pi, i, f, tmp)
        if pi == 0:
            ch += ",fade=in:st=0:d=0.5"
        args += a; chains.append(ch + f",setsar=1[v{i}]"); labels.append(f"[v{i}]"); durs.append(f / FPS); i += 1
    for ci, ((c, flip), f) in enumerate(zip(srcs, cut_f)):
        a, ch = cut_chain(style, c, ci, i, f, flip)
        args += a; chains.append(ch + f",setsar=1[v{i}]"); labels.append(f"[v{i}]"); durs.append(f / FPS); i += 1
    n_vid = i

    XF = 0.6
    if style == 'sad':  # dissolves; every transition eats XF seconds
        prev, off = labels[0], 0.0
        for k in range(1, len(labels)):
            off += durs[k - 1] - XF
            chains.append(f"{prev}{labels[k]}xfade=transition=fade:duration={XF}:offset={off:.3f}[x{k}]"); prev = f"[x{k}]"
        total = sum(durs) - XF * (len(durs) - 1)
        drop_at = sum(durs[:len(pan_f)]) - XF * len(pan_f)
        chains.append(f"{prev}fade=out:st={total - 1.2:.3f}:d=1.2,hue=s=0.12,eq=contrast=1.08:brightness=0.05:gamma=1.15,"
                      "drawbox=x=0:y=0:w=1080:h=110:color=black:t=fill,drawbox=x=0:y=970:w=1080:h=110:color=black:t=fill[vc]")
    else:
        end_f, end_col = (6, 'white') if style == 'rapid' else (20, 'black')
        chains.append(f"color={end_col}:s=1080x1080:r={FPS}:d={end_f / FPS},setsar=1,format=yuv420p[vb]")
        chains.append(''.join(labels) + f"[vb]concat=n={len(labels) + 1}:v=1:a=0" +
                      (",eq=contrast=1.12:saturation=1.25" if style == 'rapid' else '') + "[vc]")
        total = sum(durs) + end_f / FPS
        drop_at = sum(pan_f) / FPS
    chains.append("[vc]noise=alls=7:allf=t,vignette=PI/5,pad=1080:1920:0:420:black,format=yuv420p[v]")

    # audio: song placed so its drop lands where the cuts start, plus style SFX
    args += ['-ss', str(spec['drop'] - drop_at), '-t', str(total), '-i', spec['music']]
    sfx = []
    if style == 'meme':
        sfx = [('boom', durs[0], 1.0)]
    elif style in ('rapid', 'ramp'):
        sfx = [('hit', drop_at, 0.7)] + ([('whoosh', drop_at + sum(cut_s[:-1]) - 0.25, 0.6)] if style == 'ramp' else [])
    sfx = [(SFX[name], at, vol) for name, at, vol in sfx if name in SFX]
    mix = [f"[{n_vid}:a]volume={0.55 if style == 'meme' else 1.0}[m]"]
    for k, (f, at, vol) in enumerate(sfx):
        args += ['-i', f]
        d = int(at * 1000)
        mix.append(f"[{n_vid + 1 + k}:a]volume={vol},adelay={d}|{d}[s{k}]")
    mix.append(''.join(['[m]'] + [f'[s{k}]' for k in range(len(sfx))]) +
               f"amix=inputs={1 + len(sfx)}:normalize=0:duration=first,afade=t=in:d=0.3,"
               f"afade=t=out:st={total - 0.8:.3f}:d=0.8,loudnorm=I=-14:TP=-1.5[a]")
    chains += mix

    os.makedirs(os.path.dirname(os.path.abspath(spec['out'])), exist_ok=True)
    cmd = ['ffmpeg', '-v', 'error', '-y', *args, '-filter_complex', ';'.join(chains), '-map', '[v]', '-map', '[a]',
           '-t', f'{total:.3f}', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k',
           '-movflags', '+faststart', spec['out']]
    subprocess.run(cmd, check=True)
    print(f"{spec['out']}  [{style}] {total:.2f}s, drop at {drop_at:.2f}s, cuts {[round(s, 2) for s in cut_s]}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit('usage: python make.py spec.json')
    spec_path = os.path.abspath(sys.argv[1])
    os.chdir(os.path.dirname(spec_path))
    spec = json.load(open(spec_path, encoding='utf-8'))
    configure(spec)
    main(spec)

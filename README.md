# Beat Meme Reels

Make 9:16 meme reels where every cut lands on the beat. You give it some pictures or clips, a song and a line or two of text. It finds the drop, detects the real onsets after it, and renders a finished reel with ffmpeg.

## Styles

| Style | Look |
|---|---|
| `aura` | White caption bar, an impact frame on the drop, then about 1.6 s cuts with shake, RGB split and glow. Made for phonk. |
| `sad` | Black-and-white letterbox, italic lowercase subtitles, slow dissolves, no drop. For sad or lofi songs. |
| `meme` | Classic white top caption, a smash zoom and boom on the punchline, quick plain cuts. |
| `rapid` | A short hook, then 10+ cuts on every kick with flips and flashes. Ends on a white flash. |
| `ramp` | Huge one-word-at-a-time kinetic text, cuts that speed up, a slam ending. |

## Requirements

- Python 3.10+ with Pillow (`pip install -r requirements.txt`)
- [ffmpeg](https://ffmpeg.org/download.html) on your PATH
- Fonts: Arial Bold, Georgia Italic and Impact by default (they ship with Windows). On macOS or Linux, set `"fonts"` in the spec.

## Use

**1. Find the drop** in your song:

```powershell
python drop.py song.mp3
# 50.85s  score 1.13  beat~0.35s
```

**2. Number your pictures.** Put them in folders under `image_dir` and make a contact sheet:

```powershell
python sheet.py pics/hero hero_sheet.jpg
```

`hero#4` in a spec means picture number 4 on that sheet. You can also give a plain file path or a video clip.

**3. Write a spec** (see [example/spec.json](example/spec.json)):

```json
{
  "out": "out/reel.mp4",
  "style": "aura",
  "image_dir": "pics",
  "panels": [{"src": "hero#0", "lines": ["ME AFTER FIXING", "*ONE BUG"], "dur": 3.5}],
  "cuts": ["hero#1", "hero#2", "clip.mp4"],
  "music": "song.mp3",
  "drop": 50.85
}
```

- `panels`: the text setup before the drop. You can have several panels, for example a setup and then a punchline. A line starting with `*` is shown in red.
- `cuts`: what plays after the drop. The list cycles, with flipped copies, if the style needs more cuts than you gave.
- `drop`: the time in the song where the cuts start. The song is placed so its drop lands exactly when the panels end.
- `sfx` (optional): `boom`, `hit`, `whoosh` sound files. Any that are missing are skipped.
- `fonts` (optional): `bold`, `italic`, `impact` font file paths.

**4. Render**:

```powershell
python make.py spec.json
```

Output is 1080x1920 H.264 with audio normalised to -14 LUFS, ready for Reels, Shorts and TikTok.

## Rights

Use pictures, clips and music you have the rights to use. Platforms may mute or block copyrighted songs.

## License

MIT. See [LICENSE](LICENSE).

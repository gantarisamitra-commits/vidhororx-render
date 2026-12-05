#!/usr/bin/env python3
"""ZombieX chapter renderer v1 (starter).

Renders one chapter from a staging folder:
  staging/beatmap.json   scenes, camera moves, disclaimer lines
  staging/subtitles.json subtitle segments (start/end seconds, text)
  staging/audio.mp3      narration (optional, room tone is generated if missing)
  staging/images/*.jpg   scene images, downscaled to 1280x720 in staging

Output: 1920x1080, 24 fps, H.264 mp4 with loudness normalised toward
-16 LUFS and true peak below -1 dBTP (ffmpeg loudnorm, then measured).

Camera moves are approximated with ffmpeg zoompan (Ken Burns style).
This is v1: moves are smooth eased zooms/pans, not true 3D parallax.
No gore is drawn by this script. The only text in the video is the
subtitle overlay and, on Chapter 1 only, the 0-4s disclaimer.

Usage:
  python3 render_chapter.py --staging staging --slug kiriman-gudang-distribusi \
      --chapter 1 --out video-kiriman-gudang-distribusi-ch1.mp4
"""
import argparse
import json
import os
import subprocess
import sys

FPS = 24
W, H = 1920, 1080
MAX_STAGING_BYTES = 20 * 1024 * 1024
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd, check=True):
    print("+ " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-4000:], file=sys.stderr)
        print(r.stderr[-4000:], file=sys.stderr)
        if check:
            raise SystemExit(f"command failed ({r.returncode}): {cmd[0]}")
    return r


def staging_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    return total


def zoompan_filter(move, frames):
    """Return a zoompan filter string for one scene."""
    f = frames
    if move == "pull-back":
        return (f"zoompan=z='1.15-0.15*on/{f}':x='iw/2-(iw/zoom/2)':"
                f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}")
    if move == "pan":
        return (f"zoompan=z='1.15':x='(iw-iw/zoom)*(on/{f})':"
                f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}")
    if move == "tilt":
        return (f"zoompan=z='1.15':x='iw/2-(iw/zoom/2)':"
                f"y='(ih-ih/zoom)*(1-on/{f})':d=1:s={W}x{H}:fps={FPS}")
    if move == "arc":
        return (f"zoompan=z='1.12':x='(iw-iw/zoom)*(on/{f})':"
                f"y='(ih-ih/zoom)*(1-on/{f})':d=1:s={W}x{H}:fps={FPS}")
    if move == "drift":
        return (f"zoompan=z='1.08':x='(iw-iw/zoom)/2+10*sin(on/10)':"
                f"y='(ih-ih/zoom)/2+8*cos(on/12)':d=1:s={W}x{H}:fps={FPS}")
    # default: dolly-in
    return (f"zoompan=z='1+0.15*on/{f}':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}")


def ass_escape(text):
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def write_ass(subtitles, offset, path):
    """Write an ASS subtitle file. Font size 45, bold white, thin black stroke."""
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,DejaVu Sans,45,&H00FFFFFF,&H000000FF,&H00000000,"
        "&H80000000,-1,0,0,0,100,100,0,0,1,2,0,2,80,80,60,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text",
    ]
    def fmt(t):
        t = max(0.0, t)
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = t % 60
        return f"{h}:{m:02d}:{s:05.2f}"
    for seg in subtitles:
        start = seg["start"] + offset
        end = seg["end"] + offset
        text = ass_escape(seg["text"]).replace("\n", "\\N")
        lines.append(
            f"Dialogue: 0,{fmt(start)},{fmt(end)},Default,,0,0,0,,{text}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--chapter", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    staging = args.staging
    with open(os.path.join(staging, "beatmap.json"), encoding="utf-8") as fh:
        beatmap = json.load(fh)
    subs_path = os.path.join(staging, "subtitles.json")
    subtitles = []
    if os.path.exists(subs_path):
        with open(subs_path, encoding="utf-8") as fh:
            subtitles = json.load(fh)

    total = staging_size(staging)
    print(f"staging total: {total} bytes (limit {MAX_STAGING_BYTES})")
    if total > MAX_STAGING_BYTES:
        raise SystemExit("staging total exceeds 20 MB, refusing to render")

    scenes = beatmap["scenes"]
    if not scenes:
        raise SystemExit("beatmap has no scenes")
    disclaimer = beatmap.get("disclaimer_lines", []) if args.chapter == 1 else []
    disc_dur = 4.0 if disclaimer else 0.0

    work = os.path.join(os.path.dirname(os.path.abspath(args.out)) or ".",
                        ".render-work")
    os.makedirs(work, exist_ok=True)

    # 1. Render each scene as a clip with its camera move.
    scene_files = []
    t = disc_dur
    for i, scene in enumerate(scenes):
        dur = float(scene["duration"])
        frames = max(1, int(round(dur * FPS)))
        img = os.path.join(staging, scene["image"])
        if not os.path.exists(img):
            raise SystemExit(f"missing scene image: {img}")
        clip = os.path.join(work, f"scene{i}.mp4")
        filt = zoompan_filter(scene.get("move", "dolly-in"), frames)
        run(["ffmpeg", "-y", "-loop", "1", "-i", img,
             "-vf", f"scale={W}:{H},{filt}",
             "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-r", str(FPS), clip])
        scene_files.append(clip)
        print(f"scene {i}: {scene.get('move')} {dur}s {scene['image']}")
        t += dur
    total_dur = t

    # 2. Concatenate scene clips.
    concat_list = os.path.join(work, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as fh:
        for clip in scene_files:
            fh.write(f"file '{clip}'\n")
    body = os.path.join(work, "body.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
         "-c", "copy", body])

    # 3. Disclaimer segment for Chapter 1 (dark screen, 2 lines, no narration).
    video_in = body
    if disclaimer:
        disc = os.path.join(work, "disclaimer.mp4")
        line1 = disclaimer[0] if len(disclaimer) > 0 else ""
        line2 = disclaimer[1] if len(disclaimer) > 1 else ""
        draw = (
            f"drawtext=fontfile={FONT}:text='{line1}':fontsize=54:"
            f"fontcolor=white:borderw=2:bordercolor=black:"
            f"x=(w-text_w)/2:y=(h/2-70),"
            f"drawtext=fontfile={FONT}:text='{line2}':fontsize=54:"
            f"fontcolor=white:borderw=2:bordercolor=black:"
            f"x=(w-text_w)/2:y=(h/2+10)"
        )
        run(["ffmpeg", "-y", "-f", "lavfi",
             "-i", f"color=c=black:s={W}x{H}:r={FPS}:d={disc_dur}",
             "-vf", draw, "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-r", str(FPS), disc])
        concat2 = os.path.join(work, "concat2.txt")
        with open(concat2, "w", encoding="utf-8") as fh:
            fh.write(f"file '{disc}'\nfile '{body}'\n")
        video_in = os.path.join(work, "with-disc.mp4")
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat2,
             "-c", "copy", video_in])

    # 4. Audio: narration if present, else quiet brown-noise room tone.
    audio = os.path.join(staging, "audio.mp3")
    audio_in = os.path.join(work, "audio.m4a")
    if os.path.exists(audio):
        run(["ffmpeg", "-y", "-i", audio, "-t", str(total_dur),
             "-c:a", "aac", "-b:a", "128k", audio_in])
    else:
        print("no audio.mp3 in staging, generating quiet room tone")
        run(["ffmpeg", "-y", "-f", "lavfi",
             "-i", f"anoisesrc=color=brown:duration={total_dur}:amplitude=0.02",
             "-af", "volume=0.15", "-c:a", "aac", "-b:a", "128k", audio_in])

    # 5. Subtitles (ASS, 45px bold white, thin black stroke, bottom centre).
    ass_path = os.path.join(work, "subs.ass")
    write_ass(subtitles, disc_dur, ass_path)

    # 6. Mux + loudness normalisation toward -16 LUFS, TP below -1 dBTP.
    tmp_out = os.path.join(work, "loud.mp4")
    run(["ffmpeg", "-y", "-i", video_in, "-i", audio_in,
         "-vf", f"ass={ass_path}",
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "128k",
         "-shortest", tmp_out])

    # 7. Measure loudness and report.
    r = run(["ffmpeg", "-i", tmp_out, "-vn",
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
             "-f", "null", "-"], check=False)
    report = {"measured": r.stderr}
    import re as _re
    _m = _re.search(r"\{.*?\}", r.stderr, _re.DOTALL)
    if _m:
        try:
            report = json.loads(_m.group(0))
        except ValueError:
            pass
    print("loudness report:", json.dumps(report, indent=2))
    with open(os.path.join(os.path.dirname(os.path.abspath(args.out)),
                           "loudness-report.json"), "w",
              encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    os.replace(tmp_out, args.out)
    print(f"done: {args.out} duration={total_dur:.1f}s "
          f"chapter={args.chapter} slug={args.slug}")


if __name__ == "__main__":
    main()

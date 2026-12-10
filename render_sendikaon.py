#!/usr/bin/env python3
"""render_sendikaon.py — farm driver for Sendikaon (/hororbromuse) renders.

Runs ONE segment of a Sendikaon-family episode on a GitHub Actions
runner. The per-frame Python renderer lives in the staging branch
(`staging/render.py`, project-specific, vendored with sendikaon_lib.py
+ sprites + timings); this driver is project-agnostic:

  1. read staging/segments.json -> [t0, t1] for --segment N
  2. run: python3 staging/render.py --t0 T0 --t1 T1 --out OUT
  3. verify the segment with ffprobe (duration / 1920x1080 / 24 fps /
     video-only, no audio) and write render-report.json next to it

Audio mix + concat + effects + mux stay LOCAL (see SENDIKAON.md).
The ZombieX renderer (render_chapter.py, ffmpeg zoompan) is untouched.

Usage (from the repo root, on a staging branch):
  python3 render_sendikaon.py --staging staging --segment 0 \
      --out seg-tulang-di-dandang-0.mp4
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd))
        print(r.stderr[-3000:])
        raise SystemExit(1)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True,
                    help="staging dir (render.py + segments.json + assets)")
    ap.add_argument("--segment", type=int, required=True,
                    help="segment index into staging/segments.json")
    ap.add_argument("--out", required=True, help="output segment mp4")
    a = ap.parse_args()

    staging = Path(a.staging)
    seg_file = staging / "segments.json"
    render_py = staging / "render.py"
    for p in (seg_file, render_py):
        if not p.exists():
            print(f"missing in staging: {p}")
            raise SystemExit(2)
    segs = json.loads(seg_file.read_text())["segments"]
    if not 0 <= a.segment < len(segs):
        print(f"segment {a.segment} out of range (0..{len(segs) - 1})")
        raise SystemExit(2)
    t0, t1 = segs[a.segment]
    print(f"segment {a.segment}: {t0}-{t1}s ({t1 - t0:.1f}s) -> {a.out}",
          flush=True)

    t_start = time.time()
    r = subprocess.run([sys.executable, str(render_py),
                        "--t0", str(t0), "--t1", str(t1),
                        "--out", str(a.out)])
    if r.returncode != 0:
        raise SystemExit(f"render.py exit {r.returncode}")
    render_s = time.time() - t_start

    # --- verify with ffprobe ---
    out = Path(a.out)
    if not out.exists() or out.stat().st_size == 0:
        raise SystemExit(f"no output: {a.out}")
    probe = run(["ffprobe", "-v", "error", "-show_entries",
                 "stream=codec_type,width,height,r_frame_rate,codec_name",
                 "-show_entries", "format=duration,size",
                 "-of", "json", str(out)])
    j = json.loads(probe.stdout)
    fmt = j["format"]
    videos = [s for s in j["streams"] if s["codec_type"] == "video"]
    audios = [s for s in j["streams"] if s["codec_type"] == "audio"]
    assert len(videos) == 1, f"expected 1 video stream, got {len(videos)}"
    v = videos[0]
    dur = float(fmt["duration"])
    expected = t1 - t0
    report = {
        "segment": a.segment,
        "t0": t0,
        "t1": t1,
        "out": str(out),
        "duration": dur,
        "expected_duration": expected,
        "duration_diff": dur - expected,
        "width": v["width"],
        "height": v["height"],
        "fps": v["r_frame_rate"],
        "codec": v["codec_name"],
        "size_bytes": int(fmt["size"]),
        "audio_streams": len(audios),
        "render_seconds": round(render_s, 1),
    }
    print(json.dumps(report, indent=2), flush=True)
    ok = (abs(dur - expected) <= 0.5 and v["width"] == 1920
          and v["height"] == 1080 and v["r_frame_rate"] == "24/1"
          and len(audios) == 0)
    Path("render-report.json").write_text(json.dumps(report, indent=2))
    if not ok:
        raise SystemExit("VERIFY FAILED: " + json.dumps(report))
    print("VERIFY PASS", flush=True)


if __name__ == "__main__":
    main()

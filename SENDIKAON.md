# vidhororx-render — Sendikaon farm (`render-sendikaon.yml`)

GitHub Actions as a free cloud render farm for Sendikaon-family episodes
(`/hororbromuse` engine: per-frame Python/Pillow renderer with sprites,
fog, glow, steam — NOT the ffmpeg-zoompan ZombieX renderer, which lives
in `render-chapter.yml` and is untouched).

## How it works

1. Muse prepares a staging branch `staging/<slug>-sendikaon` from `main`
   (so it carries this workflow + `render_sendikaon.py`).
2. Dispatch `render-sendikaon.yml` with `slug`, `segment_start`,
   `segment_end` (indices into `staging/segments.json`) and `ref`
   (the staging branch). One matrix job renders one segment in parallel.
3. Each job installs ffmpeg + Pillow + numpy, runs
   `render_sendikaon.py --staging staging --segment N`, verifies the
   segment with ffprobe (duration / 1920x1080 / 24 fps / video-only),
   and uploads `sendikaon-<slug>-seg<N>.mp4` + `render-report.json`
   as an artifact (1 day retention — `cleanup.yml` deletes older
   artifacts and `staging/*` branches daily, do not disable it).
4. Download the artifacts locally, then concat + effects + audio mux
   locally as usual. The farm renders VIDEO ONLY, no audio.

## Staging format (`staging/` on the staging branch)

```
staging/
  render.py         project render script: must accept
                    --t0 <sec> --t1 <sec> --out <mp4> and render the
                    absolute time range [t0, t1) as video-only mp4.
                    (Adapted from the local render script: vendored
                    helpers in sendikaon_lib.py, no absolute paths.)
  sendikaon_lib.py  vendored helpers (fog/glow/lamp/dust/sprite funcs)
  segments.json     {"segments": [[t0, t1], ...]} — segment table;
                    index N is what segment_start/segment_end address.
  timings-*.json    chunk timings the render script reads (if any)
  beatmap-*.json    reference only (not read by the renderer)
  sprites/          PNG sprites the render script pastes (grade/paste
                    at render time; keep total staging <= 20 MB —
                    downscale/compress big backgrounds first)
```

Audio is NEVER uploaded to staging (render is video-only; the audio
mix stays local). No secrets in staging, in logs, or in commit messages
— the repo is public.

## Dispatch from Muse (helper)

```bash
python3 ~/workspace/custom-connectors/custom.github/bin/github_actions.py \
  dispatch --workflow render-sendikaon.yml \
  --ref staging/<slug>-sendikaon \
  --inputs-json '{"slug": "<slug>", "segment_start": "0", "segment_end": "5", "ref": "staging/<slug>-sendikaon"}'
```

## Test record

- 2026-12-10: test segment 0 (0–30 s) of the 3-min pilot
  "TULANG DI DANDANG!" v3, branch
  `staging/tulang-di-dandang-sendikaon-test` — **PASS**.
  Run 48504717866, conclusion `success`, wall 08:27:05→08:29:03 UTC
  (118 s). Artifact `sendikaon-tulang-di-dandang-seg0`
  (id 16383860351, 1,551,667 bytes, expires 2026-12-11T08:28:59Z).
  `render-report.json`: duration 30.0 s, 1920x1080, 24/1 fps, h264,
  0 audio streams, render 68.6 s on the runner vs 151.7 s local
  (2.2× faster). Frames pixel-identical to the local render
  (mean|diff| ≤ 0.005 at t=2/15/29 s). Staging total 3,842,279 bytes
  (~3.7 MB, limit 20 MB). Local reference for that segment: ~150 s
  on the dev VM (LAPORAN-PILOT-3menit-v3.md: seg0 150 dtk).

## Files

- `.github/workflows/render-sendikaon.yml` — the Actions workflow.
- `render_sendikaon.py` — farm driver: segment lookup + run + ffprobe verify.
- `staging/` — one episode's staging files, on staging branches only.

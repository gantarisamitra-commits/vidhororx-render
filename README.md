# vidhororx-render — ZombieX render farm

GitHub Actions as a free cloud render farm for ZombieX (v10.6).
Each chapter is rendered on a GitHub-hosted Ubuntu runner (2 CPU),
not on a local machine. The workflow is `render-chapter.yml` and the
rendered chapter is downloaded as an artifact.

## How it works

1. Muse prepares a staging folder for one chapter (see below).
2. `render_github.py` uploads the staging files to a branch
   `staging/<slug>-ch<N>` and dispatches the workflow on that branch.
3. The runner installs ffmpeg, runs `render_chapter.py`, checks
   loudness, and uploads `video-<slug>-ch<N>.mp4` as an artifact
   (7 day retention).
4. The artifact is downloaded and checked. One chapter failing does
   not break the others, because rendering is per chapter.

## Trigger from Muse

The render is triggered with the GitHub API (workflow dispatch).
Inputs: `slug` (default `kiriman-gudang-distribusi`), `chapter`
(default `1`), `ref` (default `main`, normally the staging branch).

From the command line, with a token in the environment only:

```bash
export GITHUB_TOKEN=...   # never put a token in a file or in chat
python3 render_github.py --slug kiriman-gudang-distribusi --chapter 1 \
    --staging ./staging
```

## Staging format

```
staging/
  beatmap.json      scenes: [{image, duration, move}], disclaimer_lines (Ch1)
  subtitles.json    [{start, end, text}]
  audio.mp3         narration (optional; room tone is generated if missing)
  images/
    scene1.jpg      downscaled to 1280x720 (renderer only uses 960x540,
                    staging total must stay <= 20 MB)
```

Camera moves in `beatmap.json`, one per scene: `dolly-in`,
`pull-back`, `pan`, `tilt`, `arc`, `drift`. Subtitles are rendered
at 45 px bold white with a thin black stroke, bottom centre, max
2 lines. The disclaimer visual appears only on Chapter 1, seconds
0-4, two lines on a dark screen, ambience only, no narration over it.

## Renderer v1 — honest limits

`render_chapter.py` is a starter renderer, not the full hybrid
engine. Camera moves are ffmpeg `zoompan` approximations with
smooth easing, not true 3D parallax or layered depth. There is no
glow-in-image-space pass, no shock zoom/shake pass, and no
contact-sheet quality gate in the runner. Loudness is normalised
with ffmpeg `loudnorm` toward -16 LUFS and then measured and
reported in `loudness-report.json`; true peak is targeted below
-1 dBTP. Check the rendered chapter by eye before using it in a
full episode, and treat the first render of a new episode as a
style check, the same way the style preview is checked.

## Files

- `.github/workflows/render-chapter.yml` — the Actions workflow.
- `render_chapter.py` — ffmpeg chapter renderer (v1).
- `render_github.py` — local driver: package, dispatch, poll, download.
- `staging/` — one chapter's staging files, on staging branches only.

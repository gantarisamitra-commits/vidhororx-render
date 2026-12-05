#!/usr/bin/env python3
"""render_github.py — local driver for the ZombieX render farm.

Packages a local staging folder, uploads it to a staging branch,
dispatches render-chapter.yml on that branch, polls the run, and
downloads the resulting artifact.

The GitHub token is NEVER hardcoded here. Pass it in the environment
as GITHUB_TOKEN (a classic PAT with repo + workflow scopes, or a
fine-grained token with Actions and Contents write on this repo).

Usage:
  export GITHUB_TOKEN=...   # in your shell only, never in a file or chat
  python3 render_github.py --repo gantarisamitra-commits/vidhororx-render \
      --slug kiriman-gudang-distribusi --chapter 1 --staging ./staging

  python3 render_github.py --repo gantarisamitra-commits/vidhororx-render \
      --slug kiriman-gudang-distribusi --chapter 1 --staging ./staging \
      --only package        # package + upload only, no dispatch

Staging folder layout (see README.md):
  staging/beatmap.json
  staging/subtitles.json
  staging/audio.mp3        (optional, room tone is generated if missing)
  staging/images/*.jpg     (downscaled to 1280x720 by this driver)

Status: the package + upload + dispatch + poll path is implemented
from the GitHub REST API docs. The artifact download path is
implemented the same way but is UNTESTED until the first real run
finishes in this repo.
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com"
MAX_STAGING_BYTES = 20 * 1024 * 1024


def call(method, path, token, body=None, raw=False):
    req = urllib.request.Request(
        API + path, data=json.dumps(body).encode() if body is not None else None,
        method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
            return resp.status, json.loads(data) if data and not raw else data
    except urllib.error.HTTPError as e:
        payload = e.read().decode(errors="replace")
        try:
            payload = json.loads(payload)
        except ValueError:
            pass
        return e.code, payload


def staging_files(staging):
    out = []
    for root, _dirs, files in os.walk(staging):
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = os.path.relpath(full, os.path.dirname(staging.rstrip("/")))
            out.append((full, rel))
    return out


def check_staging(staging):
    total = sum(os.path.getsize(f) for f, _ in staging_files(staging))
    print(f"staging total: {total} bytes (limit {MAX_STAGING_BYTES})")
    if total > MAX_STAGING_BYTES:
        raise SystemExit("staging exceeds 20 MB, downscale images first")


def downscale_images(staging):
    from PIL import Image
    img_dir = os.path.join(staging, "images")
    if not os.path.isdir(img_dir):
        return
    for name in os.listdir(img_dir):
        path = os.path.join(img_dir, name)
        im = Image.open(path)
        if im.width > 1280:
            ratio = 1280 / im.width
            im = im.resize((1280, int(im.height * ratio)), Image.LANCZOS)
            im.convert("RGB").save(path, "JPEG", quality=82)
            print(f"downscaled {name} to 1280 wide")


def get_branch_sha(repo, token, branch):
    status, data = call("GET", f"/repos/{repo}/git/ref/heads/{branch}", token)
    if status != 200:
        raise SystemExit(f"cannot read branch {branch}: {status} {data}")
    return data["object"]["sha"]


def create_branch(repo, token, branch, sha):
    status, data = call("POST", f"/repos/{repo}/git/refs", token,
                        {"ref": f"refs/heads/{branch}", "sha": sha})
    if status == 422:
        print(f"branch {branch} already exists, reusing it")
        return
    if status != 201:
        raise SystemExit(f"cannot create branch {branch}: {status} {data}")
    print(f"created branch {branch}")


def put_file(repo, token, branch, repo_path, local_path):
    with open(local_path, "rb") as fh:
        content = base64.b64encode(fh.read()).decode()
    status, existing = call(
        "GET", f"/repos/{repo}/contents/{repo_path}?ref={branch}", token)
    body = {"message": f"staging: {repo_path}",
            "content": content, "branch": branch}
    if status == 200 and isinstance(existing, dict):
        body["sha"] = existing["sha"]
    status, data = call("PUT", f"/repos/{repo}/contents/{repo_path}",
                        token, body)
    if status not in (200, 201):
        raise SystemExit(f"cannot upload {repo_path}: {status} {data}")
    print(f"uploaded {repo_path} -> {data['commit']['sha'][:7]}")
    return data["commit"]["sha"]


def dispatch(repo, token, branch, slug, chapter):
    status, data = call(
        "POST", "/repos/" + repo + "/actions/workflows/render-chapter.yml/dispatches",
        token, {"ref": branch,
                "inputs": {"slug": slug, "chapter": str(chapter),
                           "ref": branch}})
    if status != 204:
        raise SystemExit(f"dispatch failed: {status} {data}")
    print(f"dispatched render-chapter.yml on {branch}")


def poll(repo, token, branch, timeout_min=20):
    deadline = time.time() + timeout_min * 60
    run_id = None
    while time.time() < deadline:
        status, data = call(
            "GET", f"/repos/{repo}/actions/workflows/render-chapter.yml/runs"
                   f"?branch={branch}&per_page=5", token)
        if status != 200:
            raise SystemExit(f"cannot list runs: {status} {data}")
        runs = data.get("workflow_runs", [])
        if runs:
            run = runs[0]
            run_id = run["id"]
            print(f"run {run_id}: status={run['status']} "
                  f"conclusion={run.get('conclusion')}")
            if run["status"] == "completed":
                return run
        time.sleep(30)
    raise SystemExit("timed out waiting for the run to complete")


def download_artifact(repo, token, run, slug, chapter, out_dir):
    run_id = run["id"]
    status, data = call(
        "GET", f"/repos/{repo}/actions/runs/{run_id}/artifacts", token)
    if status != 200:
        raise SystemExit(f"cannot list artifacts: {status} {data}")
    arts = data.get("artifacts", [])
    if not arts:
        raise SystemExit("run completed but no artifact was uploaded")
    art = arts[0]
    print(f"artifact: {art['name']} size={art['size_in_bytes']} "
          f"expired={art['expired']}")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, f"{art['name']}.zip")
    # Artifact download returns a 302 to a signed URL. Follow it
    # WITHOUT the GitHub token (the signed URL carries its own auth).
    req = urllib.request.Request(
        API + f"/repos/{repo}/actions/artifacts/{art['id']}/zip")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Authorization", f"Bearer {token}")
    opener = urllib.request.build_opener(
        urllib.request.HTTPHandler())
    try:
        with opener.open(req, timeout=60) as resp:
            loc = resp.headers.get("Location")
            if loc:
                with urllib.request.urlopen(loc, timeout=120) as dl:
                    with open(dest, "wb") as fh:
                        fh.write(dl.read())
            else:
                with open(dest, "wb") as fh:
                    fh.write(resp.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"artifact download failed: {e.code}")
    print(f"downloaded artifact to {dest}")
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="gantarisamitra-commits/vidhororx-render")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--chapter", type=int, required=True)
    ap.add_argument("--staging", required=True)
    ap.add_argument("--only", choices=["package", "all"], default="all")
    ap.add_argument("--out-dir", default="./out")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set in the environment")
    branch = f"staging/{args.slug}-ch{args.chapter}"
    files = staging_files(args.staging)
    check_staging(args.staging)
    downscale_images(args.staging)
    check_staging(args.staging)

    main_sha = get_branch_sha(args.repo, token, "main")
    create_branch(args.repo, token, branch, main_sha)
    for local, rel in files:
        put_file(args.repo, token, branch, rel, local)
    if args.only == "package":
        print(f"packaged to branch {branch}, dispatch skipped")
        return
    dispatch(args.repo, token, branch, args.slug, args.chapter)
    run = poll(args.repo, token, branch)
    print(f"run {run['id']} conclusion={run.get('conclusion')} "
          f"url={run['html_url']}")
    if run.get("conclusion") != "success":
        raise SystemExit(f"render run did not succeed: {run.get('conclusion')}")
    download_artifact(args.repo, token, run, args.slug, args.chapter,
                      args.out_dir)


if __name__ == "__main__":
    main()

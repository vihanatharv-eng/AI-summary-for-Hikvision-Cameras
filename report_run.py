"""report_run.py - collect evidence for the project report from one real run.

Runs the same pipeline as ultimate_summary.py (same sampling window, thresholds,
prompts and model) on one full day of recorded DVR footage, but keeps every
artefact the report needs:

  report_evidence/<date>/
    console_log.txt        full console output (Figure: terminal output)
    scores.csv             every sampled frame: camera, time, score, decision
    events.json            every change event with the GPT-4o description
    examples/example_N.png frame pair + difference mask for top events
    change_scores.png      change score over the day per camera, with threshold
    contact_<ch>.jpg       all frames of a camera on one sheet (for labelling)
    labels_template.csv    fill in event_present (Y/N) to get precision/recall
    summary.txt            the daily summary text (also sent to Telegram)
    metrics.json           frames, reduction %, run time, tokens, cost
  report_evidence_<date>.zip   everything above, ready to send

Usage (on the machine that can reach the DVR, with .env filled in):
    python report_run.py                    # yesterday's full day, sends Telegram
    python report_run.py --date 2026-12-06  # a specific day
    python report_run.py --no-telegram      # do not send the summary
    python report_run.py --evaluate report_evidence/2026-12-06/labels_template.csv
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---- same settings as ultimate_summary.py ---------------------------------
DVR_LOCAL_IP = os.getenv("DVR_LOCAL_IP")
DVR_USERNAME = os.getenv("DVR_USERNAME", "admin")
DVR_PASSWORD = os.getenv("DVR_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
MODEL = "gpt-4o"
CAMERAS = [
    {"name": "Kitchen/Hall", "channel": "101"},
    {"name": "Hallway", "channel": "201"},
    {"name": "Car Parking", "channel": "301"},
    {"name": "Outside Street", "channel": "401"},
]
START_HOUR, END_HOUR, STEP_MIN = 6, 23, 15
PIXEL_THRESHOLD = 25      # tau
FRAME_THRESHOLD = 3000    # theta
# USD per 1M tokens; override in .env if OpenAI's prices change
PRICE_IN = float(os.getenv("PRICE_IN_PER_M", "2.50"))
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M", "10.00"))


def find_ffmpeg() -> str:
    env = os.getenv("FFMPEG")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    dell = Path(r"C:\Users\DELL\AppData\Local\Microsoft\WinGet\Packages")
    for p in dell.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"):
        return str(p)
    sys.exit("ffmpeg not found: set FFMPEG=... in .env")


class Tee:
    def __init__(self, path: Path):
        self.f = open(path, "w", encoding="utf-8")

    def __call__(self, msg: str = "") -> None:
        line = f"[{datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()


def grab(ffmpeg: str, channel: str, t: datetime, out: Path) -> tuple[bool, float]:
    ts = t.strftime("%Y%m%dt%H%M%Sz")
    url = (f"rtsp://{DVR_USERNAME}:{DVR_PASSWORD}@{DVR_LOCAL_IP}:554"
           f"/Streaming/tracks/{channel}?starttime={ts}")
    t0 = time.perf_counter()
    try:
        subprocess.run([ffmpeg, "-rtsp_transport", "tcp", "-i", url, "-frames:v", "1",
                        "-update", "1", str(out), "-y", "-loglevel", "quiet"], timeout=30)
    except Exception:
        pass
    ok = out.exists() and out.stat().st_size > 1000
    return ok, time.perf_counter() - t0


def prep(path: Path):
    img = cv2.imread(str(path))
    if img is None:
        return None, None
    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (21, 21), 0)
    return img, gray


def change(prev_gray, gray):
    diff = cv2.absdiff(prev_gray, gray)
    mask = cv2.threshold(diff, PIXEL_THRESHOLD, 255, cv2.THRESH_BINARY)[1]
    return float(mask.sum() / 255), mask


def describe(client, path: Path, camera: str, hhmm: str):
    img = base64.b64encode(path.read_bytes()).decode()
    t0 = time.perf_counter()
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img}", "detail": "low"}},
        {"type": "text", "text": f"{camera} at {hhmm}. Movement detected. Describe exactly what changed"
                                 " - person entering or leaving, vehicle moving, animal etc. Be specific."
                                 " 1 sentence only."}]}])
    u = r.usage
    return r.choices[0].message.content, time.perf_counter() - t0, u.prompt_tokens, u.completion_tokens


def example_figure(prev_img, img, mask, title: str, out: Path) -> None:
    h = 360
    def fit(a):
        return cv2.resize(a, (int(a.shape[1] * h / a.shape[0]), h))
    a, b = fit(prev_img), fit(img)
    m = cv2.resize(mask, (b.shape[1], h), interpolation=cv2.INTER_NEAREST)
    overlay = b.copy()
    overlay[m > 0] = (0.45 * overlay[m > 0] + 0.55 * np.array([0, 0, 255])).astype(np.uint8)
    pad = np.full((h, 12, 3), 255, np.uint8)
    row = np.hstack([a, pad, b, pad, overlay])
    bar = np.full((40, row.shape[1], 3), 255, np.uint8)
    w3 = (row.shape[1] - 24) // 3
    for i, lab in enumerate(["Previous frame (t - 15 min)", "Current frame (t)", "Changed pixels (red)"]):
        cv2.putText(bar, lab, (i * (w3 + 12) + 8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.imwrite(str(out), np.vstack([bar, row]))
    (out.with_suffix(".txt")).write_text(title, encoding="utf-8")


def contact_sheet(rows, frames_dir: Path, channel: str, out: Path) -> None:
    tiles = []
    for r in rows:
        p = frames_dir / f"{channel}_{r['time'].replace(':', '')}.jpg"
        img = cv2.imread(str(p)) if p.exists() else None
        tile = np.full((150, 240, 3), 40, np.uint8) if img is None else cv2.resize(img, (240, 150))
        flag = "CHANGED" if r["changed"] == "yes" else ("no frame" if r["grabbed"] == "no" else "")
        col = (0, 0, 255) if flag == "CHANGED" else (255, 255, 255)
        cv2.rectangle(tile, (0, 0), (240, 22), (0, 0, 0), -1)
        cv2.putText(tile, f"{r['time']} {flag}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
        tiles.append(tile)
    cols = 8
    while len(tiles) % cols:
        tiles.append(np.full((150, 240, 3), 255, np.uint8))
    grid = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    cv2.imwrite(str(out), grid, [cv2.IMWRITE_JPEG_QUALITY, 85])


def plot_scores(rows, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(CAMERAS), 1, figsize=(9, 2.0 * len(CAMERAS)), sharex=True)
    for ax, cam in zip(axes, CAMERAS):
        pts = [r for r in rows if r["channel"] == cam["channel"] and r["score"] != ""]
        x = [datetime.strptime(r["time"], "%H:%M") for r in pts]
        y = [max(float(r["score"]), 1) for r in pts]
        ax.plot(x, y, "-", color="#555", lw=1)
        ax.scatter([xx for xx, r in zip(x, pts) if r["changed"] == "yes"],
                   [yy for yy, r in zip(y, pts) if r["changed"] == "yes"], color="red", s=14, zorder=3,
                   label="sent to GPT-4o")
        ax.axhline(FRAME_THRESHOLD, color="red", ls="--", lw=1, label=f"threshold θ = {FRAME_THRESHOLD}")
        ax.set_yscale("log")
        ax.set_ylabel("score S", fontsize=8)
        ax.set_title(f"Camera {cam['channel']} - {cam['name']}", fontsize=9, loc="left")
        ax.tick_params(labelsize=7)
    axes[0].legend(fontsize=7, loc="upper right")
    import matplotlib.dates as mdates
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    axes[-1].set_xlabel("time of day", fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=200)


def evaluate(labels_csv: str) -> None:
    rows = list(csv.DictReader(open(labels_csv, encoding="utf-8")))
    tp = fp = fn = tn = 0
    for r in rows:
        truth = r["event_present"].strip().upper()
        if truth not in ("Y", "N") or r["system_flag"] == "n/a":
            continue
        pred = r["system_flag"] == "yes"
        if pred and truth == "Y":
            tp += 1
        elif pred:
            fp += 1
        elif truth == "Y":
            fn += 1
        else:
            tn += 1
    p = tp / (tp + fp) if tp + fp else 0
    rc = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * p * rc / (p + rc) if p + rc else 0
    res = {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "labelled": tp + fp + fn + tn,
           "precision": round(p, 3), "recall": round(rc, 3), "f1": round(f1, 3)}
    out = Path(labels_csv).with_name("evaluation.json")
    out.write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    print(f"saved {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD (default: yesterday)")
    ap.add_argument("--no-telegram", action="store_true")
    ap.add_argument("--evaluate", help="filled labels_template.csv")
    args = ap.parse_args()
    if args.evaluate:
        return evaluate(args.evaluate)

    for k, v in {"DVR_LOCAL_IP": DVR_LOCAL_IP, "DVR_PASSWORD": DVR_PASSWORD, "OPENAI_API_KEY": OPENAI_API_KEY}.items():
        if not v:
            sys.exit(f"{k} is not set (check your .env)")
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)
    ffmpeg = find_ffmpeg()

    day = datetime.strptime(args.date, "%Y-%m-%d") if args.date else \
        (datetime.now() - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    out = Path("report_evidence") / f"{day:%Y-%m-%d}"
    frames_dir, ex_dir = out / "frames", out / "examples"
    frames_dir.mkdir(parents=True, exist_ok=True)
    ex_dir.mkdir(exist_ok=True)
    log = Tee(out / "console_log.txt")
    run_start = time.perf_counter()
    log(f"CamSummary evidence run for {day:%A %d %B %Y}")
    log(f"Window {START_HOUR:02d}:00-{END_HOUR:02d}:00, every {STEP_MIN} min, "
        f"tau={PIXEL_THRESHOLD}, theta={FRAME_THRESHOLD}, model={MODEL} (detail=low)")

    # TC2: an invalid channel must fail gracefully
    ok, _ = grab(ffmpeg, "901", day.replace(hour=12), frames_dir / "tc2_invalid.jpg")
    log(f"TC2 invalid channel 901: {'UNEXPECTED frame' if ok else 'no frame, handled - run continues'}")

    rows, events, examples = [], [], []
    tok_in = tok_out = 0
    desc_in = desc_out = 0
    detect_ms, grab_s, api_s = [], [], []
    for cam in CAMERAS:
        log(f"Processing {cam['name']} (channel {cam['channel']})...")
        prev = None
        t = day.replace(hour=START_HOUR)
        while t <= day.replace(hour=END_HOUR):
            hhmm = t.strftime("%H:%M")
            f = frames_dir / f"{cam['channel']}_{t:%H%M}.jpg"
            ok, gs = grab(ffmpeg, cam["channel"], t, f)
            grab_s.append(gs)
            row = {"camera": cam["name"], "channel": cam["channel"], "time": hhmm,
                   "grabbed": "yes" if ok else "no", "score": "", "changed": "", "description": ""}
            if ok:
                img, gray = prep(f)
                if prev is not None and gray is not None and prev[1].shape == gray.shape:
                    t0 = time.perf_counter()
                    score, mask = change(prev[1], gray)
                    detect_ms.append((time.perf_counter() - t0) * 1000)
                    row["score"] = int(score)
                    if score > FRAME_THRESHOLD:
                        desc, lat, ti, to = describe(client, f, cam["name"], hhmm)
                        api_s.append(lat)
                        tok_in += ti
                        tok_out += to
                        desc_in += ti
                        desc_out += to
                        row.update(changed="yes", description=desc)
                        events.append({"time": hhmm, "camera": cam["name"], "channel": cam["channel"],
                                       "score": int(score), "description": desc,
                                       "prompt_tokens": ti, "completion_tokens": to,
                                       "latency_s": round(lat, 2)})
                        examples.append((score, prev[0], img, mask, f"{hhmm} {cam['name']}: {desc}"))
                        examples.sort(key=lambda e: -e[0])
                        del examples[6:]
                        log(f"  Change on {cam['name']} at {hhmm}! Score: {int(score)}")
                        log(f"  AI: {desc}")
                    else:
                        row["changed"] = "no"
                        log(f"  {cam['name']} at {hhmm}: no change (score {int(score)})")
                elif prev is None:
                    row["changed"] = "n/a"
                    log(f"  {cam['name']} at {hhmm}: reference frame")
                if gray is not None:
                    prev = (img, gray)
            else:
                log(f"  {cam['name']} at {hhmm}: no frame saved")
            rows.append(row)
            t += timedelta(minutes=STEP_MIN)

    with open(out / "scores.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (out / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    with open(out / "labels_template.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["camera", "channel", "time", "score", "system_flag", "event_present", "notes"])
        for r in rows:
            if r["grabbed"] == "yes":
                w.writerow([r["camera"], r["channel"], r["time"], r["score"], r["changed"], "", ""])
    for i, (_, a, b, m, title) in enumerate(examples, 1):
        example_figure(a, b, m, title, ex_dir / f"example_{i}.png")
    for cam in CAMERAS:
        contact_sheet([r for r in rows if r["channel"] == cam["channel"]], frames_dir, cam["channel"],
                      out / f"contact_{cam['channel']}.jpg")
    plot_scores(rows, out / "change_scores.png")

    log(f"Found {len(events)} change events total")
    summary = "All quiet today! No movement detected on any camera."
    if events:
        combined = "\n".join(f"{e['time']} {e['camera']}: {e['description']}" for e in events)
        prompt = ("Home security assistant. Write a concise daily report from these camera change events. "
                  "Group by morning (before 12), afternoon (12-18), evening (after 18). Only mention actual "
                  "movements of people or vehicles. Note exact times and which camera. End with 1 line overall "
                  f"assessment. Events: {combined}. Date: {day:%A %d %B %Y}")
        t0 = time.perf_counter()
        r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
        api_s.append(time.perf_counter() - t0)
        tok_in += r.usage.prompt_tokens
        tok_out += r.usage.completion_tokens
        summary = r.choices[0].message.content
    message = f"Daily Summary {day:%d %B %Y}\n\n{summary}"
    (out / "summary.txt").write_text(message, encoding="utf-8")
    sent = False
    if not args.no_telegram and TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
        resp = requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                             json={"chat_id": TELEGRAM_CHAT_ID, "text": message[:4096]}, timeout=20)
        sent = resp.ok
        log(f"Telegram delivery: {'OK' if sent else 'FAILED ' + str(resp.status_code)}")

    grabbed = sum(r["grabbed"] == "yes" for r in rows)
    compared = sum(r["changed"] in ("yes", "no") for r in rows)
    metrics = {
        "date": f"{day:%Y-%m-%d}", "slots_per_camera": len(rows) // len(CAMERAS),
        "frames_attempted": len(rows), "frames_grabbed": grabbed, "frames_failed": len(rows) - grabbed,
        "frames_compared": compared, "frames_sent_to_gpt4o": len(events),
        "frame_reduction_percent": round(100 * (1 - len(events) / grabbed), 1) if grabbed else None,
        "events_per_camera": {c["name"]: sum(e["channel"] == c["channel"] for e in events) for c in CAMERAS},
        "run_time_minutes": round((time.perf_counter() - run_start) / 60, 1),
        "avg_frame_grab_s": round(sum(grab_s) / len(grab_s), 2) if grab_s else None,
        "avg_change_detection_ms": round(sum(detect_ms) / len(detect_ms), 2) if detect_ms else None,
        "avg_gpt4o_latency_s": round(sum(api_s) / len(api_s), 2) if api_s else None,
        "prompt_tokens": tok_in, "completion_tokens": tok_out,
        "price_usd_per_m_in_out": [PRICE_IN, PRICE_OUT],
        "cost_usd": round(tok_in / 1e6 * PRICE_IN + tok_out / 1e6 * PRICE_OUT, 4),
        "cost_usd_if_all_frames_sent_estimate": round(
            (desc_in / 1e6 * PRICE_IN + desc_out / 1e6 * PRICE_OUT) / max(len(events), 1) * compared
            + ((tok_in - desc_in) / 1e6 * PRICE_IN + (tok_out - desc_out) / 1e6 * PRICE_OUT), 4),
        "telegram_sent": sent,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    log("METRICS " + json.dumps(metrics))
    log.f.close()
    import zipfile
    zip_path = f"report_evidence_{day:%Y-%m-%d}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in out.rglob("*"):
            if p.is_file() and "frames" not in p.parts:
                z.write(p, p.relative_to(out))
    print(f"\nDone. Send this file back: {zip_path}")


if __name__ == "__main__":
    main()

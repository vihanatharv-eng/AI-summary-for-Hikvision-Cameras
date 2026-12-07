"""Controlled simulation of one day of four home cameras with known ground truth.

Frames are sampled exactly as the batch pipeline does (every 15 min, 06:00-23:00,
69 frames per camera) and passed to the SAME change detector as ultimate_summary.py:
grayscale -> 21x21 Gaussian blur -> absdiff -> threshold tau=25 -> count > theta=3000.

Ground truth: a slot contains an event if the set or position of objects (people,
vehicles, animals) differs from the previous sample of the same camera.
Nuisance effects (not events): gradual daylight change, sensor noise, lights switched
on (indoor), infrared night mode (outdoor), slowly moving shadow (outdoor).
"""
import json, time, csv
from pathlib import Path
import numpy as np
import cv2

W, H = 1280, 720
TAU, THETA = 25, 3000
OUT = Path(__file__).with_name("out"); OUT.mkdir(exist_ok=True)
SLOTS = [6 * 60 + 15 * i for i in range(69)]  # minutes from midnight, 06:00..23:00

CAMS = [
    {"ch": "101", "name": "Kitchen/Hall", "indoor": True},
    {"ch": "201", "name": "Hallway", "indoor": True},
    {"ch": "301", "name": "Car Parking", "indoor": False},
    {"ch": "401", "name": "Outside Street", "indoor": False},
]


def background(seed, indoor):
    rng = np.random.default_rng(seed)
    img = np.zeros((H, W, 3), np.float32)
    top = np.array([200, 190, 175] if indoor else [220, 200, 160], np.float32)
    bot = np.array([120, 115, 110] if indoor else [90, 95, 100], np.float32)
    for y in range(H):
        img[y] = top + (bot - top) * y / H
    for _ in range(14):  # furniture / walls / gate / kerb
        x, y = rng.integers(0, W - 200), rng.integers(H // 4, H - 80)
        w, h = rng.integers(80, 360), rng.integers(40, 220)
        col = rng.integers(40, 200, 3).astype(np.float32)
        cv2.rectangle(img, (int(x), int(y)), (int(x + w), int(y + h)), col.tolist(), -1)
    tex = rng.normal(0, 6, (H, W, 1)).astype(np.float32)
    img += cv2.GaussianBlur(tex, (7, 7), 0)[..., None]
    return np.clip(img, 0, 255)


def daylight(minute, indoor):
    """Ambient light multiplier: rises in the morning, falls towards dusk."""
    h = minute / 60
    sun = np.clip(np.sin(np.pi * (h - 6.0) / 13.0), 0, 1)  # 06:00..19:00
    if indoor:
        return 0.55 + 0.35 * sun
    return 0.25 + 0.75 * sun


def schedule(cam, rng):
    """Return {slot_index: [objects]} describing what is visible at each sample."""
    objs = {i: [] for i in range(len(SLOTS))}
    kinds = {"101": ["person"] * 6 + ["animal"] * 2, "201": ["person"] * 5,
             "301": ["vehicle"] * 3 + ["person"] * 3 + ["animal"], "401": ["person"] * 7 + ["vehicle"] * 4 + ["animal"] * 2}
    oid = 0
    for kind in kinds[cam["ch"]]:
        start = int(rng.integers(0, len(SLOTS) - 2))
        dur = int(rng.integers(1, 3)) if kind != "vehicle" else int(rng.integers(1, 20))
        if cam["ch"] == "301" and kind == "vehicle":
            dur = int(rng.integers(8, 30))  # parked car stays for hours
        x = int(rng.integers(100, W - 400)); y = int(rng.integers(H // 3, H - 320))
        for k in range(dur):
            i = start + k
            if i >= len(SLOTS):
                break
            move = 0 if kind == "vehicle" else int(rng.integers(-150, 150))
            objs[i].append({"id": oid, "kind": kind, "x": int(np.clip(x + move, 20, W - 350)), "y": y})
        oid += 1
    return objs


SCALE = {"101": 1.8, "201": 1.8, "301": 1.3, "401": 1.0}  # closer cameras see larger people


def draw(img, o, rng, k=1.0):
    x, y = o["x"], o["y"]
    col = rng.integers(20, 230, 3).tolist()
    if o["kind"] == "person":
        cv2.ellipse(img, (x + int(30 * k), y + int(20 * k)), (int(20 * k), int(24 * k)), 0, 0, 360, (150, 170, 210), -1)
        cv2.rectangle(img, (x + int(8 * k), y + int(42 * k)), (x + int(52 * k), y + int(170 * k)), col, -1)
    elif o["kind"] == "vehicle":
        cv2.rectangle(img, (x, y + 40), (x + 320, y + 150), col, -1)
        cv2.rectangle(img, (x + 60, y), (x + 250, y + 50), col, -1)
    else:
        cv2.ellipse(img, (x + 40, y + 140), (42, 22), 0, 0, 360, col, -1)


def render(bg, minute, objs, cam, i, rng):
    img = bg.copy()
    obj_rng = np.random.default_rng(1000)  # stable colours per object id
    for o in objs:
        draw(img, o, np.random.default_rng(o["id"] * 7 + int(cam["ch"])), SCALE[cam["ch"]] if o["kind"] == "person" else 1.0)
    unlit = img.copy()
    light = daylight(minute, cam["indoor"])
    img = unlit * light
    if cam["indoor"] and minute >= 18 * 60 + 30:      # room lights switched on at 18:30
        img = unlit * 0.95 + 8
        light = 0.95
    if not cam["indoor"] and minute >= 18 * 60 + 45:  # infrared night mode with IR illuminator
        g = unlit.mean(axis=2, keepdims=True)
        img = np.repeat(np.clip(g * 0.85 + 20, 0, 255), 3, axis=2)
        light = 0.5
    if not cam["indoor"] and minute < 18 * 60:        # sun shadow edge moves slowly
        edge = int(300 + (minute - 6 * 60) / 15 * 6)
        img[:, :edge] *= 0.82
    # camera auto-exposure: partially compensates for scene brightness (gain amplifies noise)
    gain = float(np.clip((120.0 / max(img.mean(), 1.0)) ** 0.7, 0.8, 2.5))
    img = img * gain
    sigma = 2.5 * gain
    img += rng.normal(0, sigma, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def detect(prev, cur):
    g1 = cv2.GaussianBlur(cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY), (21, 21), 0)
    g2 = cv2.GaussianBlur(cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY), (21, 21), 0)
    mask = cv2.threshold(cv2.absdiff(g1, g2), TAU, 255, cv2.THRESH_BINARY)[1]
    return float(mask.sum() / 255), mask


def label_map(objs, cam):
    """Per-pixel id of the visible object (0 = background), drawn in the same order as render()."""
    lab = np.zeros((H, W), np.int32)
    for o in objs:
        m = np.zeros((H, W, 3), np.uint8)
        draw(m, o, np.random.default_rng(0), SCALE[cam["ch"]] if o["kind"] == "person" else 1.0)
        lab[m.any(axis=2)] = o["id"] + 1
    return lab


def visible_change(objs, prev_objs, cam, min_px=500):
    """Ground truth: at least min_px pixels whose visible object differs between the two samples."""
    if not objs and not prev_objs:
        return False
    return int((label_map(objs, cam) != label_map(prev_objs, cam)).sum()) >= min_px


def changed(objs, prev_objs, min_move=40):
    """Ground truth: an object appeared/left, or an object moved more than min_move px."""
    a = {o["id"]: o["x"] for o in objs}; b = {o["id"]: o["x"] for o in prev_objs}
    if set(a) != set(b):
        return True
    return any(abs(a[i] - b[i]) > min_move for i in a)


def main():
    rows, examples, times = [], {}, []
    for c, cam in enumerate(CAMS):
        rng = np.random.default_rng(42 + c)
        bg = background(7 + c, cam["indoor"])
        sched = schedule(cam, rng)
        prev = None; prev_objs = None
        for i, minute in enumerate(SLOTS):
            frame = render(bg, minute, sched[i], cam, i, rng)
            hhmm = f"{minute // 60:02d}:{minute % 60:02d}"
            if prev is not None:
                t0 = time.perf_counter(); score, mask = detect(prev, frame); times.append(time.perf_counter() - t0)
                truth = changed(sched[i], prev_objs) and visible_change(sched[i], prev_objs, cam)
                cause = ""
                if truth:
                    cause = "+".join(sorted({o["kind"] for o in sched[i]} | {o["kind"] for o in prev_objs}))
                elif cam["indoor"] and minute == 18 * 60 + 30:
                    cause = "lights on"
                elif not cam["indoor"] and minute == 18 * 60 + 45:
                    cause = "IR mode"
                rows.append({"channel": cam["ch"], "camera": cam["name"], "time": hhmm, "score": int(score),
                             "flag": score > THETA, "truth": truth, "cause": cause})
                tag = None
                if truth and score > THETA and any(o["kind"] == "person" for o in sched[i]) and "person" not in examples:
                    tag = "person"
                if truth and score > THETA and any(o["kind"] == "vehicle" for o in prev_objs) and \
                        not any(o["kind"] == "vehicle" for o in sched[i]) and "vehicle" not in examples:
                    tag = "vehicle"
                if cause == "IR mode" and score > THETA and "ir" not in examples:
                    tag = "ir"
                if tag:
                    examples[tag] = (prev.copy(), frame.copy(), mask.copy(), f"{hhmm} {cam['name']}", int(score))
            prev, prev_objs = frame, sched[i]
        if c == 2:
            cv2.imwrite(str(OUT / "sample_frame_301.jpg"), frame)
    with open(OUT / "sim_rows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

    def metrics(theta, rule=None):
        tp = fp = fn = tn = 0
        for r in rows:
            p = r["score"] > theta if rule is None else rule(r)
            t = r["truth"]
            tp += p and t; fp += p and not t; fn += (not p) and t; tn += (not p) and (not t)
        prec = tp / (tp + fp) if tp + fp else 0; rec = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        return {"theta": theta, "TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": round(prec, 3),
                "recall": round(rec, 3), "f1": round(f1, 3), "sent": tp + fp}

    m = metrics(THETA)
    v2 = metrics("max(2000,1%)", rule=lambda r: r["score"] > max(2000, 0.01 * W * H))
    sweep = [metrics(t) for t in [500, 1000, 2000, 3000, 5000, 8000, 12000, 20000, 40000]]
    per_cam = {cam["ch"]: metrics(THETA, rule=None) for cam in CAMS}
    for cam in CAMS:
        sub = [r for r in rows if r["channel"] == cam["ch"]]
        tp = sum(r["flag"] and r["truth"] for r in sub); fp = sum(r["flag"] and not r["truth"] for r in sub)
        fn = sum((not r["flag"]) and r["truth"] for r in sub)
        per_cam[cam["ch"]] = {"events_true": tp + fn, "flagged": tp + fp, "TP": tp, "FP": fp, "FN": fn}
    fps = [r for r in rows if r["flag"] and not r["truth"]]
    fns = [r for r in rows if (not r["flag"]) and r["truth"]]
    fp_causes = {}
    for r in fps:
        c = r["cause"] or ("shadow/illumination drift" if r["channel"] in ("301", "401") else "illumination drift")
        fp_causes[c] = fp_causes.get(c, 0) + 1
    res = {"resolution": [W, H], "frames_per_camera": len(SLOTS), "frames_total": len(SLOTS) * 4,
           "compared": len(rows), "true_events": sum(r["truth"] for r in rows),
           "theta3000": m, "v2_rule": v2, "sweep": sweep, "per_camera": per_cam,
           "fp_causes": fp_causes, "fn_list": [(r["channel"], r["time"], r["score"], r["cause"]) for r in fns],
           "reduction_percent": round(100 * (1 - m["sent"] / len(rows)), 1),
           "detect_ms_mean": round(1000 * np.mean(times), 2), "detect_ms_p95": round(1000 * np.percentile(times, 95), 2)}
    (OUT / "sim_results.json").write_text(json.dumps(res, indent=1))
    for k, (a, b, mask, title, score) in examples.items():
        np.save(OUT / f"ex_{k}_mask.npy", mask)
        cv2.imwrite(str(OUT / f"ex_{k}_a.png"), a); cv2.imwrite(str(OUT / f"ex_{k}_b.png"), b)
        (OUT / f"ex_{k}.txt").write_text(f"{title}|{score}")
    print(json.dumps({k: v for k, v in res.items() if k not in ("sweep",)}, indent=1))
    print("SWEEP", [(s["theta"], s["precision"], s["recall"], s["sent"]) for s in sweep])


if __name__ == "__main__":
    main()

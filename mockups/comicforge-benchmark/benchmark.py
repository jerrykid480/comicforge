#!/usr/bin/env python3
"""ComicForge cover-identification benchmark.

Research code only: it imports the supplied ComicForge modules unchanged and
never writes to the input directory.

    python benchmark.py --input <dir with cover-lightbox.jpg, cover_hash.py, ...> --output <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import io
import json
import multiprocessing as mp
import platform
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import PIL
import skimage
from PIL import Image, ImageDraw
from skimage.metrics import structural_similarity

# --------------------------------------------------------------------------- settings
SEED = 1234
WORK_LONG_SIDE = 1200
DETECTORS = ("SIFT", "ORB", "AKAZE")
DETECTOR_PARAMS = {
    "SIFT": {"nfeatures": 4000},
    "ORB": {"nfeatures": 4000},
    "AKAZE": {},  # OpenCV defaults (threshold 0.001, MLDB descriptor)
}
RATIO = 0.75
RANSAC_PX = 3.0
RANSAC_ITERS = 5000
RANSAC_CONF = 0.999
GRID = (4, 6)  # columns, rows used for spatial coverage
# Decision thresholds: fixed BEFORE the first benchmark run and not tuned afterwards.
GEO_MIN_INLIERS = 25
GEO_MIN_RATIO = 0.25
GEO_MIN_COVERAGE = 0.35
NOMATCH_MAX_INLIERS = 12  # fewer inliers than this => NO_MATCH
BLOCKS = (8, 12)  # columns, rows
BLOCK_AGREE_NCC = 0.50
BLOCK_MIN_STD = 8.0
MATCH_MIN_AGREEMENT = 0.85
MATCH_MIN_EVALUABLE = 0.60
NOMATCH_MAX_AGREEMENT = 0.30
# ComicForge per-hash limits (copied from cover_matching.py)
STRONG = {"p": 8, "d": 14, "a": 16}
PROBABLE = {"p": 12, "d": 20}
MISMATCH = {"p": 22, "d": 26}

ARTWORK = {"cover-lightbox": "training-day", "cover-01": "training-day", "cover-02": "training-day"}
for i in list(range(3, 11)) + [13, 14, 15]:
    ARTWORK[f"cover-{i:02d}"] = f"art-{i:02d}"
ARTWORK["cover-11"] = "composite-11"
ARTWORK["cover-12"] = "composite-12"
# Composites that reuse most of another cover's picture area under a different masthead.
PARTIAL = {("training-day", "composite-12"), ("art-07", "composite-11")}
ROLES = {
    "cover-lightbox": "Clean digital reference: Last Ronin Training Day",
    "cover-01": "Control: byte-identical to cover-lightbox",
    "cover-02": "Real photograph of the Training Day cover (stands in for the absent cover.jpg)",
    "cover-03": "Hard negative: The Last Ronin collected edition (same franchise)",
    "cover-04": "Negative: TMNT The IDW Collection",
    "cover-05": "Hard negative: The Last Ronin - Lost Years (same franchise)",
    "cover-06": "Negative: TMNT Volume 1",
    "cover-07": "Negative: TMNT #22 (source picture of composite cover-11)",
    "cover-08": "Negative: TMNT x Naruto",
    "cover-09": "Unrelated: Batgirl Omnibus",
    "cover-10": "Unrelated: The Spectacular Spider-Men",
    "cover-11": "Composite (Photoshop): Training Day masthead over TMNT #22 picture",
    "cover-12": "Composite (Photoshop): Last Ronin masthead over Training Day picture",
    "cover-13": "Unrelated: Batman",
    "cover-14": "Negative: TMNT Shredder #15",
    "cover-15": "Unrelated: Spawn",
}


def pair_label(ref: str, cand_art: str) -> str:
    ref_art = ARTWORK[ref]
    if ref_art == cand_art:
        return "positive"
    return "partial" if (ref_art, cand_art) in PARTIAL else "negative"


# --------------------------------------------------------------------------- ComicForge
def load_comicforge(src: Path):
    """Import the untouched ComicForge files through a temporary package shim."""
    shim = Path(tempfile.mkdtemp(prefix="cf_shim_"))
    services = shim / "archive_manager" / "services"
    services.mkdir(parents=True)
    (shim / "archive_manager" / "__init__.py").write_text('__version__ = "benchmark"\n')
    (shim / "archive_manager" / "product_identity.py").write_text('PRODUCT_NAME = "ComicForge"\n')
    (services / "__init__.py").write_text("")
    for name in ("cover_hash.py", "cover_matching.py"):
        shutil.copy(src / name, services / name)
    sys.path.insert(0, str(shim))
    return (importlib.import_module("archive_manager.services.cover_hash"),
            importlib.import_module("archive_manager.services.cover_matching"))


class MemoryCache:
    def __init__(self):
        self.b, self.j = {}, {}

    def get_bytes(self, _c, k):
        return self.b.get(k)

    def put_bytes(self, _c, k, v):
        self.b[k] = v

    def get_json(self, _c, k):
        return self.j.get(k)

    def put_json(self, _c, k, v):
        self.j[k] = v


# --------------------------------------------------------------------------- transforms
def _persp(img, offsets, pad=0.12, bg=(92, 74, 58)):
    """Place the cover on a noisy 'table' and move its corners (fractions of w/h)."""
    h, w = img.shape[:2]
    px, py = int(w * pad), int(h * pad)
    W, H = w + 2 * px, h + 2 * py
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[px + ox * w, py + oy * h] for (ox, oy) in offsets]) + np.float32(
        [[0, 0], [w, 0], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(src, dst)
    rng = np.random.default_rng(SEED)
    canvas = np.clip(np.array(bg, np.float32) + rng.normal(0, 7, (H, W, 3)), 0, 255).astype(np.uint8)
    warped = cv2.warpPerspective(img, M, (W, H))
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (W, H))
    canvas[mask > 127] = warped[mask > 127]
    return canvas


def _glare(img, spots):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = img.astype(np.float32)
    for cx, cy, rx, ry, strength in spots:
        a = strength * np.exp(-(((xx - cx * w) / (rx * w)) ** 2 + ((yy - cy * h) / (ry * h)) ** 2) ** 2)
        out = out * (1 - a[..., None]) + 255 * a[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def _gradient(img, lo, hi, axis):
    h, w = img.shape[:2]
    ramp = np.linspace(lo, hi, w if axis == "x" else h, dtype=np.float32)
    ramp = ramp[None, :, None] if axis == "x" else ramp[:, None, None]
    return np.clip(img * ramp, 0, 255).astype(np.uint8)


def _rotate(img, deg):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    c, s = abs(M[0, 0]), abs(M[0, 1])
    W, H = int(h * s + w * c), int(h * c + w * s)
    M[0, 2] += W / 2 - w / 2
    M[1, 2] += H / 2 - h / 2
    return cv2.warpAffine(img, M, (W, H), borderValue=(58, 74, 92)[::-1])


def _crop(img, left, top, right, bottom):
    h, w = img.shape[:2]
    return img[int(top * h):h - int(bottom * h), int(left * w):w - int(right * w)]


def _scale(img, f):
    return cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)


Z = (0, 0)
TRANSFORMS = [
    ("persp_mild", "perspective", {"offsets": [(0.03, 0.02), (-0.01, 0), Z, (0.01, -0.01)]}),
    ("persp_medium", "perspective", {"offsets": [(0.08, 0.03), (-0.08, 0.03), (0.01, 0), (-0.01, 0)]}),
    ("persp_strong", "perspective", {"offsets": [(0.20, 0.08), (-0.06, -0.02), (0.02, -0.05), (0.02, 0.02)]}),
    ("rot_3", "rotation", {"deg": 3}),
    ("rot_m7", "rotation", {"deg": -7}),
    ("rot_15", "rotation", {"deg": 15}),
    ("rot_90", "rotation", {"deg": 90}),
    ("rot_180", "rotation", {"deg": 180}),
    ("bright_055", "brightness", {"gain": 0.55}),
    ("bright_145", "brightness", {"gain": 1.45}),
    ("contrast_060", "contrast", {"factor": 0.60}),
    ("contrast_150", "contrast", {"factor": 1.50}),
    ("glare_small", "glare", {"spots": [(0.35, 0.30, 0.14, 0.09, 0.85)]}),
    ("glare_large", "glare", {"spots": [(0.55, 0.55, 0.34, 0.20, 0.92)]}),
    ("glare_multi", "glare", {"spots": [(0.2, 0.15, 0.18, 0.08, 0.95), (0.7, 0.5, 0.2, 0.12, 0.9),
                                        (0.4, 0.82, 0.25, 0.07, 0.9)]}),
    ("blur_1p5", "blur", {"sigma": 1.5}),
    ("blur_3", "blur", {"sigma": 3.0}),
    ("resize_050", "resize", {"factor": 0.50}),
    ("resize_025", "resize", {"factor": 0.25}),
    ("resize_015", "resize", {"factor": 0.15}),
    ("crop_3", "cropping", {"box": [0.03, 0.03, 0.03, 0.03]}),
    ("crop_8", "cropping", {"box": [0.08, 0.08, 0.08, 0.08]}),
    ("crop_top20", "cropping", {"box": [0, 0.20, 0, 0]}),
    ("crop_30_offcentre", "cropping", {"box": [0.25, 0.05, 0.05, 0.25]}),
    ("uneven_x", "uneven_lighting", {"lo": 0.35, "hi": 1.35, "axis": "x"}),
    ("uneven_y", "uneven_lighting", {"lo": 1.4, "hi": 0.3, "axis": "y"}),
    ("far_camera", "camera_distance", {"offsets": [Z, Z, Z, Z], "pad": 0.75}),
    ("table_margin", "camera_distance", {"offsets": [Z, Z, Z, Z], "pad": 0.15}),
    ("combo_moderate", "combined", {}),
    ("combo_severe", "combined", {}),
]


def apply_transform(img, name, kind, p):
    if kind == "perspective":
        return _persp(img, p["offsets"])
    if kind == "camera_distance":
        return _persp(img, p["offsets"], p["pad"])
    if kind == "rotation":
        return _rotate(img, p["deg"])
    if kind == "brightness":
        return np.clip(img * p["gain"], 0, 255).astype(np.uint8)
    if kind == "contrast":
        return np.clip((img - 127.5) * p["factor"] + 127.5, 0, 255).astype(np.uint8)
    if kind == "glare":
        return _glare(img, p["spots"])
    if kind == "blur":
        return cv2.GaussianBlur(img, (0, 0), p["sigma"])
    if kind == "resize":
        return _scale(img, p["factor"])
    if kind == "cropping":
        return _crop(img, *p["box"])
    if kind == "uneven_lighting":
        return _gradient(img, p["lo"], p["hi"], p["axis"])
    if name == "combo_moderate":
        x = _glare(_gradient(img, 0.7, 1.15, "x"), [(0.6, 0.35, 0.18, 0.1, 0.8)])
        x = _persp(x, [(0.06, 0.03), (-0.04, 0.01), Z, Z])
        return cv2.GaussianBlur(x, (0, 0), 0.8)
    x = _glare(_gradient(img, 1.25, 0.4, "y"), [(0.4, 0.5, 0.3, 0.16, 0.92)])
    x = _persp(_crop(x, 0.04, 0.02, 0.02, 0.05), [(0.16, 0.06), (-0.05, 0), (0.02, -0.04), Z], 0.3)
    return cv2.GaussianBlur(_scale(_rotate(x, 11), 0.5), (0, 0), 1.0)


# --------------------------------------------------------------------------- features
def load_work(path: Path):
    """EXIF-corrected BGR and gray copies, long side capped at WORK_LONG_SIDE."""
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)  # IMREAD_COLOR honours EXIF orientation
    s = min(1.0, WORK_LONG_SIDE / max(img.shape[:2]))
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return img, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def make_detector(name):
    return getattr(cv2, f"{name}_create")(**DETECTOR_PARAMS[name])


def extract(det, gray):
    kp, des = det.detectAndCompute(gray, None)
    return np.float32([k.pt for k in kp]).reshape(-1, 2), des


def plausibility(H, cw, ch, rw, rh):
    """Is H a believable view change? Candidate quad projected into the reference frame."""
    quad = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]).reshape(-1, 1, 2)
    proj = cv2.perspectiveTransform(quad, H).reshape(-1, 2)
    # The reference frame mapped back must lie on one side of the horizon.
    Hinv = np.linalg.inv(H)
    corners = np.array([[0, 0, 1], [rw, 0, 1], [rw, rh, 1], [0, rh, 1]], float).T
    w = (Hinv @ corners)[2]
    if not (np.all(w > 0) or np.all(w < 0)):
        return False
    back = cv2.perspectiveTransform(
        np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]]).reshape(-1, 1, 2), Hinv).reshape(-1, 2)
    if not cv2.isContourConvex(back.astype(np.float32)):
        return False
    if cv2.contourArea(back.astype(np.float32), oriented=True) <= 0:  # mirrored
        return False
    edges = [np.linalg.norm(back[(i + 1) % 4] - back[i]) for i in range(4)]
    for a, b in ((0, 2), (1, 3)):
        if not 0.5 <= edges[a] / max(edges[b], 1e-6) <= 2.0:
            return False
    aspect = (edges[0] + edges[2]) / max(edges[1] + edges[3], 1e-6)
    return bool(0.5 <= aspect / (rw / rh) <= 2.0 and np.isfinite(proj).all())


def match_features(name, ref, cand):
    """ref/cand = (points, descriptors, (w, h)). Homography maps candidate -> reference."""
    rp, rd, (rw, rh) = ref
    cp, cd, (cw, ch) = cand
    out = dict(kp_reference=len(rp), kp_candidate=len(cp), initial_matches=0, good_matches=0,
               homography_found=False, inliers=0, inlier_ratio=0.0, reproj_mean_px=None,
               reproj_rmse_px=None, grid_coverage=0.0, hull_coverage=0.0, plausible=False)
    detail = {"H": None, "src": None, "dst": None, "mask": None}
    if rd is None or cd is None or len(rp) < 2 or len(cp) < 2:
        return out, detail
    norm = cv2.NORM_L2 if name == "SIFT" else cv2.NORM_HAMMING
    knn = cv2.BFMatcher(norm).knnMatch(cd, rd, k=2)
    out["initial_matches"] = len(knn)
    best = {}
    for pair in knn:
        if len(pair) == 2 and pair[0].distance < RATIO * pair[1].distance:
            m = pair[0]  # one-to-one: keep the closest candidate point per reference point
            if m.trainIdx not in best or m.distance < best[m.trainIdx].distance:
                best[m.trainIdx] = m
    good = sorted(best.values(), key=lambda m: (m.queryIdx, m.trainIdx))
    out["good_matches"] = len(good)
    if len(good) < 4:
        return out, detail
    src = np.float32([cp[m.queryIdx] for m in good]).reshape(-1, 1, 2)
    dst = np.float32([rp[m.trainIdx] for m in good]).reshape(-1, 1, 2)
    cv2.setRNGSeed(SEED)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, RANSAC_PX, maxIters=RANSAC_ITERS,
                                 confidence=RANSAC_CONF)
    detail.update(src=src, dst=dst)
    if H is None or abs(np.linalg.det(H)) < 1e-9:
        return out, detail
    mask = mask.ravel().astype(bool)
    n = int(mask.sum())
    err = np.linalg.norm(cv2.perspectiveTransform(src, H) - dst, axis=2).ravel()[mask]
    pts = dst.reshape(-1, 2)[mask]
    cells = np.zeros(GRID[::-1], int)
    for x, y in pts:
        cells[min(int(y / rh * GRID[1]), GRID[1] - 1), min(int(x / rw * GRID[0]), GRID[0] - 1)] += 1
    hull = cv2.contourArea(cv2.convexHull(pts)) / (rw * rh) if n >= 3 else 0.0
    out.update(homography_found=True, inliers=n, inlier_ratio=n / len(good),
               reproj_mean_px=float(err.mean()) if n else None,
               reproj_rmse_px=float(np.sqrt((err ** 2).mean())) if n else None,
               grid_coverage=float((cells >= 2).sum() / cells.size), hull_coverage=float(hull),
               plausible=plausibility(H, cw, ch, rw, rh))
    detail.update(H=H, mask=mask)
    return out, detail


def geometric_ok(m):
    return bool(m["plausible"] and m["inliers"] >= GEO_MIN_INLIERS and m["inlier_ratio"] >= GEO_MIN_RATIO
                and m["grid_coverage"] >= GEO_MIN_COVERAGE)


def feature_decision(m):
    if geometric_ok(m):
        return "MATCH"
    return "NO_MATCH" if m["inliers"] < NOMATCH_MAX_INLIERS else "INCONCLUSIVE"


# --------------------------------------------------------------------------- aligned comparison
def ncc(a, b, mask):
    x, y = a[mask].astype(np.float64), b[mask].astype(np.float64)
    if x.size < 16:
        return 0.0
    x -= x.mean()
    y -= y.mean()
    d = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d > 1e-9 else 0.0


def edge_f1(a, b, mask):
    ea, eb = cv2.Canny(a, 60, 150) > 0, cv2.Canny(b, 60, 150) > 0
    k = np.ones((5, 5), np.uint8)
    da, db = cv2.dilate(ea.astype(np.uint8), k) > 0, cv2.dilate(eb.astype(np.uint8), k) > 0
    ea, eb = ea & mask, eb & mask
    if not ea.any() or not eb.any():
        return 0.0
    p, r = (eb & da).sum() / eb.sum(), (ea & db).sum() / ea.sum()
    return float(2 * p * r / (p + r)) if p + r else 0.0


def similarity(ref_gray, cand_gray, mask):
    a = cv2.GaussianBlur(ref_gray, (0, 0), 1.5)
    b = cv2.GaussianBlur(cand_gray, (0, 0), 1.5)
    _, smap = structural_similarity(a, b, full=True, data_range=255)
    res = {"ssim": float(smap[mask].mean()) if mask.any() else 0.0,
           "ncc": ncc(a, b, mask), "edge_f1": edge_f1(a, b, mask)}
    h, w = a.shape
    cols, rows = BLOCKS
    textured = evaluable = agree = 0
    cells = np.full((rows, cols), -1, int)  # -1 not evaluable, 0 disagree, 1 agree
    for j in range(rows):
        for i in range(cols):
            sl = (slice(j * h // rows, (j + 1) * h // rows), slice(i * w // cols, (i + 1) * w // cols))
            ra, rb, m = a[sl], b[sl], mask[sl]
            if ra.std() < BLOCK_MIN_STD:
                continue
            textured += 1
            if m.mean() < 0.8:
                continue
            washed = (rb > 240) & (ra < 220)  # blown out only in the photo: glare
            if washed.mean() > 0.5:
                continue
            evaluable += 1
            ok = ncc(ra, rb, m & ~washed) >= BLOCK_AGREE_NCC
            agree += ok
            cells[j, i] = int(ok)
    res["block_agreement"] = agree / evaluable if evaluable else 0.0
    res["block_evaluable"] = evaluable / textured if textured else 0.0
    return res, cells


def warp_to_ref(cand_img, H, size):
    w, h = size
    warped = cv2.warpPerspective(cand_img, H, (w, h))
    mask = cv2.warpPerspective(np.full(cand_img.shape[:2], 255, np.uint8), H, (w, h))
    return warped, cv2.erode(mask, np.ones((5, 5), np.uint8)) > 250


def combined_decision(m, sim):
    if geometric_ok(m):
        if sim["block_agreement"] >= MATCH_MIN_AGREEMENT and sim["block_evaluable"] >= MATCH_MIN_EVALUABLE:
            return "MATCH"
        if sim["block_agreement"] <= NOMATCH_MAX_AGREEMENT:
            return "NO_MATCH"
        return "INCONCLUSIVE"
    return "NO_MATCH" if m["inliers"] < NOMATCH_MAX_INLIERS else "INCONCLUSIVE"


# --------------------------------------------------------------------------- metrics
def metrics(rows, predicted, partial_as=None):
    """rows: (label, decision). partial_as None => partial counted as negative."""
    c = dict(tp=0, fp=0, tn=0, fn=0, inconclusive_positive=0, inconclusive_negative=0)
    for label, decision in rows:
        if label == "partial":
            if partial_as == "excluded":
                continue
            label = partial_as or "negative"
        pos = decision in predicted
        if label == "positive":
            c["tp" if pos else "fn"] += 1
            c["inconclusive_positive"] += decision == "INCONCLUSIVE"
        else:
            c["fp" if pos else "tn"] += 1
            c["inconclusive_negative"] += decision == "INCONCLUSIVE"
    p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else None
    r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return dict(c, precision=p, recall=r, f1=f)


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        for r in rows:
            wr.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def rounded(o):
    if isinstance(o, float):
        return round(o, 4)
    if isinstance(o, dict):
        return {k: rounded(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [rounded(v) for v in o]
    return o


# --------------------------------------------------------------------------- evidence
def evidence(out, name, det_name, imgs, feats, ref, cand):
    rimg, rgray = imgs[ref]
    cimg, cgray = imgs[cand]
    m, d = match_features(det_name, feats[det_name][ref], feats[det_name][cand])
    hmax = max(rimg.shape[0], cimg.shape[0])

    def pad(x):
        return cv2.copyMakeBorder(x, 0, hmax - x.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))

    canvas = np.hstack([pad(rimg), pad(cimg)])
    off = rimg.shape[1]
    if d["src"] is not None:
        mask = d["mask"] if d["mask"] is not None else np.zeros(len(d["src"]), bool)
        for flag, colour in ((False, (0, 0, 255)), (True, (0, 230, 0))):
            idx = np.flatnonzero(mask == flag)
            idx = idx[:: max(1, len(idx) // 120)]
            for i in idx:
                c = tuple(int(v) for v in d["src"][i, 0] + [off, 0])
                r = tuple(int(v) for v in d["dst"][i, 0])
                cv2.line(canvas, r, c, colour, 1, cv2.LINE_AA)
                cv2.circle(canvas, r, 4, colour, 1)
                cv2.circle(canvas, c, 4, colour, 1)
    panels = [canvas]
    if d["H"] is not None and m["plausible"]:
        warped, wm = warp_to_ref(cimg, d["H"], (rimg.shape[1], rimg.shape[0]))
        sim, cells = similarity(rgray, cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY), wm)
        heat = warped.copy()
        h, w = rgray.shape
        for (j, i), v in np.ndenumerate(cells):
            x0, x1, y0, y1 = i * w // BLOCKS[0], (i + 1) * w // BLOCKS[0], j * h // BLOCKS[1], (j + 1) * h // BLOCKS[1]
            colour = {1: (0, 200, 0), 0: (0, 0, 255), -1: (150, 150, 150)}[int(v)]
            roi = heat[y0:y1, x0:x1]
            heat[y0:y1, x0:x1] = (roi * 0.6 + np.array(colour) * 0.4).astype(np.uint8)
            cv2.rectangle(heat, (x0, y0), (x1, y1), (255, 255, 255), 1)
        diff = cv2.absdiff(rimg, warped)
        diff[~wm] = 0
        a = np.hstack([rimg, warped, diff, heat])
        a = cv2.resize(a, (canvas.shape[1], int(a.shape[0] * canvas.shape[1] / a.shape[1])))
        panels.append(a)
        text2 = f"block agreement {sim['block_agreement']:.2f}, SSIM {sim['ssim']:.2f}"
    else:
        text2 = "no plausible alignment"
    bar = np.full((70, canvas.shape[1], 3), 255, np.uint8)
    cv2.putText(bar, f"{ref} (left) vs {cand} | {det_name}: {m['good_matches']} good, {m['inliers']} inliers "
                     f"({m['inlier_ratio']:.2f}), green=inlier red=outlier (subsampled)", (10, 28), 0, 0.65, (0, 0, 0), 1)
    cv2.putText(bar, f"Lower row: reference | aligned candidate | abs difference | block map. {text2}",
                (10, 56), 0, 0.65, (0, 0, 0), 1)
    img = np.vstack([bar] + panels)
    img = cv2.resize(img, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(out / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


# --------------------------------------------------------------------------- performance
def _peak_mb():
    """Peak resident memory of this process (VmHWM resets on exec, unlike ru_maxrss). Linux only."""
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) / 1024
    return 0.0


def _perf_worker(method, ref_path, cand_path, src, q):
    cv2.setNumThreads(1)
    base = _peak_mb()
    times = []
    if method == "comicforge_hash":
        ch, _ = load_comicforge(Path(src))
        for _ in range(3):
            t = time.perf_counter()
            ch.compute_cover_hashes(Path(cand_path).read_bytes())
            times.append(time.perf_counter() - t)
        extra = {"single_image_hash_s": statistics.median(times), "bytes_per_cached_image": 24}
    else:
        det = make_detector(method)
        _, rg = load_work(Path(ref_path))
        rk = extract(det, rg)
        stages = {"extract_s": [], "match_s": [], "verify_s": []}
        for _ in range(5):
            t = time.perf_counter()
            cimg, cg = load_work(Path(cand_path))
            ck = extract(det, cg)
            stages["extract_s"].append(time.perf_counter() - t)
            t = time.perf_counter()
            _, d = match_features(method, (*rk, rg.shape[::-1]), (*ck, cg.shape[::-1]))
            stages["match_s"].append(time.perf_counter() - t)
            t = time.perf_counter()
            warped, wm = warp_to_ref(cimg, d["H"], rg.shape[::-1])
            similarity(rg, cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY), wm)
            stages["verify_s"].append(time.perf_counter() - t)
        extra = {k: statistics.median(v) for k, v in stages.items()}
        extra["bytes_per_cached_image"] = int(rk[1].nbytes + rk[0].nbytes)
    extra["peak_rss_increase_mb"] = _peak_mb() - base
    q.put(extra)


def measure_performance(src, out):
    """Timings and peak memory, one fresh process per method (values vary run to run)."""
    ref, photo = src / "cover-lightbox.jpg", src / "cover-test-set" / "cover-02.jpg"
    perf = {}
    ctx = mp.get_context("spawn")
    for method in ("comicforge_hash",) + DETECTORS:
        q = ctx.Queue()
        p = ctx.Process(target=_perf_worker, args=(method, str(ref), str(photo), str(src), q))
        p.start()
        perf[method] = q.get(timeout=600)
        p.join()
    (out / "performance.json").write_text(json.dumps(rounded(perf), indent=2))


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--perf-only", action="store_true", help="only re-measure performance.json")
    args = ap.parse_args()
    src, out = args.input.resolve(), args.output.resolve()
    gen, ev = out / "generated", out / "evidence"
    for d in (out, gen, ev):
        d.mkdir(parents=True, exist_ok=True)
    if args.perf_only:
        measure_performance(src, out)
        return
    cv2.setNumThreads(1)
    cv2.setRNGSeed(SEED)
    ch, cm = load_comicforge(src)

    paths = {"cover-lightbox": src / "cover-lightbox.jpg"}
    for i in range(1, 16):
        paths[f"cover-{i:02d}"] = src / "cover-test-set" / f"cover-{i:02d}.jpg"
    original_sha = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()}
    real = [f"cover-{i:02d}" for i in range(1, 16)]
    clean_refs = ["cover-lightbox"] + [f"cover-{i:02d}" for i in (3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 15)]

    # --- generated variants of the real photograph (PNG: no extra codec loss)
    photo = cv2.imread(str(paths["cover-02"]))
    manifest = []
    for name, kind, params in TRANSFORMS:
        p = gen / f"syn_{name}.png"
        cv2.imwrite(str(p), apply_transform(photo, name, kind, params))
        key = f"syn_{name}"
        paths[key] = p
        ARTWORK[key] = "training-day"
        manifest.append({"file": p.name, "source": "cover-02.jpg", "category": kind, "parameters": params})
    (gen / "manifest.json").write_text(json.dumps({"seed": SEED, "images": manifest}, indent=2))
    synth = [f"syn_{n}" for n, _, _ in TRANSFORMS]

    # ---------------- hashes
    hashes = {k: ch.compute_cover_hashes(p.read_bytes()) for k, p in paths.items()}
    variants = {k: ch.compute_cover_hash_variant_details(p.read_bytes()) for k, p in paths.items()}

    def dist(a, b):
        return {"a": ch.hamming_distance(a.average_hash, b.average_hash),
                "d": ch.hamming_distance(a.difference_hash, b.difference_hash),
                "p": ch.hamming_distance(a.perceptual_hash, b.perceptual_hash)}

    def system(ref_keys, cand):
        """Run ComicForge compare_cover_variants unchanged: cand is the local page."""
        url = "https://comicvine.gamespot.com/{}.jpg".format
        cm.fetch_provider_image = lambda u, _c: paths[u.rsplit("/", 1)[1][:-4]].read_bytes()
        local = [cm.LocalCoverVariant(0, label, h) for label, h in variants[cand]]
        issue = {"image": {"original_url": url(ref_keys[0])},
                 "associated_images": [{"original_url": url(k)} for k in ref_keys[1:]]}
        return cm.compare_cover_variants(local, issue, MemoryCache())

    def sys_class(r):
        return {"match": "MATCH", "mismatch": "NO_MATCH"}.get(r["status"], "INCONCLUSIVE")

    pairs = [(r, c, "clean_reference") for r in clean_refs for c in real + synth]
    pairs += [("cover-02", c, "photo_reference") for c in real]
    hash_rows = []
    for ref, cand, group in pairs:
        d = dist(hashes[ref], hashes[cand])
        res = system([ref], cand)
        hash_rows.append({
            "Reference": ref, "Candidate": cand, "aHash distance": d["a"], "dHash distance": d["d"],
            "pHash distance": d["p"], "group": group,
            "candidate_type": "synthetic" if cand.startswith("syn_") else "real_file",
            "ground_truth": pair_label(ref, ARTWORK[cand]), "is_control": cand in ("cover-01", ref),
            "raw_strong_rule": d["p"] <= 8 and d["d"] <= 14 and d["a"] <= 16,
            "raw_probable_rule": d["p"] <= 12 and d["d"] <= 20,
            "comicforge_status": res["status"], "comicforge_confidence": res.get("confidence"),
            "comicforge_best_p": res.get("perceptual_distance"), "comicforge_best_d": res.get("difference_distance"),
            "comicforge_best_a": res.get("average_distance"),
            "comicforge_local_variant": res.get("matched_transformation"),
            "comicforge_provider_variant": res.get("matched_provider_transformation"),
            "comicforge_decision": sys_class(res)})
    write_csv(out / "cover-matching-results.csv", hash_rows)

    # ---------------- features
    imgs = {k: load_work(p) for k, p in paths.items()}
    feats = {}
    for name in DETECTORS:
        det = make_detector(name)
        feats[name] = {k: (*extract(det, g), (g.shape[1], g.shape[0])) for k, (_, g) in imgs.items()}

    feat_rows = []
    for name in DETECTORS:
        for ref, cand, group in pairs:
            m, d = match_features(name, feats[name][ref], feats[name][cand])
            rimg, rgray = imgs[ref]
            cimg, cgray = imgs[cand]
            size = (rgray.shape[1], rgray.shape[0])
            sim = {"ssim": None, "ncc": None, "edge_f1": None, "block_agreement": 0.0, "block_evaluable": 0.0}
            aligned = {"a": None, "d": None, "p": None}
            if d["H"] is not None and m["plausible"]:
                warped, wm = warp_to_ref(cimg, d["H"], size)
                sim, _ = similarity(rgray, cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY), wm)
                if name == "SIFT" and wm.any():
                    # hashes after perspective correction; uncovered pixels filled with mid-gray
                    filled = warped.copy()
                    filled[~wm] = 128
                    pil = Image.fromarray(cv2.cvtColor(filled, cv2.COLOR_BGR2RGB))
                    aligned = dist(hashes[ref], ch.compute_cover_hashes(pil))
            feat_rows.append({
                "Reference": ref, "Candidate": cand, "detector": name, "group": group,
                "candidate_type": "synthetic" if cand.startswith("syn_") else "real_file",
                "ground_truth": pair_label(ref, ARTWORK[cand]), "is_control": cand in ("cover-01", ref),
                **m, **sim,
                "aligned_aHash": aligned["a"], "aligned_dHash": aligned["d"], "aligned_pHash": aligned["p"],
                "feature_only_decision": feature_decision(m), "final_classification": combined_decision(m, sim)})
        print("done", name, flush=True)
    write_csv(out / "feature-matching-results.csv", feat_rows)

    # ---------------- similarity without alignment (plain resize)
    unaligned = []
    for cand in real:
        rg = imgs["cover-lightbox"][1]
        cg = cv2.resize(imgs[cand][1], (rg.shape[1], rg.shape[0]), interpolation=cv2.INTER_AREA)
        sim, _ = similarity(rg, cg, np.ones(rg.shape, bool))
        unaligned.append({"Candidate": cand, "ground_truth": pair_label("cover-lightbox", ARTWORK[cand]), **sim})

    # ---------------- metrics
    def strata(rows):
        evalrows = [r for r in rows if r["group"] == "clean_reference" and not r["is_control"]]
        return {
            "real_vs_lightbox": [r for r in evalrows if r["Reference"] == "cover-lightbox" and r["candidate_type"] == "real_file"],
            "real_all_clean_references": [r for r in evalrows if r["candidate_type"] == "real_file"],
            "synthetic_vs_all_clean_references": [r for r in evalrows if r["candidate_type"] == "synthetic"]}

    methods = {}

    def add(method, rows, fn, predicted=("MATCH",)):
        methods[method] = {
            s: {mode: metrics([(r["ground_truth"], fn(r)) for r in rs], predicted, pa)
                for mode, pa in (("partial_as_negative", None), ("partial_as_positive", "positive"),
                                 ("partial_excluded", "excluded"))}
            for s, rs in strata(rows).items()}

    yes = lambda b: "MATCH" if b else "NO_MATCH"
    add("aHash<=16", hash_rows, lambda r: yes(r["aHash distance"] <= 16))
    add("dHash<=14", hash_rows, lambda r: yes(r["dHash distance"] <= 14))
    add("pHash<=8", hash_rows, lambda r: yes(r["pHash distance"] <= 8))
    add("strong_rule(AND of three)", hash_rows, lambda r: yes(r["raw_strong_rule"]))
    add("any_of_three(OR)", hash_rows, lambda r: yes(r["aHash distance"] <= 16 or r["dHash distance"] <= 14 or r["pHash distance"] <= 8))
    add("two_of_three", hash_rows, lambda r: yes((r["aHash distance"] <= 16) + (r["dHash distance"] <= 14) + (r["pHash distance"] <= 8) >= 2))
    add("comicforge_system", hash_rows, lambda r: r["comicforge_decision"])
    add("comictagger_style_aHash<16", hash_rows, lambda r: yes(r["aHash distance"] < 16))
    for name in DETECTORS:
        rows = [r for r in feat_rows if r["detector"] == name]
        add(f"{name}_geometry_only", rows, lambda r: r["feature_only_decision"])
        add(f"{name}_geometry_plus_blocks", rows, lambda r: r["final_classification"])

    # ---------------- identification: choose among all clean covers
    ident = []
    for cand in ["cover-02", "cover-11", "cover-12"] + synth:
        entry = {"candidate": cand, "expected": "cover-lightbox" if ARTWORK[cand] == "training-day" else None}
        for h in "adp":
            ds = sorted((dist(hashes[r], hashes[cand])[h], r) for r in clean_refs)
            entry[f"{h}Hash_best"], entry[f"{h}Hash_margin"] = ds[0][1], ds[1][0] - ds[0][0]
        for name in DETECTORS:
            s = sorted(((r["inliers"], r["Reference"]) for r in feat_rows
                        if r["detector"] == name and r["Candidate"] == cand and r["group"] == "clean_reference"), reverse=True)
            entry[f"{name}_best"], entry[f"{name}_inliers_best_second"] = s[0][1], [s[0][0], s[1][0]]
        ident.append(entry)

    # ---------------- hash-score sensitivity to the size of the provider image
    sizes = []
    for width in (200, 400, 600, 900, None):
        ref = Image.open(paths["cover-lightbox"]).convert("RGB")
        if width:
            ref = ref.resize((width, round(ref.height * width / ref.width)), Image.Resampling.LANCZOS)
        d = dist(ch.compute_cover_hashes(ref), hashes["cover-02"])
        bgr = cv2.cvtColor(np.array(ref), cv2.COLOR_RGB2BGR)
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        s = min(1.0, WORK_LONG_SIDE / max(g.shape))
        if s < 1:
            g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        entry = {"reference_width": width or ref.width, "hash": d}
        for name in DETECTORS:
            m, _ = match_features(name, (*extract(make_detector(name), g), g.shape[::-1]), feats[name]["cover-02"])
            entry[name] = {k: m[k] for k in ("inliers", "inlier_ratio", "grid_coverage")}
        sizes.append(entry)

    # ---------------- visual evidence
    shutil.copy(paths["cover-lightbox"], ev / "00_reference_clean.jpg")
    shutil.copy(paths["cover-02"], ev / "00_photo_real.jpg")
    for det_name in DETECTORS:
        evidence(ev, f"01_positive_real_{det_name}", det_name, imgs, feats, "cover-lightbox", "cover-02")
    for label, ref, cand in (
            ("02_composite12_vs_trainingday", "cover-lightbox", "cover-12"),
            ("03_composite11_vs_trainingday", "cover-lightbox", "cover-11"),
            ("04_composite11_vs_tmnt22", "cover-07", "cover-11"),
            ("05_negative_lastronin", "cover-lightbox", "cover-03"),
            ("06_negative_tmnt22", "cover-lightbox", "cover-07"),
            ("12_concentrated_logo_matches_shredder15", "cover-lightbox", "cover-14"),
            ("07_synthetic_perspective_strong", "cover-lightbox", "syn_persp_strong"),
            ("08_synthetic_combo_severe", "cover-lightbox", "syn_combo_severe"),
            ("09_synthetic_crop30", "cover-lightbox", "syn_crop_30_offcentre"),
            ("10_synthetic_glare_multi", "cover-lightbox", "syn_glare_multi")):
        evidence(ev, label, "SIFT", imgs, feats, ref, cand)
    tiles = []
    for cand in real[1:]:
        r = next(x for x in hash_rows if x["Reference"] == "cover-lightbox" and x["Candidate"] == cand)
        im = Image.open(paths[cand]).convert("RGB")
        im.thumbnail((260, 400))
        tile = Image.new("RGB", (270, 450), "white")
        tile.paste(im, (5, 45))
        draw = ImageDraw.Draw(tile)
        draw.text((5, 4), f"{cand}  [{r['ground_truth']}]", fill="black")
        draw.text((5, 17), f"a={r['aHash distance']} d={r['dHash distance']} p={r['pHash distance']}", fill="black")
        draw.text((5, 30), f"ComicForge: {r['comicforge_status']}/{r['comicforge_confidence']}", fill="black")
        tiles.append(tile)
    sheet = Image.new("RGB", (270 * 7, 450 * 2), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 7) * 270, (i // 7) * 450))
    sheet.save(ev / "11_hash_distances_all_candidates.jpg", quality=88)

    # ---------------- code-behaviour probes
    probes = {"border_crop": {}}
    for k in ["cover-lightbox", "cover-02", "cover-03", "cover-14", "syn_table_margin", "syn_far_camera"]:
        probes["border_crop"][k] = {"variants": [lbl for lbl, _ in variants[k]]}
        a = np.array(Image.open(paths[k]).convert("RGB")).astype(int)
        ys, xs = np.nonzero((a > 100).any(axis=2))
        probes["border_crop"][k].update(size=[a.shape[1], a.shape[0]],
                                        bbox=[int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1])
    # best-by-sum can hide a comparison that satisfies the thresholds
    from types import SimpleNamespace as NS
    saved = (cm._cached_provider_hashes, cm.hamming_distance)
    cm.fetch_provider_image = lambda u, _c: b"x"
    cm._cached_provider_hashes = lambda url, *a, **k: (NS(perceptual_hash=13 if "one" in url else 8,
                                                          difference_hash=1 if "one" in url else 14,
                                                          average_hash=1 if "one" in url else 16),) * 2
    cm.hamming_distance = lambda left, right: abs(left - right)
    zero = cm.LocalCoverVariant(0, "original", NS(perceptual_hash=0, difference_hash=0, average_hash=0))
    base = "https://comicvine.gamespot.com/"
    res = cm.compare_cover_variants([zero], {"image": {"original_url": base + "one"},
                                             "associated_images": [{"original_url": base + "two"}]}, MemoryCache())
    probes["best_by_sum"] = {"image_one_pda": [13, 1, 1], "image_two_pda": [8, 14, 16], "status": res["status"]}
    cm._cached_provider_hashes, cm.hamming_distance = saved

    # EXIF: store the photo rotated with an orientation tag; hashes should equal the upright file
    rot = Image.open(paths["cover-02"]).convert("RGB").transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    with_tag, without = io.BytesIO(), io.BytesIO()
    rot.save(with_tag, "PNG", exif=exif)
    rot.save(without, "PNG")
    probes["exif_orientation"] = {
        "tagged_vs_upright": dist(hashes["cover-02"], ch.compute_cover_hashes(with_tag.getvalue())),
        "untagged_vs_upright": dist(hashes["cover-02"], ch.compute_cover_hashes(without.getvalue()))}

    # URL slots: the three sizes of one primary image count toward the 12-URL cap
    base = "https://comicvine.gamespot.com/"
    urls = cm.issue_cover_urls({
        "image": {"original_url": base + "o", "medium_url": base + "m", "small_url": base + "s"},
        "associated_images": [{"original_url": base + f"alt{i}"} for i in range(12)]})
    probes["url_slots"] = {"returned": len(urls), "alternates_kept": sum("alt" in u for u in urls), "alternates_offered": 12}

    # Barcode: copy the reference's pixels over the aligned photo's barcode box and re-hash
    _, d = match_features("SIFT", feats["SIFT"]["cover-lightbox"], feats["SIFT"]["cover-02"])
    rimg = imgs["cover-lightbox"][0]
    h, w = rimg.shape[:2]
    warped, wm = warp_to_ref(imgs["cover-02"][0], d["H"], (w, h))
    warped[~wm] = 128

    def bgr_hash(x):
        return dist(hashes["cover-lightbox"], ch.compute_cover_hashes(Image.fromarray(cv2.cvtColor(x, cv2.COLOR_BGR2RGB))))

    patched = warped.copy()
    patched[int(.82 * h):h, 0:int(.09 * w)] = rimg[int(.82 * h):h, 0:int(.09 * w)]
    probes["barcode"] = {"aligned": bgr_hash(warped), "aligned_barcode_box_replaced": bgr_hash(patched)}

    ph, pw = imgs["cover-02"][0].shape[:2]
    quad = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]]).reshape(-1, 1, 2)
    probes["real_photo_corners_in_reference_frame"] = {
        "reference_size": [w, h], "corners": cv2.perspectiveTransform(quad, d["H"]).reshape(-1, 2).tolist()}

    # Supplementary negatives-or-variants: same line art, different colours (generated from the CLEAN reference)
    ref_bgr = cv2.imread(str(paths["cover-lightbox"]))
    hsv = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2HSV)
    hsv[..., 0] = (hsv[..., 0].astype(int) + 60) % 180
    recolours = {"hue_shift_120deg": cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR),
                 "black_and_white": cv2.cvtColor(cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)}
    probes["recolour"] = {}
    det = make_detector("SIFT")
    rg = imgs["cover-lightbox"][1]
    for label, im in recolours.items():
        p = gen / f"probe_recolour_{label}.png"
        cv2.imwrite(str(p), im)
        cimg, cg = load_work(p)
        m, d = match_features("SIFT", feats["SIFT"]["cover-lightbox"], (*extract(det, cg), cg.shape[::-1]))
        warped, wm = warp_to_ref(cimg, d["H"], rg.shape[::-1])
        sim, _ = similarity(rg, cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY), wm)
        probes["recolour"][label] = {"hash": dist(hashes["cover-lightbox"], ch.compute_cover_hashes(p.read_bytes())),
                                     "inliers": m["inliers"], "block_agreement": sim["block_agreement"],
                                     "classification": combined_decision(m, sim)}

    for k, sha in original_sha.items():
        assert hashlib.sha256(paths[k].read_bytes()).hexdigest() == sha, f"input modified: {k}"

    summary = {
        "images": {k: {"role": ROLES.get(k, "Synthetic transform of cover-02"), "artwork_id": ARTWORK[k],
                       "sha256": hashlib.sha256(paths[k].read_bytes()).hexdigest()} for k in paths},
        "test_classifications": {"positive": "same artwork", "negative": "different artwork",
                                 "partial": sorted(map(list, PARTIAL)),
                                 "controls_excluded_from_metrics": ["cover-01 (copy of reference)", "self comparisons"]},
        "software": {"python": platform.python_version(), "opencv": cv2.__version__, "numpy": np.__version__,
                     "pillow": PIL.__version__, "scikit_image": skimage.__version__, "platform": platform.machine()},
        "algorithm_settings": {"seed": SEED, "work_long_side": WORK_LONG_SIDE, "detectors": DETECTOR_PARAMS,
                               "ratio_test": RATIO, "ransac_reproj_px": RANSAC_PX, "ransac_max_iters": RANSAC_ITERS,
                               "ransac_confidence": RANSAC_CONF, "coverage_grid": GRID, "block_grid": BLOCKS},
        "thresholds": {"comicforge_strong": STRONG, "comicforge_probable": PROBABLE, "comicforge_mismatch": MISMATCH,
                       "geometry": {"min_inliers": GEO_MIN_INLIERS, "min_ratio": GEO_MIN_RATIO,
                                    "min_coverage": GEO_MIN_COVERAGE, "no_match_below_inliers": NOMATCH_MAX_INLIERS},
                       "blocks": {"agree_ncc": BLOCK_AGREE_NCC, "match_min_agreement": MATCH_MIN_AGREEMENT,
                                  "match_min_evaluable": MATCH_MIN_EVALUABLE,
                                  "no_match_max_agreement": NOMATCH_MAX_AGREEMENT}},
        "metrics": methods,
        "measurements": {"hash": hash_rows, "features": feat_rows, "similarity_without_alignment": unaligned,
                         "identification_ranking": ident, "reference_size_sweep": sizes, "code_probes": probes},
    }
    (out / "cover-matching-results.json").write_text(json.dumps(rounded(summary), indent=1, sort_keys=True))
    measure_performance(src, out)


if __name__ == "__main__":
    main()

# ComicForge cover identification: research and benchmark

> **Historical research snapshot:** This benchmark records an earlier implementation and test-data state. It is not the current matching specification, and its recommendations are not approved implementation direction. Current ComicVine matching uses only transformations of the ComicInfo-aware front cover against the issue's primary image, as documented in [ARCHITECTURE.md](../../ARCHITECTURE.md) and implemented in the current services. Verify source and current decisions before using any benchmark conclusion.

## Summary

- **At the benchmark baseline, the implementation did not accept the real photograph.** Against the clean cover it scores aHash 8, dHash 6, pHash 14 and returns `inconclusive`. pHash misses both the strong limit (8) and the probable limit (12).
- **It false-accepted nothing here**, but it rejects much that it should not. Of 30 generated versions of the photo it matched 4, called 17 inconclusive, and declared **9 a `strong_mismatch`**.
- **SIFT plus a homography alone is not safe.** It recovers the true cover, and it also accepts both Photoshop composites (`cover-11`, `cover-12`). ORB and AKAZE do the same.
- **Adding a block-by-block comparison after alignment removed those false accepts.** With SIFT: 28 of 30 generated positives matched, 2 inconclusive, no false accept in any stratum.
- **Nothing tested can tell colour variants apart.** A hue-shifted copy and a black-and-white copy of the cover are accepted by the current hashes and by the proposed check.
- **Historical recommendation at the time:** keep the hashes, add SIFT + homography + block agreement as a second stage, and run it in log-only mode until real photographs validate it. This proposal was not established as current project direction. There is **one** real independent positive in this data.

## Before you rely on this

| Issue | Effect |
|---|---|
| `cover.jpg` was not in the archive. | `cover-test-set/cover-02.jpg` stands in for it, as your note says it is an exact copy. I could not verify that. |
| `cover-02.jpg` is already cropped and near-rectangular (its corners land within about 15 px of the reference corners in a 780×1200 frame). | The real data does **not** test perspective, background or rotation. Only generated images do. |
| `cover-11` and `cover-12` are composites (their metadata records Adobe Photoshop). | `cover-11` is the Training Day masthead over TMNT #22 artwork. `cover-12` is the Last Ronin masthead over the Training Day picture. |
| `cover-12` versus Training Day, and `cover-11` versus `cover-07`, share most of the picture. | I labelled these `partial` and counted them as **not** a match. If you consider them the same artwork, say so; the JSON also reports metrics with them counted as positive or excluded. |
| The caller that builds `LocalCoverVariant` was not supplied. | The system test assumes one local page (index 0) with all variants from `compute_cover_hash_variant_details`. |
| `archive_manager` package not supplied. | Tests and benchmark use a stub for `__version__` and `PRODUCT_NAME`. ComicForge files are imported unmodified. |

## 1. Existing implementation

### Hashes (`cover_hash.py`)

| Item | Actual behaviour |
|---|---|
| aHash | Resize to 8×8 (Lanczos) in colour, then grayscale; bit = pixel > mean. |
| dHash | Resize to 9×8 then grayscale; bit = left < right. |
| pHash | **Grayscale first**, then 32×32; unnormalised DCT in pure Python; low 8×8 block; bit = coefficient > median (DC term included). |
| EXIF | `ImageOps.exif_transpose` applied. Verified: a rotated file with an orientation tag hashes identically (0/0/0); without the tag it scores 34/33/28. |
| Transparency | Composited on white. |
| Size limit | Rejects images over 50 million pixels. |
| Black borders | Pixels with every channel at or below 100 count as black. A crop variant is added if more than 4% of width or height is removed. |
| Spreads | If width > height, adds the right half. |
| Contrast | Grayscale `autocontrast(cutoff=1)`, then the same three hashes. |

The hashes are bit-identical to ComicTagger's `ImageHasher` on all 16 supplied images (`verify_comictagger_parity.py`).

**Border cropping never fired** on any supplied or generated image. One bright noise pixel near the edge defeats `getbbox`, so a photo on a dark table is not cropped. Where it does fire on real art, the threshold of 100 is high enough that it could trim dark artwork; I did not observe that here.

### Matching (`cover_matching.py`)

1. URLs: primary `original_url`, `medium_url`, `small_url`, then each `associated_images[].original_url`; trusted hosts only; capped at 12.
2. **Primary pass:** local original against the primary image. Strong if p ≤ 8 **and** d ≤ 14 **and** a ≤ 16; it then returns immediately.
3. **Expanded pass:** every local variant against every provider image, original and contrast-normalised.
4. Results are sorted by `p + d + a` and **only the lowest sum** is tested: strong (8/14/16), then probable (p ≤ 12 and d ≤ 20, aHash ignored).
5. `strong_mismatch` if nothing failed to download and every comparison has p ≥ 22 and d ≥ 26. Otherwise `inconclusive`.

### Defects found

| Finding | Evidence |
|---|---|
| Best-by-sum can hide a passing comparison (`cover_matching.py` lines 303–330). | Probe: one image at p/d/a 13/1/1 and another at 8/14/16 (passes strong) returns `inconclusive`. |
| Three sizes of the same primary image use three of the 12 slots. | Probe: with 12 alternates offered, 9 are kept. |
| `confidence_margin` is computed but never used in a decision. | Code reading. |
| The second `_cached_provider_hashes` call for the primary (line 264) is outside any `try`. | Code reading; not triggered in tests. |
| `strong_mismatch` is issued for true matches. | 9 of 30 generated positives. |

### Test coverage

All 14 supplied tests pass. They use synthetic flat colours and gradients. Missing:

- any real photo or real cover pair;
- different covers from the same series;
- EXIF orientation;
- perspective, rotation, background or cropping;
- the `probable` and `strong_mismatch` branches;
- download failures, redirects, size limits;
- the 12-URL cap;
- a threshold-passing comparison that is not the lowest sum;
- assertions on *which* variant the border and spread tests produce (both only check `len >= 2`, which the contrast variant already satisfies).

## 2. ComicTagger

Read at commit [`fa11a34`](https://github.com/comictagger/comictagger/tree/fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3) (6 September 2026).

### Normal identification

[`issueidentifier.py`](https://github.com/comictagger/comictagger/blob/fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3/comictaggerlib/issueidentifier.py), [`imagehasher.py`](https://github.com/comictagger/comictagger/blob/fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3/comictaggerlib/imagehasher.py)

- Narrows candidates by **series name and issue number first**; covers only rank what survives.
- Uses **one** hash per run: aHash by default, pHash only if the provider supplies a pHash. dHash is not used here.
- The ComicVine talker supplies URLs with no hash ([`comicvine.py` lines 1043–1047](https://github.com/comictagger/comictagger/blob/fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3/comictalker/talkers/comicvine.py#L1043-L1047)): `super_url` for the primary and `original_url` for alternates. So with ComicVine it is aHash on downloaded images.
- Preprocessing: right half for landscape images; black-border crop at 10% (ComicForge: 4%).
- Thresholds: strong 8 (stop searching), weak if best ≥ 16, alternates accepted only below 12, keep results within 4 of the best.
- Alternates and pages 1–2 are tried only when the best primary score is weak.

### Quick Tag (separate path)

[`quick_tag.py`](https://github.com/comictagger/comictagger/blob/fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3/comictaggerlib/quick_tag.py) computes aHash, dHash and pHash and sends them to an external hash server (default `https://comic-hasher.narnian.us`, maximum distance 8), then scores and filters the returned IDs. I did not inspect or call the server.

### Not used

I found no OpenCV, SIFT, homography or perspective correction, and no `exif_transpose` call, in the repository's Python files.

### Comparison

ComicForge is stricter (three hashes must agree for strong), tries more variants and handles EXIF. ComicTagger leans more on metadata narrowing. An aHash `< 16` rule, as ComicTagger's weak boundary, would accept the real photo here and also `cover-04` (15), a different cover.

## 3. Method

- **Script:** `benchmark.py`. Seed 1234, single OpenCV thread. Two full runs gave byte-identical CSVs and identical non-probe JSON; probes were added before the second run.
- **Software:** Python 3.13, OpenCV 4.14.0, NumPy 2.5.5, Pillow 13.0.0, scikit-image 0.26.0. OpenCV 5.0.0.93 was tried first; it has no `cv2.AKAZE_create`.
- **References:** 12 clean images (lightbox plus 03–10, 13–15). The photo is also used as a reference against the 15 files.
- **Candidates:** 15 supplied files and 30 transforms of the real photo (parameters in `generated/manifest.json`).
- **Excluded from metrics:** `cover-01` (copy) and self-comparisons.
- **Features:** long side at most 1200 px; SIFT and ORB capped at 4000 keypoints, AKAZE defaults; brute-force kNN, ratio 0.75, one-to-one; RANSAC 3 px, 5000 iterations. See OpenCV's [homography tutorial](https://docs.opencv.org/4.x/d1/de0/tutorial_py_feature_homography.html) and [Lowe 2004](https://www.cs.ubc.ca/~lowe/papers/ijcv04.pdf).
- **Geometry passes** if the homography is plausible, inliers ≥ 25, inlier ratio ≥ 0.25 and at least 35% of a 4×6 grid holds two or more inliers.
- **Block agreement:** warp the candidate onto the reference, split into 8×12 blocks, and count textured, visible, non-glared blocks with normalised correlation ≥ 0.5.
- **Three-way result:** `MATCH` needs geometry, agreement ≥ 0.85 and ≥ 60% of blocks evaluable. `NO_MATCH` if inliers < 12, or geometry passes with agreement ≤ 0.30. Everything else is `INCONCLUSIVE`.

The new thresholds were fixed before the first run and not changed. They are still my choices, tested on a very small set. ComicForge's thresholds were not touched.

## 4. Results

### Hashes: clean cover and photo against the supplied files

| Candidate | Truth | Clean ref a/d/p | ComicForge | Photo ref a/d/p | ComicForge |
|---|---|---|---|---|---|
| 01 | copy of clean | 0/0/0 | match strong | 8/6/14 | inconclusive |
| 02 | **real photo** | **8/6/14** | **inconclusive** | 0/0/0 | match strong |
| 03 | different | 36/35/38 | strong mismatch | 38/37/36 | strong mismatch |
| 04 | different | 15/29/22 | strong mismatch | 17/33/26 | strong mismatch |
| 05 | different | 38/25/36 | inconclusive | 36/25/32 | inconclusive |
| 06 | different | 30/35/34 | strong mismatch | 32/39/34 | strong mismatch |
| 07 | different | 28/27/32 | strong mismatch | 28/25/30 | inconclusive |
| 08 | different | 24/34/32 | strong mismatch | 30/34/24 | strong mismatch |
| 09 | different | 35/28/38 | strong mismatch | 31/32/40 | strong mismatch |
| 10 | different | 34/33/34 | strong mismatch | 32/35/32 | strong mismatch |
| 11 | composite | 22/22/28 | inconclusive | 20/18/30 | inconclusive |
| 12 | composite (partial) | 34/24/28 | inconclusive | 30/20/24 | inconclusive |
| 13 | different | 35/31/36 | strong mismatch | 33/31/34 | strong mismatch |
| 14 | different | 45/29/34 | strong mismatch | 39/31/32 | strong mismatch |
| 15 | different | 26/33/34 | strong mismatch | 24/37/34 | strong mismatch |

The only `match` results are identical-file comparisons.

**Why pHash is 14.** After alignment it is 10. Replacing only the barcode box in the aligned photo with reference pixels drops it to 4 (aHash 5, dHash 6). The barcode box accounts for most of the remaining gap on this pair.

**Provider image size** (reference resized to 200, 400, 600, 900, 1561 px wide) barely moved the hashes: 8 / 6–7 / 14.

### Hash rules as classifiers

TP/FN count positives; FP counts accepted negatives. "Real" is the 13 negative or partial files and 1 photo against the clean cover. "Matrix" is all real files against all 12 clean references (156 negatives). "Generated" is 30 positives and 330 negatives.

| Rule | Real TP / FP | Matrix TP / FP | Generated TP / FP (of 30 positives) |
|---|---|---|---|
| aHash ≤ 16 | 1 / 1 | 1 / 2 | 15 / 3 |
| dHash ≤ 14 | 1 / 0 | 1 / 1 | 17 / 0 |
| pHash ≤ 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| All three (strong) | 0 / 0 | 0 / 0 | 0 / 0 |
| Any of three | 1 / 1 | 1 / 2 | 18 / 3 |
| Two of three | 1 / 0 | 1 / 1 | 14 / 0 |
| ComicForge system | 0 / 0 | 0 / 0 | 4 / 0 |

The dHash matrix false accept is `cover-11` against `cover-07` (12/7/18): the composite reuses that picture. aHash also accepts `cover-04` against the clean cover (15).

### Feature matching on the real pair

| Detector | Keypoints ref / photo | Initial | Good | Inliers | Ratio | Reproj. mean / RMSE px | Grid / hull cover | Agreement | Result |
|---|---|---|---|---|---|---|---|---|---|
| SIFT | 4000 / 4000 | 4000 | 1749 | 1692 | 0.97 | 0.81 / 0.95 | 1.00 / 0.89 | 0.97 | MATCH |
| ORB | 4000 / 4000 | 4000 | 1405 | 1306 | 0.93 | 1.28 / 1.45 | 0.83 / 0.65 | 0.97 | MATCH |
| AKAZE | 5449 / 4246 | 4246 | 1441 | 1358 | 0.94 | 1.03 / 1.19 | 1.00 / 0.73 | 0.97 | MATCH |

### Difficult negatives

| Pair (SIFT) | Inliers | Ratio | Grid | Agreement | Geometry only | With blocks |
|---|---|---|---|---|---|---|
| clean vs `cover-12` (shared picture) | 944 | 0.93 | 0.71 | 0.57 | **false accept** | INCONCLUSIVE |
| clean vs `cover-11` (shared masthead) | 655 | 0.94 | 0.46 | 0.40 | **false accept** | INCONCLUSIVE |
| `cover-07` vs `cover-11` (shared picture) | 973 | 0.94 | 0.71 | 0.66 | **false accept** | INCONCLUSIVE |
| `cover-03` vs `cover-12` (shared masthead) | 435 | 0.88 | 0.50 | 0.40 | **false accept** | INCONCLUSIVE |
| clean vs `cover-14` (publisher logo only) | 123 | 0.72 | 0.04 | 0.07 | inconclusive | INCONCLUSIVE |

All three detectors accept the composites on geometry alone. `cover-14` shows why coverage matters: 123 inliers, all on the IDW logo.

Among the **non-composite** real files against the clean cover, the most inliers were SIFT 123, ORB 68 and AKAZE 38, all with grid coverage of 0.13 or less. No different cover from the same series or franchise passed geometry.

### Metrics with the block check

| Method | Stratum | TP | FP | TN | FN (of which inconclusive) | Negatives left inconclusive | Precision / recall / F1 |
|---|---|---|---|---|---|---|---|
| SIFT geometry only | real | 1 | 2 | 11 | 0 | 2 | 0.33 / 1.00 / 0.50 |
| SIFT geometry only | matrix | 1 | 4 | 152 | 0 | 12 | 0.20 / 1.00 / 0.33 |
| SIFT geometry only | generated | 30 | 0 | 330 | 0 | 38 | 1.00 / 1.00 / 1.00 |
| SIFT + blocks | real | 1 | 0 | 13 | 0 | 4 | 1.00 / 1.00 / 1.00 |
| SIFT + blocks | matrix | 1 | 0 | 156 | 0 | 16 | 1.00 / 1.00 / 1.00 |
| SIFT + blocks | generated | 28 | 0 | 330 | 2 (2) | 38 | 1.00 / 0.93 / 0.97 |
| ORB + blocks | generated | 25 | 0 | 330 | 5 (3) | 17 | 1.00 / 0.83 / 0.91 |
| AKAZE + blocks | generated | 25 | 0 | 330 | 5 (3) | 3 | 1.00 / 0.83 / 0.91 |

ORB and AKAZE have the same real and matrix TP/FP as SIFT. **These 1.00 values rest on one real positive and are not a reliability estimate.** The generated negatives are generated positives compared with other covers; they are not independent negatives.

### Identification: pick the right cover out of 12

| | aHash | dHash | pHash | SIFT | ORB | AKAZE |
|---|---|---|---|---|---|---|
| Correct first choice, 30 generated | 18 | 21 | 23 | 30 | 29 | 30 |

On the real photo all six rank the correct cover first. SIFT inliers were 1692 against 43 for the runner-up. This means **hashes are not a safe pre-filter** for uncropped photos: they can drop the right cover before stage two.

### Does perspective correction help?

- **Hashes:** yes. With SIFT alignment first, 22 of 30 generated positives pass ComicForge's strong or probable limits, against 4 through the current system. The real pair improves from 8/6/14 to 7/6/10, which passes `probable`. No aligned negative passed `probable`. None of the 30 passes strong, because the source photo itself does not.
- **Image comparison:** essential. Without alignment the real photo agrees on 0.48 of blocks and composite `cover-12` on 0.37.

### Which similarity measure separates?

SIFT-aligned, comparing the worst true positive with geometry against the best non-match with broad geometry:

| Measure | Lowest positive | Highest non-match | Separates? |
|---|---|---|---|
| Block agreement | 0.72 | 0.66 | Yes, narrowly |
| Global correlation | 0.58 | 0.56 | Barely |
| SSIM | 0.48 | 0.68 | No |
| Edge F1 | 0.17 | 0.74 | No |

The lowest agreement positive is the severe combined case. The 0.85 match limit leaves it inconclusive, which is the intended behaviour. Large glare reaches 0.84–0.85, so this limit sits close to some real conditions.

### Colour variants (supplementary probe)

| Generated from the clean cover | a/d/p | SIFT inliers | Agreement | Result |
|---|---|---|---|---|
| Hue shifted 120° | 4/4/2 | 2710 | 1.00 | MATCH |
| Black and white | 0/2/0 | 3873 | 1.00 | MATCH |

Both are accepted by ComicForge's strong hash thresholds as well. Every step works on grayscale or luminance-dominated data. If ComicForge must choose between colour, sketch or recoloured variants, this design cannot do it. A colour comparison after alignment is a candidate fix that I **have not tested**.

### Generated positives, case by case

All against the clean cover. SIFT columns: inliers, block agreement, share of blocks evaluable.

| Case | Category | a/d/p | ComicForge | SIFT inliers | Agreement | Evaluable | SIFT + blocks |
|---|---|---|---|---|---|---|---|
| persp_mild | perspective | 26/28/22 | **strong mismatch** | 1566 | 0.97 | 1.00 | MATCH |
| persp_medium | perspective | 27/32/24 | **strong mismatch** | 1487 | 0.97 | 1.00 | MATCH |
| persp_strong | perspective | 26/25/22 | inconclusive | 1069 | 0.97 | 1.00 | MATCH |
| rot_3 | rotation | 13/14/16 | inconclusive | 1559 | 0.97 | 1.00 | MATCH |
| rot_m7 | rotation | 14/25/20 | inconclusive | 1606 | 0.97 | 1.00 | MATCH |
| rot_15 | rotation | 22/33/26 | **strong mismatch** | 1567 | 0.97 | 1.00 | MATCH |
| rot_90 | rotation | 36/34/30 | inconclusive | 1714 | 0.97 | 0.99 | MATCH |
| rot_180 | rotation | 26/21/30 | inconclusive | 1685 | 0.97 | 0.99 | MATCH |
| bright_055 | brightness | 8/6/14 | inconclusive | 1679 | 0.97 | 0.99 | MATCH |
| bright_145 | brightness | 11/8/16 | inconclusive | 1305 | 0.98 | 0.99 | MATCH |
| contrast_060 | contrast | 8/6/14 | inconclusive | 1704 | 0.97 | 0.99 | MATCH |
| contrast_150 | contrast | 6/6/14 | inconclusive | 1433 | 0.97 | 0.99 | MATCH |
| glare_small | glare | 10/10/22 | inconclusive | 1603 | 0.91 | 0.99 | MATCH |
| glare_large | glare | 29/12/14 | inconclusive | 1278 | 0.85 | 0.99 | MATCH |
| glare_multi | glare | 15/11/18 | inconclusive | 1209 | 0.89 | 0.99 | MATCH |
| blur_1p5 | blur | 8/6/14 | inconclusive | 678 | 0.97 | 0.99 | MATCH |
| blur_3 | blur | 8/6/14 | inconclusive | 264 | 0.97 | 0.99 | MATCH |
| resize_050 | resize | 8/6/14 | inconclusive | 673 | 0.97 | 0.99 | MATCH |
| resize_025 | resize | 8/6/14 | inconclusive | 262 | 0.96 | 0.99 | MATCH |
| resize_015 | resize | 8/6/14 | inconclusive | 108 | 0.97 | 0.98 | MATCH |
| crop_3 | cropping | 7/10/10 | match probable | 1591 | 1.00 | 0.63 | MATCH |
| crop_8 | cropping | 18/13/12 | match probable | 1367 | 1.00 | 0.63 | MATCH |
| crop_top20 | cropping | 26/30/28 | **strong mismatch** | 1349 | 0.96 | 0.75 | MATCH |
| crop_30_offcentre | cropping | 26/27/28 | **strong mismatch** | 891 | 1.00 | 0.42 | INCONCLUSIVE |
| uneven_x | uneven lighting | 21/13/12 | match probable | 1550 | 0.97 | 0.99 | MATCH |
| uneven_y | uneven lighting | 8/6/12 | match probable | 1538 | 0.97 | 0.99 | MATCH |
| far_camera | camera distance | 34/34/34 | **strong mismatch** | 694 | 0.97 | 1.00 | MATCH |
| table_margin | camera distance | 28/29/24 | **strong mismatch** | 1549 | 0.96 | 1.00 | MATCH |
| combo_moderate | combined | 27/27/24 | **strong mismatch** | 929 | 0.93 | 1.00 | MATCH |
| combo_severe | combined | 35/29/34 | **strong mismatch** | 201 | 0.72 | 1.00 | INCONCLUSIVE |

## 5. Performance and practicality

Single thread on this cloud machine; medians from `performance.json` (lightbox against the photo).

| Method | Extract (one image) | Match | Verify | Peak memory increase | Cache per reference |
|---|---|---|---|---|---|
| Three hashes | 26 ms | negligible | none | 13 MB | 24 bytes |
| SIFT | 200 ms | 293 ms | 129 ms | 239 MB | 2.1 MB |
| ORB | 26 ms | 101 ms | 126 ms | 152 MB | 160 KB |
| AKAZE | 108 ms | 197 ms | 131 ms | 165 MB | 376 KB |

- **Cost per issue (arithmetic, not measured):** with 12 new provider images, SIFT is about 0.2 s for the local page plus 12 × (0.2 + 0.29 + 0.13) s, roughly 7.6 s. With cached reference features, about 5.2 s.
- **Large collections:** run stage two only when hashes are not strong, and only against the few candidates that series and issue number already allow. Do not brute-force a library.
- **Verification cost:** the measured verify step also computes SSIM and edges, which the decision does not need. Block agreement alone should be cheaper; not measured.
- **Caching:** verification needs the reference pixels as well as descriptors. The existing image cache already holds them.
- **Dependencies:** `opencv-python-headless` (x86_64 manylinux wheel 58–62 MB to download; about 162 MB installed here) and NumPy. scikit-image and SciPy are only needed by the benchmark.
- **Docker:** wheels exist for glibc Linux on x86_64 and aarch64. The 4.14.0.94 release has no musllinux wheel, so an Alpine image would need a source build. Your Dockerfile was not supplied.
- **CPU:** no GPU needed.
- **Testing and maintenance:** deterministic with a fixed RANSAC seed and one thread. Pin `<5`, or re-check the detector API on upgrade. SIFT + blocks adds roughly one module and about six constants.

| Detector | Verdict |
|---|---|
| SIFT | Recommended: no generated positive was rejected outright. |
| ORB | Cheapest; `NO_MATCH` on the 25% and 15% downscales (about 155×240 px and smaller). Reasonable if speed matters and inputs are never that small. |
| AKAZE | Same outcomes as ORB at higher cost; API moved in OpenCV 5. |

## 6. Recommended architecture

```
hashes (current, unchanged thresholds)
 ├─ strong on a comparison ──────────────► match
 └─ anything else
      SIFT + RANSAC homography against each distinct provider image
      block agreement on the aligned pair
        ├─ exactly one artwork passes ───► match (verified)
        ├─ none has >= 12 inliers AND hashes say mismatch ─► mismatch
        └─ everything else ──────────────► inconclusive
```

Tradeoffs:

- **Hashes only:** cheap, but cannot accept the real photo at current thresholds, and raising them was not justified by any experiment here.
- **Preprocessing only:** cropping or deskewing needs a reliable cover detector, which is not tested here.
- **Feature matching only:** false-accepts composites.
- **Proposed:** best results here, at the cost of a dependency and a few hundred milliseconds per candidate.

The strong-hash shortcut is kept because it had no false accept in any real or generated comparison here. It would still accept colour variants, and it was not tested against a same-art, different-masthead variant that hashes closely.

## 7. False positives and false negatives

- **False positives, hashes:** `cover-04` under aHash ≤ 16 (real). `cover-07`/`cover-11` under dHash ≤ 14 (shared picture). Three generated-against-`cover-04` pairs under aHash.
- **False positives, geometry only:** the four composite pairs above, on all detectors for the lightbox pairs. Cause: a large identical region gives a perfectly consistent homography.
- **False positives, geometry + blocks:** none, apart from the colour probe if you treat recolours as different covers.
- **False negatives, current system:** the real photo (inconclusive) and 26 of 30 generated positives, 9 of them as strong mismatch.
- **False negatives, SIFT + blocks:** `crop_30_offcentre` (only 42% of blocks visible) and `combo_severe` (glare over the art). Both inconclusive, neither rejected.

## 8. Direct answers

1. **Can the current hashes reliably identify the photo?** No. It returns inconclusive on the one real example.
2. **Which hash performs best?** dHash on the real pair (6, nearest different file 22). pHash ranks generated images best (23 of 30) yet fails its own threshold on every positive. No hash is reliable alone.
3. **Does combining help?** No meaningful gain. AND accepts nothing; two-of-three is perfect on the 14 real files but has one false accept in the matrix and finds only 14 of 30 generated positives.
4. **Does feature matching materially improve identification?** Yes for ranking and recall (30 of 30 first choice). Not safe as an acceptance test on its own.
5. **Does perspective correction improve results?** Yes on generated images. The real photo barely needed it, so real-world benefit is unproven.
6. **What best rejects different covers from the same series?** Ordinary different covers are rejected by hashes and features alike. Only the block check rejected covers that share a masthead or most of a picture.
7. **Best balance?** Hashes first, SIFT + blocks only when hashes are not strong.
8. **Exact changes:** see below.
9. **Regression tests:** see section 10.
10. **More photographs:** see section 11.

## 9. Recommended changes, in order

1. **Stop emitting `strong_mismatch` from hashes alone** (`cover_matching.py` lines 333–334). Return `inconclusive`. This is the cheapest fix for the most harmful behaviour. Check first what consumes that status.
2. **Test every comparison against the thresholds**, not only the lowest sum (lines 303–330). This can only widen acceptance, so run the negative tests with it; I did not measure its effect on false accepts.
3. **Use one size of the primary image** in `issue_cover_urls`, leaving slots for alternates.
4. **Guard the normalised primary hash call** (line 264).
5. **Add a `cover_verify.py` stage** with the logic of `match_features`, `similarity` and `combined_decision` from `benchmark.py`, without SSIM and edges.
6. **Run it in log-only mode** first. Record hash distances, inliers, coverage, agreement and the user's eventual choice.
7. **When two or more distinct provider images pass, return inconclusive.**
8. Add `opencv-python-headless` pinned below 5, and bump `COVER_MATCH_ALGORITHM_VERSION`.

Do **not** change the hash thresholds.

## 10. Regression tests to add first

1. Real photo and clean cover: today `inconclusive`; after stage two, verified match.
2. `cover-11` and `cover-12` against Training Day, and `cover-11` against `cover-07`: never `match`.
3. `cover-14` against Training Day: publisher-logo matches must not count.
4. Each same-franchise cover (03, 05) against Training Day: never `match`.
5. Perspective, rotation and table-background cases: never `strong_mismatch`.
6. Heavy crop and severe glare: `inconclusive`.
7. A passing comparison that is not the lowest sum.
8. More than 12 URLs with three primary sizes.
9. EXIF-rotated input.
10. Two provider images that both pass: `inconclusive`.
11. A colour variant, marked as an expected failure until it is solved.
12. Download failure and malformed image during the expanded pass.

## 11. Photographs needed to validate

A suggested collection target, not a statistically derived one:

- at least 50 different comics photographed by hand, uncropped, each with its ComicVine images;
- for some, several conditions: angled, hand-held, on light, dark and patterned surfaces, warm and dim light, flash glare;
- bagged and boarded copies, creased or worn copies, foil or glossy covers;
- direct and newsstand editions, price or barcode differences;
- **true variant families:** same art with different masthead, virgin, sketch, black-and-white and recoloured variants;
- consecutive issues with near-identical layouts.

Tune thresholds on one half and report on the other.

## 12. Limitations and open questions

**Limitations**

- One real independent positive. Nothing here supports a statistical claim.
- All 30 extra positives derive from that one photo, on one synthetic background.
- No page curl, bends, foil, motion blur or bagged copies.
- Images came from the files you supplied, not live ComicVine responses.
- Timings are from one machine and will differ on yours.

**Open questions**

- Should the same picture with a different masthead count as a match?
- Does ComicForge need to pick the exact variant, or only the issue?
- Are local inputs usually archive scans, or camera photos?
- What acts on `strong_mismatch` today?
- What is the Docker base image and memory limit?

## 13. Reproducing

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
# <input> holds cover-lightbox.jpg, cover-test-set/, cover_hash.py, cover_matching.py
python benchmark.py --input <input> --output <output>        # about 9 minutes here
python benchmark.py --input <input> --output <output> --perf-only
git clone https://github.com/comictagger/comictagger
git -C comictagger checkout fa11a3456cbe5aa9f54f47bdc374ba26b2b946f3
python verify_comictagger_parity.py <input> comictagger
```

Outputs: `cover-matching-results.csv`, `feature-matching-results.csv`, `cover-matching-results.json`, `performance.json`, `evidence/`, `generated/`.

In `feature-matching-results.csv`, `final_classification` is geometry plus blocks and `feature_only_decision` is geometry alone. Evidence images draw a subsample of matches, taking inliers and outliers separately, so outliers look more common than they are.

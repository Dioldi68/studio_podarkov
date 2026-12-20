#!/usr/bin/env python3
"""
Пайплайн бесшовного монтажа мастера из внешних нейросетевых видео-переходов
(Kling / Runway / Higgsfield / Seedance) по регламенту сайта-пролёта (Часть 4.3 и 5.4).

Как использовать:
1. Положите сгенерированные ролики переходов в папку raw_transitions/:
   raw_transitions/01.mp4, 02.mp4, ..., 08.mp4
2. Запустите: python3 scripts/build_master.py
3. Скрипт:
   - Склеивает швы варпом по оптическому потоку OpenCV DIS (14 кадров с весом t²) без двоения.
   - Измеряет величину движения камеры и выравнивает скорость (пол 1×, потолок 2.5× медианы).
   - Считает траекторию камеры (goodFeaturesToTrack + calcOpticalFlowPyrLK + estimateAffinePartial2D).
   - Нарезает готовые клипы в media/desktop/ (1280x720, -crf 22 -g 6 -bf 0) и media/mobile/ (960x540, -crf 25).
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw_transitions"
MEDIA = ROOT / "media"
DESKTOP_DIR = MEDIA / "desktop"
MOBILE_DIR = MEDIA / "mobile"

W_DSK, H_DSK = 1280, 720
W_MOB, H_MOB = 960, 540
FPS = 24
BLEND_FRAMES = 14


def read_video_frames(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if fr.shape[1] != W_DSK or fr.shape[0] != H_DSK:
            fr = cv2.resize(fr, (W_DSK, H_DSK), interpolation=cv2.INTER_AREA)
        frames.append(fr)
    cap.release()
    return frames


def warp_with_flow(img: np.ndarray, flow: np.ndarray, scale: float) -> np.ndarray:
    h, w = img.shape[:2]
    grid_y, grid_x = np.mgrid[0:h, 0:w].astype(np.float32)
    map_x = grid_x + flow[:, :, 0] * scale
    map_y = grid_y + flow[:, :, 1] * scale
    return cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def stitch_seam_dis(frames_a: list[np.ndarray], frames_b: list[np.ndarray], n_blend=BLEND_FRAMES) -> list[np.ndarray]:
    """Smoothly warps the last n_blend frames of clip A toward frame 0 of clip B using OpenCV DIS optical flow."""
    n_blend = min(n_blend, len(frames_a) - 1)
    if n_blend < 2:
        return frames_a

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    last_a = cv2.cvtColor(frames_a[-1], cv2.COLOR_BGR2GRAY)
    first_b = cv2.cvtColor(frames_b[0], cv2.COLOR_BGR2GRAY)
    flow_ab = dis.calc(last_a, first_b, None)
    flow_ba = dis.calc(first_b, last_a, None)

    out = list(frames_a)
    for i in range(n_blend):
        t = (i + 1) / n_blend  # 0 -> 1
        w = t * t  # quadratic weight t^2 per spec 4.3
        idx = len(frames_a) - n_blend + i
        warped_a = warp_with_flow(frames_a[idx], -flow_ab, w)
        warped_b = warp_with_flow(frames_b[0], -flow_ba, 1.0 - w)
        out[idx] = cv2.addWeighted(warped_a, 1.0 - w, warped_b, w, 0.0)
    out[-1] = frames_b[0].copy()
    return out


def estimate_motion_magnitude(frames: list[np.ndarray]) -> np.ndarray:
    """Measures per-frame camera motion magnitude (shift + scale) using LK optical flow + RANSAC affine."""
    mags = [0.0]
    prev_g = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
    for fr in frames[1:]:
        curr_g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        pts = cv2.goodFeaturesToTrack(prev_g, maxCorners=180, qualityLevel=0.01, minDistance=20)
        mag = 1.0
        if pts is not None and len(pts) >= 8:
            nxt, st1, _ = cv2.calcOpticalFlowPyrLK(prev_g, curr_g, pts, None)
            bck, st2, _ = cv2.calcOpticalFlowPyrLK(curr_g, prev_g, nxt, None)
            fb_err = np.linalg.norm(pts - bck, axis=2).reshape(-1)
            good = (st1.reshape(-1) == 1) & (st2.reshape(-1) == 1) & (fb_err < 1.5)
            if good.sum() >= 6:
                M, _ = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC)
                if M is not None:
                    scale = float(np.hypot(M[0, 0], M[0, 1]))
                    dx, dy = float(M[0, 2]), float(M[1, 2])
                    mag = abs(scale - 1.0) * 600.0 + float(np.hypot(dx, dy))
        mags.append(max(mag, 0.1))
        prev_g = curr_g
    return np.array(mags, dtype=np.float32)


def retime_uniform_speed(frames: list[np.ndarray], target_count: int = 73) -> list[np.ndarray]:
    """Redistributes frames for uniform camera speed, clamping slowdown=1.0x median and speedup=2.5x median."""
    mags = estimate_motion_magnitude(frames)
    med = float(np.median(mags[1:])) if len(mags) > 1 else 1.0
    clamped = np.clip(mags, 1.0 * med, 2.5 * med)
    cum = np.cumsum(clamped)
    cum = (cum - cum[0]) / max(cum[-1] - cum[0], 1e-6)

    targets = np.linspace(0.0, 1.0, target_count)
    indices = np.interp(targets, cum, np.arange(len(frames)))
    out = []
    for idx_f in indices:
        i0 = int(np.floor(idx_f))
        i1 = min(i0 + 1, len(frames) - 1)
        alpha = float(idx_f - i0)
        if alpha < 1e-3 or i0 == i1:
            out.append(frames[i0])
        else:
            out.append(cv2.addWeighted(frames[i0], 1.0 - alpha, frames[i1], alpha, 0.0))
    out[0] = frames[0]
    out[-1] = frames[-1]
    return out


def compute_camera_track(frames: list[np.ndarray]) -> list[list[float]]:
    """Computes cumulative scale/dx/dy trajectory relative to frame 0 for title locking (spec 5.4)."""
    track = [[1.0, 0.0, 0.0]]
    cum_s, cum_x, cum_y = 1.0, 0.0, 0.0
    prev_g = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
    for fr in frames[1:]:
        curr_g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        pts = cv2.goodFeaturesToTrack(prev_g, maxCorners=200, qualityLevel=0.01, minDistance=20)
        if pts is not None and len(pts) >= 8:
            nxt, st1, _ = cv2.calcOpticalFlowPyrLK(prev_g, curr_g, pts, None)
            bck, st2, _ = cv2.calcOpticalFlowPyrLK(curr_g, prev_g, nxt, None)
            fb_err = np.linalg.norm(pts - bck, axis=2).reshape(-1)
            good = (st1.reshape(-1) == 1) & (st2.reshape(-1) == 1) & (fb_err < 1.5)
            if good.sum() >= 6:
                M, _ = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC)
                if M is not None:
                    ds = float(np.clip(np.hypot(M[0, 0], M[0, 1]), 0.96, 1.04))
                    cum_s = float(np.clip(cum_s * ds, 0.75, 1.5))
                    cum_x = float(np.clip(cum_x + M[0, 2], -260, 260))
                    cum_y = float(np.clip(cum_y + M[1, 2], -160, 160))
        track.append([round(cum_s, 4), round(cum_x, 2), round(cum_y, 2)])
        prev_g = curr_g
    return track


def encode_mp4(frames: list[np.ndarray], out_path: Path, crf: int):
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-an",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf),
        "-g", "6", "-bf", "0", "-movflags", "+faststart", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(proc.stderr.read().decode("utf-8", errors="ignore")[-400:])


def main():
    files = sorted(RAW_DIR.glob("*.mp4"))
    if not files:
        print(f"Положите видео-переходы 01.mp4..08.mp4 в {RAW_DIR} и запустите скрипт снова.")
        sys.exit(1)

    clips = [read_video_frames(f) for f in files]
    # 1. Seam warp with OpenCV DIS
    for i in range(len(clips) - 1):
        print(f"Stitching seam {i+1} -> {i+2} via OpenCV DIS...")
        clips[i] = stitch_seam_dis(clips[i], clips[i + 1])

    # 2. Speed equalization & encoding + camera tracking
    DESKTOP_DIR.mkdir(parents=True, exist_ok=True)
    MOBILE_DIR.mkdir(parents=True, exist_ok=True)
    track_all = []
    for i, frames in enumerate(clips):
        print(f"Retiming & encoding clip_{i+1:02d}...")
        retimed = retime_uniform_speed(frames, target_count=73)
        encode_mp4(retimed, DESKTOP_DIR / f"clip_{i+1:02d}.mp4", crf=22)
        mob = [cv2.resize(fr, (W_MOB, H_MOB), interpolation=cv2.INTER_AREA) for fr in retimed]
        encode_mp4(mob, MOBILE_DIR / f"clip_{i+1:02d}.mp4", crf=25)
        out_tr = compute_camera_track(retimed)
        in_tr = compute_camera_track(list(reversed(retimed)))
        in_tr.reverse()
        track_all.append({"out": out_tr, "in": in_tr})

    # Posters from first frame of clip 1
    cv2.imwrite(str(MEDIA / "poster-desktop.jpg"), clips[0][0], [int(cv2.IMWRITE_JPEG_QUALITY), 86])
    cv2.imwrite(str(MEDIA / "og-cover.jpg"), clips[0][0], [int(cv2.IMWRITE_JPEG_QUALITY), 86])
    cv2.imwrite(
        str(MEDIA / "poster-mobile.jpg"),
        cv2.resize(clips[0][0], (W_MOB, H_MOB), interpolation=cv2.INTER_AREA),
        [int(cv2.IMWRITE_JPEG_QUALITY), 82],
    )
    (MEDIA / "track.json").write_text(
        json.dumps({"fps": FPS, "framesPerClip": 72, "clips": len(clips), "scenes": len(clips) + 1, "track": track_all}),
        encoding="utf-8",
    )
    print("Готово! Мастер собран, клипы и track.json обновлены.")


if __name__ == "__main__":
    main()

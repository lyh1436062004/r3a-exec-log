"""Synthetic scenes only. Local OCR and closed contours, no answer key or training."""

import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def reader():
    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def label_color(hues):
    # Saturated red/blue paint on neutral background in the supplied scenes.
    if len(hues) < 150:
        return None
    red = float(np.mean((hues <= 10) | (hues >= 170)))
    blue = float(np.mean((hues >= 95) & (hues <= 135)))
    return "红色" if red > 0.80 else "蓝色" if blue > 0.80 else None


def inspect_image(name, *, use_color=True):
    """Read only the four pre-authorized local assets. Return source coordinates."""
    if name not in {f"case-{i}.png" for i in range(1, 5)}:
        raise ValueError("Unregistered media handle")
    path = (ROOT / name).resolve()
    if path.parent != ROOT:
        raise ValueError("Unexpected media path")
    return analyze(path.read_bytes(), use_color)


@lru_cache(maxsize=8)
def analyze(payload, use_color):
    # The image bytes, without a case ID, go to the pixel and OCR operations.
    frame = cv2.imdecode(np.frombuffer(payload, dtype="uint8"), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Unreadable image")
    height, width = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Object geometry uses luminance against this neutral backdrop, never a color label.
    silhouettes = cv2.inRange(gray, 0, 135)
    contours, _ = cv2.findContours(
        silhouettes, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if use_color:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        sat = cv2.inRange(hsv, (0, 115, 75), (179, 255, 255))
    bodies, masks = [], []
    for contour in sorted(contours, key=lambda c: cv2.boundingRect(c)[0]):
        if cv2.contourArea(contour) < 0.05 * height * width:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        envelope = np.zeros_like(silhouettes)
        cv2.drawContours(envelope, [contour], -1, 255, cv2.FILLED)
        # The filled outline contains a plate. Only colored paint contributes hue.
        hues = hsv[:, :, 0][(sat != 0) & (envelope != 0)] if use_color else []
        center = (x + w / 2) / width
        side = "左侧" if center < 0.45 else "右侧" if center > 0.55 else None
        bodies.append(
            {
                "xywh": [x, y, w, h],
                "side": side,
                "color": label_color(hues),
                "pixels": len(hues),
                "region": f"R{len(bodies) + 1}",
            }
        )
        masks.append(envelope)
    results, _ = reader()(frame, use_cls=False)
    plates = []
    for corners, label, score in results or []:
        tag = label.strip().upper()
        if not re.fullmatch(r"[A-Z][0-9]{2}", tag):
            continue
        quad = np.round(corners).astype("int32")
        poly = np.zeros_like(silhouettes)
        cv2.fillPoly(poly, [quad], 255)
        area = cv2.countNonZero(poly)
        if not area:
            continue
        coverage = [
            round(cv2.countNonZero(cv2.bitwise_and(poly, mask)) / area, 6)
            for mask in masks
        ]
        # Most of the OCR box must be on a single body, without a competing owner.
        owners = [i for i, ratio in enumerate(coverage) if ratio >= 0.90]
        owner = None
        if len(owners) == 1 and score >= 0.9:
            win = owners[0]
            runner = max([v for j, v in enumerate(coverage) if j != win] or [0])
            if coverage[win] - runner >= 0.25:
                owner = bodies[win]["region"]
        plates.append(
            {
                "label": tag,
                "confidence": round(float(score), 5),
                "polygon": quad.tolist(),
                "coverage": coverage,
                "owner": owner,
            }
        )
    return {"width": width, "height": height, "bodies": bodies, "plates": plates}

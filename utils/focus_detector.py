import cv2
import numpy as np

ANALYSIS_SIZE = 512
SALIENCY_SIZE = 64
MIN_SALIENCY_CONTRAST = 1.5
CENTER = (0.5, 0.5)

_face_detector = None


def detect_focus_point(image):
    """
    Returns the (x, y) point, normalized to 0..1, that Ken Burns should move toward.
    Faces win over general saliency; falls back to the image center.
    All local and deterministic.
    """
    gray = _to_analysis_gray(image)
    return _face_focus(gray) or _saliency_focus(gray) or CENTER


def _to_analysis_gray(image):
    gray = cv2.cvtColor(np.asarray(image)[..., :3], cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    scale = ANALYSIS_SIZE / max(h, w)
    if scale < 1:
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return gray


def _get_face_detector():
    global _face_detector
    if _face_detector is None:
        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        _face_detector = cv2.CascadeClassifier(path)
    return _face_detector


def _face_focus(gray):
    h, w = gray.shape
    faces = _get_face_detector().detectMultiScale(
        cv2.equalizeHist(gray),
        scaleFactor=1.1,
        minNeighbors=6,
        minSize=(max(24, w // 20), max(24, h // 20)),
    )
    if len(faces) == 0:
        return None

    # area-weighted centroid keeps the largest (closest) faces dominant
    areas = faces[:, 2] * faces[:, 3]
    cx = np.average(faces[:, 0] + faces[:, 2] / 2, weights=areas) / w
    cy = np.average(faces[:, 1] + faces[:, 3] / 2, weights=areas) / h
    return float(cx), float(cy)


def _saliency_focus(gray):
    """Spectral-residual saliency (Hou & Zhang 2007), implemented with numpy only."""
    small = cv2.resize(gray, (SALIENCY_SIZE, SALIENCY_SIZE), interpolation=cv2.INTER_AREA)
    spectrum = np.fft.fft2(small.astype(np.float64))
    log_amplitude = np.log(np.abs(spectrum) + 1e-8)
    residual = log_amplitude - cv2.blur(log_amplitude, (3, 3))
    saliency = np.abs(np.fft.ifft2(np.exp(residual + 1j * np.angle(spectrum)))) ** 2
    saliency = cv2.GaussianBlur(saliency, (0, 0), 3)

    # a flat saliency map means nothing stands out, so stay centered
    if saliency.max() < MIN_SALIENCY_CONTRAST * saliency.mean():
        return None

    weights = np.clip(saliency - saliency.mean(), 0, None)
    if weights.sum() == 0:
        return None

    ys, xs = np.indices(weights.shape)
    cx = (xs * weights).sum() / weights.sum() + 0.5
    cy = (ys * weights).sum() / weights.sum() + 0.5
    return float(cx / SALIENCY_SIZE), float(cy / SALIENCY_SIZE)

"""Pure image / command helpers of the ROS adapter (moved from kcare_robot `skills/_vla_io.py`, same behaviour).

They take a message-like object (``encoding, data, height, width``) and import no ROS; numpy at module level, cv2 only
inside the functions that resize or decode. ``wh=None`` keeps the native size (the one addition to the moved code).
"""
from __future__ import annotations

import numpy as np

_CHANNELS = {'rgb8': 3, 'bgr8': 3, 'rgba8': 4, 'bgra8': 4}    # = profile camera.raw_encodings (tests/test_ros2_adapter_stub)


def ros_image_to_rgb(m, wh) -> np.ndarray:
    """A sensor_msgs/Image (rgb8 / bgr8 / rgba8 / bgra8) as an RGB uint8 array of size ``wh`` = (w, h).
    RGB order matters: the policy was trained on RGB frames (a bgr8 frame sent as is looks like another colour)."""
    if m.encoding not in _CHANNELS:
        raise ValueError(f'image encoding {m.encoding!r} not supported (use one of {sorted(_CHANNELS)})')
    ch = _CHANNELS[m.encoding]
    im = np.frombuffer(bytes(m.data), np.uint8).reshape(m.height, m.width, ch)[:, :, :3]
    if m.encoding.startswith('bgr'):
        im = im[:, :, ::-1]
    return _resized(np.ascontiguousarray(im), wh)


def compressed_to_rgb(data, wh) -> np.ndarray:
    """A sensor_msgs/CompressedImage payload (jpeg / png) as an RGB uint8 array of size ``wh``."""
    import cv2
    bgr = cv2.imdecode(np.frombuffer(bytes(data), np.uint8), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError('compressed image could not be decoded')
    return _resized(np.ascontiguousarray(bgr[:, :, ::-1]), wh)


def _resized(im: np.ndarray, wh) -> np.ndarray:
    if wh is None or tuple(im.shape[1::-1]) == tuple(wh):
        return im
    import cv2
    return cv2.resize(im, tuple(wh), interpolation=cv2.INTER_AREA)


def split_command(cmd, n_arm: int):
    """One command vector (arm joints, then the tool) -> (arm part, tool part) as plain float lists."""
    c = [float(v) for v in cmd]
    return c[:n_arm], c[n_arm:]

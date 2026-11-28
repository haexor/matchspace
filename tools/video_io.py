"""Opening a video for the tools. An unreadable file must stop a tool: OpenCV otherwise returns no frames without an error, and the tool
writes an empty result or cache that later runs take for real."""
import cv2


def open_video(path) -> cv2.VideoCapture:
    """The opened video; OSError if it cannot be read (wrong path, missing codec)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise OSError(f"Video cannot be read: {path}")
    return cap

# Contract: viewer (032)

- `meta.cameraPath` present → the camera select of `TransportBar` offers `broadcast` ("Fernsehkamera" / "Broadcast camera", i18n key `viewer.camera.broadcast`); absent → the option is not offered and the scene behaves as today.
- URL: `?match=SCENE&mode=broadcast` starts in that mode; with an unknown or unavailable mode the viewer falls back to `free` as today.
- In `broadcast` mode the camera takes position, rotation and field of view of the current scene frame from `camera-path.bin` (the whole 16:9 broadcast picture stays visible; on a canvas of another shape the rest shows more of the scene around it; changed from letterboxing while building); orbit controls are off; switching to another mode restores them.
- `ReferenceVideo` plays `original.mp4` (the broadcast clip of the scene) in step with the scene, as today.
- Panorama scenes: no visible change (FR-021).

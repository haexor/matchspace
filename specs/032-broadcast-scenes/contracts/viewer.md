# Contract: viewer (032)

- `meta.cameraPath` present → the camera select of `TransportBar` offers `broadcast` ("Fernsehkamera" / "Broadcast camera", i18n key `viewer.camera.broadcast`); absent → the option is not offered and the scene behaves as today.
- URL: `?match=SCENE&mode=broadcast` starts in that mode; with an unknown or unavailable mode the viewer falls back to `free` as today.
- In `broadcast` mode the camera takes position, rotation and field of view of the current scene frame from `camera-path.bin` (aspect 16:9 letterboxed); orbit controls are off; switching to another mode restores them.
- `ReferenceVideo` plays `original.mp4` (the broadcast clip of the scene) in step with the scene, as today.
- Panorama scenes: no visible change (FR-021).

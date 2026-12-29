# Feature Specification: Running the scene service on a server

**Created**: 2026-12-29 | **Status**: Accepted | **Input**: scenes are rendered on a local computer with a graphics card and shown on the server of vereinsfunk.

## Requirements

- **FR-001**: The scene service of spec 039 is delivered as a container image, rebuilt when it changes on `main`.
- **FR-002**: One command puts a finished scene on the server and adds it to its game; sending it again replaces it.
- **FR-003**: Only the files the service can deliver leave the computer. Footage and reports next to them stay.
- **FR-004**: A game of another team is never changed.

## Out of scope

Uploading in the browser, removing scenes, rendering on the server.

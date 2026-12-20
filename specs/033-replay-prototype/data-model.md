# Replay data model

- **Clip** — scene and motion version, source fingerprints, track identifier, first frame, count, fps, recording camera position and candidate events. The interval is half open. It must fit the source and pose data and avoid filled ball samples.
- **Motion pair** — original and candidate world joints in metres, Z up, indexed by frame and player. Only the subject may change. The same original heel or toe and support frame pairs drive both measurements. Store accepted flight spans, contact displacement, joint violations and floor minima.
- **Surface** — figure and visible mesh identifiers, vertex positions and normals, triangles, UVs, bone indices and weights, material inputs and the transforms per frame. Validate finite arrays, index bounds and scale. Convert viewer coordinates (x,y,z) to pitch (x,−z,y).
- **Render** — clip, variant, camera, sample count, dimensions, elapsed time and output files. The same time index drives camera, ball and all characters. Incomplete frames cannot count as a finished clip.

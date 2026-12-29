# Render showcase

Two rendered works produced by PVSE Studio, with the project files that produced
them. The finished demo videos and posters for both are in
`pvse-studio/public/demos/`.

## Building Studio — L-Plot G+3 Family Duplex

- `building-studio-l-house/plan.json` — the generated construction plan (plot,
  grid, stages, elements, fps, duration, total days).
- `building-studio-l-house/build.mp4` — the stage-by-stage construction video
  rendered from that plan.
- Demo copy with poster and first-person 3D walkthrough stills:
  `pvse-studio/public/demos/building-l-house-build.mp4`,
  `building-l-house-build-poster.png`,
  `building-l-house-walkthrough-entrance.png`,
  `building-l-house-walkthrough-inside.png`.

## 3D Studio — Ravi the Builder

- `studio3d-ravi-the-builder/project.json` — the project record.
- `studio3d-ravi-the-builder/characters/ravi-the-builder.json` — the assembled
  character (parts and rig).
- `studio3d-ravi-the-builder/animations/` — the 8 animation presets
  (`idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`).
- `studio3d-ravi-the-builder/exports/ravi-the-builder.gltf` (+ `.bin`) — the
  exported glTF model.
- `studio3d-ravi-the-builder/renders/<render-id>/` — each rendered clip
  (`render.json` settings and `video.mp4`; per-frame PNGs are not included).
- Demo copy with poster:
  `pvse-studio/public/demos/studio3d-character-showcase.mp4`,
  `studio3d-character-showcase-poster.png`.

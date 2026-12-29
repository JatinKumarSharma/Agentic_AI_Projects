"""Remotion TSX composition code generator.

Generates TypeScript/React source code from compiled VSDL props.
This code runs inside the Remotion renderer container.
"""

from typing import Any, Dict

import json


class RemotionTSXCompiler:
    """Generates Remotion composition TypeScript from VSDL props."""

    def generate_composition(self, props: Dict[str, Any]) -> str:
        """Generate a complete Remotion composition file."""
        scene_id = props.get("scene_id", "scene")
        duration_frames = props.get("duration_frames", 0)
        frame_rate = props.get("frame_rate", 30)
        canvas = props.get("canvas", {})
        shots = props.get("shots", [])

        width = canvas.get("width", 1920)
        height = canvas.get("height", 1080)
        bg_color = canvas.get("background_color", "#000000")

        lines = [
            'import { Composition, Sequence, useVideoConfig } from "remotion";',
            'import React from "react";',
            "",
            f'export const {scene_id.replace("-", "_")}Composition = (props: any) => {{',
            f'  const {{ scene, assets, profile }} = props;',
            f'  const {{ durationInFrames, fps }} = useVideoConfig();',
            "",
            f'  return (',
            f'    <Composition',
            f'      id="{scene_id}"',
            f'      width={{{width}}}',
            f'      height={{{height}}}',
            f'      durationInFrames={{{duration_frames}}}',
            f'      fps={{{frame_rate}}}',
            f'    >',
        ]

        for shot in shots:
            lines.append(f'      <Sequence>')
            lines.append(f'        {{/* Shot {shot.get("shot_id", "unknown")} */}}')
            for layer in shot.get("layers", []):
                lines.append(
                    f'        <Layer'
                    f' key="{layer.get("layer_id", "layer")}"'
                    f' src="{layer.get("asset_path", "")}"'
                    f' opacity={{{layer.get("opacity", 1.0)}}}'
                    f' />'
                )
            lines.append(f'      </Sequence>')

        lines.extend([
            f'    </Composition>',
            f'  );',
            f'}};',
            "",
            f'export const {scene_id.replace("-", "_")}Props = {{',
            f'  scene: {{',
            f'    duration_frames: {duration_frames},',
            f'    frame_rate: {frame_rate},',
            f'    canvas: {{ width: {width}, height: {height}, background_color: "{bg_color}" }}',
            f'  }},',
            f'  shots: {json.dumps(shots, indent=2)},',
            f'}};',
        ])

        return "\n".join(lines)

    def generate_props_json(self, props: Dict[str, Any]) -> str:
        """Generate the props JSON file for Remotion CLI."""
        return json.dumps(props, indent=2)


__all__ = ["RemotionTSXCompiler"]
"""Script Analyzer with Visual Mapping.

Decomposes a script into structured visual elements with explicit traceability
from script elements to visual representations. Every visual decision is
grounded in the source text.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum

from pvse.domain.animation_state_machine import (
    AnimationStateMachine,
    AnimationState,
    AnimationProperty,
    Keyframe,
    AnimationTrack,
    create_idle_tracks,
    create_speak_tracks,
    create_enter_tracks,
    create_exit_tracks,
    create_gesture_tracks,
)
from pvse.domain.audio_narration import (
    TTSService,
    CharacterVoice,
    AudioCue,
    create_tts_service,
)


class ScriptElementType(Enum):
    """Types of script elements."""
    DIALOGUE = "dialogue"
    ACTION = "action"
    SCENE_HEADING = "scene_heading"
    CHARACTER = "character"
    TRANSITION = "transition"
    PARENTHETICAL = "parenthetical"
    DESCRIPTION = "description"


class VisualElementType(Enum):
    """Types of visual elements."""
    CHARACTER = "character"
    ENVIRONMENT = "environment"
    PROP = "prop"
    CAMERA = "camera"
    LIGHTING = "lighting"
    EFFECT = "effect"
    TRANSITION = "transition"
    TEXT = "text"


@dataclass
class ScriptElement:
    """A parsed element from the script."""
    element_id: str = field(default_factory=lambda: str(uuid4()))
    type: ScriptElementType = ScriptElementType.DESCRIPTION
    text: str = ""
    character_name: Optional[str] = None  # For dialogue
    scene_number: Optional[int] = None
    line_number: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VisualMapping:
    """Maps a script element to visual elements with traceability."""
    mapping_id: str = field(default_factory=lambda: str(uuid4()))
    script_element_id: str = ""
    visual_elements: List["VisualElement"] = field(default_factory=list)
    confidence: float = 1.0  # 0-1 confidence in mapping
    rationale: str = ""  # Why this mapping was made
    requires_approval: bool = False


@dataclass
class VisualElement:
    """A visual element derived from script analysis."""
    element_id: str = field(default_factory=lambda: str(uuid4()))
    type: VisualElementType = VisualElementType.CHARACTER
    name: str = ""  # e.g., "arjuna", "kurukshetra_battlefield"
    description: str = ""
    asset_ref: Optional[str] = None  # References asset in registry
    visual_bible_ref: Optional[str] = None  # References Visual Bible entry
    properties: Dict[str, Any] = field(default_factory=dict)
    source_script_elements: List[str] = field(default_factory=list)  # Script element IDs
    required_in_shots: List[str] = field(default_factory=list)  # Shot IDs where needed


@dataclass
class SceneVisualPlan:
    """Complete visual plan for a scene derived from script."""
    scene_id: str = field(default_factory=lambda: str(uuid4()))
    scene_number: int = 0
    script_elements: List[ScriptElement] = field(default_factory=list)
    visual_mappings: List[VisualMapping] = field(default_factory=list)
    visual_elements: List[VisualElement] = field(default_factory=list)
    shot_breakdown: List["ShotPlan"] = field(default_factory=list)
    approval_status: str = "pending"  # pending, approved, changes_requested


@dataclass
class ShotPlan:
    """Plan for a single shot."""
    shot_id: str = field(default_factory=lambda: str(uuid4()))
    shot_number: int = 0
    description: str = ""
    camera: Dict[str, Any] = field(default_factory=dict)
    layers: List[Dict[str, Any]] = field(default_factory=list)
    duration_frames: int = 0
    source_script_elements: List[str] = field(default_factory=list)
    # Animation tracks for this shot (layer_id -> list of AnimationTrack)
    animations: Dict[str, List[AnimationTrack]] = field(default_factory=dict)
    # Audio cues for this shot
    audio_cues: List[AudioCue] = field(default_factory=list)


class ScriptAnalyzer:
    """Analyzes scripts and creates traceable visual plans."""
    
    def __init__(self, visual_bible: Optional[Any] = None, asset_registry: Optional[Any] = None, tts_service: Optional[TTSService] = None) -> None:
        self.visual_bible = visual_bible
        self.asset_registry = asset_registry
        self.tts_service = tts_service or create_tts_service()
        self._character_db: Dict[str, Dict[str, Any]] = {}
        self._environment_db: Dict[str, Dict[str, Any]] = {}
        self._prop_db: Dict[str, Dict[str, Any]] = {}
    
    def analyze_script(self, script_text: str) -> List[ScriptElement]:
        """Parse script into structured elements."""
        elements = []
        lines = script_text.strip().split("\n")
        
        current_scene = 0
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue
            
            # Scene headings open a new scene, so increment before assigning
            if line.startswith(("INT.", "EXT.", "INT/EXT.", "I/E.")):
                current_scene += 1
            
            element = self._parse_line(line, line_num, current_scene)
            if element:
                elements.append(element)
        
        return elements
    
    def _parse_line(self, line: str, line_num: int, scene_num: int) -> Optional[ScriptElement]:
        """Parse a single script line."""
        # Scene heading: INT./EXT. LOCATION - TIME
        if line.startswith(("INT.", "EXT.", "INT/EXT.", "I/E.")):
            return ScriptElement(
                type=ScriptElementType.SCENE_HEADING,
                text=line,
                scene_number=scene_num,
                line_number=line_num,
            )
        
        # Character name (uppercase, alone on line)
        if line.isupper() and len(line) < 50 and not line.startswith(("CUT", "FADE", "DISSOLVE")):
            return ScriptElement(
                type=ScriptElementType.CHARACTER,
                text=line,
                character_name=line,
                scene_number=scene_num,
                line_number=line_num,
            )
        
        # Dialogue (follows character name)
        # Parenthetical: (whispering), (beat), etc.
        if line.startswith("(") and line.endswith(")"):
            return ScriptElement(
                type=ScriptElementType.PARENTHETICAL,
                text=line,
                scene_number=scene_num,
                line_number=line_num,
            )
        
        # Transition
        if line.startswith(("CUT TO:", "FADE TO:", "DISSOLVE TO:", "SMASH CUT:")):
            return ScriptElement(
                type=ScriptElementType.TRANSITION,
                text=line,
                scene_number=scene_num,
                line_number=line_num,
            )
        
        # Action/Description
        return ScriptElement(
            type=ScriptElementType.ACTION,
            text=line,
            scene_number=scene_num,
            line_number=line_num,
        )
    
    def create_visual_plan(self, script_elements: List[ScriptElement], 
                           scene_number: int) -> SceneVisualPlan:
        """Create a complete visual plan for a scene from script elements."""
        scene_elements = [e for e in script_elements if e.scene_number == scene_number]
        
        plan = SceneVisualPlan(
            scene_id=str(uuid4()),
            scene_number=scene_number,
            script_elements=scene_elements,
        )
        
        # Analyze each script element for visual requirements
        for element in scene_elements:
            mappings = self._map_script_to_visual(element)
            plan.visual_mappings.extend(mappings)
        
        # Consolidate into unique visual elements
        plan.visual_elements = self._consolidate_visual_elements(plan.visual_mappings)
        
        # Generate shot breakdown
        plan.shot_breakdown = self._generate_shot_breakdown(plan)
        
        return plan
    
    def _map_script_to_visual(self, element: ScriptElement) -> List[VisualMapping]:
        """Map a script element to visual elements."""
        mappings = []
        
        if element.type == ScriptElementType.CHARACTER:
            # Character introduction -> character asset
            char_name = (element.character_name or "").lower()
            mappings.append(VisualMapping(
                script_element_id=element.element_id,
                visual_elements=[VisualElement(
                    type=VisualElementType.CHARACTER,
                    name=char_name,
                    description=f"Character: {element.character_name}",
                    visual_bible_ref=f"character:{char_name}",
                    source_script_elements=[element.element_id],
                )],
                rationale=f"Character '{element.character_name}' introduced in script",
                confidence=0.95,
                requires_approval=True,
            ))
        
        elif element.type == ScriptElementType.ACTION:
            # Action description -> environment, props, characters
            mappings.extend(self._extract_visual_from_action(element))
        
        elif element.type == ScriptElementType.SCENE_HEADING:
            # Scene heading -> environment, lighting, camera setup
            mappings.append(VisualMapping(
                script_element_id=element.element_id,
                visual_elements=[
                    VisualElement(
                        type=VisualElementType.ENVIRONMENT,
                        name=self._extract_location(element.text),
                        description=f"Scene location: {element.text}",
                        visual_bible_ref=f"environment:{self._extract_location(element.text).lower()}",
                        source_script_elements=[element.element_id],
                    ),
                    VisualElement(
                        type=VisualElementType.LIGHTING,
                        name="scene_lighting",
                        description=f"Lighting for: {element.text}",
                        source_script_elements=[element.element_id],
                    ),
                    VisualElement(
                        type=VisualElementType.CAMERA,
                        name="establishing_shot",
                        description="Establishing camera setup for scene",
                        source_script_elements=[element.element_id],
                    ),
                ],
                rationale=f"Scene heading establishes location and mood",
                confidence=0.9,
                requires_approval=True,
            ))
        
        elif element.type == ScriptElementType.DIALOGUE:
            # Dialogue -> character animation, lip sync, camera
            if element.character_name:
                char_name = (element.character_name or "").lower()
                mappings.append(VisualMapping(
                    script_element_id=element.element_id,
                    visual_elements=[
                        VisualElement(
                            type=VisualElementType.CHARACTER,
                            name=char_name,
                            description=f"Speaking: {element.text}",
                            properties={"animation": "speaking", "lip_sync": True},
                            source_script_elements=[element.element_id],
                        ),
                        VisualElement(
                            type=VisualElementType.CAMERA,
                            name="dialogue_coverage",
                            description=f"Coverage for {element.character_name}'s dialogue",
                            properties={"shot_type": "medium_closeup"},
                            source_script_elements=[element.element_id],
                        ),
                    ],
                    rationale=f"Dialogue requires character animation and coverage",
                    confidence=0.85,
                ))
        
        elif element.type == ScriptElementType.TRANSITION:
            mappings.append(VisualMapping(
                script_element_id=element.element_id,
                visual_elements=[VisualElement(
                    type=VisualElementType.TRANSITION,
                    name=element.text.lower().replace(" ", "_").replace(":", ""),
                    description=f"Transition: {element.text}",
                    source_script_elements=[element.element_id],
                )],
                rationale=f"Script transition requires visual transition",
                confidence=0.95,
            ))
        
        return mappings
    
    def _extract_visual_from_action(self, element: ScriptElement) -> List[VisualMapping]:
        """Extract visual elements from action description."""
        mappings = []
        text = element.text.lower()
        
        # Simple keyword extraction (Phase 1: keyword-based)
        # Phase 2+: NLP-based extraction
        
        # Character mentions
        for char_name in self._character_db.keys():
            if char_name.lower() in text:
                mappings.append(VisualMapping(
                    script_element_id=element.element_id,
                    visual_elements=[VisualElement(
                        type=VisualElementType.CHARACTER,
                        name=char_name,
                        description=f"Character action: {element.text[:100]}",
                        source_script_elements=[element.element_id],
                    )],
                    rationale=f"Character '{char_name}' mentioned in action",
                    confidence=0.7,
                ))
        
        # Environment mentions
        for env_name in self._environment_db.keys():
            if env_name.lower() in text:
                mappings.append(VisualMapping(
                    script_element_id=element.element_id,
                    visual_elements=[VisualElement(
                        type=VisualElementType.ENVIRONMENT,
                        name=env_name,
                        description=f"Environment: {element.text[:100]}",
                        source_script_elements=[element.element_id],
                    )],
                    rationale=f"Environment '{env_name}' mentioned in action",
                    confidence=0.7,
                ))
        
        # Prop mentions
        for prop_name in self._prop_db.keys():
            if prop_name.lower() in text:
                mappings.append(VisualMapping(
                    script_element_id=element.element_id,
                    visual_elements=[VisualElement(
                        type=VisualElementType.PROP,
                        name=prop_name,
                        description=f"Prop: {element.text[:100]}",
                        source_script_elements=[element.element_id],
                    )],
                    rationale=f"Prop '{prop_name}' mentioned in action",
                    confidence=0.7,
                ))
        
        return mappings
    
    def _extract_location(self, scene_heading: str) -> str:
        """Extract location from scene heading."""
        # INT. LOCATION - TIME
        parts = scene_heading.split(".")
        if len(parts) > 1:
            location_part = parts[1].split("-")[0].strip()
            return location_part.replace(" ", "_").lower()
        return "unknown_location"
    
    def _consolidate_visual_elements(self, mappings: List[VisualMapping]) -> List[VisualElement]:
        """Merge duplicate visual elements from multiple mappings."""
        consolidated: Dict[str, VisualElement] = {}
        
        for mapping in mappings:
            for element in mapping.visual_elements:
                key = f"{element.type.value}:{element.name}"
                if key in consolidated:
                    # Merge source references
                    existing = consolidated[key]
                    existing.source_script_elements.extend(mapping.script_element_id)
                    existing.source_script_elements = list(set(existing.source_script_elements))
                    # Merge properties
                    for k, v in element.properties.items():
                        if k not in existing.properties:
                            existing.properties[k] = v
                else:
                    consolidated[key] = element
        
        return list(consolidated.values())
    
    def _generate_shot_breakdown(self, plan: SceneVisualPlan) -> List[ShotPlan]:
        """Generate shot breakdown from visual plan with animation tracks."""
        shots = []

        # Group visual elements by type for shot planning
        characters = [e for e in plan.visual_elements if e.type == VisualElementType.CHARACTER]
        environments = [e for e in plan.visual_elements if e.type == VisualElementType.ENVIRONMENT]
        props = [e for e in plan.visual_elements if e.type == VisualElementType.PROP]

        # Build animation state machines for characters
        char_machines: Dict[str, AnimationStateMachine] = {}
        for char in characters:
            machine = AnimationStateMachine(char.name)
            machine.add_state(AnimationState.IDLE, create_idle_tracks(char.name))
            machine.add_state(AnimationState.SPEAK, create_speak_tracks(char.name))
            machine.add_state(AnimationState.ENTER, create_enter_tracks(char.name, from_side="left"))
            machine.add_state(AnimationState.EXIT, create_exit_tracks(char.name, to_side="right"))
            machine.add_state(AnimationState.GESTURE, create_gesture_tracks(char.name))
            machine.set_transition(AnimationState.ENTER, AnimationState.IDLE, 8)
            machine.set_transition(AnimationState.IDLE, AnimationState.SPEAK, 6)
            machine.set_transition(AnimationState.SPEAK, AnimationState.IDLE, 8)
            machine.set_transition(AnimationState.IDLE, AnimationState.GESTURE, 6)
            machine.set_transition(AnimationState.GESTURE, AnimationState.IDLE, 6)
            machine.set_transition(AnimationState.IDLE, AnimationState.EXIT, 6)
            char_machines[char.name] = machine

        # Establishing shot - environment enters, characters enter
        if environments:
            env = environments[0]
            env_layer_id = f"env_{env.name}"
            establishing_duration = 90

            # Character enter tracks
            char_tracks = {}
            for i, char in enumerate(characters):
                machine = char_machines[char.name]
                layer_id = f"char_{char.name}"
                tracks = machine.get_tracks_for_sequence(
                    [AnimationState.ENTER, AnimationState.IDLE],
                    start_frame=0
                )
                char_tracks[layer_id] = tracks

            shots.append(ShotPlan(
                shot_number=1,
                description=f"Establishing shot: {env.name}",
                camera={"type": "establishing", "movement": {"type": "slow_push_in"}},
                layers=[
                    {"layer_id": env_layer_id, "asset_ref": env.visual_bible_ref, "z_index": 0},
                    *[{"layer_id": f"char_{c.name}", "asset_ref": f"character:{c.name}", "z_index": 5} for c in characters],
                ],
                duration_frames=establishing_duration,
                source_script_elements=[e.element_id for e in plan.script_elements if e.type == ScriptElementType.SCENE_HEADING],
                animations=char_tracks,
            ))

        # Character shots for dialogue
        shot_num = 2
        for char in characters:
            machine = char_machines[char.name]
            layer_id = f"char_{char.name}"
            dialogue_duration = 120

            tracks = machine.get_tracks_for_sequence(
                [AnimationState.IDLE, AnimationState.SPEAK, AnimationState.IDLE],
                start_frame=0
            )

            # Generate audio cues for this character's dialogue
            audio_cues = []
            dialogue_elements = [e for e in plan.script_elements if e.type == ScriptElementType.DIALOGUE and e.character_name and e.character_name.lower() == char.name]
            for dlg in dialogue_elements:
                # Generate TTS audio for this dialogue
                try:
                    # Use asyncio to run the async TTS synthesis
                    import asyncio
                    tts_result = asyncio.run(self.tts_service.synthesize(
                        text=dlg.text,
                        character_name=char.name,
                    ))
                    # Create audio cue
                    cue = AudioCue(
                        asset_id=tts_result.audio_path,
                        start_frame=0,  # Will be adjusted per shot
                        duration_frames=int((tts_result.duration_ms / 1000.0) * 30),  # 30 fps default
                        volume=1.0,
                    )
                    audio_cues.append(cue)
                except Exception as e:
                    # TTS failed, continue without audio
                    print(f"TTS generation failed for {char.name}: {e}")

            shots.append(ShotPlan(
                shot_number=shot_num,
                description=f"{char.name} dialogue coverage",
                camera={"type": "medium_closeup", "movement": {"type": "static"}},
                layers=[{"layer_id": layer_id, "asset_ref": f"character:{char.name}", "z_index": 5}],
                duration_frames=dialogue_duration,
                source_script_elements=[e.element_id for e in plan.script_elements if e.type == ScriptElementType.DIALOGUE and e.character_name and e.character_name.lower() == char.name],
                animations={layer_id: tracks},
                audio_cues=audio_cues,
            ))
            shot_num += 1

        # Action shots
        action_elements = [e for e in plan.script_elements if e.type == ScriptElementType.ACTION]
        for action in action_elements:
            action_machine = char_machines[characters[0].name] if characters else None
            layer_id = f"char_{characters[0].name}" if characters else "action_layer"
            action_duration = 180

            if action_machine:
                tracks = action_machine.get_tracks_for_sequence(
                    [AnimationState.IDLE, AnimationState.GESTURE, AnimationState.IDLE],
                    start_frame=0
                )
            else:
                tracks = []

            shots.append(ShotPlan(
                shot_number=shot_num,
                description=f"Action: {action.text[:50]}...",
                camera={"type": "action", "movement": {"type": "follow"}},
                layers=[{"layer_id": layer_id, "asset_ref": f"character:{characters[0].name}", "z_index": 5}] if characters else [],
                duration_frames=action_duration,
                source_script_elements=[action.element_id],
                animations={layer_id: tracks} if tracks else {},
            ))
            shot_num += 1

        return shots


__all__ = [
    "ScriptElementType",
    "VisualElementType",
    "ScriptElement",
    "VisualMapping",
    "VisualElement",
    "SceneVisualPlan",
    "ShotPlan",
    "ScriptAnalyzer",
]
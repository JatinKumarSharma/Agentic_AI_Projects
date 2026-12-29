"""Asset Studio - Character/Prop/Environment creation with version control.

This is the asset creation and management system. Every visual asset
(character, environment, prop) is created here with full version control,
approval workflow integration, and consistency guarantees.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum

from pvse.domain.visual_bible import VisualBible
from pvse.domain.approval_workflow import ApprovalPriority, ApprovalStatus, ApprovalType, ApprovalWorkflow


class AssetType(Enum):
    """Types of visual assets."""
    CHARACTER = "character"
    ENVIRONMENT = "environment"
    PROP = "prop"
    EFFECT = "effect"


class AssetStatus(Enum):
    """Asset lifecycle status."""
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class RigType(Enum):
    """Character rig types."""
    NONE = "none"
    SIMPLE = "simple"      # Basic translation/rotation
    RIGGED = "rigged"      # Skeletal rig with bones
    MORPH = "morph"        # Morph target / blend shape


@dataclass
class AssetGeometry:
    """Geometry specifications for an asset."""
    format: str = "svg"  # svg, png, glb, fbx
    dimensions: Dict[str, float] = field(default_factory=dict)  # width, height, depth
    bounds: Dict[str, float] = field(default_factory=dict)      # min_x, max_x, etc.
    pivot: Dict[str, float] = field(default_factory=dict)       # pivot point
    uv_layout: Optional[str] = None  # UV map reference


@dataclass
class CharacterRig:
    """Character rig specification."""
    rig_type: RigType = RigType.NONE
    bone_hierarchy: List[Dict[str, Any]] = field(default_factory=list)
    morph_targets: List[str] = field(default_factory=list)
    controls: List[Dict[str, Any]] = field(default_factory=list)
    skin_weights: Optional[str] = None  # Reference to skin weight file


@dataclass
class PoseLibrary:
    """Library of character poses."""
    poses: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # e.g., {"standing": {"bones": {...}, "morphs": {...}}}


@dataclass
class ExpressionLibrary:
    """Library of facial expressions."""
    expressions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # e.g., {"happy": {"morphs": {"smile": 1.0}, "bones": {...}}}


@dataclass
class AssetVariant:
    """A variant of an asset (e.g., different outfit, damaged version)."""
    variant_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    base_asset_id: str = ""
    base_version: str = ""
    differences: Dict[str, Any] = field(default_factory=dict)
    asset_refs: Dict[str, str] = field(default_factory=dict)  # Override specific assets
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class Asset:
    """A visual asset with full version control and metadata."""
    
    # Identity
    asset_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    type: AssetType = AssetType.CHARACTER
    name: str = ""
    display_name: str = ""
    description: str = ""
    
    # Versioning
    current_version: str = "v1.0.0"
    status: AssetStatus = AssetStatus.DRAFT
    
    # Visual specification
    visual_spec: Dict[str, Any] = field(default_factory=dict)
    # For characters: {"rig": {...}, "poses": {...}, "expressions": {...}}
    # For environments: {"layers": [...], "lighting": {...}}
    # For props: {"geometry": {...}, "materials": {...}}
    
    # Geometry & Rigging
    geometry: AssetGeometry = field(default_factory=AssetGeometry)
    rig: Optional[CharacterRig] = None
    poses: PoseLibrary = field(default_factory=PoseLibrary)
    expressions: ExpressionLibrary = field(default_factory=ExpressionLibrary)
    
    # Variants
    variants: Dict[str, AssetVariant] = field(default_factory=dict)
    
    # Visual Bible integration
    visual_bible_ref: Optional[str] = None  # References Visual Bible entry
    style_profile_id: Optional[str] = None
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Approval
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_notes: str = ""
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "project_id": self.project_id,
            "type": self.type.value,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "current_version": self.current_version,
            "status": self.status.value,
            "visual_spec": self.visual_spec,
            "geometry": self.geometry.__dict__,
            "rig": self.rig.__dict__ if self.rig else None,
            "poses": self.poses.__dict__,
            "expressions": self.expressions.__dict__,
            "variants": {k: v.__dict__ for k, v in self.variants.items()},
            "visual_bible_ref": self.visual_bible_ref,
            "style_profile_id": self.style_profile_id,
            "tags": self.tags,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "approval_notes": self.approval_notes,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Asset":
        asset = cls(
            asset_id=data.get("asset_id", str(uuid4())),
            project_id=data.get("project_id", ""),
            type=AssetType(data.get("type", "character")),
            name=data.get("name", ""),
            display_name=data.get("display_name", ""),
            description=data.get("description", ""),
            current_version=data.get("current_version", "v1.0.0"),
            status=AssetStatus(data.get("status", "draft")),
            visual_spec=data.get("visual_spec", {}),
            tags=data.get("tags", []),
            created_by=data.get("created_by", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            approved_by=data.get("approved_by"),
            approved_at=data.get("approved_at"),
            approval_notes=data.get("approval_notes", ""),
        )
        asset.geometry = AssetGeometry(**data.get("geometry", {}))
        if data.get("rig"):
            asset.rig = CharacterRig(**data["rig"])
        if data.get("poses"):
            asset.poses = PoseLibrary(**data["poses"])
        if data.get("expressions"):
            asset.expressions = ExpressionLibrary(**data["expressions"])
        asset.variants = {k: AssetVariant(**v) for k, v in data.get("variants", {}).items()}
        asset.visual_bible_ref = data.get("visual_bible_ref")
        asset.style_profile_id = data.get("style_profile_id")
        asset.approval_notes = data.get("approval_notes", "")
        return asset


class AssetStudio:
    """Asset creation and management studio."""
    
    def __init__(self, project_id: str, visual_bible: VisualBible, 
                 approval_workflow: Optional["ApprovalWorkflow"] = None,
                 asset_registry: Optional[Any] = None) -> None:
        self.project_id = project_id
        self.visual_bible = visual_bible
        self.approval_workflow = approval_workflow
        self.asset_registry = asset_registry
        self._assets: Dict[str, Asset] = {}
        self._character_db: Dict[str, Asset] = {}
        self._environment_db: Dict[str, Asset] = {}
        self._prop_db: Dict[str, Asset] = {}
    
    def create_character(self, 
                         name: str,
                         display_name: str,
                         description: str,
                         created_by: str,
                         visual_spec: Dict[str, Any],
                         rig_spec: Optional[Dict[str, Any]] = None) -> Asset:
        """Create a new character asset."""
        asset = Asset(
            project_id=self.project_id,
            type=AssetType.CHARACTER,
            name=name.lower().replace(" ", "_"),
            display_name=display_name,
            description=description,
            visual_spec=visual_spec,
            created_by=created_by,
            status=AssetStatus.DRAFT,
        )
        
        if rig_spec:
            # Convert rig_type string to enum if needed
            rig_data = rig_spec.copy()
            if "rig_type" in rig_data and isinstance(rig_data["rig_type"], str):
                rig_data["rig_type"] = RigType(rig_data["rig_type"])
            asset.rig = CharacterRig(**rig_data)
        
        # Register in studio
        self._assets[asset.asset_id] = asset
        self._character_db[asset.name] = asset
        
        # Link to Visual Bible
        self.visual_bible.character_assets[asset.name] = f"{asset.asset_id}:v1.0.0"
        asset.visual_bible_ref = f"character:{asset.name}"
        
        # Request approval
        if self.approval_workflow:
            self.approval_workflow.create_request(
                approval_type=ApprovalType.CHARACTER_DESIGN,
                object_type="character_design",
                object_id=asset.asset_id,
                object_version="v1.0.0",
                title=f"Character Design: {display_name}",
                description=f"New character design for {display_name}",
                payload=asset.to_dict(),
                requested_by=created_by,
                changed_fields=["visual_spec", "rig"],
                priority=ApprovalPriority.HIGH if visual_spec.get("is_main_character") else ApprovalPriority.NORMAL,
            )
        
        return asset
    
    def create_environment(self,
                           name: str,
                           display_name: str,
                           description: str,
                           created_by: str,
                           layers: List[Dict[str, Any]],
                           lighting: Dict[str, Any]) -> Asset:
        """Create a new environment asset."""
        asset = Asset(
            project_id=self.project_id,
            type=AssetType.ENVIRONMENT,
            name=name.lower().replace(" ", "_"),
            display_name=display_name,
            description=description,
            visual_spec={
                "layers": layers,
                "lighting": lighting,
            },
            created_by=created_by,
            status=AssetStatus.DRAFT,
        )
        
        self._assets[asset.asset_id] = asset
        self._environment_db[asset.name] = asset
        
        self.visual_bible.environment_assets[asset.name] = f"{asset.asset_id}:v1.0.0"
        asset.visual_bible_ref = f"environment:{asset.name}"
        
        if self.approval_workflow:
            self.approval_workflow.create_request(
                approval_type=ApprovalType.ENVIRONMENT_DESIGN,
                object_type="environment_design",
                object_id=asset.asset_id,
                object_version="v1.0.0",
                title=f"Environment Design: {display_name}",
                description=f"New environment design for {display_name}",
                payload=asset.to_dict(),
                requested_by=created_by,
                changed_fields=["layers", "lighting"],
                priority=ApprovalPriority.NORMAL,
            )
        
        return asset
    
    def create_prop(self,
                    name: str,
                    display_name: str,
                    description: str,
                    created_by: str,
                    geometry: Dict[str, Any],
                    materials: List[Dict[str, Any]]) -> Asset:
        """Create a new prop asset."""
        asset = Asset(
            project_id=self.project_id,
            type=AssetType.PROP,
            name=name.lower().replace(" ", "_"),
            display_name=display_name,
            description=description,
            visual_spec={
                "geometry": geometry,
                "materials": materials,
            },
            created_by=created_by,
            status=AssetStatus.DRAFT,
        )
        
        self._assets[asset.asset_id] = asset
        self._prop_db[asset.name] = asset
        
        self.visual_bible.prop_assets[asset.name] = f"{asset.asset_id}:v1.0.0"
        asset.visual_bible_ref = f"prop:{asset.name}"
        
        return asset
    
    def create_variant(self,
                       base_asset_id: str,
                       variant_name: str,
                       description: str,
                       differences: Dict[str, Any],
                       asset_refs: Optional[Dict[str, str]] = None) -> AssetVariant:
        """Create a variant of an existing asset."""
        base_asset = self._assets.get(base_asset_id)
        if not base_asset:
            raise ValueError(f"Base asset {base_asset_id} not found")
        
        variant = AssetVariant(
            name=variant_name,
            description=description,
            base_asset_id=base_asset_id,
            base_version=base_asset.current_version,
            differences=differences,
            asset_refs=asset_refs or {},
        )
        
        base_asset.variants[variant.variant_id] = variant
        return variant
    
    def submit_for_approval(self, asset_id: str, submitted_by: str) -> bool:
        """Submit asset for approval."""
        asset = self._assets.get(asset_id)
        if not asset:
            return False
        
        asset.status = AssetStatus.IN_REVIEW
        
        if self.approval_workflow:
            self.approval_workflow.create_request(
                approval_type=ApprovalType.ASSET_VERSION,
                object_type="asset_version",
                object_id=asset_id,
                object_version=asset.current_version,
                title=f"Asset Review: {asset.display_name} {asset.current_version}",
                description=f"Asset version {asset.current_version} submitted for approval",
                payload=asset.to_dict(),
                requested_by=submitted_by,
                changed_fields=["status"],
                priority=ApprovalPriority.NORMAL,
            )
        
        return True
    
    def approve_asset(self, asset_id: str, approved_by: str, notes: str = "") -> bool:
        """Approve an asset."""
        asset = self._assets.get(asset_id)
        if not asset:
            return False
        
        asset.status = AssetStatus.APPROVED
        asset.approved_by = approved_by
        asset.approved_at = datetime.now().isoformat()
        asset.approval_notes = notes
        
        # Update Visual Bible references
        if asset.type == AssetType.CHARACTER:
            self.visual_bible.character_assets[asset.name] = f"{asset.asset_id}:{asset.current_version}"
        elif asset.type == AssetType.ENVIRONMENT:
            self.visual_bible.environment_assets[asset.name] = f"{asset.asset_id}:{asset.current_version}"
        elif asset.type == AssetType.PROP:
            self.visual_bible.prop_assets[asset.name] = f"{asset.asset_id}:{asset.current_version}"
        
        return True
    
    def create_new_version(self,
                           asset_id: str,
                           version: str,
                           changes: Dict[str, Any],
                           created_by: str) -> Asset:
        """Create a new version of an asset (immutable versioning)."""
        base_asset = self._assets.get(asset_id)
        if not base_asset:
            raise ValueError(f"Asset {asset_id} not found")
        
        # Create new asset as new version
        new_asset = Asset(
            project_id=self.project_id,
            type=base_asset.type,
            name=base_asset.name,
            display_name=base_asset.display_name,
            description=base_asset.description,
            visual_spec={**base_asset.visual_spec, **changes.get("visual_spec", {})},
            created_by=created_by,
            status=AssetStatus.DRAFT,
            current_version=version,
        )
        
        # Copy geometry and rig
        new_asset.geometry = base_asset.geometry
        new_asset.rig = base_asset.rig
        new_asset.poses = base_asset.poses
        new_asset.expressions = base_asset.expressions
        new_asset.variants = base_asset.variants.copy()
        new_asset.visual_bible_ref = base_asset.visual_bible_ref
        new_asset.style_profile_id = base_asset.style_profile_id
        
        # Apply changes
        if "geometry" in changes:
            new_asset.geometry = AssetGeometry(**changes["geometry"])
        if "rig" in changes:
            new_asset.rig = CharacterRig(**changes["rig"])
        if "poses" in changes:
            new_asset.poses = PoseLibrary(**changes["poses"])
        if "expressions" in changes:
            new_asset.expressions = ExpressionLibrary(**changes["expressions"])
        
        # Register
        self._assets[new_asset.asset_id] = new_asset
        
        # Update type-specific registry
        if new_asset.type == AssetType.CHARACTER:
            self._character_db[new_asset.name] = new_asset
        elif new_asset.type == AssetType.ENVIRONMENT:
            self._environment_db[new_asset.name] = new_asset
        elif new_asset.type == AssetType.PROP:
            self._prop_db[new_asset.name] = new_asset
        
        # Request approval for new version
        if self.approval_workflow:
            self.approval_workflow.create_request(
                approval_type=ApprovalType.ASSET_VERSION,
                object_type="asset_version",
                object_id=new_asset.asset_id,
                object_version=version,
                title=f"Asset Version: {new_asset.display_name} {version}",
                description=f"New version {version} of {new_asset.display_name}",
                payload=new_asset.to_dict(),
                requested_by=created_by,
                changed_fields=list(changes.keys()),
                priority=ApprovalPriority.NORMAL,
            )
        
        return new_asset
    
    def get_asset(self, asset_id: str) -> Optional[Asset]:
        return self._assets.get(asset_id)
    
    def get_character(self, name: str) -> Optional[Asset]:
        return self._character_db.get(name.lower().replace(" ", "_"))
    
    def get_environment(self, name: str) -> Optional[Asset]:
        return self._environment_db.get(name.lower().replace(" ", "_"))
    
    def get_prop(self, name: str) -> Optional[Asset]:
        return self._prop_db.get(name.lower().replace(" ", "_"))
    
    def list_assets(self, type_filter: Optional[AssetType] = None) -> List[Asset]:
        assets = list(self._assets.values())
        if type_filter:
            assets = [a for a in assets if a.type == type_filter]
        return assets


__all__ = [
    "AssetType",
    "AssetStatus",
    "RigType",
    "AssetGeometry",
    "CharacterRig",
    "PoseLibrary",
    "ExpressionLibrary",
    "AssetVariant",
    "Asset",
    "AssetStudio",
]
"""Approval Workflow - Human-in-the-loop checkpoints for consistency.

Enforces that critical visual decisions pass human review before
being locked into production. Every consistency-critical decision
requires explicit approval.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum


class ApprovalType(Enum):
    """Types of approval gates."""
    VISUAL_BIBLE = "visual_bible"           # Visual Bible approval
    CHARACTER_DESIGN = "character_design"   # Character design approval
    ENVIRONMENT_DESIGN = "environment_design"  # Environment design approval
    STYLE_PROFILE = "style_profile"         # Style profile approval
    SCENE_PLAN = "scene_plan"               # Scene visual plan approval
    SHOT_PLAN = "shot_plan"                 # Individual shot plan approval
    ASSET_VERSION = "asset_version"         # Asset version approval
    CONSISTENCY_CHECK = "consistency_check" # Consistency validation approval
    FINAL_RENDER = "final_render"           # Final render approval


class ApprovalStatus(Enum):
    """Approval decision status."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"
    EXPIRED = "expired"


class ApprovalPriority(Enum):
    """Priority of approval request."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ApprovalRequest:
    """A request for approval on a visual decision."""
    request_id: str = field(default_factory=lambda: str(uuid4()))
    approval_type: ApprovalType = ApprovalType.VISUAL_BIBLE
    object_type: str = ""  # e.g., "visual_bible", "character_design"
    object_id: str = ""    # UUID of the object
    object_version: str = ""
    
    title: str = ""
    description: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)  # Full object for review
    
    requested_by: str = ""
    requested_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    priority: ApprovalPriority = ApprovalPriority.NORMAL
    deadline: Optional[str] = None  # ISO timestamp
    
    # Review context
    consistency_report: Optional[Dict[str, Any]] = None
    changed_fields: List[str] = field(default_factory=list)
    comparison_url: Optional[str] = None  # Visual diff link
    
    # Status
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by: Optional[str] = None
    decided_at: Optional[str] = None
    decision_notes: str = ""
    
    # History
    history: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ApprovalRule:
    """Defines when approval is required."""
    rule_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    
    # Trigger conditions
    approval_type: ApprovalType = ApprovalType.VISUAL_BIBLE
    object_types: List[str] = field(default_factory=list)  # e.g., ["character_design"]
    trigger_fields: List[str] = field(default_factory=list)  # Fields that trigger approval when changed
    
    # Approval requirements
    required_approvers: int = 1
    approver_roles: List[str] = field(default_factory=list)  # e.g., ["art_director", "creative_director"]
    auto_approve_conditions: Dict[str, Any] = field(default_factory=dict)
    
    # Escalation
    escalation_timeout_hours: int = 24
    escalation_roles: List[str] = field(default_factory=list)
    
    is_active: bool = True


@dataclass
class ApprovalWorkflow:
    """Manages the approval workflow for a project."""
    workflow_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    
    # Active requests
    pending_requests: List[ApprovalRequest] = field(default_factory=list)
    completed_requests: List[ApprovalRequest] = field(default_factory=list)
    
    # Rules
    rules: List[ApprovalRule] = field(default_factory=list)
    
    # Default rules for Phase 1
    def __post_init__(self) -> None:
        if not self.rules:
            self.rules = self._default_rules()
    
    def _default_rules(self) -> List[ApprovalRule]:
        """Default approval rules for Phase 1."""
        return [
            ApprovalRule(
                name="Visual Bible Approval",
                description="Visual Bible must be approved before any scene production",
                approval_type=ApprovalType.VISUAL_BIBLE,
                object_types=["visual_bible"],
                required_approvers=1,
                approver_roles=["art_director", "creative_director"],
                escalation_timeout_hours=48,
            ),
            ApprovalRule(
                name="Character Design Approval",
                description="New character designs require art director approval",
                approval_type=ApprovalType.CHARACTER_DESIGN,
                object_types=["character_design"],
                trigger_fields=["visual_design", "color_palette", "proportions"],
                required_approvers=1,
                approver_roles=["art_director"],
                escalation_timeout_hours=24,
            ),
            ApprovalRule(
                name="Environment Design Approval",
                description="New environments require approval",
                approval_type=ApprovalType.ENVIRONMENT_DESIGN,
                object_types=["environment_design"],
                trigger_fields=["layout", "lighting", "color_mood"],
                required_approvers=1,
                approver_roles=["art_director"],
                escalation_timeout_hours=24,
            ),
            ApprovalRule(
                name="Scene Plan Approval",
                description="Scene visual plans require approval before shot production",
                approval_type=ApprovalType.SCENE_PLAN,
                object_types=["scene_visual_plan"],
                required_approvers=1,
                approver_roles=["creative_director"],
                escalation_timeout_hours=12,
            ),
            ApprovalRule(
                name="Storyboard Plan Approval",
                description="Storyboard plans require approval before production",
                approval_type=ApprovalType.SCENE_PLAN,
                object_types=["storyboard_plan"],
                required_approvers=1,
                approver_roles=["creative_director"],
                escalation_timeout_hours=12,
            ),
            ApprovalRule(
                name="Asset Version Approval",
                description="New asset versions require approval before use in scenes",
                approval_type=ApprovalType.ASSET_VERSION,
                object_types=["asset_version"],
                required_approvers=1,
                approver_roles=["art_director", "technical_director"],
                escalation_timeout_hours=24,
            ),
            ApprovalRule(
                name="Consistency Check Approval",
                description="Consistency violations require resolution approval",
                approval_type=ApprovalType.CONSISTENCY_CHECK,
                object_types=["consistency_report"],
                required_approvers=1,
                approver_roles=["art_director", "creative_director"],
                escalation_timeout_hours=6,
            ),
        ]
    
    def check_approval_required(self, approval_type: ApprovalType, 
                                 object_type: str, 
                                 changed_fields: List[str]) -> Optional[ApprovalRule]:
        """Check if an approval is required for a change."""
        for rule in self.rules:
            if not rule.is_active:
                continue
            if rule.approval_type != approval_type:
                continue
            if object_type not in rule.object_types:
                continue
            if rule.trigger_fields:
                # Check if any changed field triggers this rule
                if not any(field in rule.trigger_fields for field in changed_fields):
                    continue
            return rule
        return None
    
    def create_request(self, 
                       approval_type: ApprovalType,
                       object_type: str,
                       object_id: str,
                       object_version: str,
                       title: str,
                       description: str,
                       payload: Dict[str, Any],
                       requested_by: str,
                       changed_fields: Optional[List[str]] = None,
                       consistency_report: Optional[Dict[str, Any]] = None,
                       priority: ApprovalPriority = ApprovalPriority.NORMAL) -> Optional[ApprovalRequest]:
        """Create an approval request if required."""
        rule = self.check_approval_required(approval_type, object_type, changed_fields or [])
        if not rule:
            return None
        
        request = ApprovalRequest(
            approval_type=approval_type,
            object_type=object_type,
            object_id=object_id,
            object_version=object_version,
            title=title,
            description=description,
            payload=payload,
            requested_by=requested_by,
            priority=priority,
            consistency_report=consistency_report,
            changed_fields=changed_fields or [],
        )
        
        # Add to history
        request.history.append({
            "action": "created",
            "by": requested_by,
            "at": datetime.now().isoformat(),
            "note": f"Approval request created for {object_type} {object_id}",
        })
        
        self.pending_requests.append(request)
        return request
    
    def decide_request(self, request_id: str, decision: ApprovalStatus,
                       decided_by: str, notes: str = "") -> bool:
        """Record a decision on an approval request."""
        for request in self.pending_requests:
            if request.request_id == request_id:
                request.status = decision
                request.decided_by = decided_by
                request.decided_at = datetime.now().isoformat()
                request.decision_notes = notes
                
                request.history.append({
                    "action": "decided",
                    "decision": decision.value,
                    "by": decided_by,
                    "at": datetime.now().isoformat(),
                    "notes": notes,
                })
                
                # Move to completed
                self.pending_requests.remove(request)
                self.completed_requests.append(request)
                return True
        return False
    
    def get_pending_for_role(self, role: str) -> List[ApprovalRequest]:
        """Get pending requests for a specific role."""
        result = []
        for request in self.pending_requests:
            rule = self._find_rule(request.approval_type)
            if rule and role in rule.approver_roles:
                result.append(request)
        return result
    
    def get_overdue_requests(self) -> List[ApprovalRequest]:
        """Get requests past their deadline."""
        now = datetime.now()
        overdue = []
        for request in self.pending_requests:
            if request.deadline and datetime.fromisoformat(request.deadline) < now:
                overdue.append(request)
        return overdue
    
    def _find_rule(self, approval_type: ApprovalType) -> Optional[ApprovalRule]:
        for rule in self.rules:
            if rule.approval_type == approval_type:
                return rule
        return None


@dataclass
class ApprovalGate:
    """A gate that blocks progress until approval is granted."""
    gate_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    approval_type: ApprovalType = ApprovalType.VISUAL_BIBLE
    required_for: List[str] = field(default_factory=list)  # e.g., ["scene_render", "asset_use"]
    
    def check_passed(self, workflow: ApprovalWorkflow, object_id: str) -> bool:
        """Check if approval has been granted for this gate."""
        for request in workflow.completed_requests:
            if (request.approval_type == self.approval_type and 
                request.object_id == object_id and
                request.status == ApprovalStatus.APPROVED):
                return True
        return False


__all__ = [
    "ApprovalType",
    "ApprovalStatus",
    "ApprovalPriority",
    "ApprovalRequest",
    "ApprovalRule",
    "ApprovalWorkflow",
    "ApprovalGate",
]
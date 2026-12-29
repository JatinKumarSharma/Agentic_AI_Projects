"""Unit tests for Approval Workflow."""

import pytest
from pvse.domain.approval_workflow import (
    ApprovalWorkflow,
    ApprovalRequest,
    ApprovalRule,
    ApprovalType,
    ApprovalStatus,
    ApprovalPriority,
)


def test_approval_workflow_creation():
    """Test creating an approval workflow."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    assert workflow.project_id == "test-project"
    assert len(workflow.rules) == 7  # Default rules (incl. Storyboard Plan Approval)


def test_create_approval_request():
    """Test creating an approval request."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    request = workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_123",
        object_version="v1.0.0",
        title="Character: Arjuna",
        description="New character design for Arjuna",
        payload={"name": "arjuna", "visual_spec": {}},
        requested_by="user_123",
        changed_fields=["visual_design"],
        priority=ApprovalPriority.HIGH,
    )
    
    assert request is not None
    assert request.approval_type == ApprovalType.CHARACTER_DESIGN
    assert request.object_id == "asset_123"
    assert request.status == ApprovalStatus.PENDING
    assert request.priority == ApprovalPriority.HIGH
    assert len(workflow.pending_requests) == 1


def test_approve_request():
    """Test approving a request."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    request = workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_123",
        object_version="v1.0.0",
        title="Character: Arjuna",
        description="New character design",
        payload={},
        requested_by="user_123",
        changed_fields=["visual_design"],
    )
    
    result = workflow.decide_request(
        request_id=request.request_id,
        decision=ApprovalStatus.APPROVED,
        decided_by="art_director_1",
        notes="Approved - design matches visual bible",
    )
    
    assert result is True
    assert request.status == ApprovalStatus.APPROVED
    assert request.decided_by == "art_director_1"
    assert len(workflow.completed_requests) == 1
    assert len(workflow.pending_requests) == 0


def test_reject_request():
    """Test rejecting a request."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    request = workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_123",
        object_version="v1.0.0",
        title="Character: Arjuna",
        description="New character design",
        payload={},
        requested_by="user_123",
        changed_fields=["visual_design"],
    )
    
    result = workflow.decide_request(
        request_id=request.request_id,
        decision=ApprovalStatus.REJECTED,
        decided_by="art_director_1",
        notes="Color palette doesn't match visual bible",
    )
    
    assert result is True
    assert request.status == ApprovalStatus.REJECTED
    assert request.decision_notes == "Color palette doesn't match visual bible"


def test_changes_requested():
    """Test requesting changes."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    request = workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_123",
        object_version="v1.0.0",
        title="Character: Arjuna",
        description="New character design",
        payload={},
        requested_by="user_123",
        changed_fields=["visual_design"],
    )
    
    result = workflow.decide_request(
        request_id=request.request_id,
        decision=ApprovalStatus.CHANGES_REQUESTED,
        decided_by="art_director_1",
        notes="Adjust skin tone to match reference",
    )
    
    assert result is True
    assert request.status == ApprovalStatus.CHANGES_REQUESTED


def test_approval_rules():
    """Test approval rule matching."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    # Character design change should trigger approval
    rule = workflow.check_approval_required(
        ApprovalType.CHARACTER_DESIGN,
        "character_design",
        ["visual_design", "color_palette"]
    )
    
    assert rule is not None
    assert rule.approval_type == ApprovalType.CHARACTER_DESIGN
    assert "art_director" in rule.approver_roles


def test_get_pending_for_role():
    """Test getting pending requests for a role."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_1",
        object_version="v1.0.0",
        title="Character 1",
        description="",
        payload={},
        requested_by="user_1",
        changed_fields=["visual_design"],
    )
    
    workflow.create_request(
        approval_type=ApprovalType.ENVIRONMENT_DESIGN,
        object_type="environment_design",
        object_id="env_1",
        object_version="v1.0.0",
        title="Environment 1",
        description="",
        payload={},
        requested_by="user_2",
        changed_fields=["layout"],
    )
    
    # Art director should see both
    art_director_requests = workflow.get_pending_for_role("art_director")
    assert len(art_director_requests) == 2
    
    # Creative director should only see scene plans (not character/env designs by default)
    creative_requests = workflow.get_pending_for_role("creative_director")
    assert len(creative_requests) == 0


def test_approval_history():
    """Test approval request history tracking."""
    workflow = ApprovalWorkflow(project_id="test-project")
    
    request = workflow.create_request(
        approval_type=ApprovalType.CHARACTER_DESIGN,
        object_type="character_design",
        object_id="asset_123",
        object_version="v1.0.0",
        title="Character",
        description="",
        payload={},
        requested_by="user_123",
        changed_fields=["visual_design"],
    )
    
    assert len(request.history) == 1
    assert request.history[0]["action"] == "created"
    
    workflow.decide_request(
        request_id=request.request_id,
        decision=ApprovalStatus.APPROVED,
        decided_by="art_director_1",
        notes="Looks good",
    )
    
    assert len(request.history) == 2
    assert request.history[1]["action"] == "decided"
    assert request.history[1]["decision"] == "approved"


__all__ = [
    "test_approval_workflow_creation",
    "test_create_approval_request",
    "test_approve_request",
    "test_reject_request",
    "test_changes_requested",
    "test_approval_rules",
    "test_get_pending_for_role",
    "test_approval_history",
]
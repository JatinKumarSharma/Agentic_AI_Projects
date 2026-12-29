# VSDL Specification v1.0

## Overview

VSDL (Visual Scene Description Language) is a renderer-independent, declarative format for describing visual scenes. It is the single source of truth for scene composition in PVSE.

## Coordinate Systems

| Domain | Convention |
|--------|------------|
| 2D Screen | Normalized [0,1] × [0,1]; origin top-left; Y down |
| Time | Integer frames; frame = round(seconds × fps) |

## Core Structure

A VSDL document contains:

- `schema_version` — VSDL version identifier
- `project_id` — Project UUID
- `scene_id` — Scene UUID
- `canvas` — Resolution, frame rate, background color
- `shots` — Array of shot definitions (camera, layers, timing)
- `audio_cues` — Audio synchronization cues
- `constraints` — Spatial and continuity constraints

## Semantic Validation Rules

| Code | Rule |
|------|------|
| SV-001 | Asset not found in registry |
| SV-002 | Asset version not approved |
| SV-003 | Frame range invalid (start >= end) |
| SV-004 | Frame out of scene bounds |
| SV-005 | Layer z_index conflict |
| SV-006 | Animation keyframe out of bounds |
| SV-007 | Keyframes not sorted |
| SV-008 | Duplicate keyframe |
| SV-009 | Camera target missing |
| SV-010 | Constraint unresolvable |
| SV-011 | Audio asset type mismatch |
| SV-012 | Audio frame range invalid |
| SV-013 | Shot overlap |
| SV-014 | Circular dependency |
| SV-015 | Asset type mismatch |

## Example

See `schemas/vsdl/test-corpus/valid/minimal_scene.json` for a minimal valid document.

## Schema

The formal JSON Schema is at `schemas/vsdl/scene-1.0.0.json`.
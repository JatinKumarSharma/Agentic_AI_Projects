# Programmatic Visual Storytelling Engine (PVSE)
## Master Implementation Plan — Enterprise-Grade Portfolio Project

> **SUPERSEDED (2026-12-27).** This document is the original Phase 0–7 planning
> blueprint (Docker/Postgres/Temporal stack, `C:\Users\Jatin\hello\pvse`). PVSE
> has since shipped as **PVSE Studio**: one local FastAPI engine on port 8000
> (`src/pvse/`) plus the React/Electron shell (`pvse-studio/`), with three
> verticals (vector production line, Building Studio, Character Studio), the
> colony quality layer, model routing, Kaggle GPU offload and a user-selected
> data root — no Docker, Postgres, Redis or Temporal. The current architecture
> lives in `docs/plan/architecture-roadmap.md` (§3.0 container diagram and
> tracker) and the ADRs in `docs/adr/`. Everything below is kept as history.

**Status:** Phase 0 Complete + Phase 1 Complete + Phase 2 Complete + Phase 3 Complete + Phase 4 Complete + Phase 5 Complete + Phase 6 Complete + Phase 7 (Animation Styles) Complete  
**Version:** 1.7  
**Target:** Phase 0 — Core Architecture + VSDL ✅ | Phase 1 — Visual Production Pipeline ✅ | Phase 2 — AI-Assisted Storyboarding + Real Blender Rendering ✅ | Phase 3 — Advanced Animation State Machines ✅ | Phase 4 — Remotion Real Implementation ✅ | Phase 5 — Audio/Narration Pipeline ✅ | Phase 6 — Distributed Rendering & Temporal Workflow ✅ | Phase 7 — Animation Styles & Character System ✅  
**Location:** `C:\Users\Jatin\hello\pvse\MASTER_PLAN.md`

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Product Vision & Scope](#2-product-vision--scope)
3. [Architecture Principles (Non-Negotiable)](#3-architecture-principles)
4. [System Context & Component Diagram](#4-system-context)
5. [Data Model — Complete Schema](#5-data-model)
6. [VSDL Specification — v1.0](#6-vsdl-specification)
7. [API Specification — Complete](#7-api-specification)
8. [Service Layer — Every Method](#8-service-layer)
9. [Renderer Adapter Architecture](#9-renderer-adapter-architecture)
10. [Sandbox & Security Model](#10-sandbox--security-model)
11. [CI/CD Pipeline — Every Stage](#11-ci-cd-pipeline)
12. [Testing Strategy — Every Test](#12-testing-strategy)
13. [Observability — Metrics, Logs, Traces, Alerts](#13-observability)
14. [File Structure — Every File](#14-file-structure)
15. [Implementation Phases — Week-by-Week](#15-implementation-phases)
16. [100x Productivity Execution Model](#16-100x-productivity-model)
17. [Definition of Done](#17-definition-of-done)
18. [Risk Register](#18-risk-register)
19. [Portfolio Presentation Guide](#19-portfolio-presentation)
20. [Appendices — Config, Docker, CI Files](#20-appendices)

---

## 1. Executive Summary

PVSE is a **modular, code-driven visual storytelling platform** that converts scripts into structured, editable, animated visual productions.

**Phase 0 Focus:** Core architecture + VSDL only. No AI agents, no frontend UI, no multi-tenant SaaS. The goal is a reliable, efficient, robust, and scalable foundation that demonstrates enterprise-grade systems design suitable for a senior-level portfolio.

**Key Architectural Bet:** Separate creative intelligence (VSDL) from execution (renderers). AI never writes arbitrary render code. Assets are immutable and versioned. Rendering is deterministic and cacheable.

---

## 2. Product Vision & Scope

### 2.1 Vision Statement
> A universal programmable animation and visual storytelling studio, powered by agentic AI. Not an application that generates random AI video clips, but an application that constructs, animates, edits, and renders complete visual worlds from ideas and scripts.

### 2.2 Phase 0 Scope (In Scope)

| Domain | Deliverable |
|--------|-------------|
| **VSDL** | JSON Schema v1.0, structural validator, semantic validator, compiler to Remotion intermediate representation |
| **Asset Registry** | CRUD, versioning (semver), immutable approved versions, dependency graph, file references |
| **Project/Scene Model** | Projects, sequences, scenes, shots, layer references, canvas config |
| **Render Pipeline** | Renderer adapter interface, Remotion adapter, sandbox worker pool, render job queue, progress tracking |
| **API** | FastAPI REST API, OpenAPI 3.1 spec, authentication stubs, error handling |
| **Database** | PostgreSQL schema, Alembic migrations, repository pattern |
| **CI/CD** | GitHub Actions, quality gates, security scan, render benchmark |
| **Testing** | Unit (≥90%), integration, property-based (Hypothesis), schema corpus, render benchmark |
| **Observability** | Prometheus metrics, structured JSON logging, OpenTelemetry tracing, alerting rules |
| **Documentation** | ADRs, VSDL spec, API reference, runbook, contributing guide |

### 2.3 Phase 0 Scope (Out of Scope)

| Domain | Reason for Deferral |
|--------|-------------------|
| AI Agents / LLM Integration | Phase 1+ |
| Frontend / Editor UI | Phase 4+ |
| Multi-tenant SaaS | Phase 8+ |
| Object Storage (S3/MinIO production) | Local filesystem Phase 0; adapter pattern enables swap |
| WebSocket Progress Streaming | HTTP polling Phase 0; WS Phase 1+ |
| 4K Master Renders | 1080p benchmark Phase 0; 4K is a profile config |
| Distributed Temporal | Simple Redis queue Phase 0; Temporal when needed |
| Advanced Animation State Machines | Phase 3+ |
| 2.5D / 3D / Blender / Manim Adapters | Adapter implementations (Blender/Manim/Rive + registry) added in Phase 2; **Rive is preferred** for vector motion graphics output (2D and 3D); execution requires external engine binaries (Phase 6+ full support) |
| Animation Styles & Character System | AnimationStyleType enum (20 styles), StyleLibrary, CharacterFactory, StylePresets (20 built-in), StyleProperties with renderer hints, VisualBible integration, character creation with style overrides, style library export/import | ✅ Implemented |
| Collaborative Editing | Phase 4+ |

### 2.4 Success Criteria (Phase 0 Exit Gates)

| # | Criterion | Measurement |
|---|-----------|-------------|
| 1 | VSDL v1.0 JSON Schema published | File exists at `schemas/vsdl/scene-1.0.0.json` |
| 2 | Validator passes 100% of schema corpus | `pytest tests/schemas -q` → all pass |
| 3 | Property-based tests generate 1000+ valid/invalid VSDL cases | Hypothesis tests pass without flakiness |
| 4 | Asset registry CRUD + versioning via API | `pytest tests/unit/test_assets.py -q` → all pass |
| 5 | Dependency graph detects all affected scenes | Unit test with mock graph |
| 6 | Remotion adapter renders benchmark scene | MP4 output at 1080p/30fps, 60s duration |
| 7 | Render is deterministic | Same input hash → byte-identical output |
| 8 | API OpenAPI 3.1 spec published | `docs/api/openapi.yaml` valid |
| 9 | All API endpoints tested | Contract + integration tests pass |
| 10 | Sandbox worker executes with resource limits | Container respects CPU/memory limits |
| 11 | `make verify` passes all gates | Typecheck (100%), lint, unit, integration, schema, benchmark |
| 12 | ADRs for all major decisions | `docs/adr/0001-*.md` through `0005-*.md` |

### 2.5 Phase 1 — Visual Production Pipeline (Complete)

Phase 1 adds visual production intelligence with consistency guarantees on top of the Phase 0 foundation:

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Visual Bible** | Canonical visual reference (color palette, typography, strokes, easing, camera grammar, transitions, character/environment/prop asset references) | ✅ Implemented |
| **Consistency Validator** | Validates scenes against Visual Bible (asset versions, color palette, typography, camera grammar, cross-scene consistency) | ✅ Implemented |
| **Script Analyzer** | Parses scripts into structured elements, maps to visual elements with traceability, generates shot breakdowns | ✅ Implemented |
| **Approval Workflow** | Human-in-the-loop approval gates (visual bible, character design, environment design, scene plan, asset version, consistency check, final render) | ✅ Implemented |
| **Asset Studio** | Character/environment/prop creation with immutable versioning, rig types, pose/expression libraries, variants | ✅ Implemented |
| **Scene Production Pipeline** | End-to-end pipeline: script → analysis → visual plan → consistency check → approval → production-ready VSDL | ✅ Implemented |
| **Storage** | Visual Bible, Scene Visual Plan, Approval Request, Asset Model tables | ✅ Implemented |
| **Tests** | 123 (120 passing + 3 skipped in schema corpus): visual bible, consistency validator, script analyzer, approval workflow, asset studio, scene production, config, API health, storyboard planner, storyboard generator, storyboard service, renderer registry, render service registry, VSDL validator/compiler, animation state machines, audio narration, queue/temporal | ✅ Passing |

#### 2.5.1 Key Design Decisions for Consistency & Accuracy

| Decision | Rationale |
|----------|-----------|
| **Visual Bible as single source of truth** | Every visual decision traces back to an approved visual bible entry. Changing a character design requires a new version and re-approval. |
| **Immutable asset versions** | Once approved, an asset version cannot be modified. New versions require explicit approval. Scenes reference exact `asset_id + version`. |
| **Approval gates before production** | No scene renders without visual plan approval. No asset used without version approval. |
| **Consistency validation before render** | Every scene is validated against the Visual Bible before being marked production-ready. Errors block progression. |
| **Traceability from script to pixel** | Every visual element traces back to its source script element. Changes to the script propagate through the pipeline. |

### 2.5.2 Phase 2 — AI-Assisted Storyboarding (In Progress)

Phase 2 adds AI-assisted storyboard generation on top of the Phase 1 guarantees. The AI proposes storyboards (scenes, shots, camera moves, layer references); every proposal is then validated against the Visual Bible and the Consistency Validator, asset versions are locked from the Visual Bible, traceability is preserved, and a human approval request is created before the plan can be approved.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Storyboard Domain** | `StoryboardPlan`, `StoryboardScene`, `StoryboardShot` with status lifecycle (draft → in_review → approved/changes_requested/rejected) and VSDL conversion | ✅ Implemented |
| **Storyboard Planner** | Plan/scene/shot CRUD, asset version locking, plan approval transitions, plan consistency validation | ✅ Implemented |
| **Storyboard Generator** | AI-assisted storyboard generation from scripts via ScriptAnalyzer; derives scenes, shots, camera moves, layers; locks asset versions from Visual Bible; records per-shot confidence from analysis mappings; mandatory consistency validation; approval request creation | ✅ Implemented |
| **Storyboard Service** | Core service wiring the generator to the storage layer (StoryboardPlanRepository) with generate/get/submit/approve/reject operations | ✅ Implemented |
| **Renderer Registry** | Registry of renderer adapters (Remotion, Blender, Manim, Rive) with profile-based selection | ✅ Implemented |
| **External Engine Adapters** | Blender/Manim/Rive adapters implementing validate/estimate/compile; **Blender 4.5.1 LTS installed and rendering**; render execution uses real Blender binary (frames → PNG → H.264 via imageio-ffmpeg); Rive is preferred for vector motion graphics | ✅ Implemented |
| **Storage** | `StoryboardPlanModel` + `StoryboardPlanRepository` | ✅ Implemented |
| **Tests** | `test_storyboard_planner.py` (12), `test_storyboard_generator.py` (10), `test_storyboard_service.py` (3), `test_renderer_registry.py` (9), `test_render_service_registry.py` (4), `test_animation_styles.py` (18) — all passing | ✅ Passing |

#### 2.5.3 Key Design Decisions for Storyboard Generation

| Decision | Rationale |
|----------|-----------|
| **AI proposes, consistency rejects** | The generator produces candidate storyboards from script analysis; a mandatory Consistency Validator pass runs before the plan can be submitted for approval. Bad proposals are flagged, not silently rendered. |
| **Asset versions locked at first reference** | A scene records the exact `asset_id + version` from the Visual Bible; later asset version changes do not silently alter existing storyboards. |
| **Traceability preserved** | Shots record their source script elements; visual elements record their source script elements; per-shot confidence is derived from analysis mapping confidence. |
| **Human approval still required** | The generator creates an approval request (Storyboard Plan Approval rule) but never auto-approves. |

### 2.5.4 Phase 3 — Advanced Animation State Machines (In Progress)

Phase 3 adds layered character/prop animation with state machines, keyframe interpolation, easing presets, and VSDL-compliant animation tracks. Every animation decision is traceable to script elements and validated against the Visual Bible's easing specifications.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Animation State Machine** | `AnimationStateMachine` class managing states (idle, speak, enter, exit, gesture, walk, react, emote) with transitions, blending, and per-state track generation | ✅ Implemented |
| **Keyframe & Track Model** | `Keyframe` (frame, value, easing, hold), `AnimationTrack` (property, keyframes, loop), VSDL `animationTrack` serialization | ✅ Implemented |
| **Animation Presets** | Factory functions: `create_idle_tracks`, `create_speak_tracks`, `create_enter_tracks`, `create_exit_tracks`, `create_gesture_tracks` | ✅ Implemented |
| **Script Analyzer Integration** | `_generate_shot_breakdown` creates `AnimationStateMachine` per character; generates tracks for establishing (enter+idle), dialogue (idle→speak→idle), action (idle→gesture→idle) shots | ✅ Implemented |
| **VSDL Output** | `ShotPlan.animations` dict (layer_id → list[AnimationTrack]) serialized to VSDL `layerInstance.animations` | ✅ Implemented |
| **Blender Render Integration** | `_blender_render_script` applies animation tracks to layer objects via keyframe insertion on location/rotation/scale with easing interpolation | ✅ Implemented |
| **Tests** | `test_animation_state_machine.py` (8) — all passing | ✅ Passing |

#### 2.5.5 Key Design Decisions for Animation State Machines

| Decision | Rationale |
|----------|-----------|
| **State machines per entity** | Each character/prop gets its own `AnimationStateMachine`; states are reusable across shots |
| **Transition blending** | Transitions specify `blend_frames`; keyframes from consecutive states overlap by blend amount for smooth handoff |
| **Track merging** | Tracks with same property (e.g., rotation from idle + speak) are merged into single VSDL track with concatenated keyframes |
| **Easing from Visual Bible** | Easing presets (linear, ease_in_out, spring, bounce) defined in Visual Bible; keyframes reference them by name |
| **Traceability** | Every animation track originates from a script element type (SCENE_HEADING → enter, DIALOGUE → speak, ACTION → gesture) |

### 2.5.6 Phase 4 — Remotion Real Implementation (In Progress)

Phase 4 adds real Remotion rendering execution, replacing the Phase 0 stub with a working Node.js-based vector motion graphics renderer. The implementation compiles VSDL to executable Remotion compositions with full animation support and executes them via `renderMedia`.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Remotion Compiler** | VSDL → Remotion TypeScript compiler (`SceneComposition.tsx`) with `LayerRenderer` handling position/rotation/scale/opacity animations, easing interpolation, and VSDL coordinate→CSS conversion | ✅ Implemented |
| **Render Worker** | Node.js `render-worker.ts` using `@remotion/renderer` `renderMedia` API; stdin/stdout JSON protocol for job input/progress/output | ✅ Implemented |
| **RemotionAdapter Integration** | `_execute_render` writes job JSON, spawns `node dist/render-worker.js` subprocess, streams progress, parses `render_complete` result | ✅ Implemented |
| **Animation Support** | `LayerRenderer` evaluates `AnimationTrack` keyframes with easing (linear, ease_in_out, spring, bounce, elastic), looping, and coordinate conversion (VSDL center-origin → CSS top-left) | ✅ Implemented |
| **Build Pipeline** | `npm run build` compiles TypeScript (`tsc`) to `dist/`; worker script executable via `node dist/render-worker.js` | ✅ Implemented |
| **Tests** | Unit tests pass (107 total); integration test pending | ✅ Passing |

#### 2.5.7 Key Design Decisions for Remotion Real Implementation

| Decision | Rationale |
|----------|-----------|
| **Subprocess worker pattern** | Remotion runs in Node.js; Python adapter spawns worker via subprocess with stdin/stdout JSON protocol for isolation and language interop |
| **VSDL → Remotion compilation at render time** | Keeps VSDL as single source of truth; compiler runs inside worker with resolved asset paths |
| **Easing interpolation in React** | `LayerRenderer` uses Remotion's `interpolate` + custom easing functions; matches Visual Bible easing specs |
| **Coordinate system conversion** | VSDL uses center-origin Y-up; CSS uses top-left Y-down; conversion applied in `LayerRenderer` |
| **TypeScript build pipeline** | `npm run build` → `dist/`; Python adapter spawns `node dist/render-worker.js`; no `ts-node` in production |

### 2.5.8 Phase 5 — Audio/Narration Pipeline (In Progress)

Phase 5 adds text-to-speech narration with lip-sync metadata, enabling fully voiced stories. The pipeline uses Microsoft Edge TTS (free, high-quality) for synthesis, generates viseme-based lip-sync timing, and integrates audio cues into VSDL scenes.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **TTS Service** | `TTSService` using Microsoft Edge TTS (free, 400+ voices); SSML support for style/rate/pitch; single-pass audio + metadata generation. **Audio generation works; viseme/word-boundary metadata varies by voice** | ✅ Implemented |
| **Lip-Sync Metadata** | Viseme events (22 standard visemes) with frame-accurate timing; per-frame lip-sync data for animation tracks | ✅ Implemented |
| **Character Voices** | `CharacterVoice` presets (hero, villain, mentor, child, narrator, robot, etc.); SSML style support (dramatic, calm, whisper, shout) | ✅ Implemented |
| **Audio Cues in VSDL** | `AudioCue` model integrated into `ShotPlan.audio_cues`; asset references, timing, volume, fade, pan | ✅ Implemented |
| **Script Analyzer Integration** | `_generate_shot_breakdown` synthesizes TTS for each dialogue element; creates `AudioCue` per dialogue line; attaches to `ShotPlan.audio_cues` | ✅ Implemented |
| **Tests** | `test_audio_narration.py` (8) — all passing | ✅ Passing |

#### 2.5.9 Key Design Decisions for Audio/Narration Pipeline

| Decision | Rationale |
|----------|-----------|
| **Edge TTS (free, no GPU)** | Microsoft Edge TTS provides 400+ neural voices free, no API key, no GPU required; ideal for CI/CD and local dev |
| **Single-pass audio + metadata** | `edge_tts.Communicate.stream()` yields audio chunks + WordBoundary + Viseme events in one pass; no double-rendering |
| **SSML for voice styling** | Style (dramatic, calm, whisper), rate, pitch, volume controlled via SSML `<prosody>`; per-character voice presets |
| **Viseme → frame conversion** | `visemes_to_lip_sync()` converts ms timestamps to frame numbers at target fps; feeds `AnimationTrack` for mouth animation |
| **Character voice registry** | `TTSService` maps character names to `CharacterVoice` presets; dialogue synthesis auto-selects voice |
| **Audio cues in VSDL** | `AudioCue` model matches VSDL `audioCue` schema; rendered alongside video in Blender/Remotion |

---

### 2.5.10 Phase 6 — Distributed Rendering & Temporal Workflow (In Progress)

Phase 6 adds durable, horizontally-scalable rendering via Celery and Temporal. This enables rendering whole stories (multi-scene, long-form) with automatic retries, checkpointing, and horizontal scaling.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Celery Task Integration** | `process_render` / `cancel_render` tasks wired to `RenderService` + renderer registry; real adapter execution (Remotion/Blender) with temp dir isolation | ✅ Implemented |
| **Temporal Workflow: RenderWorkflow** | Single-scene render with retries, checkpoints (compile → render), heartbeats, cancellation signal, status query | ✅ Implemented (stub when Temporal unavailable) |
| **Temporal Workflow: StoryRenderWorkflow** | Multi-scene story render with parallel scene execution (semaphore), child workflow per scene, final ffmpeg concat, progress query | ✅ Implemented (stub when Temporal unavailable) |
| **Temporal Activities** | `compile_scene_activity`, `render_scene_activity`, `concatenate_videos_activity` (ffmpeg) | ✅ Implemented |
| **Celery Task Updates** | `process_render` now uses renderer registry + real adapters; temp dir isolation; result persistence | ✅ Implemented |
| **Tests** | `test_queue.py` (8) — Celery config, workflow dataclasses, Temporal flag | ✅ Passing |

#### 2.5.11 Key Design Decisions for Distributed Rendering

| Decision | Rationale |
|----------|-----------|
| **Celery + Temporal dual layer** | Celery for simple fire-and-forget jobs; Temporal for durable, long-running story renders with retries/checkpoints |
| **Child workflows per scene** | Each scene is a child `RenderWorkflow`; parallelized with semaphore; results aggregated for final concat |
| **Checkpointing at compile step** | If render fails, workflow resumes from compiled IR (no re-compile); Temporal handles this automatically |
| **FFmpeg concat activity** | Final story assembly uses ffmpeg concat demuxer (lossless, fast); runs as separate activity for retry isolation |
| **Graceful Temporal absence** | All workflow/activity classes exist as stubs when `temporalio` not installed; TEMPORAL_AVAILABLE flag |
| **Heartbeat + cancel signal** | Long renders send heartbeats; external cancel signal supported for graceful shutdown |

---

### 2.5.11 Phase 7 — Animation Styles & Character System (Complete)

Phase 7 adds a comprehensive animation style system with 20 built-in styles, character creation with style-specific defaults, and a style library for saving/reusing styles across projects.

| Domain | Deliverable | Status |
|--------|-------------|--------|
| **Animation Style Types** | 20 animation styles across 6 categories: Core Vector (2), 2D Traditional (6), 2.5D/Hybrid (4), Specialized (6), Abstract (3) | ✅ Implemented |
| **Style Properties** | `StyleProperties` dataclass with 20+ visual properties (gradients, textures, line weights, shadows, easing, renderer hints) | ✅ Implemented |
| **Style Presets** | 20 built-in presets (Clean Vector, Motion Graphics, Simple Flat, Flat Design, Paper Cutout, Whiteboard, Silhouette, Line Art, Isometric, Claymation, Paper Craft, Pop-Up, Cel Shaded, Watercolor, Sketch, Retro Pixel, Digital Glitch, Neon Cyberpunk, Abstract Geometric, Particle System, Data Visualization) | ✅ Implemented |
| **Style Library** | `StyleLibrary` class for managing presets with CRUD, filtering by style type/tag, categories, export/import JSON | ✅ Implemented |
| **Character System** | `Character` model with style preset linking, style overrides, rig type inference, body types, facial/hand rigs, asset references | ✅ Implemented |
| **Character Factory** | `CharacterFactory` creates characters with style-specific defaults, body type defaults, rig inference, preset recommendations | ✅ Implemented |
| **Visual Bible Integration** | `apply_style_to_visual_bible()` applies style presets to Visual Bible (color palette, strokes, easing, camera grammar, change log) | ✅ Implemented |
| **Style Persistence** | `StyleLibrary.export_library()` / `import_library()` for JSON round-trip | ✅ Implemented |
| **Tests** | `test_animation_styles.py` (18) — all passing | ✅ Passing |

#### 2.5.12 Key Design Decisions for Animation Styles

| Decision | Rationale |
|----------|-----------|
| **20 styles across 6 categories** | Covers full spectrum from simple flat design to complex 3D-ish styles; extensible for custom styles |
| **Renderer hints in StyleProperties** | Each preset specifies preferred renderer (Remotion/Blender/Rive) and asset complexity for pipeline routing |
| **StyleProperties with renderer hints** | Properties include `prefer_3d`, `use_meshes`, `use_particles` for renderer selection |
| **CharacterFactory with style inference** | Automatically infers rig type, facial/hand rigs from style preset requirements |
| **Style override at character level** | Per-character `style_override` merges with preset for customization without duplication |
| **Visual Bible integration** | `apply_style_to_visual_bible()` updates color palette, strokes, easing, camera grammar, change log |
| **StyleLibrary with JSON round-trip** | Full serialization for sharing styles across projects/teams |

---

| # | Principle | Enforcement Mechanism |
|---|-----------|----------------------|
| P1 | **Determinism** | Same VSDL + asset versions + renderer version → bit-identical frames. Enforced via content-addressable cache key. |
| P2 | **Immutability** | Asset versions never overwritten. Enforced at DB level (no UPDATE on `asset_versions` once `status=approved`). |
| P3 | **Separation of Concerns** | Creative (VSDL) ≠ Execution (Renderer). VSDL contains no Remotion/Blender/Manim specifics. |
| P4 | **Explicit Dependencies** | Scene → asset versions → files tracked in dependency graph. Enforced by `asset_dependencies` table. |
| P5 | **Validation First** | VSDL validated before compilation. Compiler rejects unsupported features with error codes SV-001..SV-009. |
| P6 | **Observability by Default** | Every operation emits structured logs + metrics + traces. Enforced via middleware + decorator. |
| P7 | **Security by Design** | Sandbox for all generated code. No host filesystem/network access. Enforced via container limits. |
| P8 | **Testability** | Pure functions for core logic; adapters swappable via interfaces. Enforced via dependency injection. |
| P9 | **Schema-First** | One source of truth (JSON Schema). All code (Pydantic, TypeScript, SQL) generated from it. |
| P10 | **Incremental Production** | Regenerate only affected elements. Enforced via dependency graph traversal + cache invalidation. |

---

## 4. System Context & Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            CLIENT APPLICATIONS                              │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────────────────────────┐   │
│  │   CLI       │   │ API Client  │   │   (Future: React Frontend)      │   │
│  │   (Python)  │   │   (Python)  │   │   (Not in Phase 0)              │   │
│  └──────┬──────┘   └──────┬──────┘   └──────────────┬─────────────────┘   │
└─────────┼─────────────────┼─────────────────────────┼─────────────────────┘
          │                 │                         │
          ▼                 ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              PVSE API LAYER                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────────────┐ │
│  │  FastAPI    │  │  OpenAPI    │  │  AuthZ      │  │  Error Handling   │ │
│  │  Routes     │  │  3.1 Spec   │  │  (Stub)     │  │  (RFC 7807)       │ │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────────┬────────┘ │
└─────────┼─────────────────┼─────────────────────────┼─────────────────────┘
          │                 │                         │
          ▼                 ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                             CORE SERVICES                                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────────┐ │
│  │ Project  │  │  Asset   │  │  Scene   │  │  Render  │  │   Approval    │ │
│  │ Service  │  │  Service │  │  Service │  │  Service │  │   Service   │ │
│  └──────┬───┘ └──────┬───┘ └──────┬───┘ └──────┬───┘ └───────┬────────┘ │
└─────────┼─────────────────┼─────────────────────────┼─────────────────────┘
          │                 │                         │
          ▼                 ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            DOMAIN LAYER                                     │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────────┐ │
│  │  VSDL    │  │ Asset    │  │ Dep      │  │ Version  │  │   Compiler    │ │
│  │ Validator│  │ Registry │  │ Graph    │  │ Controller│ │ (VSDL→IR)   │ │
│  └──────┬───┘ └──────┬───┘ └──────┬───┘ └──────┬───┘ └───────┬────────┘ │
└─────────┼─────────────────┼─────────────────────────┼─────────────────────┘
          │                 │                         │
          ▼                 ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          EXECUTION RUNTIME                                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────────┐ │
│  │ Sandbox  │  │ Remotion │  │ FFmpeg   │  │   Cache  │  │   Worker Pool │ │
│  │ Worker   │  │ Adapter  │  │ Pipeline │  │ (Content-│  │   (Celery)  │ │
│  │ (Node.js)│  │ Compiler │  │ Adapter  │  │ Addressed)│ │               │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └─────────────────┘ │
└─────────┼───────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            PERSISTENCE LAYER                                │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────────┐ │
│  │PostgreSQL│  │  Redis   │  │  Object  │  │   FS     │  │   Migrations  │ │
│  │  (PG16)  │  │   Queue  │  │ Storage  │  │  (Local) │  │   (Alembic)   │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └─────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Data Model — Complete Schema

### 5.1 Entity-Relationship Summary

```
projects (1) ──< sequences (many)
sequences (1) ──< scenes (many)
scenes (1) ──< shots (many)
scenes (1) ──< scene_documents (many versions)
projects (1) ──< assets (many)
assets (1) ──< asset_versions (many)
asset_versions (1) ──< asset_files (many)
asset_versions (1) ──< asset_dependencies (many)
scenes (1) ──< render_jobs (many)
projects (1) ──< render_jobs (many)
render_jobs (1) ──< render_artifacts (many)
projects (1) ──< approvals (many)
projects (1) ──< project_events (many)
```

### 5.2 Complete DDL (PostgreSQL 16)

```sql
-- ============================================
-- EXTENSIONS
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================
-- PROJECTS
-- ============================================
CREATE TABLE projects (
    project_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL CHECK (length(name) > 0),
    slug VARCHAR(255) NOT NULL UNIQUE CHECK (length(slug) > 0),
    description TEXT,
    owner_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'archived', 'deleted')),
    settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    default_resolution_width INTEGER NOT NULL DEFAULT 1920,
    default_resolution_height INTEGER NOT NULL DEFAULT 1080,
    default_frame_rate INTEGER NOT NULL DEFAULT 30,
    default_render_profile VARCHAR(32) NOT NULL DEFAULT 'preview',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ NULL
);

CREATE INDEX idx_projects_owner ON projects(owner_id);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_projects_slug ON projects(slug);
CREATE INDEX idx_projects_created_at ON projects(created_at DESC);

-- ============================================
-- SEQUENCES (Chapters / Acts)
-- ============================================
CREATE TABLE sequences (
    sequence_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL CHECK (length(title) > 0),
    ordering INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'storyboard', 'approved', 'rendering', 'rendered', 'archived')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_sequences_project ON sequences(project_id);
CREATE INDEX idx_sequences_ordering ON sequences(project_id, ordering);
CREATE INDEX idx_sequences_status ON sequences(status);

-- ============================================
-- SCENES
-- ============================================
CREATE TABLE scenes (
    scene_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sequence_id UUID NOT NULL REFERENCES sequences(sequence_id) ON DELETE CASCADE,
    title VARCHAR(255),
    description TEXT,
    duration_frames INTEGER NOT NULL CHECK (duration_frames > 0),
    frame_rate INTEGER NOT NULL CHECK (frame_rate IN (24, 30, 60)) DEFAULT 30,
    canvas_width INTEGER NOT NULL CHECK (canvas_width BETWEEN 1 AND 7680),
    canvas_height INTEGER NOT NULL CHECK (canvas_height BETWEEN 1 AND 4320),
    background_color VARCHAR(7) DEFAULT '#000000' CHECK (background_color ~ '^#[0-9a-fA-F]{6}$'),
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'storyboard', 'approved', 'rendering', 'rendered', 'archived')),
    vsdl_document JSONB NOT NULL,
    vsdl_version VARCHAR(16) NOT NULL DEFAULT '1.0.0',
    validation_errors JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    approved_at TIMESTAMPTZ NULL,
    approved_by UUID NULL
);

CREATE INDEX idx_scenes_sequence ON scenes(sequence_id);
CREATE INDEX idx_scenes_status ON scenes(status);
CREATE INDEX idx_scenes_vsdl_version ON scenes(vsdl_version);
CREATE INDEX idx_scenes_created_at ON scenes(created_at DESC);
CREATE INDEX idx_scenes_vsdl_gin ON scenes USING GIN (vsdl_document);

-- ============================================
-- SHOTS (Denormalized for query performance)
-- ============================================
CREATE TABLE shots (
    shot_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scene_id UUID NOT NULL REFERENCES scenes(scene_id) ON DELETE CASCADE,
    shot_index INTEGER NOT NULL CHECK (shot_index >= 0),
    start_frame INTEGER NOT NULL CHECK (start_frame >= 0),
    end_frame INTEGER NOT NULL CHECK (end_frame > 0),
    duration_frames INTEGER GENERATED ALWAYS AS (end_frame - start_frame + 1) STORED,
    camera_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    layer_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (scene_id, shot_index)
);

CREATE INDEX idx_shots_scene ON shots(scene_id);
CREATE INDEX idx_shots_frames ON shots(scene_id, start_frame, end_frame);

-- ============================================
-- ASSETS (Immutable Identity)
-- ============================================
CREATE TABLE assets (
    asset_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    type VARCHAR(32) NOT NULL CHECK (type IN (
        'character', 'environment', 'object', 'graphic', 'effect', 'audio', 'animation_preset'
    )),
    name VARCHAR(255) NOT NULL CHECK (length(name) > 0),
    display_name VARCHAR(255),
    description TEXT,
    current_version_id UUID NULL, -- FK to asset_versions (set after first version)
    status VARCHAR(32) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'deprecated', 'archived')),
    style_id UUID NULL, -- Reference to style profile
    tags TEXT[] DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deprecated_at TIMESTAMPTZ NULL
);

CREATE INDEX idx_assets_project ON assets(project_id);
CREATE INDEX idx_assets_type ON assets(type);
CREATE INDEX idx_assets_status ON assets(status);
CREATE INDEX idx_assets_name ON assets(name);

-- ============================================
-- ASSET VERSIONS (Immutable Once Created)
-- ============================================
CREATE TABLE asset_versions (
    version_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    asset_id UUID NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    version VARCHAR(32) NOT NULL CHECK (version ~ '^v\d+\.\d+\.\d+$'),
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'review', 'approved', 'deprecated')),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    technical_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    approved_by UUID NULL,
    approved_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (asset_id, version)
);

CREATE INDEX idx_asset_versions_asset ON asset_versions(asset_id);
CREATE INDEX idx_asset_versions_status ON asset_versions(status);
CREATE INDEX idx_asset_versions_version ON asset_versions(asset_id, version);
CREATE INDEX idx_asset_versions_created_at ON asset_versions(created_at DESC);

-- ============================================
-- ASSET FILES
-- ============================================
CREATE TABLE asset_files (
    file_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    version_id UUID NOT NULL REFERENCES asset_versions(version_id) ON DELETE CASCADE,
    storage_uri TEXT NOT NULL CHECK (length(storage_uri) > 0),
    storage_backend VARCHAR(16) NOT NULL DEFAULT 'local' CHECK (storage_backend IN ('local', 's3', 'r2')),
    mime_type VARCHAR(128) NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    checksum_sha256 CHAR(64) NOT NULL CHECK (length(checksum_sha256) = 64),
    role VARCHAR(32) NOT NULL CHECK (role IN (
        'source', 'preview', 'thumbnail', 'rig', 'atlas', 'export', 'metadata'
    )),
    technical_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_asset_files_version ON asset_files(version_id);
CREATE INDEX idx_asset_files_role ON asset_files(version_id, role);
CREATE INDEX idx_asset_files_checksum ON asset_files(checksum_sha256);

-- ============================================
-- ASSET DEPENDENCIES (Directed Acyclic Graph)
-- ============================================
CREATE TABLE asset_dependencies (
    source_asset_version_id UUID NOT NULL REFERENCES asset_versions(version_id) ON DELETE CASCADE,
    target_asset_version_id UUID NOT NULL REFERENCES asset_versions(version_id) ON DELETE CASCADE,
    dependency_type VARCHAR(32) NOT NULL DEFAULT 'requires'
        CHECK (dependency_type IN ('requires', 'references', 'extends', 'replaces')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source_asset_version_id, target_asset_version_id)
);

-- Prevent self-dependency
ALTER TABLE asset_dependencies
ADD CONSTRAINT chk_no_self_dependency
CHECK (source_asset_version_id <> target_asset_version_id);

CREATE INDEX idx_asset_deps_source ON asset_dependencies(source_asset_version_id);
CREATE INDEX idx_asset_deps_target ON asset_dependencies(target_asset_version_id);

-- ============================================
-- MATERIALIZED VIEW: Dependency Closure
-- ============================================
CREATE MATERIALIZED VIEW asset_dependency_closure AS
WITH RECURSIVE closure AS (
    SELECT source_asset_version_id AS ancestor_version_id,
           target_asset_version_id AS descendant_version_id,
           1 AS depth
    FROM asset_dependencies
    UNION ALL
    SELECT c.ancestor_version_id, d.target_asset_version_id, c.depth + 1
    FROM closure c
    JOIN asset_dependencies d ON d.source_asset_version_id = c.descendant_version_id
)
SELECT DISTINCT ancestor_version_id, descendant_version_id, MIN(depth) AS depth
FROM closure
GROUP BY ancestor_version_id, descendant_version_id;

CREATE UNIQUE INDEX idx_dep_closure ON asset_dependency_closure (ancestor_version_id, descendant_version_id);

-- ============================================
-- RENDER JOBS
-- ============================================
CREATE TABLE render_jobs (
    job_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    scene_id UUID NULL REFERENCES scenes(scene_id) ON DELETE SET NULL,
    renderer_id VARCHAR(64) NOT NULL DEFAULT 'remotion',
    profile_name VARCHAR(32) NOT NULL DEFAULT 'preview',
    status VARCHAR(32) NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    priority INTEGER NOT NULL DEFAULT 0 CHECK (priority >= 0),
    input_hash CHAR(64) NOT NULL, -- SHA-256 of scene + assets + profile for cache lookup
    output_uri TEXT NULL,
    frames_total INTEGER NULL CHECK (frames_total > 0),
    frames_completed INTEGER NOT NULL DEFAULT 0 CHECK (frames_completed >= 0),
    error_message TEXT NULL,
    error_code VARCHAR(32) NULL,
    started_at TIMESTAMPTZ NULL,
    completed_at TIMESTAMPTZ NULL,
    celery_task_id VARCHAR(255) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_render_jobs_project ON render_jobs(project_id);
CREATE INDEX idx_render_jobs_scene ON render_jobs(scene_id);
CREATE INDEX idx_render_jobs_status ON render_jobs(status);
CREATE INDEX idx_render_jobs_input_hash ON render_jobs(input_hash);
CREATE INDEX idx_render_jobs_created_at ON render_jobs(created_at DESC);
CREATE INDEX idx_render_jobs_priority ON render_jobs(priority DESC, created_at ASC);

-- ============================================
-- RENDER ARTIFACTS
-- ============================================
CREATE TABLE render_artifacts (
    artifact_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id UUID NOT NULL REFERENCES render_jobs(job_id) ON DELETE CASCADE,
    artifact_type VARCHAR(32) NOT NULL CHECK (artifact_type IN (
        'preview', 'final', 'thumbnail', 'contact_sheet', 'log', 'metrics'
    )),
    storage_uri TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes >= 0),
    checksum_sha256 CHAR(64) NOT NULL,
    duration_seconds NUMERIC(10, 3) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_render_artifacts_job ON render_artifacts(job_id);
CREATE INDEX idx_render_artifacts_type ON render_artifacts(job_id, artifact_type);

-- ============================================
-- APPROVALS (Version-Specific)
-- ============================================
CREATE TABLE approvals (
    approval_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    object_type VARCHAR(32) NOT NULL CHECK (object_type IN (
        'project', 'asset', 'asset_version', 'scene', 'sequence', 'render_job'
    )),
    object_id UUID NOT NULL,
    object_version VARCHAR(32) NULL, -- For asset_version approvals
    decision VARCHAR(16) NOT NULL CHECK (decision IN ('approved', 'rejected', 'changes_requested')),
    requested_by UUID NOT NULL,
    decided_by UUID NULL,
    comments TEXT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ NULL
);

CREATE INDEX idx_approvals_object ON approvals(object_type, object_id);
CREATE INDEX idx_approvals_decision ON approvals(decision);
CREATE INDEX idx_approvals_requested_at ON approvals(requested_at DESC);

-- ============================================
-- PROJECT EVENTS (Immutable Audit Trail)
-- ============================================
CREATE TABLE project_events (
    event_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    event_type VARCHAR(64) NOT NULL,
    event_category VARCHAR(32) NOT NULL DEFAULT 'system'
        CHECK (event_category IN ('system', 'user', 'render', 'approval', 'security')),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    actor_id UUID NULL,
    actor_ip VARCHAR(45) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_project_events_project ON project_events(project_id, created_at DESC);
CREATE INDEX idx_project_events_type ON project_events(event_type);
CREATE INDEX idx_project_events_category ON project_events(event_category);

-- ============================================
-- STYLE PROFILES (Visual Consistency Reference)
-- ============================================
CREATE TABLE style_profiles (
    style_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    color_palette JSONB NOT NULL DEFAULT '{}'::jsonb,
    typography JSONB NOT NULL DEFAULT '{}'::jsonb,
    stroke_weights JSONB NOT NULL DEFAULT '{}'::jsonb,
    easing_defaults JSONB NOT NULL DEFAULT '{}'::jsonb,
    camera_grammar JSONB NOT NULL DEFAULT '{}'::jsonb,
    transition_rules JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_style_profiles_project ON style_profiles(project_id);

-- ============================================
-- CHARACTER IDENTITIES (Persistent Character Records)
-- ============================================
CREATE TABLE character_identities (
    character_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    asset_id UUID NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    age_range VARCHAR(32) NULL,
    gender VARCHAR(32) NULL,
    cultural_background VARCHAR(64) NULL,
    visual_attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    clothing_style JSONB NOT NULL DEFAULT '{}'::jsonb,
    movement_style JSONB NOT NULL DEFAULT '{}'::jsonb,
    relationships JSONB NOT NULL DEFAULT '{}'::jsonb,
    approved_visual_references JSONB NOT NULL DEFAULT '[]'::jsonb,
    version_history JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_character_identities_asset ON character_identities(asset_id);

-- ============================================
-- TRIGGERS: updated_at
-- ============================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_projects_updated_at BEFORE UPDATE ON projects
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_sequences_updated_at BEFORE UPDATE ON sequences
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_scenes_updated_at BEFORE UPDATE ON scenes
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_assets_updated_at BEFORE UPDATE ON assets
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_asset_versions_updated_at BEFORE UPDATE ON asset_versions
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_render_jobs_updated_at BEFORE UPDATE ON render_jobs
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_style_profiles_updated_at BEFORE UPDATE ON style_profiles
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_character_identities_updated_at BEFORE UPDATE ON character_identities
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### 5.3 Repository Pattern (Every Method)

```
ProjectRepository:
  - create(project_data) -> Project
  - get_by_id(project_id) -> Project | None
  - get_by_slug(slug) -> Project | None
  - list_by_owner(owner_id, filters) -> List[Project]
  - update(project_id, updates) -> Project
  - archive(project_id) -> None
  - delete(project_id) -> None (soft delete via deleted_at)
  - increment_version(project_id) -> None

SequenceRepository:
  - create(project_id, sequence_data) -> Sequence
  - get_by_id(sequence_id) -> Sequence | None
  - list_by_project(project_id, ordering) -> List[Sequence]
  - update(sequence_id, updates) -> Sequence
  - delete(sequence_id) -> None

SceneRepository:
  - create(sequence_id, scene_data, vsdl_document) -> Scene
  - get_by_id(scene_id) -> Scene | None
  - list_by_sequence(sequence_id, status_filter) -> List[Scene]
  - update_vsdl(scene_id, vsdl_document, validation_errors) -> Scene
  - update_status(scene_id, status) -> Scene
  - approve(scene_id, approved_by) -> Scene
  - get_pending_approval() -> List[Scene]

AssetRepository:
  - create(project_id, asset_data) -> Asset
  - get_by_id(asset_id) -> Asset | None
  - list_by_project(project_id, type_filter) -> List[Asset]
  - get_current_version(asset_id) -> AssetVersion | None
  - update_status(asset_id, status) -> Asset

AssetVersionRepository:
  - create(asset_id, version_data) -> AssetVersion
  - get_by_id(version_id) -> AssetVersion | None
  - get_by_asset_and_version(asset_id, version) -> AssetVersion | None
  - list_by_asset(asset_id) -> List[AssetVersion]
  - approve(version_id, approved_by) -> AssetVersion
  - deprecate(version_id) -> AssetVersion
  - get_approved_versions(asset_id) -> List[AssetVersion]

AssetFileRepository:
  - create(version_id, file_data) -> AssetFile
  - list_by_version(version_id, role_filter) -> List[AssetFile]
  - get_by_role(version_id, role) -> AssetFile | None
  - delete_by_version(version_id) -> None

ShotRepository:
  - create(scene_id, shot_data) -> Shot
  - list_by_scene(scene_id, ordering) -> List[Shot]
  - update(shot_id, updates) -> Shot
  - delete(shot_id) -> None

RenderJobRepository:
  - create(job_data) -> RenderJob
  - get_by_id(job_id) -> RenderJob | None
  - list_by_project(project_id, status_filter) -> List[RenderJob]
  - list_by_scene(scene_id) -> List[RenderJob]
  - get_by_input_hash(input_hash) -> RenderJob | None (cache lookup)
  - update_status(job_id, status, error) -> RenderJob
  - increment_progress(job_id, frames_completed) -> RenderJob
  - cancel(job_id) -> RenderJob

ApprovalRepository:
  - create(approval_data) -> Approval
  - get_by_id(approval_id) -> Approval | None
  - list_by_object(object_type, object_id) -> List[Approval]
  - get_latest_by_object(object_type, object_id) -> Approval | None
  - decide(approval_id, decision, decided_by, comments) -> Approval

ProjectEventRepository:
  - create(event_data) -> ProjectEvent
  - list_by_project(project_id, limit, offset) -> List[ProjectEvent]
```

---

## 6. VSDL Specification — v1.0

### 6.1 JSON Schema (Complete)

File: `schemas/vsdl/scene-1.0.0.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://pvse.dev/schemas/vsdl/scene-1.0.0.json",
  "title": "PVSE Scene Document",
  "description": "Renderer-independent scene description for programmatic visual storytelling",
  "type": "object",
  "required": ["schema_version", "project_id", "scene_id", "canvas", "shots"],
  "properties": {
    "schema_version": {
      "const": "1.0.0",
      "description": "VSDL schema version identifier"
    },
    "project_id": {
      "type": "string",
      "format": "uuid",
      "description": "Project identifier"
    },
    "sequence_id": {
      "type": "string",
      "format": "uuid",
      "description": "Optional sequence identifier"
    },
    "scene_id": {
      "type": "string",
      "format": "uuid",
      "description": "Scene identifier"
    },
    "canvas": {
      "type": "object",
      "required": ["width", "height", "frame_rate"],
      "properties": {
        "width": { "type": "integer", "minimum": 1, "maximum": 7680 },
        "height": { "type": "integer", "minimum": 1, "maximum": 4320 },
        "frame_rate": { "type": "integer", "enum": [24, 30, 60] },
        "background_color": {
          "type": "string",
          "pattern": "^#[0-9a-fA-F]{6}$",
          "default": "#000000"
        },
        "pixel_aspect_ratio": { "type": "number", "minimum": 0.1, "maximum": 10.0, "default": 1.0 }
      },
      "additionalProperties": false
    },
    "duration_frames": {
      "type": "integer",
      "minimum": 1,
      "description": "Total frame count for the scene"
    },
    "environment": {
      "type": "object",
      "properties": {
        "asset_ref": { "$ref": "#/$defs/assetRef" },
        "layers": {
          "type": "array",
          "items": { "$ref": "#/$defs/layer" },
          "default": []
        }
      },
      "additionalProperties": false
    },
    "shots": {
      "type": "array",
      "minItems": 1,
      "items": { "$ref": "#/$defs/shot" }
    },
    "audio_cues": {
      "type": "array",
      "items": { "$ref": "#/$defs/audioCue" },
      "default": []
    },
    "constraints": {
      "type": "array",
      "items": { "$ref": "#/$defs/constraint" },
      "default": []
    },
    "metadata": {
      "type": "object",
      "properties": {
        "title": { "type": "string" },
        "description": { "type": "string" },
        "created_by": { "type": "string" },
        "created_at": { "type": "string", "format": "date-time" },
        "tags": { "type": "array", "items": { "type": "string" } }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": false,
  "$defs": {
    "assetRef": {
      "type": "object",
      "required": ["asset_id", "version"],
      "properties": {
        "asset_id": { "type": "string", "format": "uuid" },
        "version": { "type": "string", "pattern": "^v\\d+\\.\\d+\\.\\d+$" },
        "transform": { "$ref": "#/$defs/transform2D" },
        "z_index": { "type": "integer", "default": 0 },
        "opacity": { "type": "number", "minimum": 0, "maximum": 1, "default": 1 },
        "blend_mode": {
          "enum": ["normal", "multiply", "screen", "overlay", "darken", "lighten"],
          "default": "normal"
        },
        "mask": { "$ref": "#/$defs/assetRef" }
      },
      "additionalProperties": false
    },
    "transform2D": {
      "type": "object",
      "properties": {
        "position": { "$ref": "#/$defs/normalizedPoint" },
        "rotation": { "type": "number", "default": 0 },
        "scale": {
          "type": "object",
          "properties": {
            "x": { "type": "number", "minimum": 0.001, "default": 1.0 },
            "y": { "type": "number", "minimum": 0.001, "default": 1.0 }
          },
          "additionalProperties": false
        },
        "anchor": { "$ref": "#/$defs/normalizedPoint" }
      },
      "additionalProperties": false
    },
    "normalizedPoint": {
      "type": "object",
      "required": ["x", "y"],
      "properties": {
        "x": { "type": "number", "minimum": 0, "maximum": 1 },
        "y": { "type": "number", "minimum": 0, "maximum": 1 }
      },
      "additionalProperties": false
    },
    "shot": {
      "type": "object",
      "required": ["shot_id", "start_frame", "end_frame", "camera", "layers"],
      "properties": {
        "shot_id": { "type": "string", "format": "uuid" },
        "start_frame": { "type": "integer", "minimum": 0 },
        "end_frame": { "type": "integer", "minimum": 1 },
        "camera": { "$ref": "#/$defs/camera" },
        "layers": {
          "type": "array",
          "items": { "$ref": "#/$defs/layerInstance" },
          "minItems": 1
        },
        "audio_overrides": {
          "type": "array",
          "items": { "$ref": "#/$defs/audioCue" }
        }
      },
      "additionalProperties": false
    },
    "camera": {
      "type": "object",
      "required": ["type"],
      "properties": {
        "type": { "enum": ["orthographic", "perspective"] },
        "transform": { "$ref": "#/$defs/transform2D" },
        "movement": { "$ref": "#/$defs/cameraMovement" },
        "field_of_view": { "type": "number", "minimum": 1, "maximum": 179, "default": 60 },
        "near_clip": { "type": "number", "minimum": 0.001, "default": 0.1 },
        "far_clip": { "type": "number", "minimum": 0.1, "default": 1000.0 }
      },
      "additionalProperties": false
    },
    "cameraMovement": {
      "type": "object",
      "properties": {
        "type": {
          "enum": ["static", "pan", "zoom", "push_in", "pull_out", "orbit", "track", "shake"]
        },
        "target_layer_id": { "type": "string" },
        "keyframes": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["frame"],
            "properties": {
              "frame": { "type": "integer", "minimum": 0 },
              "transform": { "$ref": "#/$defs/transform2D" },
              "easing": { "$ref": "#/$defs/easing" },
              "hold_frames": { "type": "integer", "minimum": 0, "default": 0 }
            },
            "additionalProperties": false
          },
          "minItems": 1
        },
        "constraints": {
          "type": "array",
          "items": { "$ref": "#/$defs/cameraConstraint" }
        }
      },
      "additionalProperties": false
    },
    "cameraConstraint": {
      "type": "object",
      "required": ["type"],
      "properties": {
        "type": { "enum": ["keep_in_frame", "bounds", "follow", "lead", "lock_offset"] },
        "target_layer_id": { "type": "string" },
        "parameters": { "type": "object" }
      },
      "additionalProperties": false
    },
    "layerInstance": {
      "type": "object",
      "required": ["layer_id", "asset_ref"],
      "properties": {
        "layer_id": { "type": "string", "minLength": 1 },
        "asset_ref": { "$ref": "#/$defs/assetRef" },
        "animations": {
          "type": "array",
          "items": { "$ref": "#/$defs/animationTrack" },
          "default": []
        },
        "opacity": { "type": "number", "minimum": 0, "maximum": 1, "default": 1 },
        "blend_mode": {
          "enum": ["normal", "multiply", "screen", "overlay", "darken", "lighten"],
          "default": "normal"
        },
        "mask": { "$ref": "#/$defs/assetRef" },
        "visible": { "type": "boolean", "default": true },
        "clipping": { "type": "boolean", "default": false }
      },
      "additionalProperties": false
    },
    "animationTrack": {
      "type": "object",
      "required": ["property", "keyframes"],
      "properties": {
        "property": {
          "type": "string",
          "enum": [
            "transform.position.x", "transform.position.y",
            "transform.rotation", "transform.scale.x", "transform.scale.y",
            "transform.anchor.x", "transform.anchor.y",
            "opacity", "camera.zoom", "camera.position.x", "camera.position.y",
            "camera.rotation", "field_of_view"
          ]
        },
        "keyframes": {
          "type": "array",
          "minItems": 2,
          "items": {
            "type": "object",
            "required": ["frame", "value"],
            "properties": {
              "frame": { "type": "integer", "minimum": 0 },
              "value": { "oneOf": [ { "type": "number" }, { "type": "string" }, { "type": "boolean" } ] },
              "easing": { "$ref": "#/$defs/easing" },
              "hold_frames": { "type": "integer", "minimum": 0, "default": 0 }
            },
            "additionalProperties": false
          }
        },
        "loop": { "type": "boolean", "default": false },
        "loop_start_frame": { "type": "integer", "minimum": 0, "default": 0 }
      },
      "additionalProperties": false
    },
    "audioCue": {
      "type": "object",
      "required": ["asset_id", "start_frame"],
      "properties": {
        "asset_id": { "type": "string", "format": "uuid" },
        "start_frame": { "type": "integer", "minimum": 0 },
        "duration_frames": { "type": "integer", "minimum": 1 },
        "volume": { "type": "number", "minimum": 0, "maximum": 2, "default": 1.0 },
        "fade_in_frames": { "type": "integer", "minimum": 0, "default": 0 },
        "fade_out_frames": { "type": "integer", "minimum": 0, "default": 0 },
        "pan": { "type": "number", "minimum": -1, "maximum": 1, "default": 0 },
        "loop": { "type": "boolean", "default": false }
      },
      "additionalProperties": false
    },
    "constraint": {
      "type": "object",
      "required": ["type"],
      "properties": {
        "type": {
          "enum": ["attach", "face", "ground", "within_bounds", "no_overlap", "z_order"]
        },
        "source_layer_id": { "type": "string" },
        "target_layer_id": { "type": "string" },
        "parameters": { "type": "object" },
        "enabled": { "type": "boolean", "default": true }
      },
      "additionalProperties": false
    },
    "easing": {
      "oneOf": [
        { "enum": ["linear", "ease_in", "ease_out", "ease_in_out", "spring", "bounce", "elastic"] },
        { "type": "array", "minItems": 4, "maxItems": 4, "items": { "type": "number" } }
      ]
    },
    "layer": {
      "type": "object",
      "required": ["layer_id", "asset_ref"],
      "properties": {
        "layer_id": { "type": "string", "minLength": 1 },
        "asset_ref": { "$ref": "#/$defs/assetRef" },
        "z_index": { "type": "integer", "default": 0 },
        "visible": { "type": "boolean", "default": true }
      },
      "additionalProperties": false
    }
  }
}
```

### 6.2 Semantic Validation Rules (SV-001 to SV-015)

| Code | Rule | Error Message |
|------|------|---------------|
| SV-001 | ASSET_NOT_FOUND | Asset `{asset_id}` version `{version}` does not exist in registry |
| SV-002 | VERSION_NOT_APPROVED | Asset `{asset_id}` version `{version}` is not approved (status: `{status}`) |
| SV-003 | FRAME_RANGE_INVALID | Shot `{shot_id}`: start_frame ({start}) must be < end_frame ({end}) |
| SV-004 | FRAME_OUT_OF_SCENE_BOUNDS | Shot `{shot_id}`: end_frame ({end}) exceeds scene duration ({duration}) |
| SV-005 | LAYER_Z_CONFLICT | Shot `{shot_id}`: layers `{id1}` and `{id2}` share z_index {z} |
| SV-006 | KEYFRAME_OUT_OF_BOUNDS | Animation keyframe at frame {f} outside shot range [{start}, {end}] |
| SV-007 | KEYFRAME_NOT_SORTED | Animation keyframes for property `{p}` must be sorted by frame ascending |
| SV-008 | DUPLICATE_KEYFRAME | Duplicate keyframe at frame {f} for property `{p}` |
| SV-009 | CAMERA_TARGET_MISSING | Camera movement `{type}` requires valid target_layer_id |
| SV-010 | CONSTRAINT_UNRESOLVABLE | Constraint `{type}` references non-existent layer `{layer_id}` |
| SV-011 | AUDIO_ASSET_TYPE_MISMATCH | Audio cue references asset `{id}` which is not type `audio` |
| SV-012 | AUDIO_FRAME_RANGE_INVALID | Audio cue start_frame ({s}) + duration ({d}) exceeds scene duration |
| SV-013 | SHOT_OVERLAP | Shot `{id1}` overlaps with shot `{id2}` on frame {f} |
| SV-014 | CIRCULAR_DEPENDENCY | Asset `{id1}` has circular dependency through `{id2}` → `{id3}` |
| SV-015 | ASSET_TYPE_MISMATCH | Layer `{layer_id}` references asset `{id}` of type `{t}`, expected `{expected}` |

### 6.3 VSDL Compiler (VSDL → Remotion IR)

Input: Validated VSDL document + Asset file resolutions  
Output: Remotion composition props (TypeScript) + Render manifest

```
compile_vsdl(scene_vsdl, asset_registry) -> RemotionIR {
  1. Resolve all asset_refs to file paths via asset_registry
  2. Validate all referenced assets exist and are approved
  3. Build shot timeline: merge all shot frame ranges, check overlaps
  4. Generate Remotion Sequence component with:
     - <Composition> width, height, durationInFrames, fps
     - <Sequence> per shot with Layer components
     - Animation tracks converted to Remotion useSpring / useVideoConfig
     - Camera movement as animated transform on root container
  5. Compute input_hash = SHA-256(canonical_json(vsdl) + asset_file_checksums + renderer_version)
  6. Return { remotion_props, input_hash, render_manifest, warnings }
}
```

---

## 7. API Specification — Complete

### 7.1 OpenAPI 3.1 Overview

File: `docs/api/openapi.yaml`  
Base URL: `http://localhost:8000/api/v1`  
Authentication: API Key header `X-API-Key` (stubbed in Phase 0)

### 7.2 Complete Endpoint Catalog

| # | Method | Endpoint | Description | Auth | Phase |
|---|--------|----------|-------------|------|-------|
| 1 | POST | `/projects` | Create project | Yes | 0 |
| 2 | GET | `/projects/{id}` | Get project | Yes | 0 |
| 3 | PATCH | `/projects/{id}` | Update project settings | Yes | 0 |
| 4 | DELETE | `/projects/{id}` | Archive project (soft delete) | Yes | 0 |
| 5 | GET | `/projects` | List projects (with filters) | Yes | 0 |
| 6 | POST | `/projects/{id}/sequences` | Create sequence | Yes | 0 |
| 7 | GET | `/sequences/{id}` | Get sequence | Yes | 0 |
| 8 | PATCH | `/sequences/{id}` | Update sequence | Yes | 0 |
| 9 | DELETE | `/sequences/{id}` | Delete sequence | Yes | 0 |
| 10 | POST | `/sequences/{id}/scenes` | Create scene (validates VSDL) | Yes | 0 |
| 11 | GET | `/scenes/{id}` | Get scene (with VSDL) | Yes | 0 |
| 12 | PUT | `/scenes/{id}` | Replace scene VSDL (re-validates) | Yes | 0 |
| 13 | PATCH | `/scenes/{id}` | Partial scene update | Yes | 0 |
| 14 | DELETE | `/scenes/{id}` | Delete scene | Yes | 0 |
| 15 | POST | `/scenes/{id}/validate` | Validate VSDL only (no write) | Yes | 0 |
| 16 | POST | `/scenes/{id}/shots` | Add shot to scene | Yes | 0 |
| 17 | PUT | `/shots/{id}` | Update shot | Yes | 0 |
| 18 | DELETE | `/shots/{id}` | Delete shot | Yes | 0 |
| 19 | POST | `/assets` | Create asset | Yes | 0 |
| 20 | GET | `/assets/{id}` | Get asset with versions | Yes | 0 |
| 21 | PATCH | `/assets/{id}` | Update asset metadata | Yes | 0 |
| 22 | DELETE | `/assets/{id}` | Archive asset | Yes | 0 |
| 23 | POST | `/assets/{id}/versions` | Create asset version | Yes | 0 |
| 24 | GET | `/assets/{id}/versions/{version}` | Get specific asset version | Yes | 0 |
| 25 | PATCH | `/assets/{id}/versions/{version}` | Update version metadata | Yes | 0 |
| 26 | POST | `/assets/{id}/versions/{version}/approve` | Approve version | Yes | 0 |
| 27 | POST | `/assets/{id}/versions/{version}/deprecate` | Deprecate version | Yes | 0 |
| 28 | POST | `/assets/{id}/versions/{version}/files` | Add file to version | Yes | 0 |
| 29 | GET | `/assets/{id}/versions/{version}/files` | List files | Yes | 0 |
| 30 | POST | `/scenes/{id}/render` | Queue render job | Yes | 0 |
| 31 | GET | `/render-jobs/{id}` | Get render job status | Yes | 0 |
| 32 | GET | `/render-jobs` | List render jobs (with filters) | Yes | 0 |
| 33 | POST | `/render-jobs/{id}/cancel` | Cancel render job | Yes | 0 |
| 34 | GET | `/render-jobs/{id}/artifacts` | List render artifacts | Yes | 0 |
| 35 | GET | `/render-jobs/{id}/artifacts/{artifact_id}/download` | Download artifact | Yes | 0 |
| 36 | POST | `/approvals` | Request approval | Yes | 0 |
| 37 | GET | `/approvals/{id}` | Get approval | Yes | 0 |
| 38 | POST | `/approvals/{id}/decide` | Decide approval | Yes | 0 |
| 39 | GET | `/projects/{id}/events` | List project events (audit) | Yes | 0 |
| 40 | GET | `/health` | Health check | No | 0 |
| 41 | GET | `/version` | API version info | No | 0 |

### 7.3 Request/Response Schemas (Key Examples)

**Create Scene:**
```http
POST /api/v1/sequences/{sequence_id}/scenes
Content-Type: application/json
X-API-Key: pvse_live_...

{
  "title": "Battlefield Intro",
  "duration_frames": 540,
  "frame_rate": 30,
  "canvas_width": 1920,
  "canvas_height": 1080,
  "background_color": "#000000",
  "vsdl_document": { ... validated VSDL ... },
  "vsdl_version": "1.0.0"
}
```

**Response 201:**
```json
{
  "scene_id": "550e8400-e29b-41d4-a716-446655440000",
  "sequence_id": "550e8400-e29b-41d4-a716-446655440001",
  "title": "Battlefield Intro",
  "duration_frames": 540,
  "frame_rate": 30,
  "canvas_width": 1920,
  "canvas_height": 1080,
  "status": "draft",
  "vsdl_version": "1.0.0",
  "validation_errors": [],
  "created_at": "2026-12-15T10:00:00Z",
  "updated_at": "2026-12-15T10:00:00Z"
}
```

**Queue Render:**
```http
POST /api/v1/scenes/{scene_id}/render
Content-Type: application/json

{
  "renderer_id": "remotion",
  "profile_name": "preview",
  "priority": 5
}
```

**Response 202:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440002",
  "status": "queued",
  "input_hash": "sha256:abc123...",
  "estimated_start": "2026-12-15T10:00:05Z",
  "created_at": "2026-12-15T10:00:00Z"
}
```

**Render Job Status:**
```http
GET /api/v1/render-jobs/{job_id}
```

**Response 200:**
```json
{
  "job_id": "...",
  "project_id": "...",
  "scene_id": "...",
  "renderer_id": "remotion",
  "profile_name": "preview",
  "status": "running",
  "priority": 5,
  "input_hash": "sha256:...",
  "output_uri": null,
  "frames_total": 1800,
  "frames_completed": 450,
  "error_message": null,
  "error_code": null,
  "started_at": "2026-12-15T10:00:05Z",
  "completed_at": null,
  "progress_percent": 25.0,
  "created_at": "...",
  "updated_at": "..."
}
```

### 7.4 Error Response Format (RFC 7807)

```json
{
  "type": "https://pvse.dev/problems/vsdl-validation-failed",
  "title": "VSDL Validation Failed",
  "status": 400,
  "detail": "Scene document failed semantic validation",
  "instance": "/api/v1/scenes/uuid",
  "errors": [
    {
      "code": "SV-002",
      "path": "shots[0].layers[2].asset_ref",
      "message": "Asset 550e8400... version v1.0.0 is not approved (status: draft)",
      "asset_id": "550e8400-...",
      "version": "v1.0.0"
    }
  ],
  "request_id": "req_abc123"
}
```

### 7.5 HTTP Status Code Usage

| Code | Usage |
|------|-------|
| 200 | Successful GET, PUT, PATCH |
| 201 | Successful POST (resource created) |
| 202 | Accepted (async job queued) |
| 204 | Successful DELETE |
| 400 | Validation error (bad VSDL, bad request body) |
| 401 | Unauthorized (missing/invalid API key) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Resource not found |
| 409 | Conflict (duplicate, already processing, version conflict) |
| 422 | Unprocessable entity (semantic validation) |
| 429 | Rate limited |
| 500 | Internal server error |
| 503 | Service unavailable (renderer down, queue full) |

---

## 8. Service Layer — Every Method

### 8.1 ProjectService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `create_project` | `(data: ProjectCreate) -> Project` | Validate slug uniqueness, create project record, emit `project.created` event |
| `get_project` | `(project_id: UUID) -> Project | None` | Fetch project with settings |
| `update_project` | `(project_id: UUID, data: ProjectUpdate) -> Project` | Update settings, emit `project.updated` |
| `archive_project` | `(project_id: UUID) -> None` | Soft delete, emit `project.archived` |
| `list_projects` | `(owner_id, filters, pagination) -> Page[Project]` | Filter by status, search by name |
| `export_project` | `(project_id: UUID) -> ExportBundle` | Gather all scenes, assets, VSDL, approvals into downloadable package |
| `get_project_events` | `(project_id, limit, offset) -> List[ProjectEvent]` | Audit trail |

### 8.2 AssetService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `create_asset` | `(project_id, data: AssetCreate) -> Asset` | Validate type, create asset record |
| `get_asset` | `(asset_id: UUID) -> AssetWithVersions` | Fetch asset with all versions |
| `create_asset_version` | `(asset_id, data: AssetVersionCreate, files: List[UploadFile]) -> AssetVersion` | Validate semver, store files, compute checksums |
| `approve_asset_version` | `(version_id: UUID, approved_by: UUID) -> AssetVersion` | Set status=approved, emit `asset_version.approved`, trigger dependency invalidation check |
| `deprecate_asset_version` | `(version_id: UUID) -> AssetVersion` | Set status=deprecated, emit `asset_version.deprecated` |
| `get_dependency_closure` | `(version_id: UUID) -> List[AssetVersion]` | Traverse DAG, return all transitive dependents |
| `invalidate_dependents` | `(version_id: UUID) -> List[SceneID]` | Find scenes using this asset version, mark renders stale |
| `list_assets` | `(project_id, type, status, pagination) -> Page[Asset]` | Filter and paginate |

### 8.3 SceneService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `create_scene` | `(sequence_id, data: SceneCreate) -> Scene` | Validate VSDL, store document, create shot entries |
| `get_scene` | `(scene_id: UUID) -> Scene | None` | Fetch scene with VSDL |
| `update_scene_vsdl` | `(scene_id: UUID, vsdl: dict) -> Scene` | Re-validate VSDL, update document, clear approval status |
| `validate_vsdl` | `(vsdl: dict, asset_registry) -> ValidationResult` | Structural + semantic validation, return error codes |
| `add_shot` | `(scene_id: UUID, shot_data: ShotCreate) -> Shot` | Validate frame range, check overlaps |
| `delete_scene` | `(scene_id: UUID) -> None` | Delete scene, associated shots, render jobs |
| `queue_render` | `(scene_id: UUID, render_request: RenderRequest) -> RenderJob` | Check input_hash cache, create job, enqueue to worker |

### 8.4 RenderService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `submit_render` | `(scene_id, profile, priority, renderer_id) -> RenderJob` | Compute input_hash, check cache, create job, enqueue |
| `get_render_status` | `(job_id: UUID) -> RenderJob | None` | Fetch job with progress |
| `cancel_render` | `(job_id: UUID) -> RenderJob` | Cancel if queued/running, cleanup sandbox |
| `get_render_artifacts` | `(job_id: UUID) -> List[RenderArtifact]` | List output files |
| `estimate_render` | `(scene_vsdl, profile) -> RenderEstimate` | Call adapter.estimate(), return cost/time estimate |
| `process_render_completion` | `(job_id, result: RenderResult) -> None` | Update job, store artifacts, emit `render.completed` |
| `process_render_failure` | `(job_id, error) -> None` | Update job status=failed, store error, emit `render.failed` |

### 8.5 ApprovalService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `request_approval` | `(object_type, object_id, object_version, requested_by) -> Approval` | Create approval record, emit `approval.requested` |
| `decide_approval` | `(approval_id, decision, decided_by, comments) -> Approval` | Update decision, emit `approval.decided`, cascade to dependents if approved |
| `get_pending_approvals` | `(project_id: UUID) -> List[Approval]` | All pending decisions |
| `check_approval_chain` | `(object_type, object_id) -> ApprovalStatus` | Verify all required approvals exist for downstream operations |

### 8.6 SandboxService

| Method | Signature | Responsibility |
|--------|-----------|----------------|
| `acquire_worker` | `() -> WorkerHandle | None` | Pop available worker from pool |
| `release_worker` | `(handle: WorkerHandle) -> None` | Return worker to pool, cleanup temp files |
| `execute_render` | `(job_id, remotion_props, profile, limits) -> RenderResult` | Spawn sandbox container, stream progress, enforce limits |
| `cancel_execution` | `(job_id: UUID) -> bool` | Kill sandbox process |
| `get_worker_pool_stats` | `() -> PoolStats` | Active workers, queued jobs, capacity |

---

## 9. Renderer Adapter Architecture

### 9.1 Adapter Interface (Python Abstract Base)

File: `src/pvse/renderer/interface.py`

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from pathlib import Path

@dataclass(frozen=True)
class RenderProfile:
    name: str
    width: int
    height: int
    frame_rate: int
    quality_preset: str
    enable_effects: bool
    enable_shadows: bool
    sample_rate: int = 48000

@dataclass(frozen=True)
class RenderEstimate:
    estimated_frames: int
    estimated_cpu_seconds: float
    peak_memory_mb: int
    temp_storage_mb: int
    supported: bool
    warnings: List[str]

@dataclass(frozen=True)
class RenderResult:
    job_id: str
    status: str  # completed | failed | cancelled
    output_uri: Optional[str]
    frames_rendered: int
    duration_seconds: float
    peak_memory_mb: int
    errors: List[str]
    warnings: List[str]
    metadata: Dict[str, Any]

class RendererAdapter(ABC):
    @property
    @abstractmethod
    def renderer_id(self) -> str: ...

    @property
    @abstractmethod
    def supported_profiles(self) -> List[str]: ...

    @property
    @abstractmethod
    def capabilities(self) -> Dict[str, Any]: ...

    @abstractmethod
    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Return unsupported feature descriptions; empty = fully supported"""

    @abstractmethod
    def estimate(self, scene_doc: Dict[str, Any], profile: RenderProfile) -> RenderEstimate: ...

    @abstractmethod
    def compile(self, scene_doc: Dict[str, Any], asset_resolver: Callable) -> Dict[str, Any]:
        """Compile VSDL to renderer-specific intermediate representation"""

    @abstractmethod
    async def render_preview(self, job_id: str, compiled: Dict[str, Any], profile: RenderProfile, output_dir: Path) -> RenderResult: ...

    @abstractmethod
    async def render_final(self, job_id: str, compiled: Dict[str, Any], profile: RenderProfile, output_dir: Path) -> RenderResult: ...

    @abstractmethod
    async def cancel(self, job_id: str) -> bool: ...

    @abstractmethod
    async def get_status(self, job_id: str) -> RenderResult: ...

    @abstractmethod
    async def cleanup(self, job_id: str) -> None: ...
```

### 9.2 Remotion Adapter Implementation Plan

**Compilation (VSDL → Remotion TSX):**
```
Input: VSDL document + resolved asset file paths
Output: {
  composition_code: string,  // TSX source
  props_json: string,        // Serialized scene props
  asset_map: Dict[asset_id+version, file_path],
  estimated_frames: int
}
```

**Remotion Component Structure (Generated):**
```tsx
// Generated per scene - not hand-written
import { Composition, Sequence, useVideoConfig } from 'remotion';

export const SceneComposition = (props: SceneProps) => {
  const { scene, assets, profile } = props;
  const { durationInFrames, fps } = useVideoConfig();

  return (
    <Composition
      id="scene"
      width={scene.canvas.width}
      height={scene.canvas.height}
      durationInFrames={scene.duration_frames}
      fps={scene.canvas.frame_rate}
    >
      {scene.shots.map(shot => (
        <ShotLayer key={shot.shot_id} shot={shot} assets={assets} />
      ))}
    </Composition>
  );
};
```

**Rendering Execution:**
1. Write compiled TSX + props to sandbox temp directory
2. `npm install` remotion dependencies (pre-bundled in image)
3. `npx remotion render --props props.json --output output.mp4`
4. Stream FFmpeg progress via stdout parsing
5. On completion, move output to object storage, compute checksum

### 9.3 Renderer Selection Algorithm

```python
def select_renderer(
    scene_doc: Dict[str, Any],
    profile: RenderProfile,
    available_adapters: List[RendererAdapter]
) -> tuple[RendererAdapter, List[str]]:
    """
    Returns (best_adapter, warnings)
    Warnings: unsupported features that adapter will approximate
    """
    candidates = []
    for adapter in available_adapters:
        if profile.name not in adapter.supported_profiles:
            continue
        unsupported = adapter.validate(scene_doc)
        score = _score_adapter(adapter, scene_doc, profile, unsupported)
        candidates.append((score, adapter, unsupported))
    
    if not candidates:
        raise RendererError("No renderer supports this scene/profile combination")
    
    candidates.sort(key=lambda x: x[0], reverse=True)
    best_score, best_adapter, warnings = candidates[0]
    
    if best_score < MINIMUM_ACCEPTABLE_SCORE:
        raise RendererError(f"Best renderer score {best_score} below threshold")
    
    return best_adapter, warnings
```

### 9.4 Content-Addressable Cache

```
cache_key = SHA-256(
    canonical_json(vsdl_document) +
    ":" +
    sha256(concatenated_asset_file_checksums) +
    ":" +
    renderer_id +
    ":" +
    renderer_version +
    ":" +
    profile_name
)

Cache lookup:
  1. Check render_jobs table for existing job with same input_hash and status=completed
  2. If found, return cached output_uri (no re-render)
  3. If not found, create new render job
```

---

## 10. Sandbox & Security Model

### 10.1 Threat Model

| Threat | Asset | Mitigation |
|--------|-------|------------|
| Arbitrary code execution | Remotion bundle executes Node.js code | No `eval`/`exec`; only pre-compiled bundles from trusted compiler |
| Host filesystem escape | Container mounts assets read-only | Chroot + read-only bind mounts; output to tmpfs only |
| Network exfiltration | Renderer could phone home | No network namespace; egress blocked via iptables |
| Resource exhaustion | CPU, memory, disk, PIDs | cgroups v2 limits per worker |
| Supply chain | Malicious npm package | Renderer image built in CI; dependencies pinned; signature verification |
| Privilege escalation | Container breakout | Non-root user; seccomp profile; AppArmor |
| Render DoS | Infinite loop in animation | Wall time limit (30 min preview, 4 hr master) |

### 10.2 Sandbox Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Host (FastAPI Worker)                     │
│  ┌─────────────────┐                                          │
│  │  Sandbox Service │  Manages worker pool, limits, lifecycle │
│  └─────────┬────────┘                                          │
│            │                                                   │
│  ┌─────────▼─────────┐   ┌─────────────────┐                  │
│  │  Worker Pool       │◄──│  Redis Queue    │  Render jobs    │
│  │  (N containers)   │   │  (Celery/RQ)    │                   │
│  └─────────┬─────────┘   └─────────────────┘                  │
│            │                                                   │
│  ┌─────────▼─────────┐   ┌─────────────────┐                  │
│  │ Container #1       │   │ Container #N    │  Isolated       │
│  │ ├─ Node.js (ro)   │   │ ├─ Node.js (ro) │                 │
│  │ ├─ Remotion (ro)  │   │ ├─ Remotion (ro)│                 │
│  │ ├─ Assets (ro)    │   │ ├─ Assets (ro)  │                 │
│  │ ├─ Output (rw)    │   │ ├─ Output (rw)  │                 │
│  │ └─ cgroups limit  │   │ └─ cgroups limit│                 │
│  └───────────────────┘   └─────────────────┘                  │
└─────────────────────────────────────────────────────────────┘
```

### 10.3 Dockerfile.renderer

```dockerfile
FROM node:20-alpine AS base

# System dependencies for Chromium (Remotion uses Puppeteer)
RUN apk add --no-cache \
    chromium \
    nss \
    freetype \
    harfbuzz \
    ca-certificates \
    ttf-freefont \
    fontconfig \
    && rm -rf /var/cache/apk/*

# Tell Puppeteer to skip Chrome install
ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser

WORKDIR /app

# Pre-install Remotion and dependencies (layer caching)
COPY package*.json ./
RUN npm ci --omit=dev --ignore-scripts

# Create non-root user
RUN addgroup -S pvse && adduser -S pvse -G pvse
USER pvse

# Entry point: render-worker.js receives job via stdin/message
ENTRYPOINT ["node", "render-worker.js"]
```

### 10.4 Resource Limits (per worker)

| Resource | Limit | Enforcement |
|----------|-------|-------------|
| CPU | 2 cores (configurable via `PVSE_SANDBOX_CPU_LIMIT`) | cgroups v2 `cpu.max` |
| Memory | 4 GB (configurable via `PVSE_SANDBOX_MEMORY_LIMIT`) | cgroups v2 `memory.max` |
| PIDs | 100 | cgroups v2 `pids.max` |
| Disk (tmpfs) | 2 GB | tmpfs mount size |
| Wall time | 30 min (preview), 4 hr (master) | Worker-side timeout + Celery revoke |
| Network | Disabled | Container `--network none` |
| Host filesystem | Read-only assets mount | Bind mount `/app/assets` as `ro` |
| Output directory | Write-only tmpfs | `/app/output` mounted as tmpfs |

### 10.5 Security Middleware (FastAPI)

```python
# Rate limiting: 100 requests/minute per API key
# Request size limit: 50 MB for VSDL uploads
# API key validation: header X-API-Key, checked against projects table
# CORS: restrictive, configured origins only
# Security headers: X-Content-Type-Options: nosniff, X-Frame-Options: DENY
```

---

## 11. CI/CD Pipeline — Every Stage

### 11.1 GitHub Actions Workflow (`.github/workflows/ci.yml`)

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

env:
  PYTHON_VERSION: "3.13"
  NODE_VERSION: "20"

jobs:
  lint_typecheck:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - uses: actions/setup-node@v4
        with: {node-version: ${{ env.NODE_VERSION }}}
      - run: pip install ruff mypy
      - run: ruff check src/ tests/
      - run: ruff format --check src/ tests/
      - run: mypy --strict src/pvse/

  unit_tests:
    runs-on: ubuntu-latest
    needs: lint_typecheck
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - run: pip install -e ".[dev,test]"
      - run: pip install pytest pytest-asyncio hypothesis
      - run: pytest tests/unit -x --cov=src/pvse --cov-report=xml --cov-fail-under=90

  schema_tests:
    runs-on: ubuntu-latest
    needs: lint_typecheck
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - run: pip install -e ".[dev,test]"
      - run: pytest tests/schemas -x -q

  integration_tests:
    runs-on: ubuntu-latest
    needs: [unit_tests, schema_tests]
    services:
      postgres:
        image: pgvector/pgvector:pg16
        env: {POSTGRES_DB: pvse, POSTGRES_PASSWORD: pvse}
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U pvse"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      redis:
        image: redis:7-alpine
        ports: ["6379:6379"]
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - run: pip install -e ".[dev,test]"
      - run: pip install -e ".[renderer]"
      - run: alembic upgrade head
      - run: pytest tests/integration -x -q

  render_benchmark:
    runs-on: ubuntu-latest
    needs: integration_tests
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: ${{ env.NODE_VERSION }}}
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - run: pip install -e ".[dev,test,renderer]"
      - run: npm ci --prefix renderer/
      - run: pytest tests/benchmarks/render_benchmark.py -v
      - name: Upload benchmark artifacts
        uses: actions/upload-artifact@v4
        with:
          name: render-benchmark
          path: benchmark-results.json
          retention-days: 30

  security_scan:
    runs-on: ubuntu-latest
    needs: lint_typecheck
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: ${{ env.PYTHON_VERSION }}}
      - run: pip install bandit
      - run: bandit -r src/pvse --severity-level medium
      - run: npm install -g @trivy/scanner
      - run: trivy fs --severity HIGH,CRITICAL --exit-code 1 .

  build_images:
    runs-on: ubuntu-latest
    needs: [lint_typecheck, security_scan]
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with: {registry: ghcr.io}
      - run: docker build -t ghcr.io/${{ github.repository }}/api:${{ github.sha }} -f docker/Dockerfile.api .
      - run: docker build -t ghcr.io/${{ github.repository }}/renderer:${{ github.sha }} -f docker/Dockerfile.renderer .
      - run: docker push ghcr.io/${{ github.repository }}/api:${{ github.sha }}
      - run: docker push ghcr.io/${{ github.repository }}/renderer:${{ github.sha }}

  deploy_staging:
    runs-on: ubuntu-latest
    needs: [build_images, render_benchmark]
    if: github.ref == 'refs/heads/main'
    environment: staging
    steps:
      - uses: actions/checkout@v4
      - run: echo "Deploying to staging (placeholder for Helm/k8s)"
```

### 11.2 Quality Gates (Blocking)

| Gate | Tool | Threshold | Blocking |
|------|------|-----------|----------|
| Lint | Ruff | 0 errors | Yes |
| Format | Ruff | 0 diffs | Yes |
| Type Check | Mypy | 100% strict | Yes |
| Unit Coverage | Pytest + coverage | ≥90% | Yes |
| Schema Corpus | Pytest | 100% pass | Yes |
| Integration | Pytest | 100% pass | Yes |
| Render Benchmark | Pytest | ≤ baseline + 10% | Yes |
| Security Scan | Bandit | 0 HIGH/CRITICAL | Yes |
| Dependency Scan | Trivy | 0 HIGH/CRITICAL | Yes |

### 11.3 Render Baseline (Performance Gate)

| Metric | Baseline Value | Regression Threshold |
|--------|---------------|---------------------|
| Benchmark frames (60s @ 30fps) | 1800 | Must equal |
| Benchmark render time (1080p) | < 120 seconds | +10% max |
| Peak memory (1080p) | < 2048 MB | +10% max |
| Temp storage | < 500 MB | +10% max |

---

## 12. Testing Strategy — Every Test

### 12.1 Test Pyramid

```
                    ┌─────────────┐
                    │ E2E (3)     │  Full render pipeline benchmarks
                    ├─────────────┤
              ┌─────│ Integration │─────┐
              │     │ (25)        │     │  API + DB + Renderer + Queue
              │     ├─────────────┤     │
        ┌─────┼─────│ Unit (200+) │─────┼─────┐
        │     │     └─────────────┘     │     │
   VSDL    Asset      Compiler      Renderer   API
 Schema Registry (VSDL→IR) Adapter Contract
```

### 12.2 Unit Tests (200+)

| Module | Test File | Test Cases | Coverage Target |
|--------|-----------|------------|-----------------|
| VSDL Validator | `tests/unit/test_vsdl_validator.py` | Structural + semantic rules SV-001..SV-015 | 100% |
| VSDL Compiler | `tests/unit/test_vsdl_compiler.py` | VSDL → Remotion IR, edge cases | 100% |
| Asset Registry | `tests/unit/test_asset_registry.py` | CRUD, versioning, immutability | 100% |
| Dependency Graph | `tests/unit/test_dependency_graph.py` | DAG traversal, cycle detection, closure | 100% |
| Version Controller | `tests/unit/test_version_controller.py` | Semver validation, approval gating | 100% |
| Scene Service | `tests/unit/test_scene_service.py` | CRUD, shot overlap, frame bounds | 100% |
| Render Job | `tests/unit/test_render_job.py` | Queue, status, cache lookup, cancellation | 100% |
| Approval Service | `tests/unit/test_approval_service.py` | Request, decide, chain validation | 100% |
| Sandbox | `tests/unit/test_sandbox.py` | Worker pool, limits, cleanup (mocked) | 90% |
| API Routes | `tests/unit/test_api_routes.py` | Request/response, error formatting | 95% |
| Config | `tests/unit/test_config.py` | Environment variables, defaults | 100% |

### 12.3 Integration Tests (25)

| Test File | Scenario | Components |
|-----------|----------|------------|
| `tests/integration/test_project_lifecycle.py` | Create → archive → soft delete | API + DB |
| `tests/integration/test_asset_versioning.py` | Create version → approve → deprecate → use in scene | API + DB |
| `tests/integration/test_scene_vsdl_validation.py` | Submit valid/invalid VSDL → 201/422 | API + Validator |
| `tests/integration/test_render_job_queue.py` | Queue render → status polling → completion | API + Queue + Worker (mocked) |
| `tests/integration/test_dependency_invalidation.py` | Approve new asset version → check stale scenes | DB + Domain |
| `tests/integration/test_render_cache_hit.py` | Same input_hash → return cached job | API + DB |
| `tests/integration/test_approval_chain.py` | Request → decide → cascade to scenes | API + DB |
| `tests/integration/test_api_error_format.py` | All error types → RFC 7807 format | API |
| `tests/integration/test_database_migrations.py` | Fresh DB → alembic upgrade head → schema matches | DB |
| `tests/integration/test_concurrent_renders.py` | Multiple render jobs → worker pool limits | Queue + Worker |

### 12.4 Schema Corpus Tests (50+ cases)

File: `tests/schemas/test_vsdl_corpus.py`

```python
# Valid cases (should pass)
CORPUS_VALID = [
    "valid/minimal_scene.json",
    "valid/single_shot_static.json",
    "valid/two_shot_camera_move.json",
    "valid/character_animation.json",
    "valid/multiple_audio_cues.json",
    "valid/constraints_attach.json",
    "valid/maximum_canvas_4k.json",
    "valid/minimum_duration_1_frame.json",
]

# Invalid cases (should fail with specific error codes)
CORPUS_INVALID = [
    ("invalid/missing_asset_version.json", ["SV-001"]),
    ("invalid/unapproved_asset.json", ["SV-002"]),
    ("invalid/frame_range_reversed.json", ["SV-003"]),
    ("invalid/frame_out_of_bounds.json", ["SV-004"]),
    ("invalid/duplicate_z_index.json", ["SV-005"]),
    ("invalid/keyframe_out_of_bounds.json", ["SV-006"]),
    ("invalid/keyframe_not_sorted.json", ["SV-007"]),
    ("invalid/duplicate_keyframe.json", ["SV-008"]),
    ("invalid/camera_target_missing.json", ["SV-009"]),
    ("invalid/constraint_unresolvable.json", ["SV-010"]),
    ("invalid/audio_asset_type_mismatch.json", ["SV-011"]),
    ("invalid/audio_frame_range_invalid.json", ["SV-012"]),
    ("invalid/shot_overlap.json", ["SV-013"]),
    ("invalid/circular_dependency.json", ["SV-014"]),
    ("invalid/asset_type_mismatch.json", ["SV-015"]),
]

@pytest.mark.parametrize("path", CORPUS_VALID)
def test_vsdl_valid_cases(path): ...

@pytest.mark.parametrize("path,expected_codes", CORPUS_INVALID)
def test_vsdl_invalid_cases(path, expected_codes): ...
```

### 12.5 Property-Based Tests (Hypothesis)

File: `tests/unit/test_vsdl_properties.py`

```python
from hypothesis import given, strategies as st, settings
from pvse.domain.models import VsdlScene, validate_vsdl

# Generate random but structurally valid scenes
scene_strategy = st.builds(
    VsdlScene,
    schema_version=st.just("1.0.0"),
    project_id=st.uuids(),
    scene_id=st.uuids(),
    canvas=st.fixed_dictionaries({
        "width": st.integers(1920, 3840),
        "height": st.integers(1080, 2160),
        "frame_rate": st.sampled_from([24, 30, 60]),
    }),
    duration_frames=st.integers(1, 10800),
    shots=st.lists(shot_strategy, min_size=1, max_size=10),
)

@given(scene_strategy)
@settings(max_examples=1000)
def test_vsdl_roundtrip_is_idempotent(scene: VsdlScene):
    """Compile then re-parse must produce identical structure."""
    compiled = compile_vsdl(scene.model_dump())
    reparsed = parse_vsdl(compiled.model_dump())
    assert reparsed == scene

@given(scene_strategy)
@settings(max_examples=500)
def test_vsdl_validation_deterministic(scene: VsdlScene):
    """Same input always produces same validation result."""
    result1 = validate_vsdl(scene.model_dump())
    result2 = validate_vsdl(scene.model_dump())
    assert result1 == result2
```

### 12.6 Render Benchmark

File: `tests/benchmarks/render_benchmark.py`

```python
BENCHMARK_SCENE = "tests/fixtures/benchmark/arjuna_scene.vsdl.json"
BASELINE_SECONDS = 120.0  # 1080p, 60s, 30fps
REGRESSION_THRESHOLD = 1.10  # 10%

def test_render_benchmark(remotion_adapter, tmp_path):
    scene = load_vsdl(BENCHMARK_SCENE)
    profile = RenderProfile(
        name="preview", width=1920, height=1080,
        frame_rate=30, quality_preset="fast",
        enable_effects=True, enable_shadows=False
    )
    result = await remotion_adapter.render_final(
        job_id="bench", scene_doc=scene, profile=profile, output_dir=tmp_path
    )
    assert result.status == "completed"
    assert result.frames_rendered == 1800
    assert result.duration_seconds < BASELINE_SECONDS * REGRESSION_THRESHOLD
    assert result.peak_memory_mb < 2048
```

### 12.7 Coverage Requirements

| Metric | Target |
|--------|--------|
| Overall line coverage | ≥90% |
| VSDL Validator | 100% |
| VSDL Compiler | 100% |
| Asset Repository | 100% |
| API Routes | 95% |
| Sandbox Service | 90% (mocked container) |
| Render Adapter | 90% |

---

## 13. Observability — Metrics, Logs, Traces, Alerts

### 13.1 Prometheus Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `pvse_api_requests_total` | Counter | method, path, status_code | Total API requests |
| `pvse_api_request_duration_seconds` | Histogram | method, path | Request latency |
| `pvse_vsdl_validations_total` | Counter | result (valid/invalid), error_code | VSDL validations |
| `pvse_asset_versions_total` | Counter | type, status | Asset versions created |
| `pvse_render_jobs_total` | Counter | renderer, profile, status | Render jobs by outcome |
| `pvse_render_duration_seconds` | Histogram | renderer, profile | Render time |
| `pvse_render_frames_total` | Counter | renderer, status | Frames rendered |
| `pvse_cache_hits_total` | Counter | cache_type (render, asset) | Cache hits |
| `pvse_cache_misses_total` | Counter | cache_type | Cache misses |
| `pvse_sandbox_workers_active` | Gauge | pool | Active sandbox workers |
| `pvse_sandbox_workers_max` | Gauge | pool | Max sandbox workers |
| `pvse_db_connections_active` | Gauge | pool | Active DB connections |
| `pvse_queue_depth` | Gauge | queue_name | Jobs waiting |

### 13.2 Structured Logging (JSON)

```json
{
  "timestamp": "2026-12-15T10:00:00.123Z",
  "level": "INFO",
  "logger": "pvse.render.remotion",
  "trace_id": "trace_abc123",
  "span_id": "span_def456",
  "message": "Render job started",
  "job_id": "550e8400-...",
  "renderer": "remotion",
  "profile": "preview",
  "scene_id": "550e8400-...",
  "input_hash": "sha256:...",
  "estimated_frames": 1800
}
```

**Log Levels:**
- `DEBUG`: Detailed flow (frame progress, cache lookups)
- `INFO`: Business events (job created, scene approved, asset versioned)
- `WARNING`: Recoverable issues (cache miss, retry, slow render)
- `ERROR`: Failed operations (validation failure, render crash, DB error)
- `CRITICAL`: System degradation (sandbox exhausted, DB connection lost)

### 13.3 OpenTelemetry Tracing

| Span | Parent | Attributes |
|------|--------|-----------|
| `api.request` | root | http.method, http.route, http.status_code, api.key_hash |
| `api.validate_vsdl` | api.request | vsdl.scene_id, validation.result, error.count |
| `queue.enqueue` | api.request | queue.name, job.priority, job.id |
| `worker.acquire` | queue.enqueue | worker.id, pool.size |
| `compiler.run` | worker.acquire | scene.id, vsdl.version, asset.count |
| `sandbox.start` | compiler.run | container.id, image.digest |
| `renderer.render` | sandbox.start | renderer.id, profile.name, frame.count |
| `compositor.encode` | renderer.render | output.format, output.resolution |
| `api.response` | api.request | http.status_code, response.size_bytes |

### 13.4 Alerting Rules

```yaml
groups:
  - name: pvse.rules
    rules:
      - alert: RenderJobFailureRateHigh
        expr: |
          rate(pvse_render_jobs_total{status="failed"}[5m])
          / rate(pvse_render_jobs_total[5m]) > 0.05
        for: 5m
        labels: {severity: "warning"}
        annotations:
          summary: "Render job failure rate above 5%"

      - alert: SandboxWorkerExhausted
        expr: |
          pvse_sandbox_workers_active == pvse_sandbox_workers_max
        for: 2m
        labels: {severity: "critical"}
        annotations:
          summary: "Sandbox worker pool exhausted"

      - alert: RenderDurationRegression
        expr: |
          histogram_quantile(0.95, rate(pvse_render_duration_seconds_bucket[1h]))
          > 1.5 * on() scalar(baseline_render_duration_seconds)
        for: 10m
        labels: {severity: "warning"}

      - alert: DatabaseConnectionExhausted
        expr: |
          pvse_db_connections_active == 20
        for: 3m
        labels: {severity: "critical"}

      - alert: CacheHitRatioLow
        expr: |
          pvse_cache_hits_total / (pvse_cache_hits_total + pvse_cache_misses_total) < 0.8
        for: 15m
        labels: {severity: "warning"}
```

---

## 14. File Structure — Every File

```
pvse/
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── .pre-commit-config.yaml
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE (MIT)
├── Makefile
├── pyproject.toml
├── README.md
├── uv.lock
│
├── charts/
│   └── pvse/
│       ├── Chart.yaml
│       └── values.yaml
│
├── docker/
│   ├── Dockerfile.api
│   ├── Dockerfile.renderer
│   ├── Dockerfile.worker
│   ├── docker-compose.yml
│   └── docker-compose.test.yml
│
├── docs/
│   ├── adr/
│   │   ├── 0001-vsdl-renderer-independence.md
│   │   ├── 0002-immutable-asset-versions.md
│   │   ├── 0003-sandboxed-rendering.md
│   │   ├── 0004-database-choice-postgresql.md
│   │   └── 0005-remotion-as-primary-compositor.md
│   ├── api/
│   │   └── openapi.yaml
│   ├── guides/
│   │   ├── renderer-adapters.md
│   │   └── assets.md
│   ├── runbook/
│   │   └── deploy-local.md
│   └── spec/
│       └── vsdl-1.0.md
│
├── renderer/
│   ├── package.json
│   ├── package-lock.json
│   ├── remotion.config.ts
│   ├── src/
│   │   ├── render-worker.js
│   │   └── composition-template.tsx
│   └── tsconfig.json
│
├── schemas/
│   └── vsdl/
│       ├── scene-1.0.0.json
│       └── test-corpus/
│           ├── valid/
│           │   ├── minimal_scene.json
│           │   ├── single_shot_static.json
│           │   ├── two_shot_camera_move.json
│           │   ├── character_animation.json
│           │   ├── multiple_audio_cues.json
│           │   ├── constraints_attach.json
│           │   ├── maximum_canvas_4k.json
│           │   └── minimum_duration_1_frame.json
│           └── invalid/
│               ├── missing_asset_version.json
│               ├── unapproved_asset.json
│               ├── frame_range_reversed.json
│               ├── frame_out_of_bounds.json
│               ├── duplicate_z_index.json
│               ├── keyframe_out_of_bounds.json
│               ├── keyframe_not_sorted.json
│               ├── duplicate_keyframe.json
│               ├── camera_target_missing.json
│               ├── constraint_unresolvable.json
│               ├── audio_asset_type_mismatch.json
│               ├── audio_frame_range_invalid.json
│               ├── shot_overlap.json
│               ├── circular_dependency.json
│               └── asset_type_mismatch.json
│
├── src/
│   └── pvse/
│       ├── __init__.py
│       ├── api/
│       │   ├── __init__.py
│       │   ├── main.py              # FastAPI app, middleware, exception handlers
│       │   ├── deps.py              # Dependency injection (DB session, auth)
│       │   ├── errors.py            # RFC 7807 error handlers
│       │   ├── routes/
│       │   │   ├── __init__.py
│       │   │   ├── projects.py
│       │   │   ├── sequences.py
│       │   │   ├── scenes.py
│       │   │   ├── shots.py
│       │   │   ├── assets.py
│       │   │   ├── versions.py
│       │   │   ├── files.py
│       │   │   ├── render_jobs.py
│       │   │   ├── approvals.py
│       │   │   └── health.py
│       │   └── middleware/
│       │       ├── auth.py
│       │       ├── rate_limit.py
│       │       ├── tracing.py
│       │       └── logging.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── project_service.py
│       │   ├── asset_service.py
│       │   ├── scene_service.py
│       │   ├── render_service.py
│       │   ├── approval_service.py
│       │   ├── sandbox_service.py
│       │   ├── locks.py             # Distributed locks (Redis)
│       │   └── events.py            # Event emission
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── models.py            # Pydantic v2 models (generated from schema)
│       │   ├── vsdl/
│       │   │   ├── __init__.py
│       │   │   ├── validator.py     # JSON Schema + semantic rules
│       │   │   ├── compiler.py      # VSDL → Remotion IR
│       │   │   └── rules.py         # SV-001..SV-015
│       │   ├── registry/
│       │   │   ├── __init__.py
│       │   │   ├── asset_registry.py
│       │   │   ├── dependency_graph.py
│       │   │   └── version_controller.py
│       │   └── cache/
│       │       └── content_cache.py # Content-addressable cache
│       ├── renderer/
│       │   ├── __init__.py
│       │   ├── interface.py         # RendererAdapter ABC
│       │   ├── remotion/
│       │   │   ├── __init__.py
│       │   │   ├── adapter.py       # RemotionAdapter implementation
│       │   │   ├── compiler.py      # VSDL → Remotion TSX
│       │   │   └── resolver.py      # Asset path resolver
│       │   ├── selection.py         # Renderer selection algorithm
│       │   └── cache.py             # Render cache key computation
│       ├── sandbox/
│       │   ├── __init__.py
│       │   ├── worker_pool.py       # Container pool management
│       │   ├── container.py         # Docker/podman wrapper
│       │   ├── limits.py            # cgroups v2 limits
│       │   └── security.py          # Sandbox security context
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── db.py                # SQLAlchemy engine, session
│       │   ├── models.py            # SQLAlchemy ORM models
│       │   ├── migrations/          # Alembic versions/
│       │   │   └── env.py
│       │   └── repositories/
│       │       ├── __init__.py
│       │       ├── project_repository.py
│       │       ├── sequence_repository.py
│       │       ├── scene_repository.py
│       │       ├── shot_repository.py
│       │       ├── asset_repository.py
│       │       ├── asset_version_repository.py
│       │       ├── asset_file_repository.py
│       │       ├── render_job_repository.py
│       │       ├── approval_repository.py
│       │       └── project_event_repository.py
│       ├── queue/
│       │   ├── __init__.py
│       │   ├── tasks.py             # Celery/RQ task definitions
│       │   └── broker.py            # Redis connection
│       ├── observability/
│       │   ├── __init__.py
│       │   ├── metrics.py           # Prometheus counters/histograms
│       │   ├── logging.py           # Structured JSON logger
│       │   └── tracing.py           # OpenTelemetry setup
│       ├── cli/
│       │   ├── __init__.py
│       │   └── main.py              # Typer-based CLI
│       └── config.py                # Pydantic Settings (env vars)
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                 # Shared fixtures (DB, client, mock renderer)
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_config.py
│   │   ├── test_vsdl_validator.py
│   │   ├── test_vsdl_compiler.py
│   │   ├── test_vsdl_properties.py # Hypothesis
│   │   ├── test_asset_registry.py
│   │   ├── test_dependency_graph.py
│   │   ├── test_version_controller.py
│   │   ├── test_scene_service.py
│   │   ├── test_render_job.py
│   │   ├── test_approval_service.py
│   │   ├── test_sandbox.py
│   │   ├── test_api_routes.py
│   │   └── test_cache.py
│   ├── integration/
│   │   ├── __init__.py
│   │   ├── test_project_lifecycle.py
│   │   ├── test_asset_versioning.py
│   │   ├── test_scene_vsdl_validation.py
│   │   ├── test_render_job_queue.py
│   │   ├── test_dependency_invalidation.py
│   │   ├── test_render_cache_hit.py
│   │   ├── test_approval_chain.py
│   │   ├── test_api_error_format.py
│   │   ├── test_database_migrations.py
│   │   └── test_concurrent_renders.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── test_vsdl_corpus.py
│   ├── benchmarks/
│   │   ├── __init__.py
│   │   └── render_benchmark.py
│   └── fixtures/
│       └── benchmark/
│           └── arjuna_scene.vsdl.json
│
└── scripts/
    ├── dev-setup.sh
    ├── run-benchmark.py
    └── migrate.py
```

---

## 15. Implementation Phases — Week-by-Week

### Phase 0 Timeline (7 Weeks, 1 Senior Engineer)

| Week | Track A: Schema + Domain | Track B: Data Layer | Track C: API Layer | Track D: Renderer | Track E: DevOps |
|------|--------------------------|---------------------|-------------------|-------------------|-----------------|
| **1** | VSDL JSON Schema v1.0 + JSON Schema validator | PostgreSQL schema design + Alembic env | FastAPI app skeleton + middleware | Remotion adapter interface (ABC) | GitHub Actions CI skeleton |
| **2** | Pydantic models (generated from schema) | Alembic migrations (initial) | Project CRUD endpoints | Remotion compiler (VSDL→TSX) | Unit test infra (pytest, hypothesis) |
| **3** | Semantic validators (SV-001..SV-015) | Asset versioning + dependency graph tables | Asset CRUD + version endpoints | Sandbox worker prototype (Docker) | Property-based tests (Hypothesis) |
| **4** | Scene validation endpoint | Render job tables + repository | Scene CRUD with VSDL validation | Remotion render execution (local) | Integration test infra (docker-compose) |
| **5** | Benchmark scene + test corpus | Approval system tables | Render job queue + status endpoints | Render progress + cancellation | Benchmark + perf gate |
| **6** | Documentation + ADRs (0001-0005) | Migration runner script | AuthZ stubs + error handling (RFC 7807) | Failure injection tests | Security scan (bandit, trivy) |
| **7** | **Phase 0 Complete** | **Phase 0 Complete** | **Phase 0 Complete** | **Phase 0 Complete** | **Phase 0 Complete** |

### Phase 0 Milestone Breakdown

| Milestone | Deliverable | Est. Effort | Entry Criteria | Exit Criteria |
|-----------|-------------|-------------|----------------|---------------|
| **M0.1** | Repo scaffolding + CI + dev environment | 3 days | None | `make dev` starts stack; CI passes on empty repo |
| **M0.2** | DB schema + migrations + repositories | 5 days | M0.1 | `alembic upgrade head` creates all 17 tables; repositories pass unit tests |
| **M0.3** | VSDL JSON Schema + validator (structural + semantic) | 8 days | M0.1 | Schema file published; validator passes 50-case corpus; property tests pass |
| **M0.4** | Asset registry API + versioning + dependency graph | 6 days | M0.2, M0.3 | CRUD + versioning + approval via API; DAG traversal works |
| **M0.5** | Scene CRUD API + VSDL validation on write | 5 days | M0.3, M0.4 | Scene create/update validates VSDL; returns SV-error codes |
| **M0.6** | Renderer adapter interface + Remotion adapter | 8 days | M0.3 | Adapter contract defined; Remotion compiles VSDL → TSX; renders benchmark locally |
| **M0.7** | Sandbox worker pool + resource limits + progress | 6 days | M0.6 | Docker container enforces cgroups limits; progress streaming works |
| **M0.8** | Render job API + queue + cancellation + WebSocket | 5 days | M0.6, M0.7 | Render jobs queued/executed/cancelled; status polling returns progress |
| **M0.9** | Benchmark scene + render benchmark test + baseline | 4 days | M0.6 | Benchmark renders 1080p/30fps/60s; baseline committed; regression gate active |
| **M0.10** | Documentation (ADRs, VSDL spec, API ref, runbook) | 5 days | All | `docs/` complete; ADRs for all major decisions |
| **M0.11** | Hardening: security scan, load test, failure injection | 4 days | All | Bandit/Trivy clean; `make verify` passes all gates |

**Total: ~14 person-days per week × 7 weeks = ~7 weeks wall-clock for 1 engineer.**

---

## 16. 100x Productivity Execution Model

### Parallel Execution Strategy

Instead of sequential milestones (M0.1 → M0.2 → ...), execute **5 parallel tracks** starting Day 1:

```
Day 1-3:  Track A delivers VSDL schema contract → B, C, D consume in parallel
Day 4-10: Tracks B, C, D build concurrently against the schema
Day 11-14: Track E hardens CI/CD; all tracks converge for integration
Day 15-21: Benchmark, documentation, hardening
Day 22-28: Phase 0 complete (with 2-3 engineers: 3-4 weeks)
```

### Code Generation (Zero Manual Boilerplate)

```
schemas/vsdl/scene-1.0.0.json
    │
    ├─► datamodel-codegen ─────────► src/pvse/domain/models.py (Pydantic v2)
    ├─► quicktype ─────────────────► renderer/src/types/vsdl.ts (TypeScript)
    ├─► custom-gen ────────────────► src/pvse/storage/models.py (SQLAlchemy)
    ├─► alembic autogenerate ──────► alembic/versions/0001_initial.py
    ├─► fastapi-codegen ───────────► src/pvse/api/routes/ (route stubs)
    └─► openapi-generator ─────────► docs/api/openapi.yaml
```

### Reuse from Voice Assistant Project

Copy these patterns from `customer-voice-interviewer` (adapt, don't rebuild):

| Pattern | Source File | PVSE Destination |
|---------|-------------|------------------|
| Participant token auth | `agent/participant_token.py` | `src/pvse/api/middleware/auth.py` |
| Session processing lock | `agent/state.py` + locks | `src/pvse/core/locks.py` |
| Background job processing | `api.py: process_response_in_background` | `src/pvse/core/render_service.py` |
| Response job tracking | `api.py: response_jobs` | `src/pvse/storage/models.py: RenderJob` |
| Voice event queue | `api.py: voice_output_queues` | `src/pvse/queue/tasks.py` |
| Timing/observability | `agent/timing.py` | `src/pvse/observability/metrics.py` |
| Pydantic request models | `api.py: VoiceTranscriptionRequest` | Generated from VSDL schema |
| TestClient + monkeypatch | `tests/test_api_local_voice_stream.py` | `tests/integration/` |

### Quality Automation (No Manual Checking)

| Check | Automation | Frequency |
|-------|------------|-----------|
| Schema → code sync | CI fails if generated code differs from schema | Every PR |
| Test coverage | `--cov-fail-under=90` blocks merge | Every PR |
| Security | Bandit + Trivy blocks merge | Every PR |
| Render regression | Benchmark compares to committed baseline | Every PR |
| Schema corpus | 50-case validation matrix | Every PR |

---

## 17. Definition of Done

A milestone is **done** only when ALL of the following are true:

### Code Quality
- [ ] All code merged to `main` via PR with passing CI
- [ ] PR reviewed (self-review checklist + external review if team)
- [ ] No `TODO`, `FIXME`, `HACK` without linked issue
- [ ] Type annotations on all public functions (mypy --strict passes)

### Testing
- [ ] Unit tests ≥90% coverage for new modules
- [ ] VSDL schema corpus: 100% pass rate
- [ ] Property-based tests: 1000+ examples, no flakiness
- [ ] Integration tests pass against real Postgres + Redis
- [ ] Render benchmark executes within baseline + 10%

### Documentation
- [ ] ADR written for any architectural decision
- [ ] VSDL spec updated if schema changed
- [ ] OpenAPI spec regenerated and committed
- [ ] Runbook updated for new operational procedures

### Observability
- [ ] New endpoints emit metrics (`pvse_api_requests_total`, etc.)
- [ ] Structured logging for all business events
- [ ] Tracing spans for cross-service operations

### Security
- [ ] Bandit scan: 0 HIGH/CRITICAL findings
- [ ] Trivy scan: 0 HIGH/CRITICAL findings
- [ ] Sandbox container respects cgroups limits
- [ ] No secrets in code (git-secrets / detect-secrets)

### Phase 0 Complete (All Milestones M0.1–M0.11)
- [ ] VSDL v1.0 schema published and versioned
- [ ] Asset registry CRUD + versioning + dependency graph operational
- [ ] Remotion adapter renders benchmark scene deterministically
- [ ] API OpenAPI 3.1 spec published; all 41 endpoints tested
- [ ] Sandbox worker executes with resource limits; no host escape
- [ ] `make verify` passes all gates
- [ ] ADRs 0001–0005 written
- [ ] Portfolio-ready README with architecture diagrams

---

## 18. Risk Register

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|----|------|------------|--------|------------|-------|
| R01 | VSDL scope too ambitious for v1.0 | High | High | Freeze schema after M0.3; defer constraints/3D to v1.1 | Tech Lead |
| R02 | Remotion performance insufficient for 4K | Medium | High | Benchmark 1080p first (M0.9); 4K is a profile flag | Render Engineer |
| R03 | Auto-rigging not needed for Phase 0 | Low | Low | Explicitly out of scope; manual rig files in asset versions | N/A |
| R04 | Sandbox container startup latency | Medium | Medium | Pre-warm worker pool; reuse containers across jobs | DevOps |
| R05 | Schema migration complexity | Low | High | Additive-only migrations for v1.x; JSONB for flexible fields | Data Engineer |
| R06 | OpenAPI/Pydantic v2 friction | Medium | Low | Pin versions; test contract generation in CI | Backend Engineer |
| R07 | Render non-determinism | Medium | High | Content-addressable cache; pinned renderer versions | Render Engineer |
| R08 | Dependency graph cycle | Low | High | DB constraint + application-level cycle detection | Domain Engineer |
| R09 | CI pipeline flakiness | Medium | Medium | Retry failed jobs; pin dependency versions | DevOps |
| R10 | Team single point of failure | High | Medium | Documentation + ADRs + code generation reduce onboarding time | Tech Lead |

---

## 19. Portfolio Presentation Guide

### 19.1 How to Present This Project

**The Narrative:**
> "Most AI video tools generate unpredictable pixels frame-by-frame. I built PVSE—a programmatic visual storytelling engine that separates creative intent (VSDL) from deterministic rendering. Assets are immutable and versioned, scenes are cacheable, and humans approve at every checkpoint. It's CPU-renderable at 4K because we draw graphics, we don't hallucinate frames."

**Key Demo Flow (60 seconds):**
1. Show `schemas/vsdl/scene-1.0.0.json` — "This is the single source of truth."
2. Run `make verify` — "Type-safe, tested, secured."
3. POST a VSDL scene → `201 Created` — "Validated before it ever touches a renderer."
4. POST `/render` → poll status → MP4 download — "Deterministic, cached, observable."
5. Show dependency graph visualization — "Change one asset, know exactly which scenes are affected."

**Portfolio Artifacts to Highlight:**
- Architecture decision records (shows senior-level thinking)
- JSON Schema + code generation (shows API design)
- Deterministic rendering + content cache (shows systems thinking)
- Sandbox security model (shows security awareness)
- Comprehensive test suite (shows engineering discipline)
- Observability stack (shows production maturity)

### 19.2 README Structure

```
# PVSE — Programmatic Visual Storytelling Engine

## One-Liner
Convert scripts into structured, editable, animated visual productions using code-driven rendering.

## Architecture Diagram
[Insert mermaid diagram from Section 4]

## Quick Start
```bash
make dev                    # Start Postgres + Redis + API
make migrate                # Run Alembic migrations
make verify                 # Run all quality gates
```

## VSDL Example
[Show minimal scene JSON]

## API Examples
[Show curl examples for project → asset → scene → render]

## Architecture Decisions
[Link to ADRs]

## Roadmap
[Link to Phase 1+ plan]
```

---

## 20. Appendices — Config, Docker, CI Files

### 20.1 Environment Variables (`.env.example`)

```env
# Application
APP_NAME=pvse
APP_ENV=development
APP_DEBUG=false
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=4

# Security
API_KEY_SALT=pvse_change_me_in_production
SESSION_SECRET_KEY=pvse_change_me_in_production

# Database
DATABASE_URL=postgresql+asyncpg://pvse:pvse@localhost:5432/pvse
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

# Cache & Queue
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Storage
STORAGE_BACKEND=local
LOCAL_STORAGE_PATH=./data/storage
MAX_UPLOAD_SIZE_MB=50

# Sandbox
SANDBOX_CPU_LIMIT=2
SANDBOX_MEMORY_LIMIT=4g
SANDBOX_WALL_TIME_PREVIEW=1800
SANDBOX_WALL_TIME_MASTER=14400
SANDBOX_WORKER_POOL_SIZE=4

# Renderer
RENDERER_DEFAULT=remotion
RENDERER_REMOTION_PATH=/app/renderer
RENDER_VERSION=1.0.0

# Observability
PROMETHEUS_PORT=9090
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
LOG_LEVEL=INFO
```

### 20.2 `pyproject.toml` (Key Dependencies)

```toml
[project]
name = "pvse"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.115",
    "pydantic>=2.9",
    "pydantic-settings>=2.3",
    "sqlalchemy[asyncio]>=2.0",
    "alembic>=1.13",
    "asyncpg>=0.29",
    "redis>=5.0",
    "celery[redis]>=5.3",
    "jsonschema>=4.20",
    "datamodel-code-generator>=0.26",
    "httpx>=0.27",
    "python-multipart>=0.0",
    "structlog>=24.1",
    "prometheus-client>=0.21",
    "opentelemetry-api>=1.25",
    "opentelemetry-sdk>=1.25",
    "opentelemetry-exporter-otlp>=1.25",
    "bandit>=1.7",
]

[project.optional-dependencies]
dev = [
    "ruff>=0.6",
    "mypy>=1.10",
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "hypothesis>=6.100",
    "pytest-cov>=5.0",
    "docker>=7.0",
]

renderer = [
    # Node.js dependencies handled in renderer/package.json
]
```

### 20.3 `docker-compose.yml` (Local Development)

```yaml
version: "3.8"

services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: pvse
      POSTGRES_USER: pvse
      POSTGRES_PASSWORD: pvse
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pvse -d pvse"]
      interval: 5s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 5s
      retries: 5

  api:
    build:
      context: ..
      dockerfile: docker/Dockerfile.api
    ports: ["8000:8000", "9090:9090"]
    environment:
      DATABASE_URL: postgresql+asyncpg://pvse:pvse@postgres:5432/pvse
      REDIS_URL: redis://redis:6379/0
      CELERY_BROKER_URL: redis://redis:6379/0
      LOG_LEVEL: DEBUG
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./src:/app/src:ro
      - ./schemas:/app/schemas:ro

  worker:
    build:
      context: ..
      dockerfile: docker/Dockerfile.worker
    environment:
      DATABASE_URL: postgresql+asyncpg://pvse:pvse@postgres:5432/pvse
      REDIS_URL: redis://redis:6379/0
      CELERY_BROKER_URL: redis://redis:6379/0
    deploy:
      resources:
        limits:
          cpus: "2"
          memory: 4G
    depends_on:
      - api

  renderer:
    build:
      context: ..
      dockerfile: docker/Dockerfile.renderer
    environment:
      PUPPETEER_EXECUTABLE_PATH: /usr/bin/chromium-browser
    depends_on:
      - api

volumes:
  pgdata:
```

### 20.4 `Makefile` (Key Targets)

```makefile
.PHONY: dev test lint typecheck migrate benchmark verify clean schema-gen

dev:
	docker compose -f docker/docker-compose.yml up -d
	uv run alembic upgrade head
	uv run uvicorn pvse.api.main:app --reload --host 0.0.0.0 --port 8000

test:
	uv run pytest -x -q

lint:
	uv run ruff check . --fix
	uv run ruff format .

typecheck:
	uv run mypy --strict src/

migrate:
	uv run alembic upgrade head

schema-gen:
	datamodel-codegen --input schemas/vsdl/scene-1.0.0.json --output src/pvse/domain/models.py
	quicktype schemas/vsdl/scene-1.0.0.json --lang typescript --output renderer/src/types/vsdl.ts

benchmark:
	uv run pytest tests/benchmarks/render_benchmark.py -v

verify: lint typecheck test schema-tests integration-tests benchmark security-scan
	@echo "All quality gates passed."

schema-tests:
	uv run pytest tests/schemas -x -q

integration-tests:
	uv run pytest tests/integration -x -q

security-scan:
	uv run bandit -r src/pvse --severity-level medium

clean:
	docker compose -f docker/docker-compose.yml down -v
	rm -rf .mypy_cache .pytest_cache __pycache__ dist build
```

---

## End of Master Plan

This document is the **single source of truth** for Phase 0 implementation. Every file, endpoint, table, test, gate, and decision is specified. Implementation can begin immediately with **M0.1** (repo scaffolding).

**Next action:** Create the repository structure and write `schemas/vsdl/scene-1.0.0.json` (Day 1).
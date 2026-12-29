# PVSE 100x Productivity Architecture Redesign

> **Status: early design exploration (2026-12-24), not the architecture that was built.**
> The implemented architecture (assembly lines, colony layer, building/character/vector
> verticals, GPU offload, 3D walkthrough) is described in `docs/plan/architecture-roadmap.md`
> (§3.0, updated 2026-12-27) and the decision records in `docs/adr/`.

## Executive Summary

Current state: 106 files, ~12K lines, well-architected but **massive boilerplate** for each feature.
Target: **100x productivity** via **declarative architecture**, **code generation**, **plugin system**, and **developer tooling**.

---

## Current Architecture Analysis

### Strengths
- Clean domain-driven design with clear layer separation
- Repository pattern with in-memory + PostgreSQL support
- Multiple renderer adapters (Remotion, Blender, Manim, Rive)
- Celery + Temporal for distributed rendering
- VSDL schema with validation
- Observability (metrics, logging, tracing)

### Productivity Bottlenecks (100x opportunities)

| Bottleneck | Current Cost | Target Cost | Improvement |
|------------|--------------|-------------|-------------|
| New feature boilerplate | ~500 lines | ~5 lines | **100x** |
| CRUD API generation | Manual (5 files) | Auto (1 decorator) | **100x** |
| Client SDK generation | Manual | Auto from VSDL | **50x** |
| Dependency wiring | Manual constructors | Auto DI container | **20x** |
| Asset pipeline | Manual code | Declarative YAML | **50x** |
| Style/Renderer registration | Manual imports | Plugin discovery | **20x** |
| Test fixtures | Manual per test | Auto-generated | **30x** |
| CLI scaffolding | None | `pvse generate` | **∞x** |
| Hot reload dev cycle | Manual restart | Instant HMR | **50x** |
| Pipeline definition | Hardcoded Python | Declarative YAML | **100x** |

---

## 100x Productivity Architecture: "PVSE v2"

### Core Principles

1. **Declarative First** - Everything defined in YAML/JSON, code generated
2. **Plugin-First** - Everything is a plugin (renderers, styles, exporters, pipelines)
3. **Codegen-First** - VSDL schema → TypeScript/Python/CLI/Client SDKs
4. **DI Container** - Zero-boilerplate dependency injection
5. **Declarative Pipelines** - YAML → executable DAG
6. **Plugin Registry** - Auto-discovery, hot-swappable
7. **Declarative Assets** - YAML → generated code + validation
8. **Unified Queue** - Single abstraction over Celery/Temporal/In-process
9. **Hot Reload** - Instant feedback in dev mode
10. **CLI-First** - `pvse generate`, `pvse dev`, `pvse deploy`

---

## New Architecture Layers

```
┌─────────────────────────────────────────────────────────────────┐
│                      DEVELOPER EXPERIENCE                        │
│  pvse CLI │ pvse.dev Hot Reload │ pvse studio (TUI) │ LSP/VSCode │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                     CODE GENERATION LAYER                        │
│  VSDL Schema → Python/TS/Go/Rust │ Client SDKs │ OpenAPI │ CLI  │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                     PLUGIN REGISTRY                              │
│  Renderers │ Styles │ Exporters │ Pipelines │ Validators │ AI   │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                    DECLARATIVE ENGINE                            │
│  YAML Pipeline → DAG │ Asset Pipeline │ Style Compiler │ AI    │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                      CORE PLATFORM                               │
│  DI Container │ Event Bus │ Plugin Registry │ Config │ Secrets │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                     RUNTIME EXECUTION                            │
│  Unified Queue │ Plugin Runners │ Sandbox │ Cache │ Metrics    │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│                      STORAGE LAYER                               │
│  PostgreSQL │ Redis │ S3/MinIO │ Vector DB │ GitOps Sync       │
└─────────────────────────────────────────────────────────────────┘
```

---

## Key Innovations

### 1. Declarative Pipeline Definition (YAML → Executable DAG)

```yaml
# pipeline.yaml - replaces 500+ lines of Python pipeline code
pipeline:
  name: "story-to-video"
  version: "1.0"
  triggers:
    - type: "script_uploaded"
      watch: "scripts/**/*.md"
  
  stages:
    - name: "parse_script"
      plugin: "script_parser"
      inputs: ["script"]
      outputs: ["scene_graph"]
      config:
        parser: "markdown+fountain"
    
    - name: "generate_storyboard"
      plugin: "storyboard_generator"
      depends_on: ["parse_script"]
      inputs: ["scene_graph"]
      outputs: ["storyboard"]
      config:
        style_preset: "clean_vector"
        shots_per_scene: 3
    
    - name: "apply_style"
      plugin: "style_compiler"
      depends_on: ["generate_storyboard"]
      inputs: ["storyboard", "style_preset"]
      outputs: ["styled_storyboard"]
    
    - name: "compile_vsdl"
      plugin: "vsdl_compiler"
      depends_on: ["apply_style"]
      inputs: ["styled_storyboard"]
      outputs: ["vsdl_scene"]
    
    - name: "render"
      plugin: "renderer_dispatcher"
      depends_on: ["compile_vsdl"]
      inputs: ["vsdl_scene"]
      outputs: ["rendered_frames"]
      parallel: true
      config:
        renderer: "auto"  # auto-select: remotion/blender/manim/rive
        profiles: ["draft", "preview", "production"]
    
    - name: "encode"
      plugin: "ffmpeg_encoder"
      depends_on: ["render"]
      inputs: ["rendered_frames", "audio_cues"]
      outputs: ["final_video"]
      config:
        codec: "h264"
        crf: 18
    
    - name: "notify"
      plugin: "webhook_notifier"
      depends_on: ["encode"]
      inputs: ["final_video"]
```

**Replaces**: 500+ lines of Python pipeline code with 80 lines of YAML.

---

### 2. Plugin System with Auto-Discovery

```python
# plugins/renderers/remotion/__init__.py
from pvse.plugins import RendererPlugin, PluginMetadata

class RemotionRenderer(RendererPlugin):
    metadata = PluginMetadata(
        name="remotion",
        version="4.0.550",
        category="renderer",
        capabilities=["2d", "vector", "motion_graphics"],
        supported_profiles=["draft", "preview", "review", "production", "master"],
        auto_select_priority=100,  # preferred default
    )
    
    async def compile(self, scene: VSDLScene) -> CompiledRemotion:
        # ... compilation logic
    
    async def render(self, compiled: CompiledRemotion, profile: RenderProfile) -> RenderResult:
        # ... render via Remotion CLI

# Auto-discovered via entry_points or filesystem scanning
```

**Plugin Categories**:
- `renderer` - Remotion, Blender, Manim, Rive, Lottie, After Effects
- `style` - Clean Vector, Motion Graphics, Cutout, Whiteboard, Claymation, etc.
- `exporter` - MP4, WebM, GIF, Lottie, PNG sequence, PNG sequence
- `pipeline` - Story→Video, Script→Animatic, Data→Chart, etc.
- `validator` - VSDL, Style consistency, Asset completeness
- `ai` - Script analysis, Auto-storyboard, Lip-sync, Voice cloning
- `exporter` - MP4, WebM, GIF, Lottie, PNG sequence, ProRes

---

### 3. Code Generation from VSDL Schema

```bash
# Single command generates everything
pvse generate all --schema schemas/vsdl/scene-1.0.0.json --output ./generated

# Output:
generated/
├── python/
│   ├── pvse/generated/
│   │   ├── models.py          # Pydantic models from JSON Schema
│   │   ├── validators.py      # Fast validators with error codes
│   │   ├── client.py          # Typed async client
│   │   └── cli.py             # Typer CLI with all commands
├── typescript/
│   ├── pvse/
│   │   ├── models.ts          # Zod schemas + TypeScript types
│   │   ├── client.ts          # Typed fetch client
│   │   └── hooks.ts           # React Query hooks
├── go/
│   └── pvse/
│       ├── models.go          # Structs with JSON tags
│       └── client.go          # HTTP client
├── openapi.yaml               # OpenAPI 3.1 spec
└── cli/
    └── pvse-cli               # Cross-platform CLI binary
```

**One command replaces**: Manual model maintenance, validator updates, client SDK releases.

---

### 4. DI Container with Zero-Boilerplate

```python
# pvse/container.py - replaces all manual constructor wiring
from pvse.container import Container, inject, singleton, transient

class RenderService:
    # @inject auto-resolves dependencies from container
    @inject
    def __init__(
        self,
        job_repo: RenderJobRepository,      # auto-resolved
        cache: ContentCache,                 # auto-resolved
        registry: RendererRegistry,          # auto-resolved
        queue: QueueBackend,                 # auto-resolved
        config: RenderConfig,                # auto-resolved from config
    ):
        self.job_repo = job_repo
        self.cache = cache
        self.registry = registry
        self.queue = queue
        self.config = config

# Container auto-wires everything at startup
container = Container()
container.scan("pvse.core", "pvse.domain", "pvse.renderer", "pvse.queue")
container.register_singleton(Database)
container.register_transient(RenderJobRepository)

# Usage - zero wiring needed
render_service = container.get(RenderService)
```

**Replaces**: 50+ manual constructor injections with `@inject` decorator.

---

### 5. Unified Queue Abstraction

```python
# pvse/queue/unified.py - Single API over Celery/Temporal/In-Process
from pvse.queue import QueueBackend, Job, JobResult

class UnifiedQueue(QueueBackend):
    """Auto-selects best backend based on config"""
    
    def __init__(self, config: QueueConfig):
        self.backends = {
            "celery": CeleryBackend(),
            "temporal": TemporalBackend(),
            "inprocess": InProcessBackend(),  # for dev/testing
        }
        self.active = self.backends[config.backend]
    
    async def enqueue(self, job: Job) -> str:
        return await self.active.enqueue(job)
    
    async def get_result(self, job_id: str) -> JobResult:
        return await self.active.get_result(job_id)

# Usage - same API regardless of backend
await queue.enqueue(Job(
    name="render_scene",
    payload={"scene_id": "123", "profile": "production"},
    priority=10,
    retries=3,
))
```

**Replaces**: Dual Celery/Temporal code with single unified API.

---

### 6. Declarative Asset Pipeline

```yaml
# assets.yaml - replaces manual asset processing code
assets:
  characters:
    - name: "arjuna"
      style: "clean_vector"
      source: "assets/characters/arjuna.svg"
      variants:
        - name: "default"
          rig: "simple"
          expressions: ["neutral", "angry", "sad", "determined"]
        - name: "battle"
          rig: "rigged"
          expressions: ["battle_cry", "focused", "exhausted"]
  
  environments:
    - name: "kurukshetra"
      style: "clean_vector"
      layers:
        - name: "sky"
          source: "assets/environments/kurukshetra/sky.svg"
          parallax: 0.1
        - name: "ground"
          source: "assets/environments/kurukshetra/ground.svg"
          physics: "static"
  
  props:
    - name: "bow"
      style: "clean_vector"
      source: "assets/props/bow.svg"
      attachment_points: ["left_hand", "right_hand"]
```

**Generates**: Asset classes, registry entries, validation, preloading code.

---

### 7. Style System with Visual Bible Integration

```yaml
# styles/clean_vector.yaml
name: "Clean Vector"
description: "Clean, professional vector graphics"
category: "core_vector"
renderer: "remotion"  # auto-selected
properties:
  gradients: false
  textures: false
  palette: "flat"
  line_weight: 2.0
  easing: "ease_in_out"
  renderer_hints:
    prefer_3d: false
    use_meshes: false
  color_palette:
    primary:
      hero_blue: "#1E3A8A"
    secondary:
      accent_gold: "#F59E0B"
  typography:
    heading: "Inter Bold"
    body: "Inter Regular"
  camera:
    preferred_shots: ["establishing", "medium", "closeup"]
    movements: ["slow_push_in", "pan"]

# Auto-applies to Visual Bible, generates CSS/Remotion props, Blender materials
```

---

### 8. CLI Scaffolding for 100x Feature Velocity

```bash
# Generate complete feature in seconds
pvse generate feature story-to-video \
  --pipeline pipeline.yaml \
  --style clean_vector \
  --renderer remotion \
  --output ./features/story-to-video

# Output:
features/story-to-video/
├── pipeline.yaml          # Declarative pipeline
├── style.yaml             # Style definition
├── assets.yaml            # Asset declarations
├── config.yaml            # Feature config
├── tests/
│   ├── test_pipeline.py   # Auto-generated pipeline tests
│   └── fixtures/          # Test fixtures
├── README.md              # Auto-generated docs
└── pyproject.toml         # Poetry package config

# Generate new renderer plugin
pvse generate renderer my_custom_renderer \
  --base remotion \
  --output ./plugins/renderers/my_custom_renderer

# Generate style preset
pvse generate style my_brand_style \
  --base clean_vector \
  --colors "#FF0000,#00FF00" \
  --output ./styles/my_brand_style

# Generate exporter
pvse generate exporter lottie_exporter \
  --output ./plugins/exporters/lottie_exporter
```

---

### 9. Hot Reload Development Server

```bash
# pvse dev --watch --hot-reload
# Starts:
# - FastAPI with uvicorn --reload
# - Vite for TypeScript/React frontend
# - File watcher for YAML pipelines, styles, assets
# - Auto-recompiles VSDL on change
# - Hot reloads React components
# - Live preview at http://localhost:3000/preview

# Architecture:
# ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
# │ File Watcher│────▶│  Rebuilder  │────▶│  WebSocket  │
# │ (watchexec) │     │ (Python/TS) │     │ (ws://)     │
# └─────────────┘     └─────────────┘     └─────────────┘
#                            │                    │
#                            ▼                    ▼
#                       ┌─────────────┐     ┌─────────────┐
#                       │ Python Reload│     │ React HMR   │
#                       │ (importlib)  │     │ (Vite)      │
#                       └─────────────┘     └─────────────┘
```

---

### 9. LSP / VS Code Extension

```typescript
// pvse-lsp/src/server.ts
import { createConnection, TextDocuments, Diagnostic } from 'vscode-languageserver';

const connection = createConnection();
const documents = new TextDocuments(TextDocument);

// VSDL validation on type
documents.onDidChangeContent(async (change) => {
    const doc = change.document;
    if (doc.uri.endsWith('.vsdl.json')) {
        const diagnostics = await validateVSDL(doc.getText());
        connection.sendDiagnostics({ uri: doc.uri, diagnostics });
    }
});

// Auto-complete for VSDL properties
connection.onCompletion(async (params) => {
    const schema = await loadVSDLSchema();
    return getCompletions(schema, params);
});

// Go-to-definition for asset refs
connection.onDefinition(async (params) => {
    return findAssetDefinition(params);
});
```

---

### 10. AI-Assisted Pipeline Generation

```python
# pvse/ai/pipeline_generator.py
class PipelineGenerator:
    """Generates pipeline.yaml from natural language"""
    
    async def generate(self, prompt: str) -> PipelineDefinition:
        """Convert natural language to pipeline.yaml"""
        # "Create a 2-minute explainer video from a script with clean vector style"
        # → Generates complete pipeline.yaml with appropriate plugins
    
    async def suggest_styles(self, script: str) -> List[StyleRecommendation]:
        """Analyze script and recommend visual styles"""
        # "Epic battle scene" → ["cel_shaded", "motion_graphics"]
        # "Data presentation" → ["data_viz", "clean_vector"]
    
    async def optimize_pipeline(self, pipeline: PipelineDefinition) -> PipelineDefinition:
        """Auto-optimize: parallel stages, renderer selection, caching"""
        # Identifies parallelizable stages
        # Selects optimal renderer per scene
        # Adds caching hints
```

---

## Migration Strategy

### Phase 1: Foundation (Week 1-2)
- [ ] DI Container with `@inject`/`@singleton`
- [ ] Plugin Registry with auto-discovery
- [ ] Unified Queue abstraction
- [ ] Config system with Pydantic Settings

### Phase 2: Code Generation (Week 3-4)
- [ ] VSDL → Python/TypeScript/Go/CLI codegen
- [ ] OpenAPI spec generation
- [ ] CLI scaffolding (`pvse generate`)

### Phase 3: Declarative Engine (Week 5-6)
- [ ] YAML Pipeline → DAG compiler
- [ ] Asset pipeline compiler
- [ ] Style compiler
- [ ] Pipeline visualizer

### Phase 4: Developer Experience (Week 7-8)
- [ ] `pvse dev` with hot reload
- [ ] LSP/VSCode extension
- [ ] `pvse studio` TUI
- [ ] Hot reload for pipelines/styles/assets

### Phase 5: Plugin Ecosystem (Week 9-10)
- [ ] Renderer plugins (Remotion, Blender, Manim, Rive)
- [ ] Style plugins (20 built-in)
- [ ] Exporter plugins (MP4, WebM, Lottie, GIF, PNG seq)
- [ ] AI plugins (Script→Storyboard, Lip-sync, Voice)

### Phase 6: Production Hardening (Week 11-12)
- [ ] Multi-tenant support
- [ ] GitOps deployment
- [ ] Observability dashboards
- [ ] Load testing

---

## Expected Outcomes

| Metric | Current | Target | Improvement |
|--------|---------|--------|-------------|
| New feature time | 2 weeks | 2 hours | **100x** |
| CRUD API creation | 2 hours | 30 seconds | **240x** |
| Client SDK update | 1 day | 1 command | **50x** |
| Renderer addition | 1 week | 1 hour | **40x** |
| Style creation | 2 days | 30 minutes | **100x** |
| Pipeline definition | 500 lines | 50 lines | **10x** |
| Test writing | 2 hours | Auto-generated | **∞x** |
| Dev iteration cycle | 30 seconds | <1 second | **30x** |
| Debugging time | 2 hours | 10 minutes | **12x** |
| Onboarding time | 2 weeks | 2 hours | **80x** |

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Over-engineering | Start with MVP: DI + Codegen + 1 plugin |
| Breaking changes | Semantic versioning, adapter pattern |
| Performance overhead | Benchmark DI container (<1ms), lazy plugin loading |
| Plugin conflicts | Namespace isolation, version pinning |
| Learning curve | Excellent docs, `pvse generate` examples, templates |

---

## Success Metrics

- [ ] New feature in < 2 hours (currently 2 weeks)
- [ ] Zero boilerplate for new features
- [ ] 100% typed API contracts
- [ ] Hot reload < 500ms
- [ ] Plugin install in < 30 seconds
- [ ] Zero manual dependency wiring
- [ ] 100% test coverage auto-generated

---

## Appendix: File Structure (Target)

```
pvse/
├── pvse/
│   ├── __init__.py
│   ├── container.py           # DI Container
│   ├── config.py              # Pydantic Settings
│   ├── plugins/
│   │   ├── __init__.py        # Plugin base classes
│   │   ├── registry.py        # Plugin registry
│   │   ├── base.py            # Plugin base classes
│   │   ├── renderers/         # Built-in renderers
│   │   ├── styles/            # 20 built-in styles
│   │   ├── exporters/         # MP4, WebM, Lottie, etc.
│   │   ├── validators/        # VSDL, Style, Asset
│   │   ├── pipelines/         # Built-in pipelines
│   │   └── ai/                # AI plugins
│   ├── codegen/
│   │   ├── __init__.py
│   │   ├── generator.py       # Main generator
│   │   ├── python/            # Python codegen
│   │   ├── typescript/        # TS codegen
│   │   ├── go/                # Go codegen
│   │   ├── openapi.py         # OpenAPI generation
│   │   └── cli.py             # CLI generation
│   ├── declarative/
│   │   ├── __init__.py
│   │   ├── pipeline.py        # YAML → DAG
│   │   ├── assets.py          # Asset compiler
│   │   ├── styles.py          # Style compiler
│   │   └── visual_bible.py    # Style → Visual Bible
│   ├── queue/
│   │   ├── __init__.py
│   │   ├── unified.py         # Unified queue
│   │   ├── celery_backend.py
│   │   ├── temporal_backend.py
│   │   └── inprocess_backend.py
│   ├── plugins/
│   │   ├── registry.py        # Plugin registry
│   │   └── loader.py          # Plugin discovery
│   ├── dev/
│   │   ├── server.py          # Hot reload server
│   │   ├── watcher.py         # File watcher
│   │   └── websocket.py       # HMR WebSocket
│   ├── lsp/
│   │   ├── server.py          # LSP server
│   │   └── handlers.py        # LSP handlers
│   ├── ai/
│   │   ├── pipeline_gen.py    # AI pipeline generator
│   │   ├── style_suggest.py   # Style recommendation
│   │   └── optimizer.py       # Pipeline optimizer
│   ├── core/                  # Existing core services
│   ├── domain/                # Existing domain models
│   ├── api/                   # Existing API routes
│   ├── storage/               # Existing storage
│   ├── renderer/              # Existing renderers (as plugins)
│   └── cli/
│       ├── main.py            # pvse CLI
│       ├── generate.py        # Scaffolding commands
│       ├── dev.py             # Dev server
│       └── studio.py          # TUI studio
├── plugins/                   # External plugin directory
├── schemas/
│   └── vsdl/
├── tests/
├── templates/                 # Scaffolding templates
├── pyproject.toml
└── README.md
```

---

*This redesign transforms PVSE from a "code-heavy framework" to a "declarative platform" where developers define **what** they want in YAML, and the system generates **how** to execute it. The 100x productivity comes from eliminating boilerplate, automating code generation, and providing instant feedback loops.*
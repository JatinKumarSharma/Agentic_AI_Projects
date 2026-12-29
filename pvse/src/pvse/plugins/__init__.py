"""PVSE Plugin System - Auto-discovery, hot-swappable plugins with lifecycle management."""

from __future__ import annotations

import asyncio
import inspect
import importlib
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type, TypeVar, Set, Callable
from enum import Enum

from pvse.container import Container, Lifecycle, get_container

if TYPE_CHECKING:
    from pvse.domain.animation_styles import AnimationStylePreset

T = TypeVar('T')


class PluginCategory(Enum):
    RENDERER = "renderer"
    STYLE = "style"
    EXPORTER = "exporter"
    PIPELINE = "pipeline"
    VALIDATOR = "validator"
    AI = "ai"
    ASSET_PROCESSOR = "asset_processor"


@dataclass
class PluginMetadata:
    name: str
    version: str
    category: PluginCategory
    description: str = ""
    author: str = ""
    license: str = "MIT"
    
    # Capabilities
    capabilities: List[str] = field(default_factory=list)
    supported_profiles: List[str] = field(default_factory=list)
    supported_formats: List[str] = field(default_factory=list)
    
    # Dependencies
    dependencies: List[str] = field(default_factory=list)  # Other plugin names
    conflicts: List[str] = field(default_factory=list)
    
    # Discovery
    auto_select_priority: int = 0  # Higher = preferred for auto-selection
    tags: List[str] = field(default_factory=list)
    
    # Config schema (JSON Schema)
    config_schema: Dict[str, Any] = field(default_factory=dict)


class PluginBase(ABC):
    """Base class for all plugins."""
    
    metadata: PluginMetadata
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._initialized = False
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the plugin (async setup)."""
        self._initialized = True
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Cleanup resources."""
        self._initialized = False
    
    def get_metadata(self) -> PluginMetadata:
        return self.metadata
    
    def get_config(self) -> Dict[str, Any]:
        return self.config
    
    def validate_config(self) -> List[str]:
        """Validate config against metadata.schema. Returns list of errors."""
        errors: List[str] = []
        # Basic validation - can be extended
        return errors


class PluginRegistry:
    """Registry for plugin discovery, loading, and management."""
    
    def __init__(self, container: Optional[Container] = None):
        self.container = container or get_container()
        self._plugins: Dict[str, PluginBase] = {}
        self._metadata: Dict[str, PluginMetadata] = {}
        self._categories: Dict[PluginCategory, Set[str]] = {cat: set() for cat in PluginCategory}
        self._load_order: List[str] = []
        self._plugin_paths: List[Path] = []
        self._entry_point_groups: List[str] = [
            'pvse.renderers',
            'pvse.styles', 
            'pvse.exporters',
            'pvse.pipelines',
            'pvse.validators',
            'pvse.ai',
            'pvse.asset_processors',
        ]
    
    def add_plugin_path(self, path: Path) -> 'PluginRegistry':
        """Add a filesystem path to scan for plugins."""
        self._plugin_paths.append(path.resolve())
        return self
    
    def add_entry_point_group(self, group: str) -> 'PluginRegistry':
        self._entry_point_groups.append(group)
        return self
    
    def register(self, plugin: PluginBase) -> 'PluginRegistry':
        """Manually register a plugin instance."""
        metadata = plugin.get_metadata()
        name = metadata.name
        
        if name in self._plugins:
            raise ValueError(f"Plugin {name} already registered")
        
        # Validate dependencies
        self._validate_dependencies(metadata)
        
        self._plugins[name] = plugin
        self._metadata[name] = metadata
        self._categories[metadata.category].add(name)
        self._load_order.append(name)
        
        # Register with DI container
        self.container.register_instance(type(plugin), plugin)
        
        return self
    
    def _validate_dependencies(self, metadata: PluginMetadata) -> None:
        for dep in metadata.dependencies:
            if dep not in self._metadata:
                raise ValueError(f"Plugin {metadata.name} depends on missing plugin: {dep}")
        
        for conflict in metadata.conflicts:
            if conflict in self._metadata:
                raise ValueError(f"Plugin {metadata.name} conflicts with {conflict}")
    
    def get(self, name: str) -> Optional[PluginBase]:
        return self._plugins.get(name)
    
    def get_metadata(self, name: str) -> Optional[PluginMetadata]:
        return self._metadata.get(name)
    
    def get_by_category(self, category: PluginCategory) -> List[PluginBase]:
        return [self._plugins[name] for name in self._categories[category]]
    
    def get_by_category_metadata(self, category: PluginCategory) -> List[PluginMetadata]:
        return [self._metadata[name] for name in self._categories[category]]
    
    def auto_select(self, category: PluginCategory, profile: Optional[str] = None) -> Optional[PluginBase]:
        """Auto-select best plugin for category based on profile."""
        candidates = [
            (meta.auto_select_priority, name) 
            for name, meta in self._metadata.items() 
            if meta.category == category
        ]
        
        if not candidates:
            return None
        
        # Filter by profile support
        if profile:
            filtered = [
                (p, n) for p, n in candidates 
                if not self._metadata[n].supported_profiles or profile in self._metadata[n].supported_profiles
            ]
            if filtered:
                candidates = filtered
        
        if not candidates:
            return None
        
        # Select highest priority
        candidates.sort(reverse=True)
        return self._plugins[candidates[0][1]]
    
    async def discover(self) -> int:
        """Discover and load all plugins from paths and entry points."""
        count = 0
        
        # Load from filesystem paths
        for path in self._plugin_paths:
            count += await self._load_from_path(path)
        
        # Load from entry points
        count += await self._load_from_entry_points()
        
        # Initialize all plugins in dependency order
        await self._initialize_all()
        
        return count
    
    async def _load_from_path(self, path: Path) -> int:
        """Load plugins from a filesystem path."""
        count = 0
        if not path.exists():
            return 0
        
        # Add to sys.path for imports
        parent = path.parent
        if str(parent) not in sys.path:
            sys.path.insert(0, str(parent))
        
        for py_file in path.rglob("*.py"):
            if py_file.name.startswith("_"):
                continue
            try:
                module_name = py_file.relative_to(parent).with_suffix("").as_posix().replace("/", ".")
                module = importlib.import_module(module_name)
                
                # Find plugin classes
                for name in dir(module):
                    obj = getattr(module, name)
                    if (inspect.isclass(obj) and 
                        issubclass(obj, PluginBase) and 
                        obj != PluginBase and
                        not inspect.isabstract(obj)):
                        
                        # Instantiate and register
                        plugin = obj()
                        self.register(plugin)
                        count += 1
            except Exception as e:
                print(f"Failed to load plugin from {py_file}: {e}")
        
        return count
    
    async def _load_from_entry_points(self) -> int:
        """Load plugins from setuptools entry points."""
        count = 0
        import importlib.metadata as metadata
        
        for group in self._entry_point_groups:
            try:
                eps = metadata.entry_points(group=group)
                for ep in eps:
                    try:
                        plugin_class = ep.load()
                        if inspect.isclass(plugin_class) and issubclass(plugin_class, PluginBase):
                            plugin = plugin_class()
                            self.register(plugin)
                            count += 1
                    except Exception as e:
                        print(f"Failed to load entry point {ep.name}: {e}")
            except Exception:
                pass  # Entry point group doesn't exist
        return count
    
    async def _initialize_all(self) -> None:
        """Initialize all plugins in dependency order."""
        # Build dependency graph
        initialized: set[str] = set()
        
        async def init_plugin(name: str) -> None:
            if name in initialized:
                return
            
            plugin = self._plugins[name]
            metadata = self._metadata[name]
            
            # Initialize dependencies first
            for dep in metadata.dependencies:
                if dep not in initialized:
                    await init_plugin(dep)
            
            # Validate config
            errors = plugin.validate_config()
            if errors:
                raise ValueError(f"Plugin {name} config validation failed: {errors}")
            
            await plugin.initialize()
            initialized.add(name)
        
        for name in self._load_order:
            await init_plugin(name)
    
    async def shutdown_all(self) -> None:
        """Shutdown all plugins in reverse order."""
        for name in reversed(self._load_order):
            plugin = self._plugins.get(name)
            if plugin:
                try:
                    await plugin.shutdown()
                except Exception as e:
                    print(f"Error shutting down {name}: {e}")
        self._plugins.clear()
        self._metadata.clear()
        for cat in self._categories:
            self._categories[cat].clear()
        self._load_order.clear()
    
    def list_plugins(self) -> List[Dict[str, Any]]:
        """List all registered plugins with metadata."""
        return [
            {
                "name": name,
                "version": meta.version,
                "category": meta.category.value,
                "description": meta.description,
                "capabilities": meta.capabilities,
                "profiles": meta.supported_profiles,
                "priority": meta.auto_select_priority,
            }
            for name, meta in self._metadata.items()
        ]


class PluginManager:
    """High-level plugin management with hot-reload support."""
    
    def __init__(self, registry: Optional[PluginRegistry] = None):
        self.registry = registry or PluginRegistry()
        self._hot_reload_watcher = None
    
    async def startup(self, plugin_paths: Optional[List[Path]] = None) -> int:
        """Startup plugin system."""
        if plugin_paths:
            for path in plugin_paths:
                self.registry.add_plugin_path(path)
        
        count = await self.registry.discover()
        return count
    
    async def shutdown(self) -> None:
        await self.registry.shutdown_all()
    
    async def reload_plugin(self, name: str) -> bool:
        """Hot-reload a single plugin."""
        if name not in self.registry._plugins:
            return False
        
        # Shutdown old
        old_plugin = self.registry._plugins[name]
        await old_plugin.shutdown()
        
        # Find and reload module
        # This is simplified - real implementation would track module
        return False
    
    def get_plugin(self, name: str) -> Optional[PluginBase]:
        return self.registry.get(name)
    
    def list_plugins(self) -> List[Dict[str, Any]]:
        return self.registry.list_plugins()


# Decorator for easy plugin creation
def plugin(
    name: str,
    version: str = "1.0.0",
    category: PluginCategory = PluginCategory.RENDERER,
    description: str = "",
    capabilities: Optional[List[str]] = None,
    supported_profiles: Optional[List[str]] = None,
    auto_select_priority: int = 0,
    **kwargs: Any,
) -> Callable[[Type[T]], Type[T]]:
    """Decorator to create a plugin class with metadata."""
    def decorator(cls: Type[T]) -> Type[T]:
        metadata = PluginMetadata(
            name=name,
            version=version,
            category=category,
            description=description,
            capabilities=capabilities or [],
            supported_profiles=supported_profiles or [],
            auto_select_priority=auto_select_priority,
            **kwargs
        )
        setattr(cls, "metadata", metadata)
        setattr(cls, "_pvse_plugin", True)
        return cls
    return decorator


# Built-in plugin categories
class RendererPlugin(PluginBase):
    """Base class for renderer plugins."""
    
    @abstractmethod
    async def compile(self, scene: Dict[str, Any], asset_resolver: Callable[[str, str], str]) -> Dict[str, Any]:
        """Compile VSDL scene to renderer-specific IR."""
        pass
    
    @abstractmethod
    async def render_preview(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: 'RenderProfile',
        output_dir: Path,
    ) -> 'RenderResult':
        pass
    
    @abstractmethod
    async def render_final(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: 'RenderProfile',
        output_dir: Path,
    ) -> 'RenderResult':
        pass


class StylePlugin(PluginBase):
    """Base class for style plugins."""
    
    @abstractmethod
    def compile(self, style_preset: 'AnimationStylePreset') -> Dict[str, Any]:
        """Compile style preset to renderer-agnostic format."""
        pass
    
    @abstractmethod
    def apply_to_visual_bible(self, visual_bible: Any, preset: 'AnimationStylePreset') -> None:
        """Apply style to Visual Bible."""
        pass


class ExporterPlugin(PluginBase):
    """Base class for exporter plugins."""
    
    @abstractmethod
    async def export(
        self,
        frames_dir: Path,
        output_path: Path,
        config: Dict[str, Any],
    ) -> Path:
        """Export frames to final format."""
        pass


class PipelinePlugin(PluginBase):
    """Base class for pipeline plugins."""
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any], context: 'PipelineContext') -> Dict[str, Any]:
        pass


class ValidatorPlugin(PluginBase):
    """Base class for validator plugins."""
    
    @abstractmethod
    async def validate(self, document: Dict[str, Any]) -> tuple[bool, List[str]]:
        pass


class AIPlugin(PluginBase):
    """Base class for AI plugins."""
    
    @abstractmethod
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        pass


# Plugin context types
@dataclass
class PipelineContext:
    project_id: str
    job_id: str
    variables: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RenderProfile:
    name: str
    width: int
    height: int
    frame_rate: int
    quality_preset: str
    enable_effects: bool
    enable_shadows: bool
    sample_rate: int = 48000


@dataclass
class RenderResult:
    job_id: str
    status: str  # completed, failed, cancelled
    output_uri: Optional[str]
    frames_rendered: int
    duration_seconds: float
    peak_memory_mb: int
    errors: List[str]
    warnings: List[str]
    metadata: Dict[str, Any]


# Global plugin registry instance
_plugin_registry: Optional[PluginRegistry] = None
_plugin_manager: Optional[PluginManager] = None


def get_plugin_registry() -> PluginRegistry:
    global _plugin_registry
    if _plugin_registry is None:
        _plugin_registry = PluginRegistry()
    return _plugin_registry


def get_plugin_manager() -> PluginManager:
    global _plugin_manager
    if _plugin_manager is None:
        _plugin_manager = PluginManager()
    return _plugin_manager


def set_plugin_registry(registry: PluginRegistry) -> None:
    global _plugin_registry
    _plugin_registry = registry


def set_plugin_manager(manager: PluginManager) -> None:
    global _plugin_manager
    _plugin_manager = manager


__all__ = [
    'PluginCategory',
    'PluginMetadata',
    'PluginBase',
    'PluginRegistry',
    'PluginManager',
    'RendererPlugin',
    'StylePlugin',
    'ExporterPlugin',
    'PipelinePlugin',
    'ValidatorPlugin',
    'AIPlugin',
    'PluginMetadata',
    'PluginCategory',
    'PipelineContext',
    'RenderProfile',
    'RenderResult',
    'get_plugin_registry',
    'get_plugin_manager',
    'set_plugin_registry',
    'set_plugin_manager',
    'plugin',
    'RendererPlugin',
    'StylePlugin',
    'ExporterPlugin',
    'PipelinePlugin',
    'ValidatorPlugin',
    'AIPlugin',
    'PipelineContext',
    'RenderProfile',
    'RenderResult',
]
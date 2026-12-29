"""PVSE Dependency Injection Container - Zero-boilerplate DI with @inject decorator."""

import inspect
import asyncio
from typing import Any, Callable, Dict, Type, TypeVar, Optional, cast, get_type_hints
from functools import wraps
from contextvars import ContextVar, Token

T = TypeVar('T')

# Context variable for request-scoped dependencies
_request_scope: ContextVar[Dict[Type[Any], Any]] = ContextVar('_request_scope', default={})

class Lifecycle:
    SINGLETON = "singleton"
    TRANSIENT = "transient"
    SCOPED = "scoped"

class Registration:
    def __init__(
        self,
        interface: Type[Any],
        implementation: Optional[Type[Any]] = None,
        factory: Optional[Callable[..., Any]] = None,
        instance: Any = None,
        lifecycle: str = Lifecycle.SINGLETON,
    ):
        self.interface = interface
        self.implementation = implementation or interface
        self.factory = factory
        self.instance = instance
        self.lifecycle = lifecycle
        self._singleton_instance: Any = None
        self._scoped_instances: Dict[int, Any] = {}

class Container:
    """Zero-boilerplate DI Container with @inject support."""

    def __init__(self) -> None:
        self._registrations: Dict[Type[Any], Registration] = {}
        self._resolving: set[Type[Any]] = set()
        self._lock = asyncio.Lock()

    def register(
        self,
        interface: Type[T],
        implementation: Optional[Type[T]] = None,
        *,
        factory: Optional[Callable[..., T]] = None,
        instance: Optional[T] = None,
        lifecycle: str = Lifecycle.SINGLETON,
    ) -> 'Container':
        """Register a dependency."""
        reg = Registration(
            interface=interface,
            implementation=implementation,
            factory=factory,
            instance=instance,
            lifecycle=lifecycle,
        )
        self._registrations[interface] = reg
        return self

    def register_singleton(self, interface: Type[T], implementation: Optional[Type[T]] = None) -> 'Container':
        return self.register(interface, implementation, lifecycle=Lifecycle.SINGLETON)

    def register_transient(self, interface: Type[T], implementation: Optional[Type[T]] = None) -> 'Container':
        return self.register(interface, implementation, lifecycle=Lifecycle.TRANSIENT)

    def register_scoped(self, interface: Type[T], implementation: Optional[Type[T]] = None) -> 'Container':
        return self.register(interface, implementation, lifecycle=Lifecycle.SCOPED)

    def register_factory(self, interface: Type[T], factory: Callable[..., T], lifecycle: str = Lifecycle.SINGLETON) -> 'Container':
        return self.register(interface, factory=factory, lifecycle=lifecycle)

    def register_instance(self, interface: Type[T], instance: T) -> 'Container':
        return self.register(interface, instance=instance, lifecycle=Lifecycle.SINGLETON)

    async def get(self, interface: Type[T]) -> T:
        """Resolve a dependency asynchronously."""
        async with self._lock:
            return self._resolve(interface)

    def get_sync(self, interface: Type[T]) -> T:
        """Resolve a dependency synchronously."""
        return self._resolve(interface)

    def _resolve(self, interface: Type[T]) -> T:
        """Internal resolution logic."""
        if interface in self._resolving:
            raise RuntimeError(f"Circular dependency detected for {interface}")

        registration = self._registrations.get(interface)
        if not registration:
            # Try to auto-register concrete classes
            if not inspect.isabstract(interface):
                registration = Registration(interface=interface, implementation=interface)
                self._registrations[interface] = registration
            else:
                raise KeyError(f"No registration for {interface}")

        self._resolving.add(interface)
        try:
            if registration.lifecycle == Lifecycle.SINGLETON:
                if registration._singleton_instance is None:
                    registration._singleton_instance = self._create_instance(registration)
                return cast(T, registration._singleton_instance)

            elif registration.lifecycle == Lifecycle.SCOPED:
                scope_id = id(_request_scope.get())
                if scope_id not in registration._scoped_instances:
                    registration._scoped_instances[scope_id] = self._create_instance(registration)
                return cast(T, registration._scoped_instances[scope_id])

            else:  # TRANSIENT
                return cast(T, self._create_instance(registration))
        finally:
            self._resolving.discard(interface)

    def _create_instance(self, registration: Registration) -> Any:
        """Create instance using factory, implementation, or instance."""
        if registration.instance is not None:
            return registration.instance

        if registration.factory:
            # Resolve factory dependencies
            sig = inspect.signature(registration.factory)
            kwargs: Dict[str, Any] = {}
            for param_name, param in sig.parameters.items():
                if param.annotation != inspect.Parameter.empty:
                    kwargs[param_name] = self._resolve(param.annotation)
            return registration.factory(**kwargs)

        # Instantiate implementation class
        implementation = registration.implementation
        sig = inspect.signature(implementation.__init__)
        init_kwargs: Dict[str, Any] = {}
        for param_name, param in sig.parameters.items():
            if param_name == 'self':
                continue
            if param.annotation != inspect.Parameter.empty:
                init_kwargs[param_name] = self._resolve(param.annotation)
            elif param.default != inspect.Parameter.empty:
                init_kwargs[param_name] = param.default
        return implementation(**init_kwargs)

    def create_scope(self) -> 'RequestScope':
        """Create a new request scope."""
        return RequestScope(self)

    def scan(self, *modules: str) -> 'Container':
        """Auto-register classes with @injectable decorator from modules."""
        for module_name in modules:
            module = __import__(module_name, fromlist=[''])
            for name in dir(module):
                obj = getattr(module, name)
                if inspect.isclass(obj) and hasattr(obj, '_pvse_injectable'):
                    lifecycle = getattr(obj, '_pvse_lifecycle', Lifecycle.SINGLETON)
                    self.register_singleton(obj) if lifecycle == Lifecycle.SINGLETON else (
                        self.register_transient(obj) if lifecycle == Lifecycle.TRANSIENT else
                        self.register_scoped(obj)
                    )
        return self

    def clear(self) -> None:
        """Clear all registrations (useful for testing)."""
        self._registrations.clear()


class RequestScope:
    """Context manager for request-scoped dependencies."""

    def __init__(self, container: Container) -> None:
        self.container = container
        self.token: Optional[Token[Dict[Type[Any], Any]]] = None

    def __enter__(self) -> 'RequestScope':
        self.token = _request_scope.set({})
        return self

    def __exit__(
        self,
        exc_type: Optional[type],
        exc_val: Optional[BaseException],
        exc_tb: Optional[Any],
    ) -> None:
        if self.token:
            _request_scope.reset(self.token)


def injectable(lifecycle: str = Lifecycle.SINGLETON) -> Callable[[Type[T]], Type[T]]:
    """Decorator to mark a class as injectable."""
    def decorator(cls: Type[T]) -> Type[T]:
        setattr(cls, '_pvse_injectable', True)
        setattr(cls, '_pvse_lifecycle', lifecycle)
        return cls
    return decorator


def inject(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator to auto-inject dependencies into a function/class."""
    sig = inspect.signature(func)

    @wraps(func)
    async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
        container = get_container()
        bound = sig.bind_partial(*args, **kwargs)
        for param_name, param in sig.parameters.items():
            if param_name not in bound.arguments and param.annotation != inspect.Parameter.empty:
                if param.annotation != inspect.Parameter.empty:
                    try:
                        dep = await container.get(param.annotation)
                        kwargs[param_name] = dep
                    except KeyError:
                        if param.default == inspect.Parameter.empty:
                            raise
        return await func(*args, **kwargs)

    @wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        container = get_container()
        bound = sig.bind_partial(*args, **kwargs)
        for param_name, param in sig.parameters.items():
            if param_name not in bound.arguments and param.annotation != inspect.Parameter.empty:
                if param.annotation != inspect.Parameter.empty:
                    try:
                        dep = container.get_sync(param.annotation)
                        kwargs[param_name] = dep
                    except KeyError:
                        if param.default == inspect.Parameter.empty:
                            raise
        return func(*args, **kwargs)

    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper


# Global container instance
_container: Optional[Container] = None

def get_container() -> Container:
    global _container
    if _container is None:
        _container = Container()
    assert _container is not None
    return _container

def set_container(container: Container) -> None:
    global _container
    _container = container

def create_container() -> Container:
    """Create and configure a new container."""
    return Container()


# Convenience decorators
def singleton(cls: Type[T]) -> Type[T]:
    setattr(cls, '_pvse_injectable', True)
    setattr(cls, '_pvse_lifecycle', Lifecycle.SINGLETON)
    return cls

def transient(cls: Type[T]) -> Type[T]:
    setattr(cls, '_pvse_injectable', True)
    setattr(cls, '_pvse_lifecycle', Lifecycle.TRANSIENT)
    return cls

def scoped(cls: Type[T]) -> Type[T]:
    setattr(cls, '_pvse_injectable', True)
    setattr(cls, '_pvse_lifecycle', Lifecycle.SCOPED)
    return cls


__all__ = [
    'Container',
    'RequestScope',
    'Lifecycle',
    'Registration',
    'injectable',
    'inject',
    'singleton',
    'transient',
    'scoped',
    'get_container',
    'set_container',
    'create_container',
    'injectable',
    'inject',
]

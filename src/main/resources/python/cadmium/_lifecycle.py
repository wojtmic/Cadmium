from enum import Enum


class LifecycleEvent(Enum):
    RELOAD = "reload"


_lifecycle_registry: dict[LifecycleEvent, list] = {}


def lifecycle(*events: LifecycleEvent):
    def decorator(func):
        for event in events:
            _lifecycle_registry.setdefault(event, []).append(func)
        return func
    return decorator


def _fire_lifecycle(event: LifecycleEvent):
    import traceback
    for handler in _lifecycle_registry.get(event, []):
        try:
            handler()
        except BaseException as e:
            name = getattr(handler, "__name__", repr(handler))
            formatted = "".join(traceback.format_exception(type(e), e, e.__traceback__))
            _plugin.getComponentLogger().error(
                f"Unhandled exception in lifecycle handler '{name}' for '{event.value}':\n{formatted}"
            )

import importlib
import os
import sys
import traceback

# folders inside the data folder that hold library code, not user scripts
_LIBRARY_DIRS = ("venv", ".cadmium_bundle", ".graalpy")


def _is_under(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def _is_user_module(name: str, mod, root: str) -> bool:
    if name == "cadmium" or name.startswith("cadmium."):
        return False
    file = getattr(mod, "__file__", None)
    paths = [file] if file else list(getattr(mod, "__path__", None) or [])
    for p in paths:
        real = os.path.realpath(p)
        if not _is_under(real, root):
            continue
        if any(_is_under(real, os.path.join(root, d)) for d in _LIBRARY_DIRS):
            continue
        return True
    return False


def _clear_registrations():
    import cadmium
    import cadmium.schedule
    import cadmium._async

    cadmium._registry.clear()
    cadmium._raw_registry.clear()
    _bridge.clearRaw()
    cadmium.schedule.cancel_all_tasks()
    cadmium._async._cancel_all()
    _coroutine_manager.shutdown()

    svc = sys.modules.get("cadmium.ext.svc")
    if svc is not None:
        svc._vc_registry.clear()
    keybinds = sys.modules.get("cadmium.fluorine.keybinds")
    if keybinds is not None:
        keybinds._handlers.clear()


def _purge_user_modules(root: str):
    root = os.path.realpath(root)
    # collect first: namespace packages resolve __path__ through their parent,
    # so deleting while scanning breaks children of an already-removed parent
    doomed = []
    for name, mod in list(sys.modules.items()):
        try:
            if mod is not None and _is_user_module(name, mod, root):
                doomed.append(name)
        except Exception:
            pass
    for name in doomed:
        sys.modules.pop(name, None)


def _load_entrypoint(module_name: str):
    """Imports the entrypoint. Returns a formatted traceback on failure, None on success."""
    importlib.invalidate_caches()
    try:
        importlib.import_module(module_name)
    except BaseException:
        sys.modules.pop(module_name, None)
        return traceback.format_exc()
    return None


def _teardown():
    from cadmium import _lifecycle

    _clear_registrations()
    _lifecycle._fire_lifecycle(_lifecycle.LifecycleEvent.RELOAD)
    _lifecycle._lifecycle_registry.clear()


def _soft_reload(root: str, module_name: str):
    _teardown()
    _purge_user_modules(root)
    return _load_entrypoint(module_name)

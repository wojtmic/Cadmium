import inspect
from dataclasses import dataclass, field
from typing import Optional
from cadmium.player import Player
from cadmium._async import is_async_callable

@dataclass
class CommandContext:
    sender: Player
    label: str
    argv: list = field(default_factory=list)

    @property
    def args(self):
        return self.argv


def _wrap_sender(raw_sender):
    return Player(raw=raw_sender)


def _accepts_sender(completer) -> bool:
    try:
        params = inspect.signature(completer).parameters.values()
    except (TypeError, ValueError):
        return False
    positional = 0
    for p in params:
        if p.kind is inspect.Parameter.VAR_POSITIONAL:
            return True
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD):
            positional += 1
    return positional >= 3


def _report_command_error(kind: str, name: str, func, exc: BaseException):
    import traceback
    func_name = getattr(func, "__name__", repr(func))
    frames = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in frames if "cadmium/command.py" not in f.filename]
    formatted = "".join(traceback.format_list(frames))
    formatted += f"{type(exc).__name__}: {exc}\n"

    _plugin.getComponentLogger().error(
        f"Unhandled exception in {kind} '{func_name}' for command '/{name}':\n{formatted}"
    )


def command(name: str, permission: str = None, completer=None):
    def decorator(func):
        func_is_async = is_async_callable(func)
        completer_wants_sender = completer is not None and _accepts_sender(completer)

        def executor(sender, label, args):
            py_sender = _wrap_sender(sender)
            if permission and not sender.hasPermission(permission):
                py_sender.send("<red>You don't have permission.")
                return
            ctx = CommandContext(sender=py_sender, label=label, argv=list(args))
            if func_is_async:
                near = py_sender.raw if hasattr(py_sender, "raw") else None
                _coroutine_manager.start(func, ctx, near)
            else:
                try:
                    func(ctx)
                except BaseException as e:
                    _report_command_error("command", name, func, e)
                    py_sender.send("<red>An internal error occurred while running this command.")

        def java_completer(sender, label, args):
            if completer is None:
                return []
            if permission and not sender.hasPermission(permission):
                return []
            arg_id = len(args) - 1
            full_args = list(args)
            try:
                if completer_wants_sender:
                    return completer(arg_id, full_args, _wrap_sender(sender)) or []
                return completer(arg_id, full_args) or []
            except BaseException as e:
                _report_command_error("completer", name, completer, e)
                return []

        _command_manager.register(name, executor, java_completer, permission)
        return func
    return decorator

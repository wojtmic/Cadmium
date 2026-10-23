#!/usr/bin/env python3
"""Generate java_types.pyi from stub-dump.json (produced by /cadmium dumpstubs)."""
import json
import keyword
import re
import sys
from pathlib import Path

PRIMITIVES = {
    "int": "builtins.int", "long": "builtins.int", "short": "builtins.int",
    "byte": "builtins.int", "char": "builtins.str",
    "double": "builtins.float", "float": "builtins.float",
    "boolean": "builtins.bool",
    "void": "None",
}

LANG_MAP = {
    "java.lang.String": "builtins.str",
    "java.lang.Object": "builtins.object",
    "java.lang.Integer": "builtins.int",
    "java.lang.Long": "builtins.int",
    "java.lang.Short": "builtins.int",
    "java.lang.Byte": "builtins.int",
    "java.lang.Double": "builtins.float",
    "java.lang.Float": "builtins.float",
    "java.lang.Boolean": "builtins.bool",
    "java.lang.Character": "builtins.str",
    "java.lang.CharSequence": "builtins.str",
    "java.lang.Number": "builtins.float",
    "java.lang.Void": "None",
}

CONTAINER_MAP = {
    "java.util.List": "JList",
    "java.util.Collection": "JList",
    "java.util.Set": "JList",
    "java.util.Map": "builtins.dict",
    "java.util.Optional": "Any",
    "com.google.common.collect.Multimap": "builtins.dict",
}

# Java collections keep their real Java method names at runtime (GraalPy does
# not rename them to add()->append() etc.) - map them to a small stub with
# the actual Java API instead of Python's `list`/`set`, which have different
# method names and would falsely flag working code like `.getDrops().add(x)`.
JAVA_COLLECTION_PREAMBLE = '''
class JList:
    def add(self, value: Any) -> bool: ...
    def get(self, index: int) -> Any: ...
    def size(self) -> int: ...
    def clear(self) -> None: ...
    def remove(self, value: Any) -> bool: ...
    def isEmpty(self) -> bool: ...
    def __iter__(self) -> Any: ...
'''

GENERIC_VAR_RE = re.compile(r"^[A-Z][0-9]?$")

TYPE_NAME_HINTS = {
    "boolean": "flag",
    "int": "value", "long": "value", "short": "value", "byte": "value",
    "double": "value", "float": "value",
    "char": "char",
    "java.lang.String": "text",
    "java.lang.CharSequence": "text",
    "java.lang.Object": "value",
    "java.lang.Integer": "value", "java.lang.Long": "value",
    "java.lang.Double": "value", "java.lang.Float": "value",
    "java.lang.Boolean": "flag", "java.lang.Number": "value",
}

CAMEL_BOUNDARY_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def param_name(java_type: str, declared: str | None) -> str:
    """Real name if the class carried one, else a name derived from the type."""
    if declared:
        return declared
    if java_type.endswith("[]"):
        base = param_name(java_type[:-2], None)
        return base + ("es" if base.endswith(("s", "x", "z", "ch", "sh")) else "s")
    if java_type in TYPE_NAME_HINTS:
        return TYPE_NAME_HINTS[java_type]
    if GENERIC_VAR_RE.match(java_type):
        return "value"
    simple = java_type.split("<", 1)[0].rsplit(".", 1)[-1].rsplit("$", 1)[-1]
    simple = re.sub(r"\W", "", simple)
    if not simple or not simple[0].isalpha():
        return "value"
    if simple.isupper():
        return simple.lower()
    return simple[0].lower() + simple[1:]


def nullable(java_type: str, known: dict) -> str:
    """Any Java reference can be null, so parameters accept None."""
    resolved = resolve_type(java_type, known)
    if java_type in PRIMITIVES or resolved == "Any" or resolved == "None":
        return resolved
    return f"{resolved} | None"


def breadth(rendered_params: list[str]) -> tuple[int, int]:
    """How permissive a signature is; broader ones must be listed last."""
    types = [p.split(": ", 1)[1].removesuffix(" | None") for p in rendered_params]
    return (
        sum(t in ("Any", "builtins.object") for t in types),
        sum(t == "builtins.float" for t in types),
    )


def signature_params(m: dict, known: dict) -> list[str]:
    """Rendered `name: type` params, with names deduped against each other."""
    raw = [(param_name(p["type"], p.get("name")), nullable(p["type"], known))
           for p in m["params"]]
    counts: dict[str, int] = {}
    for name, _ in raw:
        counts[name] = counts.get(name, 0) + 1

    seen: dict[str, int] = {}
    out = []
    for name, ptype in raw:
        if counts[name] > 1:
            seen[name] = seen.get(name, 0) + 1
            name = f"{name}{seen[name]}"
        if keyword.iskeyword(name) or keyword.issoftkeyword(name):
            name += "_"
        out.append(f"{name}: {ptype}")
    if m.get("varargs") and out:
        last_name, _, last_type = out[-1].partition(": ")
        last_type = last_type.removesuffix(" | None")
        inner = (last_type[len("builtins.list["):-1]
                 if last_type.startswith("builtins.list[") else "Any")
        out[-1] = f"*{last_name}: {inner}"
    return out


def stub_name(java_name: str) -> str:
    return "J" + java_name.rsplit(".", 1)[-1].replace("$", "_")


def resolve_type(java_type: str, known: dict) -> str:
    if java_type.endswith("[]"):
        return f"builtins.list[{resolve_type(java_type[:-2], known)}]"
    if java_type in PRIMITIVES:
        return PRIMITIVES[java_type]
    if java_type in LANG_MAP:
        return LANG_MAP[java_type]
    if GENERIC_VAR_RE.match(java_type):
        return "Any"
    if java_type in known:
        return known[java_type]
    return CONTAINER_MAP.get(java_type, "Any")


def emit_class(cls: dict, known: dict) -> str:
    name = stub_name(cls["name"])
    lines = []

    if cls["is_enum"]:
        lines.append(f"class {name}:")
        for const in cls["enum_constants"]:
            lines.append(f"    {const}: {name}")
        if not cls["enum_constants"]:
            lines.append("    pass")
    else:
        bases = [known[b] for b in [cls.get("superclass"), *cls.get("interfaces", [])] if b in known]
        base_str = f"({', '.join(bases)})" if bases else ""
        lines.append(f"class {name}{base_str}:")
        if not cls["fields"] and not cls["methods"]:
            lines.append("    pass")

    if not cls["is_enum"]:
        for f in cls["fields"]:
            if not f["static"] or keyword.iskeyword(f["name"]):
                continue
            lines.append(f"    {f['name']}: {resolve_type(f['type'], known)}")

    ctors = cls.get("constructors")
    if not cls["is_enum"]:
        if ctors is None:
            lines.append("    def __init__(self, *args: Any) -> None: ...")
        elif ctors:
            seen_ctors = set()
            rendered_ctors = []
            for c in ctors:
                params = signature_params(c, known)
                key = tuple(p.split(": ", 1)[1] for p in params)
                if key in seen_ctors:
                    continue
                seen_ctors.add(key)
                rendered_ctors.append(params)
            rendered_ctors.sort(key=breadth)
            for params in rendered_ctors:
                prefix = "    @overload\n" if len(rendered_ctors) > 1 else ""
                args = ", ".join(["self", *params])
                lines.append(f"{prefix}    def __init__({args}) -> None: ...")

    by_name: dict[str, list] = {}
    for m in cls["methods"]:
        by_name.setdefault(m["name"], []).append(m)

    for mname, overloads in by_name.items():
        # `or`/`and`/`from` etc. exist on the real Java object but aren't
        # reachable via dot syntax in Python (keyword after a dot is a
        # SyntaxError) - only getattr(obj, "or")(...) would work, so
        # there's no honest `def` to emit. Skip rather than mis-stub.
        if keyword.iskeyword(mname):
            continue

        statics = [m for m in overloads if m["static"]]
        instances = [m for m in overloads if not m["static"]]
        if statics and instances:
            overloads = statics if len(statics) >= len(instances) else instances

        rendered = []
        seen_sigs = set()
        for m in overloads:
            params = signature_params(m, known)
            key = tuple(p.split(": ", 1)[1] for p in params)
            if key in seen_sigs:
                continue
            seen_sigs.add(key)
            rendered.append((m, params))

        rendered.sort(key=lambda r: breadth(r[1]))

        decorate = len(rendered) > 1
        for m, params in rendered:
            ret = resolve_type(m["return_type"], known)
            args = ([] if m["static"] else ["self"]) + params
            prefix = ""
            if decorate:
                prefix += "    @overload\n"
            if m["static"]:
                prefix += "    @staticmethod\n"
            lines.append(f"{prefix}    def {mname}({', '.join(args)}) -> {ret}: ...")

    return "\n".join(lines)


JAVA_PYI_HEADER = '''"""Type stub for GraalPy's built-in `java` polyglot interop module.

AUTO-GENERATED from stub-dump.json - regenerate, don't hand-edit.

`java.type(...)` returns a live handle to the named Java class, acting as
both that class's constructor and its static namespace. Every class Cadmium
dumps stubs for gets an overload below, so `java.type("org.bukkit.Material")`
is typed as `type[JMaterial]` instead of `Any`; anything else falls through
to the untyped catch-all.
"""
import builtins
from typing import Any, Literal, overload

from java_types import (
'''


def emit_java_module(classes: list) -> str:
    names = sorted(stub_name(c["name"]) for c in classes)
    lines = [JAVA_PYI_HEADER.rstrip("\n")]
    lines.extend(f"    {n}," for n in names)
    lines.append(")\n")
    for c in sorted(classes, key=lambda c: c["name"]):
        lines.append("@overload")
        lines.append(
            f'def type(name: Literal["{c["name"]}"])'
            f' -> builtins.type[{stub_name(c["name"])}]: ...'
        )
    lines.append("@overload")
    lines.append("def type(name: builtins.str) -> Any: ...")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: emit_java_stubs.py <stub-dump.json> <output-dir>")

    dump = json.loads(Path(sys.argv[1]).read_text())
    classes = dump["classes"]
    known = {c["name"]: stub_name(c["name"]) for c in classes}

    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "java_types.pyi"

    header = (
            '"""AUTO-GENERATED from stub-dump.json - regenerate, don\'t hand-edit."""\n'
            '# mypy: disable-error-code="override"\n'
            "import builtins\n"
            "from typing import Any, overload\n"
            + JAVA_COLLECTION_PREAMBLE
            + "\n"
    )
    body = "\n\n".join(emit_class(c, known) for c in classes)
    out_file.write_text(header + body + "\n")

    java_file = out_dir / "java.pyi"
    java_file.write_text(emit_java_module(classes))

    print(f"wrote {out_file} and {java_file} ({len(classes)} classes)")


if __name__ == "__main__":
    main()
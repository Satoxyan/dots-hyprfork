#!/usr/bin/env bash
set -euo pipefail

exec python3 - <<'PY'
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
state_dir = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))
source = state_dir / "quickshell/user/generated/rscode-colors.json"
settings_path = HOME / ".rscode/User/settings.json"


def fail(message):
    print(f"sync_rscode_theme: {message}", file=sys.stderr)
    sys.exit(1)


def strip_jsonc(text):
    # RSCode settings.json accepts comments and trailing commas.
    out = []
    i, n = 0, len(text)
    in_string = escape = False
    while i < n:
        c = text[i]
        if in_string:
            out.append(c)
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i = min(i + 2, n)
            continue
        out.append(c)
        i += 1

    cleaned = "".join(out)
    out = []
    i, n = 0, len(cleaned)
    in_string = escape = False
    while i < n:
        c = cleaned[i]
        if in_string:
            out.append(c)
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            out.append(c)
            i += 1
            continue
        if c == ",":
            j = i + 1
            while j < n and cleaned[j] in " \t\r\n":
                j += 1
            if j < n and cleaned[j] in "}]":
                i += 1
                continue
        out.append(c)
        i += 1
    return "".join(out)


if not settings_path.exists():
    raise SystemExit(0)

try:
    payload = json.loads(source.read_text())
except (OSError, json.JSONDecodeError) as error:
    fail(f"cannot read {source}: {error}")

if not isinstance(payload, dict) or not isinstance(payload.get("theme"), str) or not payload["theme"]:
    fail(f"{source} has no theme name")

customizations = {}
for key in ("colorCustomizations", "tokenColorCustomizations"):
    value = payload.get(key)
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and isinstance(v, (str, dict)) for k, v in value.items()
    ):
        fail(f"{source} has an invalid {key}")
    customizations[key] = value

try:
    original = settings_path.read_text()
    settings = json.loads(strip_jsonc(original))
except (OSError, json.JSONDecodeError) as error:
    fail(f"cannot read {settings_path}: {error}")
if not isinstance(settings, dict):
    fail(f"{settings_path} is not a JSON object")

# shortcut: JSONC comments in settings.json are dropped when this rewrites the file, switch to a span-preserving editor if comments must survive.
settings["workbench.colorTheme"] = payload["theme"]
for setting, incoming in (
    ("workbench.colorCustomizations", customizations["colorCustomizations"]),
    ("editor.tokenColorCustomizations", customizations["tokenColorCustomizations"]),
):
    existing = settings.get(setting)
    if not isinstance(existing, dict):
        existing = {}
    existing.update(incoming)
    settings[setting] = existing

rendered = json.dumps(settings, ensure_ascii=False, indent=4) + "\n"
if rendered == original:
    raise SystemExit(0)

try:
    mode = stat.S_IMODE(settings_path.stat().st_mode)
    fd, tmp = tempfile.mkstemp(prefix=".settings.json.", dir=settings_path.parent, text=True)
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(rendered)
        os.chmod(tmp, mode)
        os.replace(tmp, settings_path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
except OSError as error:
    fail(f"cannot write {settings_path}: {error}")
PY

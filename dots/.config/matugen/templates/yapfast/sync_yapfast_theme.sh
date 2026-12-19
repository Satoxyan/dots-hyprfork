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
data_dir = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "yapfast"
source = state_dir / "quickshell/user/generated/yapfast-colors.json"
layout_path = data_dir / "layout.json"
theme_name = "Matugen"

REQUIRED = [
    "background", "on_surface", "surface_dim", "surface_container_lowest",
    "surface_container_low", "surface_container", "surface_container_high",
    "surface_container_highest", "on_surface_variant", "outline",
    "outline_variant", "primary", "on_primary", "error", "on_error",
]


def fail(message):
    print(f"sync_yapfast_theme: {message}", file=sys.stderr)
    sys.exit(1)


def luminance(hex_colour):
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def mix(a, b, amount):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * (1 - amount) + y * amount):02x}" for x, y in zip(pa, pb))


try:
    colours_in = json.loads(source.read_text())
except (OSError, json.JSONDecodeError) as error:
    fail(f"cannot read {source}: {error}")

missing = [key for key in REQUIRED if key not in colours_in]
if missing:
    fail(f"{source} is missing: {', '.join(missing)}")

c = colours_in
try:
    dark = luminance(c["background"]) < 0.5
except (TypeError, ValueError, IndexError):
    fail(f"{source} has an invalid background colour")
if not all(isinstance(c[key], str) and len(c[key]) == 7 and c[key].startswith("#") for key in REQUIRED):
    fail(f"{source} has a malformed colour value")

colours = {
    "rail": c["surface_dim"],
    "sidebar": c["surface_container_low"],
    "panel": c["surface_dim"],
    "chat": c["surface_container"],
    "stage": c["surface_container"],
    "raised": c["surface_container_high"],
    "field": c["surface_container_high"],
    "sunken": c["surface_container_lowest"],
    "hover": c["on_surface"] + ("14" if dark else "0f"),
    "active": c["surface_container_highest"],
    "row-hover": c["on_surface"] + ("0f" if dark else "0a"),
    "line": c["outline_variant"],
    "edge": c["outline_variant"],
    "outline": c["outline_variant"],
    "outline-chat": c["outline_variant"],
    "outline-field": c["outline_variant"],
    "text": c["on_surface"],
    "secondary": c["on_surface_variant"],
    "muted": c["outline"],
    "faint": c["outline_variant"],
    "accent": c["primary"],
    "accent-hover": mix(c["primary"], c["on_surface"], 0.12 if dark else 0.10),
    "on-accent": c["on_primary"],
    "accent-soft": c["primary"] + ("26" if dark else "2e"),
    "danger": c["error"],
    "danger-hover": mix(c["error"], c["on_surface"], 0.12 if dark else 0.10),
    "on-danger": c["on_error"],
    "live": "#3ecf7e" if dark else "#1f9d55",
    "loud": "#ff8c42" if dark else "#d9622b",
    "link": c["primary"],
    "button-default": c["surface_container_high"],
    "button-default-hover": c["surface_container_highest"],
    "overlay": "#ffffff" if dark else "#000000",
    "shimmer": "#ffffff10" if dark else "#ffffff66",
    "reply-spine": c["outline_variant"],
    "tooltip": c["surface_container_lowest"],
    "avatar": c["outline"],
}

if layout_path.exists():
    try:
        layout = json.loads(layout_path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {layout_path}: {error}")
    if not isinstance(layout, dict):
        fail(f"{layout_path} is not a JSON object")
else:
    layout = {}

custom_themes = layout.get("custom_themes")
if not isinstance(custom_themes, list):
    custom_themes = []
custom_themes = [entry for entry in custom_themes if isinstance(entry, dict)]

index = next((i for i, entry in enumerate(custom_themes) if entry.get("name") == theme_name), None)
existing_id = custom_themes[index].get("id") if index is not None else None
used_ids = {entry.get("id") for i, entry in enumerate(custom_themes) if i != index}

def valid_id(value):
    return (
        isinstance(value, str)
        and value.startswith("custom:")
        and value[7:].isdigit()
        and value not in used_ids
    )

if valid_id(existing_id):
    theme_id = existing_id
else:
    number = 1
    while f"custom:{number}" in used_ids:
        number += 1
    theme_id = f"custom:{number}"

theme = {
    "id": theme_id,
    "name": theme_name,
    "base": "yap",
    "dark": dark,
    "colours": colours,
}
if index is None:
    custom_themes.append(theme)
else:
    custom_themes[index] = theme

old_theme = layout.get("theme")
if old_theme != theme_id:
    if isinstance(old_theme, str) and old_theme:
        layout["previous_theme"] = old_theme
    layout["theme"] = theme_id
layout["custom_themes"] = custom_themes

try:
    data_dir.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(layout_path.stat().st_mode) if layout_path.exists() else 0o644
    fd, tmp = tempfile.mkstemp(prefix=".layout.json.", dir=data_dir, text=True)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(layout, handle, ensure_ascii=False, separators=(",", ":"))
            handle.write("\n")
        os.chmod(tmp, mode)
        os.replace(tmp, layout_path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
except OSError as error:
    fail(f"cannot write {layout_path}: {error}")
PY

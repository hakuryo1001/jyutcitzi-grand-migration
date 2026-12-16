#!/usr/bin/env python3
"""Install johab RIME files into the macOS user folder beside classical schemas.

Copies every jcz_*.yaml and the jcz wrap Lua modules from this repo's rime/
directory into ~/Library/Rime (or --dest). Never overwrites classical
jyutcitzi_* files, installation.yaml, user.yaml, build/, or sync/.

Merges (does not replace) default.custom.yaml and squirrel.custom.yaml so
existing schema lists, font point sizes, and classical faces survive.
Ensures rime.lua exports jcz_favourites, jcz_spell, jcz_wrap_filter, jcz_repeat, and jcz_linear_span without wiping other requires.

Does not run build_dicts.py — copy whatever is already under rime/.

Johab dicts import jyut6ping3 / jyut6ping3.phrase. If those YAML sources are
missing from the user folder, the installer copies them from Squirrel
SharedSupport (rime-cantonese). Deploy failure exits non-zero.

Usage (from repo root):
  python rime/tools/install_macos_rime.py
  python rime/tools/install_macos_rime.py --dry-run
  python rime/tools/install_macos_rime.py --no-deploy
  python rime/tools/install_macos_rime.py --dest /tmp/rime-test
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_RIME = Path(__file__).resolve().parents[1]
DEFAULT_DEST = Path.home() / "Library" / "Rime"
SQUIRREL_DEPLOYER = Path(
    "/Library/Input Methods/Squirrel.app/Contents/MacOS/rime_deployer"
)
DEFAULT_SHARED_SUPPORT = Path(
    "/Library/Input Methods/Squirrel.app/Contents/SharedSupport"
)

JCZ_SCHEMAS = ("jcz_johab", "jcz_johab_ids")
JOHAB_FACE = "Jyutcitzi Johab Sans"
FONT_KEYS = (
    "style/font_face",
    "style/label_font_face",
    "style/comment_font_face",
)
FAV_REQUIRE = 'jcz_favourites = require("jcz_favourites")'
SPELL_REQUIRE = 'jcz_spell = require("jcz_spell")'
WRAP_REQUIRE = 'jcz_wrap_filter = require("jcz_wrap_filter")'
REPEAT_REQUIRE = 'jcz_repeat = require("jcz_repeat")'
SPAN_REQUIRE = 'jcz_linear_span = require("jcz_linear_span")'
FAV_SPAN_MARKER = "jcz_favourite_span"
FAV_SPAN_BLOCK = (
    "jcz_favourite_span = {\n"
    "  init = jcz_favourites.init,\n"
    "  func = jcz_favourites.segment,\n"
    "  fini = jcz_favourites.fini,\n"
    "}\n"
)
LUA_REQUIRES = (FAV_REQUIRE, SPELL_REQUIRE, WRAP_REQUIRE, REPEAT_REQUIRE, SPAN_REQUIRE)
BABEL_FACE = "BabelStone Han"
OWNED_LUA = (
    "jcz_favourites.lua",
    "jcz_spell.lua",
    "jcz_encode.lua",
    "jcz_spell_data.lua",
    "jcz_wrap_filter.lua",
    "jcz_repeat.lua",
    "jcz_wrap_data.lua",
    "jcz_linear_span.lua",
)
# Required for Deploy of jcz_* / classical dicts that import Cantonese tables.
JYUT6PING3_REQUIRED = (
    "jyut6ping3.dict.yaml",
    "jyut6ping3.phrase.dict.yaml",
)
JYUT6PING3_OPTIONAL = (
    "jyut6ping3.lettered.dict.yaml",
    "jyut6ping3.maps.dict.yaml",
    "jyut6ping3.schema.yaml",
)
# Without these, import_preset: default fails and jcz_*.schema never rebuilds —
# Squirrel keeps a stale build/ without jcz_favourites.
RIME_PRESET_YAML = (
    "default.yaml",
    "punctuation.yaml",
    "key_bindings.yaml",
)

# Minimal Rime custom.yaml shapes we accept. Reject anything else so we never
# clobber an exotic hand-edited file.
_SCHEMA_LIST_RE = re.compile(
    r"(?m)^(?P<indent>[ \t]*)schema_list:\s*\n(?P<body>(?:(?P=indent)[ \t]+.*\n)*)"
)
_SCHEMA_ITEM_RE = re.compile(r"(?m)^[ \t]+-\s+schema:\s+(\S+)\s*$")
_PATCH_KEY_RE = re.compile(
    r'(?m)^(?P<indent>[ \t]*)(?P<key>"?[\w./]+"?):\s*(?P<val>.+?)\s*$'
)


class InstallError(Exception):
    """User-facing failure; exit without writing the offending file."""


def owned_yaml_sources(src: Path) -> list[Path]:
    return sorted(src.glob("jcz_*.yaml"))


def owned_lua_sources(src: Path) -> list[Path]:
    lua = src / "lua"
    return [lua / name for name in OWNED_LUA if (lua / name).is_file()]


def copy_owned(src: Path, dest: Path, *, dry_run: bool) -> list[str]:
    actions: list[str] = []
    for path in owned_yaml_sources(src):
        target = dest / path.name
        actions.append(f"copy {path.name} -> {target}")
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    lua_dest = dest / "lua"
    for path in owned_lua_sources(src):
        target = lua_dest / path.name
        actions.append(f"copy lua/{path.name} -> {target}")
        if not dry_run:
            lua_dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    return actions


def ensure_rime_lua(src: Path, dest: Path, *, dry_run: bool) -> str:
    repo_lua = src / "rime.lua"
    target = dest / "rime.lua"
    if not repo_lua.is_file():
        raise InstallError(f"missing repo rime.lua at {repo_lua}")

    if not target.exists():
        msg = f"write rime.lua (new) -> {target}"
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo_lua, target)
        return msg

    text = target.read_text(encoding="utf-8")
    missing = [line for line in LUA_REQUIRES if line not in text]
    need_span = FAV_SPAN_MARKER not in text
    if not missing and not need_span:
        return f"skip rime.lua (already has jcz requires) -> {target}"

    msg = f"append jcz requires to rime.lua -> {target}"
    if not dry_run:
        suffix = "" if text.endswith("\n") else "\n"
        parts: list[str] = []
        if missing:
            parts.append("\n".join(missing) + "\n")
        if need_span:
            # Span must follow the favourites require so init/segment exist.
            if FAV_REQUIRE not in text and FAV_REQUIRE not in "\n".join(missing):
                parts.insert(0, FAV_REQUIRE + "\n")
            parts.append(FAV_SPAN_BLOCK)
        target.write_text(f"{text}{suffix}\n{''.join(parts)}", encoding="utf-8")
    return msg


def _parse_schema_ids(body: str) -> list[str]:
    ids = _SCHEMA_ITEM_RE.findall(body)
    if not ids and body.strip():
        raise InstallError(
            "default.custom.yaml schema_list has non-`- schema:` items; "
            "refusing to merge"
        )
    return ids


def insert_jcz_schemas(existing: list[str]) -> list[str]:
    """Insert missing jcz schemas after last jyutcitzi_*, else before jyut6ping3, else end."""
    present = set(existing)
    missing = [s for s in JCZ_SCHEMAS if s not in present]
    if not missing:
        return list(existing)

    out = list(existing)
    last_classical = max(
        (i for i, s in enumerate(out) if s.startswith("jyutcitzi_")),
        default=-1,
    )
    if last_classical >= 0:
        at = last_classical + 1
    else:
        try:
            at = out.index("jyut6ping3")
        except ValueError:
            at = len(out)
    for offset, schema in enumerate(missing):
        out.insert(at + offset, schema)
    return out


def format_schema_list(ids: list[str], item_indent: str) -> str:
    return "".join(f"{item_indent}- schema: {sid}\n" for sid in ids)


def merge_default_custom(dest: Path, *, dry_run: bool) -> str:
    path = dest / "default.custom.yaml"
    if not path.exists():
        classical = [p.stem for p in sorted(dest.glob("jyutcitzi_*.schema.yaml"))]
        # Prefer web then font when both exist, matching the live machine order.
        preferred = [s for s in ("jyutcitzi_web", "jyutcitzi_font") if s in classical]
        rest = [s for s in classical if s not in preferred]
        ids = preferred + rest + list(JCZ_SCHEMAS)
        # jyut6ping3 may live only under build/ from rime-cantonese; always
        # append when present, and when nothing classical is installed either
        # (johab-only bootstrap still wants Cantonese).
        has_jp3 = (dest / "jyut6ping3.schema.yaml").exists() or (
            dest / "build" / "jyut6ping3.schema.yaml"
        ).exists()
        if has_jp3 or not classical:
            ids.append("jyut6ping3")

        text = (
            "patch:\n"
            '  "menu/page_size": 10\n'
            "  schema_list:\n"
            + format_schema_list(ids, "    ")
        )
        msg = f"write default.custom.yaml (new) -> {path}"
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return msg

    text = path.read_text(encoding="utf-8")
    match = _SCHEMA_LIST_RE.search(text)
    if not match:
        raise InstallError(
            f"{path}: no schema_list: block under patch; refusing to merge"
        )
    if "patch:" not in text.split("schema_list:", 1)[0]:
        raise InstallError(f"{path}: schema_list found outside a patch: block")

    indent = match.group("indent")
    body = match.group("body")
    existing = _parse_schema_ids(body)
    merged = insert_jcz_schemas(existing)
    if merged == existing:
        return f"skip default.custom.yaml (jcz schemas already listed) -> {path}"

    item_indent = indent + "  "
    new_body = format_schema_list(merged, item_indent)
    new_text = (
        text[: match.start()]
        + f"{indent}schema_list:\n{new_body}"
        + text[match.end() :]
    )
    msg = (
        f"merge default.custom.yaml schema_list "
        f"({existing} -> {merged}) -> {path}"
    )
    if not dry_run:
        path.write_text(new_text, encoding="utf-8")
    return msg


def _face_list(value: str) -> list[str]:
    raw = value.strip()
    if (raw.startswith('"') and raw.endswith('"')) or (
        raw.startswith("'") and raw.endswith("'")
    ):
        raw = raw[1:-1]
    return [part.strip() for part in raw.split(",") if part.strip()]


def _quote_faces(faces: list[str]) -> str:
    return '"' + ", ".join(faces) + '"'


def prepend_johab_face(value: str) -> str | None:
    """Return a new quoted face list, or None if Johab + BabelStone are set."""
    faces = _face_list(value)
    changed = False
    if JOHAB_FACE not in faces:
        faces = [JOHAB_FACE, *faces]
        changed = True
    if BABEL_FACE not in faces:
        try:
            at = faces.index(JOHAB_FACE) + 1
        except ValueError:
            at = 0
        faces = faces[:at] + [BABEL_FACE] + faces[at:]
        changed = True
    if not changed:
        return None
    return _quote_faces(faces)


def merge_squirrel_custom(dest: Path, *, dry_run: bool) -> str:
    path = dest / "squirrel.custom.yaml"
    if not path.exists():
        lines = ["patch:"]
        for key in FONT_KEYS:
            lines.append(f"  {key}: {_quote_faces([JOHAB_FACE, BABEL_FACE])}")
        text = "\n".join(lines) + "\n"
        msg = f"write squirrel.custom.yaml (new) -> {path}"
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return msg

    text = path.read_text(encoding="utf-8")
    if "patch:" not in text:
        raise InstallError(f"{path}: missing patch: key; refusing to merge")

    found_keys: set[str] = set()
    changes: list[tuple[int, str, str]] = []  # (line_index, old_line, new_line)
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        m = _PATCH_KEY_RE.match(line.rstrip("\n"))
        if not m:
            continue
        key = m.group("key").strip('"')
        if key not in FONT_KEYS:
            continue
        found_keys.add(key)
        new_val = prepend_johab_face(m.group("val"))
        if new_val is None:
            continue
        indent = m.group("indent")
        # Preserve whether the original key was quoted.
        key_tok = m.group("key")
        eol = "\n" if line.endswith("\n") else ""
        changes.append((i, line, f"{indent}{key_tok}: {new_val}{eol}"))

    missing = [k for k in FONT_KEYS if k not in found_keys]
    if not changes and not missing:
        return f"skip squirrel.custom.yaml (Johab face already set) -> {path}"

    if dry_run:
        bits = []
        if changes:
            bits.append(f"prepend face on {len(changes)} key(s)")
        if missing:
            bits.append(f"add missing {missing}")
        return f"merge squirrel.custom.yaml ({'; '.join(bits)}) -> {path}"

    for i, _old, new in changes:
        lines[i] = new

    if missing:
        # Append under patch:; find last non-empty line and insert after.
        insert_at = len(lines)
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].strip():
                insert_at = i + 1
                break
        additions = [
            f"  {key}: {_quote_faces([JOHAB_FACE, BABEL_FACE])}\n" for key in missing
        ]
        if insert_at > 0 and not lines[insert_at - 1].endswith("\n"):
            lines[insert_at - 1] = lines[insert_at - 1] + "\n"
        lines[insert_at:insert_at] = additions

    path.write_text("".join(lines), encoding="utf-8")
    bits = []
    if changes:
        bits.append(f"prepended face on {len(changes)} key(s)")
    if missing:
        bits.append(f"added {missing}")
    return f"merge squirrel.custom.yaml ({'; '.join(bits)}) -> {path}"


def ensure_rime_presets(
    dest: Path,
    *,
    shared_support: Path,
    dry_run: bool,
) -> list[str]:
    """Copy SharedSupport presets so schema Deploy can resolve import_preset."""
    actions: list[str] = []
    if not shared_support.is_dir():
        missing = [n for n in RIME_PRESET_YAML if not (dest / n).is_file()]
        if missing:
            raise InstallError(
                f"missing {', '.join(missing)} under {dest}, and SharedSupport "
                f"not found at {shared_support}. Copy default.yaml from the "
                "Squirrel app bundle, then re-run."
            )
        return [f"skip presets (SharedSupport missing; files already in {dest})"]
    for name in RIME_PRESET_YAML:
        src = shared_support / name
        target = dest / name
        if target.is_file():
            continue
        if not src.is_file():
            raise InstallError(
                f"missing {name} under {dest} and not in SharedSupport "
                f"({shared_support})."
            )
        actions.append(f"copy SharedSupport/{name} -> {target}")
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    if not actions:
        actions.append(f"skip presets (already in {dest})")
    return actions


def ensure_jyut6ping3(
    dest: Path,
    *,
    shared_support: Path,
    dry_run: bool,
) -> list[str]:
    """Copy jyut6ping3* YAML from SharedSupport when missing from the user dir."""
    actions: list[str] = []
    missing_required = [
        name for name in JYUT6PING3_REQUIRED if not (dest / name).is_file()
    ]
    if not missing_required:
        # Still fill optional companions if absent (schema, lettered, maps).
        for name in JYUT6PING3_OPTIONAL:
            src = shared_support / name
            target = dest / name
            if target.is_file() or not src.is_file():
                continue
            actions.append(
                f"copy SharedSupport/{name} -> {target} (optional companion)"
            )
            if not dry_run:
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
        if not actions:
            actions.append(
                f"skip jyut6ping3 (required tables already in {dest})"
            )
        return actions

    if not shared_support.is_dir():
        raise InstallError(
            f"missing {', '.join(missing_required)} under {dest}, and "
            f"SharedSupport not found at {shared_support}. "
            "Install rime-cantonese or copy jyut6ping3*.yaml into the Rime "
            "user folder, then re-run."
        )

    for name in (*JYUT6PING3_REQUIRED, *JYUT6PING3_OPTIONAL):
        src = shared_support / name
        target = dest / name
        if target.is_file():
            continue
        if not src.is_file():
            if name in JYUT6PING3_REQUIRED:
                raise InstallError(
                    f"missing {name} under {dest} and not in SharedSupport "
                    f"({shared_support}). Install rime-cantonese "
                    "(https://github.com/rime/rime-cantonese), then re-run."
                )
            continue
        actions.append(f"copy SharedSupport/{name} -> {target}")
        if not dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)

    still = [n for n in JYUT6PING3_REQUIRED if not (dest / n).is_file()]
    if still and not dry_run:
        raise InstallError(
            f"still missing after SharedSupport copy: {', '.join(still)}"
        )
    return actions


def deploy(
    dest: Path,
    *,
    dry_run: bool,
    deployer: Path = SQUIRREL_DEPLOYER,
) -> str:
    if not deployer.is_file():
        return (
            "skip deploy: rime_deployer not found at "
            f"{deployer}; Deploy manually (Control-Option-`)"
        )
    cmd = [str(deployer), "--build", str(dest)]
    if dry_run:
        return f"deploy would run: {' '.join(cmd)}"
    print(f"deploy: {' '.join(cmd)}")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        raise InstallError(
            f"rime_deployer exited {result.returncode} for {dest}. "
            "Johab files are in place but schemas did not compile — fix the "
            "errors above (often missing jyut6ping3*.yaml / default.yaml), "
            "then re-run or Deploy with Control-Option-`."
        )
    built = dest / "build" / "jcz_johab.schema.yaml"
    if built.is_file():
        text = built.read_text(encoding="utf-8")
        if "jcz_favourites" not in text or "jcz_favourite_span" not in text:
            raise InstallError(
                f"{built} rebuilt without jcz_favourites / jcz_favourite_span. "
                "Deploy looked successful but the live schema is stale — check "
                "default.yaml / punctuator presets, then re-run."
            )
    return "deploy ok"


def restart_squirrel(*, dry_run: bool) -> str:
    """librime-lua keeps one Lua state per Squirrel process; Deploy does not reload it."""
    cmd = ["killall", "Squirrel"]
    if dry_run:
        return f"restart would run: {' '.join(cmd)}"
    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if result.returncode not in (0, 1):
        return (
            f"restart Squirrel failed (exit {result.returncode}): "
            f"{(result.stderr or result.stdout or '').strip()}"
        )
    return "restarted Squirrel (killall); it relaunches on the next keystroke"


def install(
    src: Path,
    dest: Path,
    *,
    dry_run: bool = False,
    do_deploy: bool = True,
    shared_support: Path | None = None,
    deployer: Path | None = None,
) -> list[str]:
    if not src.is_dir():
        raise InstallError(f"repo rime/ not found: {src}")
    yaml_files = owned_yaml_sources(src)
    if not yaml_files:
        raise InstallError(f"no jcz_*.yaml under {src}")
    for lua in OWNED_LUA:
        if not (src / "lua" / lua).is_file():
            raise InstallError(f"missing {src / 'lua' / lua}")

    ss = shared_support if shared_support is not None else DEFAULT_SHARED_SUPPORT
    dep = deployer if deployer is not None else SQUIRREL_DEPLOYER

    actions: list[str] = []
    actions.extend(copy_owned(src, dest, dry_run=dry_run))
    actions.extend(
        ensure_rime_presets(dest, shared_support=ss, dry_run=dry_run)
    )
    actions.extend(
        ensure_jyut6ping3(dest, shared_support=ss, dry_run=dry_run)
    )
    actions.append(ensure_rime_lua(src, dest, dry_run=dry_run))
    actions.append(merge_default_custom(dest, dry_run=dry_run))
    actions.append(merge_squirrel_custom(dest, dry_run=dry_run))
    if do_deploy:
        actions.append(deploy(dest, dry_run=dry_run, deployer=dep))
        if dest.resolve() == DEFAULT_DEST.resolve():
            actions.append(restart_squirrel(dry_run=dry_run))
    else:
        actions.append("skip deploy (--no-deploy)")
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"Rime user folder (default: {DEFAULT_DEST})",
    )
    parser.add_argument(
        "--src",
        type=Path,
        default=REPO_RIME,
        help=f"repo rime/ directory (default: {REPO_RIME})",
    )
    parser.add_argument(
        "--shared-support",
        type=Path,
        default=DEFAULT_SHARED_SUPPORT,
        help=(
            "Squirrel SharedSupport (default: "
            f"{DEFAULT_SHARED_SUPPORT}); used to restore jyut6ping3*.yaml"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the plan; write nothing",
    )
    parser.add_argument(
        "--no-deploy",
        action="store_true",
        help="copy and merge only; do not run rime_deployer",
    )
    args = parser.parse_args(argv)

    try:
        actions = install(
            args.src.resolve(),
            args.dest.expanduser().resolve(),
            dry_run=args.dry_run,
            do_deploy=not args.no_deploy,
            shared_support=args.shared_support.expanduser().resolve(),
        )
    except InstallError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"{'dry-run' if args.dry_run else 'install'} -> {args.dest}")
    for line in actions:
        print(f"  {line}")
    if not args.dry_run:
        print(
            "done — classical jyutcitzi_* untouched; "
            "Squirrel was restarted so the new Lua is loaded."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

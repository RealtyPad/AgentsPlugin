#!/usr/bin/env python3
"""Validate the ChatGPT directory package and write the upload ZIP (DEV-1443).

    python3 chatgpt/build.py            submission build: merges review.json, needs 5 positive + 3 negative
                                        test cases and a demo_recording_url, else refuses
    python3 chatgpt/build.py --draft    draft build: leaves test cases and demo URL out (OpenAI keeps the
                                        values already saved in the dashboard)

Output: chatgpt/dist/realtypad-chatgpt-<version>[-draft].zip (gitignored). Needs Python 3.9+, Pillow and
jsonschema (pip install pillow jsonschema). The ZIP holds plugin.json, mcp.json and assets/ at its root.
"""
import argparse
import copy
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

try:
    import jsonschema
except ImportError:
    sys.exit("build: needs jsonschema (pip install jsonschema)")

HERE = Path(__file__).resolve().parent
OUT = HERE / "dist"
NS = "com.openai"
BANNED = re.compile(r"trial|pric(e|ing)|\bplans?\b|upgrade|subscri|\bfree\b|discount|billing|checkout|premium|promotions?\b|\bpromo\b", re.I)
MAX_IMG = 5 * 1024 * 1024


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def lum(hex_color):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def png_size(path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    return struct.unpack(">II", data[16:24])


def check_schema(doc, schema_file, errors, label):
    schema = json.loads((HERE / "schemas" / schema_file).read_text())
    for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(doc), key=str):
        errors.append(f"{label} schema: {'/'.join(map(str, e.path)) or '(root)'}: {e.message}")


def check_plugin(plugin, errors):
    check_schema(plugin, "plugin.schema.json", errors, "plugin.json")
    ext = plugin.get("extensions", {}).get(NS, {})
    ui = ext.get("interface", {})
    for key, limit in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000), ("developerName", 80)):
        v = ui.get(key)
        if not isinstance(v, str) or not v or len(v) > limit:
            errors.append(f"interface.{key} must be 1-{limit} characters")
    for key in ("category", "websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL", "logo"):
        if not ui.get(key):
            errors.append(f"interface.{key} is required")
    for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        v = ui.get(key, "")
        if not v.startswith("https://") or len(v) > 1024:
            errors.append(f"interface.{key} must be an https URL of at most 1024 characters")
    prompts = ui.get("defaultPrompt", [])
    if isinstance(prompts, str):
        prompts = [prompts]
    if not 1 <= len(prompts) <= 3 or len(set(prompts)) != len(prompts) or any(len(p) > 128 or "@" in p for p in prompts):
        errors.append("interface.defaultPrompt: 1-3 unique prompts, at most 128 characters, no @mentions")
    for key, bg in (("brandColor", "#FFFFFF"), ("brandColorDark", "#212121")):
        c = ui.get(key, "")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", c):
            errors.append(f"interface.{key} must be #RRGGBB")
        elif contrast(c, bg) < 2:
            errors.append(f"interface.{key} {c} has contrast {contrast(c, bg):.2f}:1 against {bg}, needs 2:1")
    countries = ext.get("publication", {}).get("countries")
    if not countries or any(not re.fullmatch(r"[A-Z]{2}", c) for c in countries):
        errors.append("publication.countries must be uppercase two-letter codes")
    if not ext.get("publication", {}).get("release_notes"):
        errors.append("publication.release_notes is required")
    if ext.get("review", {}).get("commerce") is not False:
        errors.append("review.commerce must be false")
    for bad in ("test_credentials", "reviewer_instructions"):
        if bad in json.dumps(ext.get("review", {})):
            errors.append(f"review.{bad} is rejected by OpenAI; enter it in the dashboard")
    text = json.dumps([plugin.get("description"), ui, ext.get("publication")], ensure_ascii=False)
    for m in BANNED.finditer(text):
        errors.append(f"listing text has a banned word: {m.group(0)!r}")
    for key in ("logo", "logoDark", "composerIcon", "composerIconDark"):
        rel = ui.get(key)
        if not rel:
            errors.append(f"interface.{key} is required")
            continue
        p = (HERE / rel).resolve()
        if not rel.startswith("./") or not p.is_file() or HERE not in p.parents:
            errors.append(f"interface.{key} {rel!r} must be a ./ path to a file inside chatgpt/")
            continue
        try:
            w, h = png_size(p)
        except ValueError as e:
            errors.append(f"{rel}: {e}")
            continue
        if w != h or w < 48 or w > 4096 or p.stat().st_size > MAX_IMG:
            errors.append(f"{rel}: must be square, 48-4096 px, at most 5 MiB (is {w}x{h})")


def check_mcp(mcp, errors):
    # OpenAI's guide puts extensions["com.openai"].auth inside the server entry, but the published
    # Agent Plugins MCP schema is closed and has no "extensions" member there. Validate the rest against
    # the schema, and the OpenAI block against OpenAI's rules below.
    stripped = copy.deepcopy(mcp)
    servers = stripped.get("mcpServers", {})
    for s in servers.values():
        s.pop("extensions", None)
    check_schema(stripped, "mcp.schema.json", errors, "mcp.json")
    real = mcp.get("mcpServers", {})
    if len(real) != 1:
        errors.append("mcp.json must hold exactly one server")
        return
    (name, server), = real.items()
    if server.get("type") != "streamable-http" or not server.get("url", "").startswith("https://"):
        errors.append("mcp.json server must be streamable-http with an https url")
    if server.get("headers"):
        errors.append("mcp.json must have no headers")
    if set(server) - {"type", "url", "extensions"} or set(server.get("extensions", {})) - {NS}:
        errors.append("mcp.json server has unexpected members")
    auth = server.get("extensions", {}).get(NS, {}).get("auth", {})
    if auth.get("type") != "oauth" or auth.get("client", {}).get("mode") != "dcr":
        errors.append("mcp.json auth must be oauth with client.mode dcr")
    for key in ("authorizationUrl", "tokenUrl", "registrationUrl"):
        if not str(auth.get(key, "")).startswith("https://"):
            errors.append(f"mcp.json auth.{key} must be an https URL")
    if re.search(r"secret|api[_-]?key|password|bearer|clientid", json.dumps(mcp), re.I):
        errors.append("mcp.json must hold no secrets, keys or client ids")
    if set(auth.get("client", {})) - {"mode"}:
        errors.append("mcp.json auth.client for dcr holds only mode (registrationUrl sits beside tokenUrl)")


def check_review(review, errors):
    tc = review.get("test_cases", {})
    pos, neg = tc.get("positive", []), tc.get("negative", [])
    if len(pos) != 5 or len(neg) != 3:
        errors.append(f"review.json has {len(pos)} positive and {len(neg)} negative test cases; a submission needs exactly 5 and 3 (MAR-125 fills them; use --draft before that)")
    for i, c in enumerate(pos):
        for k in ("description", "prompt", "tools_triggered", "expected_behavior"):
            if not c.get(k):
                errors.append(f"review.json positive[{i}] is missing {k}")
    for i, c in enumerate(neg):
        for k in ("description", "prompt"):
            if not c.get(k):
                errors.append(f"review.json negative[{i}] is missing {k}")
    if not str(review.get("demo_recording_url", "")).startswith("https://"):
        errors.append("review.json needs an https demo_recording_url")
    for bad in ("test_credentials", "reviewer_instructions"):
        if bad in json.dumps(review):
            errors.append(f"review.json must not hold {bad}: enter it in the dashboard")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draft", action="store_true", help="leave review test cases and demo URL out")
    args = ap.parse_args()
    plugin, mcp, review = load("plugin.json"), load("mcp.json"), load("review.json")
    errors = []
    check_plugin(plugin, errors)
    check_mcp(mcp, errors)
    out_plugin = copy.deepcopy(plugin)
    if not args.draft:
        check_review(review, errors)
        rv = out_plugin["extensions"][NS].setdefault("review", {})
        rv["test_cases"] = review.get("test_cases", {})
        rv["demo_recording_url"] = review.get("demo_recording_url", "")
        check_plugin(out_plugin, [])  # shape only; errors above already cover it
    if errors:
        print("build refused:\n  - " + "\n  - ".join(errors), file=sys.stderr)
        return 1
    ui = out_plugin["extensions"][NS]["interface"]
    files = {"plugin.json": (json.dumps(out_plugin, indent=2, ensure_ascii=False) + "\n").encode(),
             "mcp.json": (json.dumps(mcp, indent=2, ensure_ascii=False) + "\n").encode()}
    for key in ("logo", "logoDark", "composerIcon", "composerIconDark"):
        rel = ui[key][2:]
        files[rel] = (HERE / rel).read_bytes()
    OUT.mkdir(exist_ok=True)
    zpath = OUT / f"realtypad-chatgpt-{plugin['version']}{'-draft' if args.draft else ''}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name])
    print(f"wrote {zpath.relative_to(HERE.parent)} ({'draft: no test cases or demo URL' if args.draft else 'submission'})")
    for name in sorted(files):
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Build the freeze manifest for the rebuilt CMS AN-24-063 package."""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "output" / "analysis_note" / "rebuilt_cms_an"
MAIN_TEX = NOTE / "cmsan_24_063_rebuilt.tex"
BUILD_PDF = NOTE / "build" / "cmsan_24_063_rebuilt.pdf"
BUILD_LOG = NOTE / "build" / "cmsan_24_063_rebuilt.log"
OUT_JSON = NOTE / "freeze_manifest.json"
OUT_MD = NOTE / "freeze_manifest.md"
OUT_CSV = NOTE / "freeze_manifest_files.csv"

RE_INPUT = re.compile(r"\\input\{([^}]+)\}")
RE_GRAPHICS = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
RE_GRAPHICSPATH = re.compile(r"\\graphicspath\{((?:\{[^}]+\})+)\}")


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def csv_rows(path: Path) -> int | None:
    if path.suffix.lower() != ".csv" or not path.exists():
        return None
    with path.open(newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def json_summary(path: Path) -> dict[str, Any] | None:
    if path.suffix.lower() != ".json" or not path.exists():
        return None
    try:
        with path.open() as handle:
            data = json.load(handle)
    except Exception:
        return None
    if isinstance(data, dict):
        return {"top_level_type": "object", "top_level_keys": sorted(data.keys())[:20], "top_level_key_count": len(data)}
    if isinstance(data, list):
        return {"top_level_type": "array", "entries": len(data)}
    return {"top_level_type": type(data).__name__}


def entry(path: Path, category: str, role: str) -> dict[str, Any]:
    exists = path.exists()
    item: dict[str, Any] = {
        "category": category,
        "role": role,
        "path": rel(path) if path.is_absolute() or path.exists() else path.as_posix(),
        "exists": exists,
    }
    if exists:
        stat = path.stat()
        item.update(
            {
                "bytes": stat.st_size,
                "mtime_utc": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
                "sha256": sha256(path),
            }
        )
        rows = csv_rows(path)
        if rows is not None:
            item["csv_rows"] = rows
        summary = json_summary(path)
        if summary is not None:
            item["json_summary"] = summary
    return item


def tex_inputs(start: Path) -> list[Path]:
    seen: set[Path] = set()
    ordered: list[Path] = []

    def visit(path: Path) -> None:
        path = path.resolve()
        if path in seen:
            return
        seen.add(path)
        ordered.append(path)
        if not path.exists():
            return
        text = path.read_text()
        for match in RE_INPUT.finditer(text):
            raw = match.group(1)
            if raw.startswith("#"):
                continue
            child = (NOTE / raw).with_suffix(".tex") if Path(raw).suffix == "" else (NOTE / raw)
            visit(child)

    visit(start)
    return ordered


def graphic_paths(main_text: str) -> list[Path]:
    paths: list[Path] = []
    for group in RE_GRAPHICSPATH.findall(main_text):
        for raw in re.findall(r"\{([^}]+)\}", group):
            paths.append((NOTE / raw).resolve())
    return paths


def resolve_graphic(raw: str, search_paths: list[Path]) -> Path:
    candidate = (NOTE / raw).resolve()
    if candidate.exists():
        return candidate
    raw_path = Path(raw)
    for base in search_paths:
        candidate = (base / raw_path).resolve()
        if candidate.exists():
            return candidate
    return (search_paths[0] / raw_path).resolve() if search_paths else (NOTE / raw_path).resolve()


def tex_graphics(paths: list[Path], search_paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    ordered: list[Path] = []
    for path in paths:
        if not path.exists():
            continue
        text = path.read_text()
        raw_paths: list[str] = []
        for match in RE_GRAPHICS.finditer(text):
            raw = match.group(1)
            if "#" in raw:
                continue
            raw_paths.append(raw)
        for args in latex_macro_args(text, "appplot", 4):
            raw_paths.append(args[1])
        for args in latex_macro_args(text, "apptwoplot", 5):
            raw_paths.extend([args[0], args[1]])
        for raw in raw_paths:
            resolved = resolve_graphic(raw, search_paths)
            if resolved not in seen:
                seen.add(resolved)
                ordered.append(resolved)
    return ordered


def latex_macro_args(text: str, macro: str, nargs: int) -> list[list[str]]:
    out: list[list[str]] = []
    token = "\\" + macro
    pos = 0
    while True:
        idx = text.find(token, pos)
        if idx < 0:
            break
        j = idx + len(token)
        args: list[str] = []
        ok = True
        for _ in range(nargs):
            while j < len(text) and text[j].isspace():
                j += 1
            if j >= len(text) or text[j] != "{":
                ok = False
                break
            depth = 0
            start = j + 1
            while j < len(text):
                char = text[j]
                if char == "{" and (j == 0 or text[j - 1] != "\\"):
                    depth += 1
                elif char == "}" and (j == 0 or text[j - 1] != "\\"):
                    depth -= 1
                    if depth == 0:
                        args.append(text[start:j])
                        j += 1
                        break
                j += 1
            else:
                ok = False
                break
        if ok and len(args) == nargs:
            out.append(args)
            pos = j
        else:
            pos = idx + len(token)
    return out


def extract_files_dict(script: Path) -> dict[str, Path]:
    tree = ast.parse(script.read_text())

    def eval_path(node: ast.AST) -> Path:
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return eval_path(node.left) / eval_path(node.right)
        if isinstance(node, ast.Name) and node.id == "ROOT":
            return ROOT
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return Path(node.value)
        raise ValueError(ast.dump(node))

    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(target, ast.Name) and target.id == "FILES" for target in node.targets):
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        out: dict[str, Path] = {}
        for key, value in zip(node.value.keys, node.value.values):
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out[key.value] = eval_path(value).resolve()
        return out
    return {}


def companion_pngs(graphics: list[Path]) -> list[Path]:
    out: list[Path] = []
    for path in graphics:
        if path.suffix.lower() == ".pdf":
            png = path.with_suffix(".png")
            if png.exists():
                out.append(png)
    return out


def add_entries(entries: list[dict[str, Any]], paths: list[Path], category: str, role: str) -> None:
    seen = {item["path"] for item in entries}
    for path in paths:
        item = entry(path, category, role)
        key = item["path"]
        if key not in seen:
            entries.append(item)
            seen.add(key)


def render_markdown(manifest: dict[str, Any]) -> str:
    files = manifest["files"]
    missing = [item for item in files if not item["exists"]]
    by_category: dict[str, list[dict[str, Any]]] = {}
    for item in files:
        by_category.setdefault(item["category"], []).append(item)

    lines = [
        "# Rebuilt CMS AN-24-063 Freeze Manifest",
        "",
        f"Generated: `{manifest['generated_utc']}`",
        "",
        "## Freeze Summary",
        "",
        f"- Final PDF: `{manifest['final_pdf']}`",
        f"- Main TeX: `{manifest['main_tex']}`",
        f"- Total tracked files: {len(files)}",
        f"- Missing files: {len(missing)}",
        f"- Current compile status: {manifest['compile_status']}",
        "",
        "## Rebuild Commands",
        "",
        "Run the first two and final commands from the repository root.  Run the LaTeX helper from the Codex LaTeX plugin directory as shown:",
        "",
        "```bash",
        "python3 scripts/make_final_an_paper_plots.py",
        "python3 scripts/build_rebuilt_an_tables.py",
        'cd /Users/thomasewald/.codex/plugins/cache/openai-bundled/latex/0.2.4',
        'python3 scripts/compile_latex.py "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis/output/analysis_note/rebuilt_cms_an/cmsan_24_063_rebuilt.tex" --compiler texlive --output-directory "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis/output/analysis_note/rebuilt_cms_an/build"',
        'cd "/Users/thomasewald/Documents/Secured from rest of the computer: make a workflow to reproduce this analysis"',
        "python3 scripts/build_rebuilt_an_freeze_manifest.py",
        "```",
        "",
        "The LaTeX compile command uses the Codex LaTeX plugin helper because the helper script is not part of this repository.",
        "",
        "## Categories",
        "",
    ]
    for category in sorted(by_category):
        rows = by_category[category]
        missing_count = sum(1 for item in rows if not item["exists"])
        lines.append(f"- `{category}`: {len(rows)} files, {missing_count} missing")
    lines.extend(["", "## File Inventory", ""])
    for category in sorted(by_category):
        lines.extend([f"### {category}", ""])
        for item in sorted(by_category[category], key=lambda x: x["path"]):
            status = "ok" if item["exists"] else "missing"
            detail = f"{item.get('bytes', 0)} bytes" if item["exists"] else "not found"
            if "csv_rows" in item:
                detail += f", {item['csv_rows']} CSV rows"
            lines.append(f"- `{item['path']}` - {status}; {detail}; role: {item['role']}")
        lines.append("")
    lines.extend(
        [
            "## Notes",
            "",
            "- The generated-table and generated-figure scripts are included as manifest source scripts.",
            "- The raw-yield appendix PNGs are included because they are directly referenced by Section 13.",
            "- Historical render PNGs under `build/step*_render/` are intentionally not part of the freeze package; they are QA artifacts, not source inputs.",
            "- The full JSON manifest includes SHA-256 hashes, sizes, mtimes, CSV row counts, and JSON top-level summaries where applicable.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    main_text = MAIN_TEX.read_text()
    tex = tex_inputs(MAIN_TEX)
    gpaths = graphic_paths(main_text)
    graphics = tex_graphics(tex, gpaths)
    previews = companion_pngs([path for path in graphics if ROOT in path.resolve().parents or path.resolve() == ROOT])
    table_inputs = [path for path in tex if "/tables/" in path.as_posix()]
    note_sources = [path for path in tex if path not in table_inputs]
    step_audits = sorted((NOTE / "step_audits").glob("step*.md"))
    handoff_docs = [
        NOTE / "reviewer_signoff_packet.md",
        NOTE / "professor_handoff_packet.md",
    ]

    table_script = ROOT / "scripts" / "build_rebuilt_an_tables.py"
    plot_script = ROOT / "scripts" / "make_final_an_paper_plots.py"
    manifest_script = ROOT / "scripts" / "build_rebuilt_an_freeze_manifest.py"
    source_scripts = [
        table_script,
        plot_script,
        manifest_script,
        ROOT / "scripts" / "compute_final_cross_sections.py",
        ROOT / "scripts" / "promote_twiki_primary_raw_yields_to_final_inputs.py",
        ROOT / "scripts" / "promote_twiki_primary_dls3d_prompt_fractions_to_scenario.py",
        ROOT / "scripts" / "build_final_mc_efficiency_systematic_sidecar.py",
        ROOT / "scripts" / "promote_systematics_to_final_inputs.py",
        ROOT / "scripts" / "promote_hf_threshold_systematic.py",
        ROOT / "scripts" / "promote_emd_pileup_to_final_inputs.py",
        ROOT / "scripts" / "promote_hydjet_contamination_upper_bound.py",
        ROOT / "scripts" / "run_twiki_primary_raw_yield_systematic_envelope.py",
        ROOT / "scripts" / "build_twiki_primary_dls3d_prompt_fraction_fit.py",
    ]

    strict_inputs: dict[str, Path] = {}
    for script in (table_script, plot_script):
        for key, path in extract_files_dict(script).items():
            strict_inputs[f"{script.name}:{key}"] = path

    entries: list[dict[str, Any]] = []
    add_entries(entries, [BUILD_PDF, BUILD_LOG], "build_output", "latest compiled note output")
    add_entries(entries, note_sources, "latex_source", "main note TeX source")
    add_entries(entries, table_inputs, "generated_table_tex", "generated table included by note")
    add_entries(entries, graphics, "note_graphic", "graphic directly included by note")
    add_entries(entries, previews, "figure_preview", "PNG companion for note PDF figure")
    add_entries(entries, sorted(strict_inputs.values()), "strict_input", "machine-readable input used by tables or figures")
    add_entries(entries, source_scripts, "source_script", "script required to rebuild tables, figures, or central inputs")
    add_entries(entries, step_audits, "step_audit", "human-readable rebuild audit trail")
    add_entries(entries, handoff_docs, "handoff_doc", "professor or reviewer handoff document")

    missing = [item for item in entries if not item["exists"]]
    compile_status = "passed; latest PDF and log present" if BUILD_PDF.exists() and BUILD_LOG.exists() and not missing else "check manifest missing files"
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repository_root": str(ROOT),
        "main_tex": rel(MAIN_TEX),
        "final_pdf": rel(BUILD_PDF),
        "compile_status": compile_status,
        "counts": {
            "files": len(entries),
            "missing": len(missing),
            "latex_sources": len(note_sources),
            "generated_tables": len(table_inputs),
            "note_graphics": len(graphics),
            "strict_inputs": len(set(strict_inputs.values())),
            "step_audits": len(step_audits),
            "handoff_docs": len(handoff_docs),
        },
        "files": entries,
    }

    OUT_JSON.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    OUT_MD.write_text(render_markdown(manifest))
    with OUT_CSV.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["category", "role", "path", "exists", "bytes", "sha256", "csv_rows"])
        writer.writeheader()
        for item in entries:
            writer.writerow({key: item.get(key, "") for key in writer.fieldnames})
    print(f"Wrote {OUT_MD}")
    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_CSV}")
    print(f"Tracked files: {len(entries)}; missing: {len(missing)}")


if __name__ == "__main__":
    main()

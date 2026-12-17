#!/usr/bin/env python3
"""Verify a dataflow-atlas companion Markdown document against its DAG spec and codebase.

Checks:
  1. 100% node ID and Inputs/Outputs parity with the DAG JSON spec (when --spec is given).
  2. Internal #ID anchor integrity.
  3. Relative file link existence and #Lstart / #Lstart-Lend line bounds.
  4. Symbol-in-range / enclosing-scope sanity check to catch shifted or renamed code links.
  5. VS Code Markdown Preview styling checks (no inner backticks hiding blue link styling,
     no unescaped dunder `__` bolding, no unlinked source/data filenames).
  6. Optional git drift check (--check-git) comparing the pinned commit in the doc header
     against HEAD and the working tree for all linked files.

Usage:
  python3 verify_dag_doc.py --doc docs/my_dag.md --spec /tmp/my_dag_spec.json --check-git
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Optional

CODE_EXT_RE = re.compile(
    r"\b[\w./-]+\.(?:py|r|R|jl|cpp|cc|c|h|hpp|rs|ts|tsx|js|jsx|sql|csv|tsv|json|yaml|yml|toml|cif)\b"
)
PIN_SHA_RE = re.compile(
    r"(?:pinned\s+to\s+commit|commit)[\s*:`]+([0-9a-f]{7,40})\b",
    re.IGNORECASE,
)
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
ANCHOR_RE = re.compile(r'<a\s+id="([^"]+)"></a>')


def _symbol_in_scope(sym: str, lines: list[str], start: int, end: int) -> tuple[bool, str]:
    """Check if `sym` appears in [start..end] or in an enclosing definition above `start`."""
    snippet = "\n".join(lines[start - 1 : end])
    if sym in snippet:
        return True, "exact"

    # Handle dotted names like Class.method by checking the leaf method name too
    leaf = sym.split(".")[-1]
    if leaf != sym and leaf in snippet:
        return True, "leaf"

    # Check up to 100 lines above `start` for an enclosing def/class/assignment naming `sym`
    lookback_start = max(0, start - 101)
    above = lines[lookback_start : start - 1]
    def_pat = re.compile(rf"\b(?:def|class)\s+{re.escape(leaf)}\b|^\s*{re.escape(leaf)}\s*[:=]")
    for ln in reversed(above):
        if def_pat.search(ln):
            return True, "enclosing"

    # Check small shift (±10 lines) as a helpful hint
    win_s = max(0, start - 11)
    win_e = min(len(lines), end + 10)
    if leaf in "\n".join(lines[win_s:win_e]):
        return False, "shifted_nearby"
    return False, "missing"


def _extract_leading_symbol(label: str) -> Optional[str]:
    """Extract a leading code identifier from a link label like `resolve\\_sites (sites.py:75)`."""
    clean = label.replace("`", "").replace(r"\_", "_").strip()
    # Skip labels that are purely file paths / filenames with extensions
    head = clean.split()[0] if clean else ""
    head = head.strip("(),:")
    if not head or "/" in head or ":" in head:
        return None
    if re.search(r"\.[a-zA-Z0-9]+$", head) and not re.match(r"^[A-Z][A-Za-z0-9_]*\.[A-Za-z_]", head):
        return None
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", head):
        return head
    return None


def _run_git_drift_check(doc_path: Path, text: str, linked_files: set[Path]) -> list[str]:
    notes: list[str] = []
    m = PIN_SHA_RE.search("\n".join(text.splitlines()[:40]))
    if not m:
        notes.append("GIT DRIFT: No pinned commit SHA found in the first 40 lines of the doc.")
        return notes

    sha = m.group(1)
    repo_root_proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=doc_path.parent,
        capture_output=True,
        text=True,
    )
    if repo_root_proc.returncode != 0:
        notes.append(f"GIT DRIFT: Pinned to {sha}, but {doc_path.parent} is not inside a git repo.")
        return notes

    repo_root = Path(repo_root_proc.stdout.strip()).resolve()
    rel_paths = []
    for lf in sorted(linked_files):
        try:
            rel_paths.append(str(lf.resolve().relative_to(repo_root)))
        except ValueError:
            continue

    head_sha = subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"], cwd=repo_root, text=True
    ).strip()

    if not rel_paths:
        notes.append(f"GIT DRIFT: Pinned to {sha} (HEAD={head_sha}); no linked workspace files to diff.")
        return notes

    diff_proc = subprocess.run(
        ["git", "diff", "--stat", f"{sha}..HEAD", "--", *rel_paths],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if diff_proc.returncode != 0:
        notes.append(f"GIT DRIFT: Could not diff {sha}..HEAD ({diff_proc.stderr.strip()}).")
    elif diff_proc.stdout.strip():
        notes.append(f"GIT DRIFT ({sha} -> {head_sha}): Linked files changed in commits:\n{diff_proc.stdout.rstrip()}")
    else:
        notes.append(f"GIT DRIFT ({sha} -> {head_sha}): 0 linked files changed in commits.")

    wt_proc = subprocess.run(
        ["git", "status", "--porcelain", "--", *rel_paths],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if wt_proc.returncode == 0 and wt_proc.stdout.strip():
        notes.append(f"GIT WORKING TREE: Uncommitted edits in linked files:\n{wt_proc.stdout.rstrip()}")
    return notes


def verify(
    doc_path: Path,
    spec_path: Optional[Path] = None,
    check_git: bool = False,
    strict_warnings: bool = False,
) -> int:
    text = doc_path.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []

    anchors = set(ANCHOR_RE.findall(text))
    links = LINK_RE.findall(text)

    internal_count = 0
    file_link_count = 0
    linked_files: set[Path] = set()
    line_cache: dict[Path, list[str]] = {}

    for label, target in links:
        if target.startswith("#"):
            internal_count += 1
            aid = target[1:]
            if aid not in anchors:
                errors.append(f"Broken internal anchor: [{label}]({target})")
            continue
        if target.startswith(("http://", "https://", "mailto:")):
            continue

        file_link_count += 1
        rel_path, frag = target.split("#", 1) if "#" in target else (target, None)
        resolved = (doc_path.parent / rel_path).resolve()
        if not resolved.exists():
            errors.append(f"Broken file link: [{label}]({target}) -> {resolved}")
            continue
        linked_files.add(resolved)

        # Styling checks for relative code/data links (skip local .svg/.png sibling links)
        if not rel_path.endswith((".svg", ".png")):
            if "`" in label:
                warnings.append(
                    f"Backticks inside code link label (hides blue link style in VS Code Preview): [{label}]({target})"
                )
            if re.search(r"(?<!\\)__", label):
                warnings.append(
                    f"Unescaped dunder `__` inside link label (may render bold): [{label}]({target})"
                )

        if frag:
            m = re.fullmatch(r"L(\d+)(?:-L(\d+))?", frag)
            if not m:
                errors.append(f"Invalid line fragment syntax: [{label}]({target})")
                continue
            s = int(m.group(1))
            e = int(m.group(2)) if m.group(2) else s
            if resolved not in line_cache:
                line_cache[resolved] = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
            lines = line_cache[resolved]
            if not (1 <= s <= e <= len(lines)):
                errors.append(
                    f"Line range out of bounds (1..{len(lines)}): [{label}]({target})"
                )
                continue
            sym = _extract_leading_symbol(label)
            if sym:
                ok, reason = _symbol_in_scope(sym, lines, s, e)
                if not ok:
                    hint = " (found within ±10 lines — likely line-number drift)" if reason == "shifted_nearby" else ""
                    warnings.append(f"Symbol `{sym}` not found at {rel_path}#{frag}{hint}")

    # Check for unlinked source/data filenames outside Markdown links
    in_code_fence = False
    for ln_no, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            continue
        stripped = LINK_RE.sub("", line)
        for m in CODE_EXT_RE.finditer(stripped):
            warnings.append(f"Unlinked filename on line {ln_no}: {m.group(0)}")

    # DAG-vs-doc parity check
    parity_msg = "skipped (no --spec)"
    if spec_path is not None:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        spec_nodes = set(spec["nodes"])
        missing_in_doc = sorted(spec_nodes - anchors)
        extra_in_doc = sorted(anchors - spec_nodes)
        if missing_in_doc:
            errors.append(f"Nodes in DAG missing from doc anchors: {missing_in_doc}")
        if extra_in_doc:
            errors.append(f"Extra anchors in doc not in DAG: {extra_in_doc}")

        parts = re.split(r'(?=<a\s+id="[^"]+"></a>)', text)[1:]
        checked_sections = 0
        for part in parts:
            nid = ANCHOR_RE.search(part).group(1)
            if nid not in spec_nodes:
                continue
            checked_sections += 1
            m_in = re.search(r"^\*\s+\*\*Inputs:\*\*\s*(.+)$", part, re.MULTILINE)
            m_out = re.search(r"^\*\s+\*\*Outputs:\*\*\s*(.+)$", part, re.MULTILINE)
            if not m_in:
                errors.append(f"[{nid}] Missing `* **Inputs:**` line")
            else:
                doc_in = set(re.findall(r"\(#([^)]+)\)", m_in.group(1)))
                dag_in = set(spec["in"].get(nid, []))
                if doc_in != dag_in:
                    errors.append(f"[{nid}] Inputs mismatch: doc={sorted(doc_in)} vs dag={sorted(dag_in)}")
            if not m_out:
                errors.append(f"[{nid}] Missing `* **Outputs:**` line")
            else:
                doc_out = set(re.findall(r"\(#([^)]+)\)", m_out.group(1)))
                dag_out = set(spec["out"].get(nid, []))
                if doc_out != dag_out:
                    errors.append(f"[{nid}] Outputs mismatch: doc={sorted(doc_out)} vs dag={sorted(dag_out)}")
        parity_msg = f"{checked_sections}/{len(spec_nodes)} nodes checked"

    # Summary output
    print(f"Doc:            {doc_path}")
    print(f"DAG parity:     {parity_msg}")
    print(f"Internal links: {internal_count}")
    print(f"File links:     {file_link_count} ({len(linked_files)} unique files)")
    print(f"Errors:         {len(errors)}")
    print(f"Warnings:       {len(warnings)}")

    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  - {e}")
    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print(f"  - {w}")

    if check_git:
        print()
        for note in _run_git_drift_check(doc_path, text, linked_files):
            print(note)

    if errors or (strict_warnings and warnings):
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify a dataflow-atlas companion Markdown doc.")
    ap.add_argument("--doc", required=True, type=Path, help="Path to companion Markdown file.")
    ap.add_argument("--spec", type=Path, default=None, help="Path to JSON graph spec emitted by dag_kit.py.")
    ap.add_argument("--check-git", action="store_true", help="Report git diff on linked files since pinned commit.")
    ap.add_argument("--strict-warnings", action="store_true", help="Exit non-zero if any warnings are emitted.")
    args = ap.parse_args()
    return verify(args.doc, args.spec, check_git=args.check_git, strict_warnings=args.strict_warnings)


if __name__ == "__main__":
    sys.exit(main())

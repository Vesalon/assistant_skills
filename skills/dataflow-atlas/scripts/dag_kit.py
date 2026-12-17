#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Reusable matplotlib SVG-first DAG drawing kit for the `dataflow-atlas` skill.

Provides:
- Semantic light & dark color themes (`THEMES`)
- `Box` geometry and port helpers
- `DagCanvas` for rounded boxes with corner ID pill badges, zone backdrops,
  unlabeled direct straight-line arrows, Liang-Barsky collision auditing,
  SVG export (with `svg.fonttype = "path"`), ephemeral QA PNG export,
  and canonical JSON graph-spec export for `verify_dag_doc.py`
- `git_provenance()` for pinning generated atlases to a git commit
- `build_atlas()` convenience runner for rendering light + dark SVGs together

Requires: Python 3.10+, matplotlib (or `uv run --with matplotlib`).
Tip: set `MPLCONFIGDIR=/tmp/mpl` in sandboxed/read-only environments.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Liberation Sans", "Arial"],
        "mathtext.fontset": "stixsans",
        "svg.fonttype": "path",
    }
)

# Semantic role styles: (facecolor, edgecolor, titlecolor, badge_bg, linewidth)
# Zone styles: (facecolor, edgecolor, labelcolor)
THEMES: dict[str, dict] = {
    "light": {
        "bg": "#ffffff",
        "ink": "#16202a",
        "mute": "#4b5563",
        "arrow": "#475569",
        "badge_fg": "#ffffff",
        "zone_neutral": ("#f8fafc", "#cbd5e1", "#475569"),
        "zone_accent": ("#f4f8fd", "#bfdbfe", "#1d4ed8"),
        "input": ("#eff6ff", "#3b82f6", "#1e3a8a", "#2563eb", 1.5),
        "reference": ("#fffbeb", "#d97706", "#78350f", "#d97706", 1.5),
        "setup": ("#f1f5f9", "#64748b", "#1e293b", "#475569", 1.35),
        "core": ("#ffffff", "#0f766e", "#0f4c46", "#0f766e", 1.6),
        "aggregate": ("#f5f3ff", "#7c3aed", "#4c1d95", "#7c3aed", 1.5),
        "output_primary": ("#ecfdf5", "#059669", "#064e3b", "#059669", 2.0),
        "output_secondary": ("#f0fdf4", "#16a34a", "#14532d", "#15803d", 2.0),
    },
    "dark": {
        "bg": "#0f172a",
        "ink": "#f1f5f9",
        "mute": "#94a3b8",
        "arrow": "#94a3b8",
        "badge_fg": "#ffffff",
        "zone_neutral": ("#131e32", "#334155", "#94a3b8"),
        "zone_accent": ("#0f1d36", "#1e3a8a", "#60a5fa"),
        "input": ("#172554", "#60a5fa", "#bfdbfe", "#2563eb", 1.6),
        "reference": ("#2c1d0b", "#f59e0b", "#fde68a", "#d97706", 1.6),
        "setup": ("#1e293b", "#64748b", "#e2e8f0", "#475569", 1.4),
        "core": ("#0d252a", "#2dd4bf", "#99f6e4", "#0d9488", 1.65),
        "aggregate": ("#22153d", "#a78bfa", "#ddd6fe", "#7c3aed", 1.6),
        "output_primary": ("#092920", "#34d399", "#a7f3d0", "#059669", 2.1),
        "output_secondary": ("#0c2818", "#4ade80", "#bbf7d0", "#16a34a", 2.1),
    },
}


def _existing_dir(path: Optional[Path]) -> Optional[str]:
    if path is None:
        return None
    p = Path(path).resolve()
    while not p.exists() and p != p.parent:
        p = p.parent
    return str(p if p.is_dir() else p.parent)


def git_provenance(repo_dir: Optional[Path] = None) -> dict[str, object]:
    """Return git commit metadata for pinning generated atlases.

    Returns a dict with keys: `available`, `short_sha`, `full_sha`, `dirty`, `date`, `label`.
    Fails gracefully when invoked outside a git repository.
    """
    cwd = _existing_dir(repo_dir)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        short_sha = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=cwd, stderr=subprocess.DEVNULL, text=True
        ).strip()
        full_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=cwd, stderr=subprocess.DEVNULL, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=cwd, stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = bool(status)
        label = f"Commit {short_sha}{' (dirty)' if dirty else ''}"
        return {
            "available": True,
            "short_sha": short_sha,
            "full_sha": full_sha,
            "dirty": dirty,
            "date": date_str,
            "label": label,
        }
    except Exception:
        return {
            "available": False,
            "short_sha": None,
            "full_sha": None,
            "dirty": False,
            "date": date_str,
            "label": f"Generated {date_str}",
        }


class Box:
    """Axis-aligned box with convenient port-fraction helpers."""

    def __init__(self, node_id: str, x: float, y: float, w: float, h: float):
        self.key = node_id
        self.x = x
        self.y = y
        self.w = w
        self.h = h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0

    @property
    def top(self) -> float:
        return self.y + self.h

    @property
    def bottom(self) -> float:
        return self.y

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    def pt_top(self, frac: float = 0.5) -> tuple[float, float]:
        return (self.x + self.w * frac, self.top)

    def pt_bottom(self, frac: float = 0.5) -> tuple[float, float]:
        return (self.x + self.w * frac, self.bottom)

    def pt_left(self, frac: float = 0.5) -> tuple[float, float]:
        return (self.left, self.y + self.h * frac)

    def pt_right(self, frac: float = 0.5) -> tuple[float, float]:
        return (self.right, self.y + self.h * frac)


def segment_hits_box(
    p0: tuple[float, float], p1: tuple[float, float], box: Box, margin: float = 0.06
) -> bool:
    """Liang-Barsky line-segment vs expanded AABB intersection test."""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    xmin, xmax = box.left - margin, box.right + margin
    ymin, ymax = box.bottom - margin, box.top + margin

    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - xmin), (dx, xmax - x0), (-dy, y0 - ymin), (dy, ymax - y0)):
        if abs(p) < 1e-12:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


class DagCanvas:
    """Single-theme matplotlib canvas for drawing an ID-badged straight-line DAG."""

    def __init__(self, width: float, height: float, theme: str = "light", dpi: int = 150):
        if theme not in THEMES:
            raise ValueError(f"Unknown theme {theme!r}; expected one of {tuple(THEMES)}")
        self.width = width
        self.height = height
        self.theme_name = theme
        self.palette = THEMES[theme]
        self.dpi = dpi

        self.fig, self.ax = plt.subplots(figsize=(width, height), dpi=dpi)
        self.fig.patch.set_facecolor(self.palette["bg"])
        self.ax.set_facecolor(self.palette["bg"])
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(0, height)
        self.ax.axis("off")

        self.boxes: dict[str, Box] = {}
        self.titles: dict[str, str] = {}
        self.roles: dict[str, str] = {}
        self.edges: list[tuple[str, str, tuple[float, float], tuple[float, float]]] = []

    @property
    def ink(self) -> str:
        return self.palette["ink"]

    @property
    def mute(self) -> str:
        return self.palette["mute"]

    def _resolve_color(self, color: str) -> str:
        if color == "ink":
            return self.ink
        if color == "mute":
            return self.mute
        return color

    def header(
        self,
        title: str,
        subtitle: str,
        legend_items: Sequence[tuple[str, str]],
        *,
        x: float = 1.0,
        title_y: Optional[float] = None,
        subtitle_y: Optional[float] = None,
        legend_y: Optional[float] = None,
        title_size: float = 21.0,
        subtitle_size: float = 11.2,
    ) -> None:
        """Draw the diagram title, subtitle/provenance line, and semantic role legend."""
        ty = self.height - 0.85 if title_y is None else title_y
        sy = ty - 0.70 if subtitle_y is None else subtitle_y
        ly = sy - 0.80 if legend_y is None else legend_y

        self.ax.text(
            x, ty, title, fontsize=title_size, fontweight="bold", color=self.ink, ha="left", va="center"
        )
        self.ax.text(
            x, sy, subtitle, fontsize=subtitle_size, color=self.mute, ha="left", va="center"
        )

        lx = x
        for role, label in legend_items:
            fc, ec, _, _, lw = self.palette[role]
            self.ax.add_patch(
                FancyBboxPatch(
                    (lx, ly - 0.16),
                    0.50,
                    0.32,
                    boxstyle="round,pad=0.0,rounding_size=0.07",
                    facecolor=fc,
                    edgecolor=ec,
                    linewidth=lw,
                    zorder=10,
                )
            )
            self.ax.text(lx + 0.64, ly, label, fontsize=9.8, color=self.ink, ha="left", va="center")
            lx += 0.64 + len(label) * 0.135 + 0.82

    def zone(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        *,
        style: str = "zone_neutral",
        label_pos: str = "bottom",
        fontsize: float = 9.0,
        pad_r: float = 0.26,
        lw: float = 1.1,
    ) -> None:
        """Draw a subtle rounded backdrop grouping a logical region of the DAG."""
        fc, ec, tc = self.palette[style]
        self.ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle=f"round,pad=0.0,rounding_size={pad_r}",
                facecolor=fc,
                edgecolor=ec,
                linewidth=lw,
                zorder=1,
            )
        )
        ly = (y + 0.32) if label_pos == "bottom" else (y + h - 0.32)
        self.ax.text(
            x + w / 2.0, ly, label, fontsize=fontsize, fontweight="bold", color=tc, ha="center", va="center", zorder=2
        )

    def add_box(
        self,
        node_id: str,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        lines: Sequence[tuple[str, float, str, float]] = (),
        *,
        role: str = "core",
        title_size: float = 10.2,
        pad_r: float = 0.16,
        zorder: int = 10,
    ) -> Box:
        """Draw a node card with a top-left ID pill badge.

        `lines` is a sequence of `(text, fontsize, color_or_token, gap_above)` tuples,
        where `color_or_token` may be `"ink"`, `"mute"`, or a hex color string.
        """
        if node_id in self.boxes:
            raise ValueError(f"Duplicate node ID {node_id!r}")
        box = Box(node_id, x, y, w, h)
        fc, ec, tc, badge_bg, lw = self.palette[role]

        self.ax.add_patch(
            FancyBboxPatch(
                (box.x, box.y),
                box.w,
                box.h,
                boxstyle=f"round,pad=0.0,rounding_size={pad_r}",
                facecolor=fc,
                edgecolor=ec,
                linewidth=lw,
                zorder=zorder,
            )
        )

        badge_h = 0.36
        badge_w = max(0.68, 0.24 + 0.165 * len(box.key))
        bx = box.left + 0.10
        by = box.top - badge_h - 0.08
        self.ax.add_patch(
            FancyBboxPatch(
                (bx, by),
                badge_w,
                badge_h,
                boxstyle="round,pad=0.0,rounding_size=0.08",
                facecolor=badge_bg,
                edgecolor="none",
                zorder=zorder + 2,
            )
        )
        self.ax.text(
            bx + badge_w / 2.0,
            by + badge_h / 2.0,
            box.key,
            ha="center",
            va="center",
            fontsize=8.3,
            fontweight="bold",
            color=self.palette["badge_fg"],
            zorder=zorder + 3,
        )

        content_top = box.top - 0.18
        content_bot = box.bottom + 0.10
        content_cy = (content_top + content_bot) / 2.0 - 0.10

        if not lines:
            self.ax.text(
                box.cx,
                content_cy,
                title,
                ha="center",
                va="center",
                fontsize=title_size,
                fontweight="bold",
                color=tc,
                zorder=zorder + 1,
            )
        else:
            offsets = [0.0]
            for _, _, _, gap in lines:
                offsets.append(offsets[-1] - gap)
            total_span = offsets[0] - offsets[-1]
            y_start = content_cy + total_span / 2.0

            title_x = box.cx
            if y_start > by - 0.08 and box.w < 4.5:
                title_x = box.cx + badge_w * 0.30

            self.ax.text(
                title_x,
                y_start,
                title,
                ha="center",
                va="center",
                fontsize=title_size,
                fontweight="bold",
                color=tc,
                zorder=zorder + 1,
            )
            for (txt, fs, col, _), dy in zip(lines, offsets[1:]):
                self.ax.text(
                    box.cx,
                    y_start + dy,
                    txt,
                    ha="center",
                    va="center",
                    fontsize=fs,
                    color=self._resolve_color(col),
                    zorder=zorder + 1,
                )

        self.boxes[node_id] = box
        self.titles[node_id] = title
        self.roles[node_id] = role
        return box

    def arrow(
        self,
        src_id: str,
        dst_id: str,
        src_pt: tuple[float, float],
        dst_pt: tuple[float, float],
        *,
        lw: float = 1.25,
    ) -> None:
        """Draw a plain, unlabeled, direct straight-line input -> output arrow."""
        if src_id not in self.boxes or dst_id not in self.boxes:
            raise KeyError(f"Arrow endpoints must exist before drawing: {src_id!r} -> {dst_id!r}")
        self.edges.append((src_id, dst_id, src_pt, dst_pt))
        self.ax.add_patch(
            FancyArrowPatch(
                src_pt,
                dst_pt,
                arrowstyle="-|>,head_length=7.0,head_width=4.6",
                color=self.palette["arrow"],
                linewidth=lw,
                shrinkA=0,
                shrinkB=0,
                zorder=5,
            )
        )

    def audit_collisions(self, margin: float = 0.06) -> list[tuple[str, str, str]]:
        """Check every straight arrow against every non-endpoint box."""
        hits: list[tuple[str, str, str]] = []
        for src_k, dst_k, p0, p1 in self.edges:
            for bk, box in self.boxes.items():
                if bk in (src_k, dst_k):
                    continue
                if segment_hits_box(p0, p1, box, margin=margin):
                    hits.append((src_k, dst_k, bk))
        print(
            f"[{self.theme_name}] Boxes: {len(self.boxes)}, Arrows: {len(self.edges)}, "
            f"Box-crossing hits: {len(hits)}"
        )
        for s, d, bk in hits:
            print(f"  HIT: {s} -> {d} crosses box {bk}")
        return hits

    def save_svg(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(path, bbox_inches="tight", pad_inches=0.25, facecolor=self.palette["bg"])
        print(f"[{self.theme_name}] Wrote SVG: {path}")
        return path

    def save_qa_png(self, path: Path, dpi: int = 150) -> Path:
        """Write an ephemeral PNG (typically under /tmp) for visual inspection."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(path, bbox_inches="tight", pad_inches=0.25, dpi=dpi, facecolor=self.palette["bg"])
        print(f"[{self.theme_name}] Wrote QA PNG: {path}")
        return path

    def close(self) -> None:
        plt.close(self.fig)

    def graph_spec(self, repo_dir: Optional[Path] = None) -> dict:
        """Export canonical graph topology for `verify_dag_doc.py`."""
        adj_in: dict[str, list[str]] = {k: [] for k in self.boxes}
        adj_out: dict[str, list[str]] = {k: [] for k in self.boxes}
        for s, d, _, _ in self.edges:
            if d not in adj_out[s]:
                adj_out[s].append(d)
            if s not in adj_in[d]:
                adj_in[d].append(s)
        return {
            "nodes": list(self.boxes.keys()),
            "titles": dict(self.titles),
            "roles": dict(self.roles),
            "in": adj_in,
            "out": adj_out,
            "git": git_provenance(repo_dir),
        }


def build_atlas(
    build_fn: Callable[[DagCanvas, dict[str, object]], None],
    *,
    width: float,
    height: float,
    out_dir: Path,
    stem: str,
    themes: Sequence[str] = ("light", "dark"),
    qa_png_dir: Optional[Path] = Path("/tmp"),
    spec_path: Optional[Path] = None,
    repo_dir: Optional[Path] = None,
    collision_margin: float = 0.06,
) -> dict:
    """Render SVG(s) for all requested themes, audit collisions, write ephemeral QA PNG(s), and export JSON spec.

    `build_fn(canvas, prov)` populates boxes, zones, header, and arrows on `canvas`.
    """
    out_dir = Path(out_dir)
    prov = git_provenance(repo_dir or out_dir)
    spec: Optional[dict] = None
    total_hits = 0

    for theme in themes:
        canvas = DagCanvas(width, height, theme=theme)
        build_fn(canvas, prov)
        hits = canvas.audit_collisions(margin=collision_margin)
        total_hits += len(hits)

        suffix = "" if theme == "light" else f"_{theme}"
        canvas.save_svg(out_dir / f"{stem}{suffix}.svg")
        if qa_png_dir is not None:
            canvas.save_qa_png(Path(qa_png_dir) / f"{stem}_qa_{theme}.png")
        if spec is None:
            spec = canvas.graph_spec(repo_dir or out_dir)
        canvas.close()

    assert spec is not None
    spec["collision_hits"] = total_hits
    target_spec = Path(spec_path) if spec_path is not None else (Path("/tmp") / f"{stem}_spec.json")
    target_spec.parent.mkdir(parents=True, exist_ok=True)
    target_spec.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"Wrote graph spec: {target_spec}")
    return spec

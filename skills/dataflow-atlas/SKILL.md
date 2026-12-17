---
name: dataflow-atlas
description: Creates and refreshes SVG-first quantitative dataflow DAGs paired with standalone, code-linked Markdown reference docs for split-pane navigation and technical discussion. Use when documenting value-oriented scientific pipelines, mathematical or thermochemical models, descriptor/feature pipelines, or ETL lineages (10-50 nodes per diagram) where equations, inputs/outputs, and exact source-code traceability matter. Also use to refresh an existing atlas after code changes (git drift check and line re-anchoring). Do NOT use for generic CRUD/UI apps, state machines, or control-flow call graphs.
---

# Dataflow Atlas

Build a **coupled, verifiable split-pane reference** for data- and math-oriented codebases:

1. **Zoomable SVG DAGs** (`<topic>_dag.svg` and `<topic>_dag_dark.svg`) with corner ID badges, semantic color roles, real LaTeX/mathtext equations, and **zero** arrow-vs-box collisions.
2. **Standalone Companion Markdown** (`<topic>_dag.md`) keyed 1-to-1 by badge ID, with clickable `Inputs`/`Outputs` traversal, in-place variable/unit definitions, worked examples, clickable relative code links (`#Lstart-Lend`), and a pinned git commit SHA.
3. **Mechanical Verification** guaranteeing 100% diagram-to-doc edge parity, zero broken anchors/paths/line ranges, and drift detection across future commits.

Below, `<skill-dir>` stands for the directory holding this `SKILL.md`. Address bundled scripts and references relative to `<skill-dir>`.

---

## Prerequisites & Deliverable Policy

* **Dependencies:** `python3` (≥ 3.10) and `matplotlib` (or `uv run --with matplotlib` if `matplotlib` is not in the active environment). Set `MPLCONFIGDIR=/tmp/mpl` in sandboxed or read-only environments. (No Graphviz, Mermaid CLI, or headless browser required.)
* **SVG-first:** Commit/deliver **SVGs** (`<topic>_dag.svg` + `<topic>_dag_dark.svg`) with `svg.fonttype = "path"` so dense equations zoom cleanly in any viewer.
* **Ephemeral QA PNGs only:** Render PNGs only to `/tmp/` for your own visual inspection pass — do **not** write `.png` files into the project directory unless the user explicitly asks for them.
* **Size limit:** Target **10–50 nodes** per diagram. Split larger pipelines into one atlas per domain category rather than cramming everything onto one canvas.

---

## Mode A — Create a New Dataflow Atlas

### Phase 1: Code Survey & Scope Interview (Do NOT draw yet)

1. Read the relevant source modules, registries, and data tables for the target pipeline.
2. Before writing any diagram code, propose a concise text outline (proposed node groups, leaves, and boundaries) and confirm **five scope decisions** with the user (propose smart defaults based on what you read so they can answer in a few lines):
   * **Target slice / leaves:** Which outputs, columns, or subsystem belong in *this* atlas?
   * **Upstream boundary:** Where do roots stop? *(e.g., stop at parsed inputs rather than raw file/CLI ingestion.)*
   * **Granularity / expansion:** Share repeated transform nodes once, or expand parallel per-track chains?
   * **Intentional omissions:** Which cross-cutting concerns should be excluded to keep the graph readable *(e.g., validation gates, error/status flags, unused/WIP data sources)*?
   * **Anchor example(s) & output path:** 1–2 concrete examples to thread through the Markdown doc, output directory, and whether both light + dark SVGs are wanted (default: both).

### Phase 2: Layout & SVG Generation

Use the reusable kit in `<skill-dir>/scripts/dag_kit.py` (`DagCanvas`, `build_atlas`, `THEMES`, `git_provenance`).

1. Write a domain builder script `<out_dir>/build_<topic>_dag.py` that imports `dag_kit` (adding `<skill-dir>/scripts` to `sys.path`, or copying `dag_kit.py` locally alongside the builder if the project should rebuild the DAG without depending on an installed skill).
2. Assign every node a short, mnemonic **ID badge** grouped by prefix (e.g., `M1..` inputs, `D1..` reference data, `S1..` setup, `T1..` shared math, `R1..` / `R1-H` tracks, `A1..` aggregations, `L1..` output leaves) and one of the kit's semantic roles:
   * `input`, `reference`, `setup`, `core`, `aggregate`, `output_primary`, `output_secondary`
   * Customize the legend text per domain while keeping the semantic palette consistent.
3. Follow the **Visual Layout Rules** below (non-negotiable).
4. Run the builder:
   ```bash
   MPLCONFIGDIR=/tmp/mpl python3 <out_dir>/build_<topic>_dag.py
   ```
5. **Collision audit:** Iterate box coordinates and arrow port fractions until `Box-crossing hits: 0` on all themes.
6. **Mandatory visual QA:** Open the ephemeral `/tmp/<topic>_dag_qa_light.png` and `/tmp/<topic>_dag_qa_dark.png` with your image-reading tool. Check for:
   * Overlapping text, clipped equations, or titles colliding with top-left ID badges.
   * Cramped arrows, visual clutter, or unreadable contrast on either light or dark theme.
   * Fix any visual issues and re-run before moving to Phase 3.

#### Visual Layout Rules (Hard-Won Anti-Patterns)

* **NO Mermaid** for >~12 nodes or equation-heavy scientific graphs.
* **Plain, unlabeled, direct straight-line arrows only** (`input -> output`). Never draw orthogonal PCB-style bus rails, 90° routed corners, junction dots, or arrow labels — they destroy trace readability.
* **Natural topological depth over rigid grids:** Let short paths terminate early near their inputs (e.g., in a boxed side zone) instead of forcing all leaves onto one bottom row.
* **Smart local root placement:** Place shared roots directly above the gap between their primary consumers; move global scalar constants ($T, R, p^\circ$, etc.) into the header subtitle instead of wiring perimeter lines across the canvas.
* **Keep boxes visual, not verbose:** Put the ID badge, clear title, and key equation/signature in the box — never cram prose definitions or tautological subtitles inside boxes. Offload full explanations to `<topic>_dag.md`.
* **Embed the git commit pin** in the SVG subtitle via `prov["label"]` from `dag_kit.git_provenance()`.

### Phase 3: Standalone Companion Markdown (`<topic>_dag.md`)

Follow the exact schema and rules in `<skill-dir>/references/companion_template.md`:

1. Pin the header to the current commit (`Pinned to commit \`<short-sha>\` (<YYYY-MM-DD>)`) and link both `<topic>_dag.svg` and `<topic>_dag_dark.svg`.
2. Add a **Global Operating Conditions & Pipeline Wiring** section linking global constants and orchestration entry points.
3. Add a **Quick-Jump Node Index** table (`Group | ID | Node Title | Role / Output | Primary Code`).
4. Write one standalone section per node (`<a id="ID"></a>` + `### [ID] Title`) with:
   * Exact `Inputs` and `Outputs` links matching every incoming/outgoing arrow in the SVG.
   * Plain-language explanation of what concrete value/object the node holds.
   * LaTeX equation(s), in-place definitions of **all** local symbols and units, and a worked value for the anchor example(s).
   * Structured **Code** bullet list linking both the shared physics/library lines AND the track-specific call sites using **relative Markdown links** (`../../path/to/file.py#Lstart-Lend`).
5. **Critical VS Code Markdown Preview rule:** Do **not** wrap relative code link labels in backticks (backticks override link color and make links look like plain inline code). Escape underscores (`\_`) inside non-backticked link labels so `_private` and `__init__.py` render literally.

### Phase 4: Mechanical Audit

Run `<skill-dir>/scripts/verify_dag_doc.py` (standard library only) against the companion doc and the JSON spec emitted by `build_atlas`:

```bash
python3 <skill-dir>/scripts/verify_dag_doc.py \
  --doc <out_dir>/<topic>_dag.md \
  --spec /tmp/<topic>_dag_spec.json \
  --check-git
```

Do not consider the atlas complete until:
* `Box-crossing hits: 0` in the builder output,
* Both light and dark QA PNGs have been visually inspected,
* `verify_dag_doc.py` reports **0 errors** (100% node and `Inputs`/`Outputs` parity, 0 broken anchors/files/line ranges) and **0 unresolved warnings** (no inner backticks in code links, no unlinked source/data filenames, no symbol drift).

---

## Mode B — Refresh an Existing Atlas (Code Drift Handling)

When code has changed since an atlas was generated and the user wants to update it without rebuilding from scratch:

1. **Audit drift first:**
   ```bash
   python3 <skill-dir>/scripts/verify_dag_doc.py \
     --doc <out_dir>/<topic>_dag.md \
     --check-git
   ```
   Inspect the `GIT DRIFT` file list and any out-of-bounds line errors or `Symbol ... not found` warnings.
2. **Inspect the actual diff** on the changed linked files:
   ```bash
   git diff <pinned-sha>..HEAD -- <changed-files>
   ```
3. **Choose the minimal update path:**
   * **Line-shift / refactor only** *(equations, inputs, outputs, and dataflow edges unchanged)*:
     - Re-anchor shifted `#Lstart-Lend` references and renamed symbols in `<topic>_dag.md`.
     - Update the `Pinned to commit` SHA in `<topic>_dag.md` (and re-run `build_<topic>_dag.py` if you also want the SVG subtitle commit updated).
   * **Semantic or topology change** *(new/removed node, changed formula, new data source or edge)*:
     - Patch only the affected nodes/edges in `build_<topic>_dag.py`, re-run to confirm `Box-crossing hits: 0`, and visually inspect the updated `/tmp` QA PNG.
     - Update the corresponding node sections, Quick-Jump table, and `Inputs`/`Outputs` links in `<topic>_dag.md`, and bump the pinned commit SHA.
4. **Re-verify:** Run `verify_dag_doc.py --doc <out_dir>/<topic>_dag.md --spec /tmp/<topic>_dag_spec.json --check-git` and confirm 0 errors / 0 drift warnings.

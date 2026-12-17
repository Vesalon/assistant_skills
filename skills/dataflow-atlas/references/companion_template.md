# Companion Markdown Document Template (`dataflow-atlas`)

Use this structure when writing `<topic>_dag.md` so the document works smoothly in a split-pane Markdown preview alongside `<topic>_dag.svg` / `<topic>_dag_dark.svg` and passes `<skill-dir>/scripts/verify_dag_doc.py`.

## Formatting Rules

1. **Exact anchors:** Put `<a id="ID"></a>` directly above every node heading `### [ID] Title` (where `ID` matches the box's corner pill badge verbatim).
2. **Exact Inputs/Outputs syntax:** Every node section MUST contain:
   - `* **Inputs:** ...` — either `None *(upstream boundary root)*` / `None *(pulled data root)*`, or comma-separated internal links `[ID — Short Title](#ID)` matching every incoming arrow in the SVG.
   - `* **Outputs:** ...` — either `None *(leaf output)*`, or comma-separated internal links `[ID — Short Title](#ID)` matching every outgoing arrow in the SVG.
3. **VS Code–friendly code links (no inner backticks!):**
   - Use **relative paths** from the Markdown file to the codebase/data file with `#Lstart-Lend` (or `#Lline`), e.g.:
     `[resolve\_sites (sites.py:75–160)](../../src/pkg/sites.py#L75-L160)`
   - **Do NOT put backticks inside `[...]`** on code links — in VS Code Markdown Preview, `<code>` overrides `<a>` color and hides the blue link styling.
   - **Escape underscores** (`\_`) inside non-backticked link labels so names like `_parse_nbs` or `__init__.py` never trigger Markdown italics or bold.
4. **Standalone readability:** Define every symbol, variable, and unit in place within each node section so a reader jumping directly to `#ID` from the SVG never has to hunt upward for symbol definitions.
5. **Pin to git commit:** Include `Pinned to commit \`<short-sha>\` (<YYYY-MM-DD>)` in the top metadata block so `verify_dag_doc.py --check-git` can detect code drift later.

---

## Skeleton

```markdown
# <Domain / Category Name> — Companion DAG Reference

This document is the full-text, standalone companion to the <domain> dataflow DAG (light: [<topic>_dag.svg](./<topic>_dag.svg); dark: [<topic>_dag_dark.svg](./<topic>_dag_dark.svg)). Open the SVG in one pane (with infinite zoom) and this rendered Markdown in the other: every box carries a corner ID badge (`I1`, `D1`, `T1`, `L1`, …) that maps 1-to-1 to a section below.

* **Pinned to commit:** `<short-sha>` (`<YYYY-MM-DD>`) *(note `(dirty)` if generated against uncommitted edits)*

---

## Global Operating Conditions & Pipeline Wiring

* **Key constants / parameters:** e.g., $T_{\mathrm{ref}} = 298.15\ \mathrm{K}$ ([T\_REF\_K (constants.py:18)](../../src/.../constants.py#L18)).
* **Orchestration entry point:** [run\_pipeline (engine.py:42–95)](../../src/.../engine.py#L42-L95) wires inputs → transforms → outputs.
* **Scope & intentional omissions:** State what was deliberately excluded from the graph (e.g., validation gates, error/status flags, unused backends).
* **Sign / unit conventions:** State any global sign or unit rules.

---

## Quick-Jump Node Index

| Group | ID | Node Title | Role / Output | Primary Code |
|---|---|---|---|---|
| **Inputs** | [I1](#I1) | <Input Title> | <Short output summary> | [func\_name (file.py:10)](../../src/.../file.py#L10-L45) |
| **Reference Data** | [D1](#D1) | <Table Title> | <Short summary> | [TABLE\_NAME (tables.py:12)](../../src/.../tables.py#L12-L80) |
| **Core Transforms** | [T1](#T1) | <Equation / Step Title> | <Short summary> | [compute\_step (core.py:30)](../../src/.../core.py#L30-L72) |
| **Output Leaves** | [L1](#L1) | `output_column_name` | <Units / category> | [build\_leaf (outputs.py:55)](../../src/.../outputs.py#L55-L88) |

---

## 1. <Group Name> (`<Prefix>`)

<One-sentence overview of this layer.>

<a id="T1"></a>
### [T1] <Node Title>

* **Inputs:** [I1 — <Input Title>](#I1), [D1 — <Table Title>](#D1)
* **Outputs:** [L1 — `output_column_name`](#L1)
* **What this node holds:** <2–3 plain-language sentences explaining what concrete value/structure this box holds and why it exists.>
* **Equation:**
  $$y = f(x, \theta)$$
* **Definitions:**
  * $y$: <Meaning and units $[\dots]$.>
  * $x$: <Meaning from [I1](#I1) and units $[\dots]$.>
  * $\theta$: <Meaning from [D1](#D1) and units $[\dots]$.>
* **Example:** <Concrete worked value using the agreed anchor example.>
* **Code:**
  * [compute\_step (core.py:30–72)](../../src/.../core.py#L30-L72) — <5–10 word description of what this block does for this node.>
  * Caller: [build\_leaf (outputs.py:61)](../../src/.../outputs.py#L61) — <how this track invokes it.>
```

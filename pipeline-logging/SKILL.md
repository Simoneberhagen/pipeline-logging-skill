---
name: pipeline-logging
description: Add or extend the standardized ADLS audit-log layer used in this SAS→PySpark/Synapse pricing pipeline — the per-run xlsx trail with columns level/notebook/step/description/value/variation. Use when instrumenting a pipeline notebook with run logging, adding a log row to a filter/join/modification cell, or replicating the logging strategy to another notebook in the folder or another project. The single reference implementation is 0_tar_parvenc/1_exposicion_tar_parvenc.ipynb.
---

# Pipeline logging layer

A run-time **audit log** for the technical-pricing notebooks: after a run, anyone can open one
spreadsheet and see exactly what each cell did to the data (rows dropped, exposure totals, null counts,
join integrity). It is written to ADLS as `.xlsx` and echoed to cell output.

**Reference implementation (the only notebook instrumented so far):**
`0_tar_parvenc/1_exposicion_tar_parvenc.ipynb`. Read its logging-setup cell (right after the config/
utilities cells) and its instrumented cells before replicating — it is the source of truth for the
exact code. The canonical cell is also copied verbatim in
[reference/logging_setup_cell.py](reference/logging_setup_cell.py).

## The format (summary — full spec in reference/LOG_FORMAT.md)

One row per metric. Columns, in order:

| column | meaning |
|---|---|
| `level` | `INFO`, or `ERROR` when an integrity guard fails (the run then aborts) |
| `notebook` | constant name of the notebook, e.g. `1_exposicion_tar_parvenc` |
| `step` | notebook section + locator, mirroring the markdown headings: `2.1 dedup renovaciones - rowcount` |
| `description` | Spanish, describes **what the number in `value` means** |
| `value` | **one number** (count/total), or the packed `{k: v}{k: v}` for the INIT config row |
| `variation` | rowcounts: `−N (−p%)` removed vs previous step; counts: `p% del total (base)`; else blank |

File: `abfss://{container_raw}@{storage_account_raw}.dfs.core.windows.net/{path_root}/log/<prefix>_<run-key>_<YEAR>_<TS>.xlsx`
(LoB/year live in the **filename**, not in a column). One file per run, no master. Full details, helper
semantics, and worked examples: [reference/LOG_FORMAT.md](reference/LOG_FORMAT.md).

## To instrument a notebook

1. **Insert the logging-setup cell** right after the config/utilities cells (it must run before any
   `log*` call and only depend on things defined above it). Copy
   [reference/logging_setup_cell.py](reference/logging_setup_cell.py) and change the four marked spots:
   `NOTEBOOK`, `LOG_PREFIX`, the run-key + year used in the filename, and the INIT `log(...)` line.
2. **Rebuild the code-cell index** yourself (`json.load` the `.ipynb`; markdown cells are skipped; IDE
   `In[ ]` numbers are meaningless). Locate cells by a stable text anchor, not by position.
3. **Wrap each mutating cell** with the right helper (cheat-sheet below). `step` = the cell's own
   markdown section number + a short locator. `description` in Spanish, describing the value.
4. **Call `flush_log()`** at the very end (after the final write). A failing hard `assert_log` flushes
   automatically before raising.
5. **Validate statically** (no Spark here): `json.load` the notebook (valid JSON, original cell order),
   `ast.parse` every code cell (0 syntax errors), and confirm each edited cell keeps its logic anchor.

### Helper cheat-sheet

| helper | use for | value / variation |
|---|---|---|
| `log_filter(step, desc, after)` | filters, dedup, joins | `value` = rows remaining; `variation` = removed `±N (±%)` vs the running count |
| `log_count(step, desc, n, base=None)` | null / anomaly counts, distributions | `value` = `n`; `variation` = `p% del total (base)` (`base` defaults to the running row count) |
| `log(step, desc, value=…)` | totals, single scalars, the INIT row | `value` = the number/packed string; `variation` blank |
| `assert_log(step, ok, desc, hard=True)` | integrity guards (schema, unique key) | **no row on pass**; `ERROR` row + abort on fail |

## Rules (what keeps the log clean — follow these exactly)

- **One number per `value`**; the `description` must describe that number. No `before -> after` ranges in
  `value` (the delta goes in `variation`).
- **Never double-count.** `log_filter` keeps a running row count (`_ROWS["prev"]`); each filter/join
  counts its DataFrame once and reuses the prior step's count. Anomaly `base` defaults to that running
  count — don't add a fresh `.count()` when one already exists; fold metrics into one `.agg(...).first()`.
- **Comment out redundant checks** (revertible, prefix `# [redundante] …`) rather than deleting them —
  e.g. a checkpoint that re-reports a known row count, or two rows that are the same number reshaped.
- **Asserts are not business data:** hard guards write no row when they pass; there are no PASS rows.
- **Deferred bugs are not logged.** If a known bug is being left as-is, note it in a code comment and in
  the project's changes doc — do **not** emit a `WARN`/log row for it.
- Descriptions in **Spanish** (accent-free, matching the notebook's comment style); `step` labels mirror
  the notebook's own section numbering (`0`–`8`, sub-sections `2.1`, `7a`, …).

## Replicating across the folder / another project

Each notebook gets its **own** logging-setup cell with its own `NOTEBOOK` name and `RUN_LOG` filename
(same helpers, same 6 columns). For another project, keep the format identical and only adapt the ADLS
path and the run-key variables (here `lob`, `RUN_YEAR`) to that project's config. For a fully guided,
pasteable version see [reference/METAPROMPT.md](reference/METAPROMPT.md).

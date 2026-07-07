# Metaprompt — Instrument a pipeline notebook with the standard audit-log layer

You are Claude Code working in a SAS→PySpark technical-pricing pipeline (Azure Synapse). Your job is to add
the project's **standardized run-logging layer** to a target notebook so that, after a run, anyone can open
one `.xlsx` and see exactly what each cell did to the data. Reproduce the format **exactly** — the single
reference implementation is `0_tar_parvenc/1_exposicion_tar_parvenc.ipynb`.

## Inputs (read first, in order)

1. **`.claude/skills/pipeline-logging/reference/LOG_FORMAT.md`** — the exact format spec (columns, `step`
   grammar, helper semantics, worked examples, what must NOT be logged). This is the contract.
2. **`.claude/skills/pipeline-logging/reference/logging_setup_cell.py`** — the canonical setup cell to
   paste (with the four `<<< CHANGE PER NOTEBOOK >>>` spots).
3. **`0_tar_parvenc/1_exposicion_tar_parvenc.ipynb`** — the reference notebook. Read its setup cell and a
   few instrumented cells to see the pattern in practice.
4. **The target notebook** you are instrumenting.

Do **not** rely on memory for the format — read the spec.

## Scope & guardrails

- Instrument **one notebook** unless told otherwise. Do not execute against the database (no Synapse/SQL/
  ADLS in this environment) — validate statically.
- **Do not change business logic.** Keep the existing DataFrame/variable chain and Spanish comments intact.
  Adding a log call or folding metrics into one existing `.agg` is allowed; changing a transformation is not.
- Keep the notebook **runnable top-to-bottom**; the setup cell must sit after config and depend only on
  things defined above it.

## Steps

1. **Rebuild the code-cell index.** `json.load` the `.ipynb`; the workbook/section codes count **code
   cells only** (markdown skipped); IDE `In[ ]` numbers are meaningless. Locate cells by a stable text
   anchor (`"".join(cell["source"])`), never by position. Edit the matched cell's `source`.
2. **Insert the setup cell** right after the config/utilities cells. Copy
   `reference/logging_setup_cell.py` and set the four marked spots: `NOTEBOOK`, `LOG_PREFIX`, the run-key
   and year used in the filename, and the INIT `log(...)` line (echo this notebook's key parameters).
3. **Instrument every mutating cell** (filter / dedup / join / modification / write) with the right helper:
   - filters / joins → `log_filter(step, desc, df.count())` — `value` = rows remaining, `variation` =
     removed. The running counter avoids double counts; do not also count the "before".
   - null / anomaly counts, distributions → `log_count(step, desc, n, base=None)` — `base` defaults to the
     running row count. Fold several metrics into one `.agg(...).first()`.
   - totals / scalars → `log(step, desc, value=…)`.
   - integrity guards (schema equality, unique key, "column present") → `assert_log(step, ok, desc,
     hard=True)` — writes no row on pass, aborts on fail.
   Set `step` = the cell's own markdown section number + a short locator; `description` = Spanish text that
   describes the value.
4. **Call `flush_log()`** once at the very end (after the final write).
5. **Apply the "clean log" rules** from LOG_FORMAT.md: one number per `value`; never double-count; comment
   out redundant checks with `# [redundante] …` (revertible); no PASS rows; no deferred-bug WARN rows
   (put those in code comments + the changes doc instead).

## Self-check before finishing

- [ ] Notebook still parses as valid JSON; cells in original order; every code cell `ast.parse`s.
- [ ] Setup cell present after config; `NOTEBOOK`/filename set; INIT row logs first.
- [ ] Each mutating cell emits rows via `log`/`log_filter`/`log_count`; guards via `assert_log(hard=True)`;
      `flush_log()` at the end.
- [ ] `value` is a single number (or the packed INIT string); `step`/`description` follow the spec;
      descriptions in Spanish.
- [ ] No new `.count()` where a running count exists; no PASS rows; no deferred-bug WARN rows; redundant
      checks commented (not deleted).
- [ ] Business logic and the variable chain unchanged; scope stayed on the one notebook.

Produce a short summary: cells edited (by section code), any checks you commented out as redundant, and the
exact ADLS path where the log lands.

## Expanding to the folder / another project

Repeat per notebook, each with its own `NOTEBOOK` name and `RUN_LOG` filename (identical helpers and
columns). For another project, keep the 6-column format and only adapt the ADLS path and the run-key/year
variables to that project's config.

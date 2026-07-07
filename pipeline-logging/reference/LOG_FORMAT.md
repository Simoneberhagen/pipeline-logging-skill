# Log format — exact specification

The single reference implementation is `0_tar_parvenc/1_exposicion_tar_parvenc.ipynb`. This document is
the source of truth for the format; the code lives in that notebook's logging-setup cell (copied verbatim
in `logging_setup_cell.py`).

## Output

- **One `.xlsx` per run**, written to ADLS (no master/append file):
  `abfss://{container_raw}@{storage_account_raw}.dfs.core.windows.net/{path_root}/log/<prefix>_<run-key>_<YEAR>_<TS>.xlsx`
  — e.g. `.../tarifa_motos/log/exposicion_MOTOS_2025_20260622_092748.xlsx`.
- The **LoB / run-key and the year live in the filename**, not in a column, and the timestamp
  (`RUN_TS`, `%Y%m%d_%H%M%S`) makes each run's file unique.
- Rows accumulate in memory (`_LOG_ROWS`) and are flushed by `flush_log()` at the end of the run (and
  automatically before a hard-assert failure raises). Dev fallback: writes to a local `logs/` folder and
  prints the `mssparkutils.fs.cp(...)` command to copy it up.

## Columns (exact order)

| # | column | type | meaning |
|---|---|---|---|
| 1 | `level` | str | `INFO` for normal rows; `ERROR` only when an integrity guard fails (the run then aborts). `WARN` exists in the API but is not used for business rows. |
| 2 | `notebook` | str | Constant name of the notebook emitting the row, e.g. `1_exposicion_tar_parvenc`. Lets one folder's logs be concatenated and filtered by notebook. |
| 3 | `step` | str | The cell's place in the pipeline: notebook **section number + short locator**, mirroring the markdown headings. Examples: `1. Import - join polizas/anulaciones`, `2.1 dedup renovaciones - rowcount`, `3.1 exposicion - EXP>1`, `7a cartera join - sin FTERM`, `8 guardar - filas escritas`. |
| 4 | `description` | str | Plain Spanish (accent-free) describing **what the number in `value` means**. It must match the value, not the action. |
| 5 | `value` | str | Exactly **one number** (thousands-separated by `_f`), or the packed `{k: v}{k: v}` string for the INIT config row. Guards write `FAIL` here. |
| 6 | `variation` | str | For rowcounts: rows removed vs the previous step, `−N (−p%)`. For null/anomaly counts: `p% del total (base)`. Blank for plain totals, the INIT row, and guards. |

## `step` grammar

`"<section> <name> - <locator>"`, where `<section>` is the notebook's own numbering
(`0`, `1`, `2.1`–`2.4`, `3.1`, `3.2`, `5 Examinar`/`5 Modificar`, `6`, `7a`–`7e`, `8`, `Append`), `<name>`
is a 1–3 word Spanish tag for the section, and `<locator>` pinpoints the metric within the cell
(`rowcount`, `null FINI`, `total exp`, `EXP>1`, `sin FTERM`, `filas escritas`, …). Keeping the section
prefix means the whole log sorts and groups by pipeline stage.

## Helpers and their semantics

```
log(step, description, value="", variation="")   # single scalar / total / packed INIT row (INFO)
log_filter(step, description, after)              # filter/join: value = rows remaining, variation = removed ±N (±%)
log_count(step, description, n, base=None)        # count: value = n, variation = "p% del total (base)"; base defaults to running count
assert_log(step, ok, description, hard=True)      # integrity guard: NO row on pass; ERROR row + abort on fail
log_warn(step, description)                        # reserved; not used for business rows
flush_log()                                        # write the xlsx to ADLS (call once at the end)
```

Key invariants:
- **`_ROWS["prev"]`** is a running row count. `log_filter` reads it as the "before", logs `after`, then
  updates it — so consecutive filters never re-count the same DataFrame, and `log_count`'s `base` defaults
  to it (percentages come for free, no extra Spark job).
- **`_f(n)`** formats ints as `1,234` and floats as `1,234.5`; strings pass through unchanged.
- Fold several metrics from one DataFrame into a single `.agg(...).first()` and emit one `log*` row per
  metric — do not issue a separate `.count()` per metric.

## Worked examples (from the reference notebook)

| step | description | value | variation |
|---|---|---|---|
| `0. Config - parametros del run` | Ventana de datos y fecha de cierre de este run | `{year: 2025}{fecha_cierre: 2025-12-31}{fecini: 2025-01-01}{fecfin: 2025-12-31}` | |
| `2.4 filtro >2 movimientos - rowcount` | Filas restantes tras eliminar el movimiento mas antiguo (polizas con >2 movimientos) | `1,141,700` | `-52 (-0.0%)` |
| `3.1 exposicion - total exp` | Exposicion total en polizas-anyo (suma de EXP) | `202,228.5` | |
| `3.1 exposicion - null FINI` | Filas con FINI NULL (fecha de inicio no derivada) | `0` | `0.0% del total (1,141,700)` |
| `7a cartera - clave unica` (guard, only if it fails) | (POLIZA, APLICA) no es clave unica en CARTERA_AUTOS | `FAIL` | |

## What is deliberately NOT in the log

- **No PASS rows** for asserts (hard guards are silent unless they fail).
- **No deferred-bug WARN rows.** Known-but-unfixed issues stay as code comments and in the project's
  changes doc (`audit/STEP2_CHANGES.md`), never as a log row.
- **No `before -> after` in `value`.** The remaining count is the value; the delta is the variation.
- **No redundant rows.** A metric already reported once (a checkpoint re-count, a reshaped duplicate) is
  commented out at its site with `# [redundante] …` so it is easy to revert.

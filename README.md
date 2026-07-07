# pipeline-logging skill

A reusable **Claude Code skill** that adds a standardized run-time **audit log** to a SAS→PySpark /
Azure Synapse technical-pricing notebook: after a run, one `.xlsx` shows exactly what each cell did to the
data (rows dropped, exposure totals, null counts, join integrity), written to ADLS and echoed to cell
output.

The log is a per-run spreadsheet with six columns:

| `level` | `notebook` | `step` | `description` | `value` | `variation` |
|---|---|---|---|---|---|

One row per metric; `value` is a single number that its Spanish `description` explains; `step` mirrors the
notebook's own section numbering. Full contract in
[`pipeline-logging/reference/LOG_FORMAT.md`](pipeline-logging/reference/LOG_FORMAT.md).

## What's in here

```
pipeline-logging/                 # the skill — copy this folder into your .claude/skills/
├── SKILL.md                      # skill definition + workflow + rules
└── reference/
    ├── LOG_FORMAT.md             # the exact log format (columns, step grammar, helpers, examples)
    ├── logging_setup_cell.py     # canonical setup cell to paste (4 marked per-notebook change-spots)
    └── METAPROMPT.md             # standalone pasteable prompt to instrument a notebook
```

It is self-contained: `LOG_FORMAT.md` and `logging_setup_cell.py` fully define the format and code. (The
original reference implementation lives in the internal `ADP-tarifa-motor` project at
`0_tar_parvenc/1_exposicion_tar_parvenc.ipynb`; that notebook is intentionally **not** included here.)

## Install

Copy the `pipeline-logging/` folder into a skills directory Claude Code reads:

- **All your projects (personal):** `~/.claude/skills/pipeline-logging/`
  (Windows: `%USERPROFILE%\.claude\skills\pipeline-logging\`)
- **One project (shared with the team via that repo):** `<project>/.claude/skills/pipeline-logging/`

```bash
# personal install, from a clone of this repo:
mkdir -p ~/.claude/skills
cp -r pipeline-logging ~/.claude/skills/
```

Claude Code discovers it automatically (no restart needed for new sessions).

## Use

Once installed, in a Claude Code session either:

- ask in natural language — e.g. *"add the pipeline logging to `2_primas_del_periodo.ipynb`"* — and the
  skill's description makes Claude pick it up; or
- run it explicitly: `/pipeline-logging`; or
- if you're not using Claude Code, paste
  [`pipeline-logging/reference/METAPROMPT.md`](pipeline-logging/reference/METAPROMPT.md) into any agent.

It will insert the setup cell (you set `NOTEBOOK` + filename), instrument each filter/join/modification
with the right helper, and keep the exact same log format.

## Adapting to another project

Keep the six columns and helper semantics identical; only change the ADLS path and the run-key/year
variables used in the log filename to match that project's config. See the "Expanding" sections of
`SKILL.md` and `METAPROMPT.md`.

# === LOGGING SETUP — canonical audit-log cell (paste right after the config/utilities cells) ===
#
# Reference implementation: 0_tar_parvenc/1_exposicion_tar_parvenc.ipynb
# The helper bodies below are VERBATIM from that notebook. To reuse in another notebook, change ONLY
# the four spots marked  <<< CHANGE PER NOTEBOOK >>>  — keep everything else identical so every
# notebook in the folder produces the exact same 6-column format.
#
#   1) NOTEBOOK    — the notebook's name (goes in the `notebook` column)
#   2) LOG_PREFIX  — filename prefix for this notebook's logs (e.g. "exposicion")
#   3) RUN_KEY / RUN_YEAR — the run identifiers used in the filename (here `lob` and the closing year)
#   4) the final INIT log(...) line — echo this notebook's key run parameters
#
# Requires (defined in the config cells above): container_raw, storage_account_raw, path_root, and the
# run-key/year variables. openpyxl must be importable (it is, in Synapse).

import os
import pandas as pd
from datetime import datetime          # OK in notebook runtime

NOTEBOOK   = "1_exposicion_tar_parvenc"        # <<< CHANGE PER NOTEBOOK >>>
LOG_PREFIX = "exposicion"                        # <<< CHANGE PER NOTEBOOK >>>
RUN_KEY    = lob                                 # <<< CHANGE PER NOTEBOOK >>> (run identifier in the filename)
RUN_YEAR   = fecha_cierre[:4]                    # <<< CHANGE PER NOTEBOOK >>> (year source for the filename)

RUN_TS  = datetime.now().strftime("%Y%m%d_%H%M%S")
# LoB/run-key and year go in the FILENAME (not as a column). One file per run, no master.
RUN_LOG = f"abfss://{container_raw}@{storage_account_raw}.dfs.core.windows.net/{path_root}/log/{LOG_PREFIX}_{RUN_KEY}_{RUN_YEAR}_{RUN_TS}.xlsx"

_LOG_ROWS = []                                   # se vuelca a ADLS con flush_log()
_COLS = ["level", "notebook", "step", "description", "value", "variation"]
_ROWS = {"prev": None}                           # ultimo recuento de filas (para no recontar)

def _f(n):
    """Formatea numeros con separador de miles; deja strings tal cual."""
    if isinstance(n, bool):
        return str(n)
    if isinstance(n, int):
        return f"{n:,}"
    if isinstance(n, float):
        return f"{n:,.1f}"
    return str(n)

def _row(level, step, description, value="", variation=""):
    rec = {"level": level, "notebook": NOTEBOOK, "step": step, "description": description,
           "value": _f(value) if value != "" else "", "variation": variation}
    _LOG_ROWS.append(rec)
    print(f"LOG | {level:5} | {NOTEBOOK} | {step} | {description} | {rec['value']} {('('+variation+')') if variation else ''}".rstrip())

def log(step, description, value="", variation=""): _row("INFO", step, description, value, variation)
def log_warn(step, description):                    _row("WARN", step, description)

def _pct(part, base):
    return f"{(100*part/base):+.1f}%" if base else "n/a"

def log_filter(step, description, after):
    """Recuento tras un filtro/join. value = filas restantes; variation = filas eliminadas
    (delta + %) respecto al paso anterior. Reutiliza el recuento previo para NO contar dos
    veces el mismo DataFrame."""
    prev = _ROWS["prev"]
    var = "" if prev is None else f"{after - prev:+,} ({_pct(after - prev, prev)})"
    log(step, description, value=after, variation=var)
    _ROWS["prev"] = after
    return after

def log_count(step, description, n, base=None):
    """Conteo de nulos/anomalias. value = n; variation = % sobre el total (base).
    Si no se pasa base, usa el ultimo recuento de filas (sin recontar)."""
    base = _ROWS["prev"] if base is None else base
    log(step, description, value=n, variation=(f"{(100*n/base):.1f}% del total ({base:,})" if base else ""))

def assert_log(step, ok, description, hard=True):
    """Guard de integridad. NO escribe fila si pasa (mantiene el log de negocio limpio).
    Si falla: registra ERROR, vuelca a ADLS y (si hard) detiene el run."""
    if ok:
        return
    _row("ERROR", step, description, value="FAIL")
    if hard:
        flush_log()
        raise AssertionError(f"[{step}] {description}")

def flush_log():
    """Escribe las filas acumuladas a ADLS como xlsx (un fichero por run, sin master)."""
    if not _LOG_ROWS:
        return
    df_run = pd.DataFrame(_LOG_ROWS)[_COLS]
    try:
        df_run.to_excel(RUN_LOG, index=False)
        print(f"LOG | wrote {len(df_run)} rows -> {RUN_LOG}")
    except Exception as e:
        # Fallback dev / sin-ADLS: escribe local y (en Synapse) se copia arriba.
        os.makedirs("logs", exist_ok=True)
        local = os.path.abspath(os.path.join("logs", f"{LOG_PREFIX}_{RUN_KEY}_{RUN_YEAR}_{RUN_TS}.xlsx"))
        df_run.to_excel(local, index=False)
        print(f"LOG | ADLS write failed ({e}); wrote {local}. "
              f"In Synapse: mssparkutils.fs.cp('file:{local}', '{RUN_LOG}')")

# <<< CHANGE PER NOTEBOOK >>>  echo this notebook's key run parameters as the first row
log("0. Config - parametros del run", "Ventana de datos y fecha de cierre de este run",
    value=f"{{year: {RUN_YEAR}}}{{fecha_cierre: {fecha_cierre}}}{{fecini: {fecini.date()}}}{{fecfin: {fecfin.date()}}}")

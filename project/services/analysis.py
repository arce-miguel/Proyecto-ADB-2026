"""Análisis de consultas con reglas heurísticas propias sobre las vistas de SQL Server."""
import hashlib
import re

import pyodbc
from django.utils import timezone

from ..models import DbSetting, QueryAnalysis
from .sqlserver import ConnError, conn_string, friendly
from .storage_ops import _clean, _q

SQL_USER_DBS = ("SELECT name FROM sys.databases WHERE database_id > 4 AND state_desc = 'ONLINE' "
                "AND source_database_id IS NULL ORDER BY name")

SQL_MISSING = """
SELECT TOP 50 DB_NAME(mid.database_id) AS db, mid.statement AS tbl,
       mid.equality_columns AS eq, mid.inequality_columns AS ineq, mid.included_columns AS inc,
       migs.avg_user_impact AS impact, migs.user_seeks AS seeks, migs.user_scans AS scans
FROM sys.dm_db_missing_index_groups mig
JOIN sys.dm_db_missing_index_group_stats migs ON migs.group_handle = mig.index_group_handle
JOIN sys.dm_db_missing_index_details mid ON mid.index_handle = mig.index_handle
WHERE mid.database_id > 4
ORDER BY migs.avg_total_user_cost * migs.avg_user_impact * (migs.user_seeks + migs.user_scans) DESC
"""

SQL_COSTLY = """
SELECT TOP 150
  DB_NAME(CAST(pa.value AS int)) AS db,
  OBJECT_NAME(st.objectid, CAST(pa.value AS int)) AS obj,
  SUBSTRING(st.text, (qs.statement_start_offset / 2) + 1,
    ((CASE qs.statement_end_offset WHEN -1 THEN DATALENGTH(st.text) ELSE qs.statement_end_offset END
      - qs.statement_start_offset) / 2) + 1) AS stmt,
  qs.execution_count AS execs,
  qs.total_logical_reads AS reads
FROM sys.dm_exec_query_stats qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
CROSS APPLY (SELECT value FROM sys.dm_exec_plan_attributes(qs.plan_handle) WHERE attribute = 'dbid') pa
WHERE CAST(pa.value AS int) > 4 AND CAST(pa.value AS int) < 32767
ORDER BY qs.total_logical_reads DESC
"""

SQL_STATS = """
SELECT TOP 15 OBJECT_SCHEMA_NAME(s.object_id) + N'.' + OBJECT_NAME(s.object_id) AS obj, s.name AS stat_name,
       sp.[rows] AS n_rows, sp.modification_counter AS mods
FROM sys.stats s
CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE OBJECTPROPERTY(s.object_id, 'IsUserTable') = 1
  AND sp.[rows] >= 500 AND sp.modification_counter > 0.2 * sp.[rows]
ORDER BY sp.modification_counter * 1.0 / NULLIF(sp.[rows], 0) DESC
"""

STAR = re.compile(r'select\s+(distinct\s+)?(top\s*\(?\s*\d+\s*\)?\s+)?(\w+\.)?\*', re.I)


# ----------------------------------------------------------------- reglas (funciones puras)
def costly_rules(stmt, execs, reads):
    """Devuelve (% de mejora estimado, [recomendaciones]) para una consulta."""
    avg = reads / execs if execs else 0
    pct, msgs = 0, []
    if STAR.search(stmt or ''):
        pct += 20
        msgs.append('Usa SELECT *: selecciona solo las columnas necesarias para reducir lecturas y transferencia.')
    if avg > 10000:
        pct += 30
        msgs.append(f'Promedia {round(avg):,} lecturas lógicas por ejecución: revisa índices y filtros.')
    elif avg > 1000:
        pct += 15
        msgs.append(f'Promedia {round(avg):,} lecturas lógicas por ejecución: conviene revisar sus índices.')
    return min(pct, 90), msgs


def short_table(statement):
    """'[db].[Sales].[Orders]' -> 'Sales.Orders'."""
    return re.sub(r'^\[[^\]]+\]\.', '', statement or '').replace('[', '').replace(']', '')


def index_statement(tbl, eq, ineq, inc):
    cols = ', '.join(x for x in (eq, ineq) if x)
    h = hashlib.md5(f'{tbl}{eq}{ineq}{inc}'.encode()).hexdigest()[:6]
    nombre = re.sub(r'\W', '', short_table(tbl).split('.')[-1])
    sql = f'CREATE NONCLUSTERED INDEX [IX_{nombre}_{h}] ON {tbl} ({cols})'
    return sql + (f' INCLUDE ({inc})' if inc else '')


def _key(*parts):
    return hashlib.md5('|'.join(str(p) for p in parts).encode()).hexdigest()


# ----------------------------------------------------------------- análisis
def analyze(inst):
    """Analiza la instancia, guarda los hallazgos y devuelve cuántos encontró."""
    inicio = timezone.now()
    try:
        cn = pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                        inst.encrypt, inst.trust_cert), timeout=8)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e
    excluidas = set(DbSetting.objects.filter(instance=inst, excluded=True).values_list('name', flat=True))
    found = {}
    try:
        cn.timeout = 90
        cur = cn.cursor()
        try:
            cur.execute(SQL_USER_DBS)
            dbs = [r.name for r in cur.fetchall() if r.name not in excluidas]

            # 1) Índices faltantes (el % lo estima el propio optimizador)
            cur.execute(SQL_MISSING)
            for r in cur.fetchall():
                if r.db in excluidas:
                    continue
                pct = max(1, min(99, round(float(r.impact or 0))))
                usos = (r.seeks or 0) + (r.scans or 0)
                rec = (f'Crear un índice en {short_table(r.tbl)}. El optimizador estima un {pct} % de mejora '
                       f'y lo habría usado en {usos} consultas.\n{index_statement(r.tbl, r.eq, r.ineq, r.inc)}')
                found[_key('mi', r.db, r.tbl, r.eq, r.ineq, r.inc)] = dict(
                    kind='Índice faltante', db=r.db, obj=short_table(r.tbl), pct=pct, recommendation=rec)

            # 2) Consultas costosas / SELECT *
            cur.execute(SQL_COSTLY)
            for r in cur.fetchall():
                if r.db in excluidas or not r.db:
                    continue
                pct, msgs = costly_rules(r.stmt, r.execs, r.reads)
                if not msgs:
                    continue
                texto = ' '.join((r.stmt or '').split())
                obj = r.obj or ('Consulta ad hoc: ' + texto[:70] + ('…' if len(texto) > 70 else ''))
                found[_key('q', r.db, r.obj, texto)] = dict(
                    kind='Consulta costosa', db=r.db, obj=obj, pct=pct,
                    recommendation=' '.join(msgs) + '\n' + texto[:300])

            # 3) Estadísticas desactualizadas (se revisa cada base de usuario)
            for db in dbs[:10]:
                try:
                    cur.execute('USE ' + _q(db))
                    cur.execute(SQL_STATS)
                    for r in cur.fetchall():
                        ratio = r.mods * 100 / r.n_rows
                        pct = max(15, min(50, round(ratio / 2)))
                        rec = (f'Las estadísticas «{r.stat_name}» recibieron {r.mods:,} cambios sobre {r.n_rows:,} filas '
                               f'({round(ratio)} %). Actualízalas:\nUPDATE STATISTICS {r.obj} [{r.stat_name}];')
                        found[_key('s', db, r.obj, r.stat_name)] = dict(
                            kind='Estadísticas desactualizadas', db=db, obj=r.obj, pct=pct, recommendation=rec)
                except pyodbc.Error:
                    continue      # sin permiso en esa base: se omite
                finally:
                    try:
                        cur.execute('USE master')
                    except pyodbc.Error:
                        pass
        except pyodbc.Error as e:
            raise ConnError('No se pudo analizar el servidor: ' + _clean(e)) from e
    finally:
        cn.close()

    ahora = timezone.now()
    for k, v in found.items():
        QueryAnalysis.objects.update_or_create(instance=inst, key=k, defaults=dict(v, analyzed_at=ahora))
    inst.analyses.filter(analyzed_at__lt=inicio).delete()      # ya no se detectan
    return len(found)

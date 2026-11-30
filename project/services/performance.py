"""Desempeño: consultas con más CPU y lecturas, y esperas principales (lectura en vivo)."""
import pyodbc

from .sqlserver import ConnError, conn_string, friendly
from .storage_ops import _clean

_TOP = """
SELECT TOP 10
  DB_NAME(CAST(pa.value AS int)) AS db,
  OBJECT_NAME(st.objectid, CAST(pa.value AS int)) AS obj,
  SUBSTRING(st.text, (qs.statement_start_offset / 2) + 1,
    ((CASE qs.statement_end_offset WHEN -1 THEN DATALENGTH(st.text) ELSE qs.statement_end_offset END
      - qs.statement_start_offset) / 2) + 1) AS stmt,
  qs.execution_count AS execs,
  qs.total_worker_time / 1000 AS cpu_ms,
  qs.total_elapsed_time / 1000 AS elapsed_ms,
  qs.total_logical_reads AS reads
FROM sys.dm_exec_query_stats qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
CROSS APPLY (SELECT value FROM sys.dm_exec_plan_attributes(qs.plan_handle) WHERE attribute = 'dbid') pa
WHERE CAST(pa.value AS int) > 4 AND CAST(pa.value AS int) < 32767
ORDER BY {orden} DESC
"""
SQL_WAITS = """
WITH w AS (
  SELECT wait_type, wait_time_ms, waiting_tasks_count, signal_wait_time_ms
  FROM sys.dm_os_wait_stats
  WHERE wait_time_ms > 0
    AND wait_type NOT LIKE 'SLEEP%' AND wait_type NOT LIKE 'BROKER%' AND wait_type NOT LIKE 'XE%'
    AND wait_type NOT LIKE 'HADR%' AND wait_type NOT LIKE 'SQLTRACE%' AND wait_type NOT LIKE 'QDS%'
    AND wait_type NOT LIKE 'CLR%' AND wait_type NOT LIKE 'FT_IFTS%' AND wait_type NOT LIKE 'PWAIT%'
    AND wait_type NOT LIKE 'PREEMPTIVE%' AND wait_type NOT LIKE 'DIRTY_PAGE%' AND wait_type NOT LIKE 'DISPATCHER%'
    AND wait_type NOT IN ('CHECKPOINT_QUEUE','LAZYWRITER_SLEEP','LOGMGR_QUEUE','REQUEST_FOR_DEADLOCK_SEARCH',
      'WAITFOR','ONDEMAND_TASK_QUEUE','SP_SERVER_DIAGNOSTICS_SLEEP','WAIT_XTP_OFFLINE_CKPT_NEW_LOG',
      'DIRTY_PAGE_POLL','RESOURCE_QUEUE','TRACEWRITE','LOGMGR_RESERVE_APPEND')
)
SELECT TOP 10 wait_type, wait_time_ms, waiting_tasks_count, signal_wait_time_ms,
       100.0 * wait_time_ms / SUM(wait_time_ms) OVER () AS pct
FROM w ORDER BY wait_time_ms DESC
"""
EXPLICA = [
    ('PAGEIOLATCH', 'Lecturas de datos desde disco: revisa índices, memoria y rendimiento del disco.'),
    ('WRITELOG', 'Escritura del log de transacciones: el disco del log puede ser lento.'),
    ('LCK_M', 'Bloqueos entre sesiones: busca transacciones largas.'),
    ('CXPACKET', 'Paralelismo: consultas que se reparten en varios núcleos.'),
    ('CXCONSUMER', 'Paralelismo: consultas que se reparten en varios núcleos.'),
    ('SOS_SCHEDULER_YIELD', 'Presión de CPU: las consultas esperan su turno de procesador.'),
    ('ASYNC_NETWORK_IO', 'El cliente consume los resultados lentamente.'),
    ('PAGELATCH', 'Contención sobre páginas en memoria.'),
    ('IO_COMPLETION', 'Operaciones de E/S que no son de datos (por ejemplo, respaldos).'),
    ('BACKUPIO', 'Escritura de un respaldo.'),
]


def _explica(tipo):
    for pref, texto in EXPLICA:
        if tipo.startswith(pref):
            return texto
    return ''


def _consulta(r):
    texto = ' '.join((r.stmt or '').split())
    return {'db': r.db or '—', 'obj': r.obj or 'Consulta ad hoc', 'text': texto[:220], 'execs': int(r.execs or 0),
            'cpu_ms': int(r.cpu_ms or 0), 'avg_ms': round((r.elapsed_ms or 0) / max(r.execs or 1, 1), 1),
            'reads': int(r.reads or 0)}


def read(inst):
    try:
        cn = pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                        inst.encrypt, inst.trust_cert), timeout=8)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e
    try:
        cn.timeout = 60
        cur = cn.cursor()
        try:
            cur.execute(_TOP.format(orden='qs.total_worker_time'))
            por_cpu = [_consulta(r) for r in cur.fetchall()]
            cur.execute(_TOP.format(orden='qs.total_logical_reads'))
            por_lecturas = [_consulta(r) for r in cur.fetchall()]
            cur.execute(SQL_WAITS)
            esperas = [{'type': r.wait_type, 'ms': int(r.wait_time_ms), 'tasks': int(r.waiting_tasks_count),
                        'signal': int(r.signal_wait_time_ms), 'pct': round(float(r.pct), 1),
                        'hint': _explica(r.wait_type)} for r in cur.fetchall()]
        except pyodbc.Error as e:
            raise ConnError('No se pudo leer el desempeño: ' + _clean(e)) from e
        return {'cpu': por_cpu, 'reads': por_lecturas, 'waits': esperas}
    finally:
        cn.close()

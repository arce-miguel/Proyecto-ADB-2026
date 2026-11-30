"""Conexión y lectura de datos reales de SQL Server (pyodbc + ODBC Driver 18)."""
import pyodbc

MARKETING = {'17': '2025', '16': '2022', '15': '2019', '14': '2017', '13': '2016'}
RECOV = {'SIMPLE': 'Simple', 'FULL': 'Completo', 'BULK_LOGGED': 'Registro masivo'}
GB = 1024 ** 3


class ConnError(Exception):
    """Error de conexión con mensaje listo para mostrarse al usuario."""


SQL_BASE = """
SELECT CAST(SERVERPROPERTY('ServerName') AS nvarchar(256)) AS server_name,
       CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(64)) AS product_version,
       CAST(SERVERPROPERTY('ProductMajorVersion') AS nvarchar(16)) AS major,
       CAST(SERVERPROPERTY('Edition') AS nvarchar(128)) AS edition,
       si.cpu_count, si.physical_memory_kb,
       DATEDIFF(SECOND, si.sqlserver_start_time, SYSDATETIME()) AS uptime_s
FROM sys.dm_os_sys_info si
"""
SQL_OS = "SELECT host_platform, host_distribution FROM sys.dm_os_host_info"
SQL_MEM = "SELECT total_physical_memory_kb AS total, available_physical_memory_kb AS avail FROM sys.dm_os_sys_memory"
SQL_PMEM = "SELECT physical_memory_in_use_kb AS used FROM sys.dm_os_process_memory"
# Los últimos ~2 horas de CPU (una lectura por minuto) que SQL Server guarda en memoria
SQL_CPUH = """
SELECT TOP (120)
  CAST(si.ms_ticks - x.timestamp AS bigint) AS age_ms,
  x.rec.value('(./Record/SchedulerMonitorEvent/SystemHealth/ProcessUtilization)[1]', 'int') AS sql_cpu,
  x.rec.value('(./Record/SchedulerMonitorEvent/SystemHealth/SystemIdle)[1]', 'int') AS idle
FROM (SELECT timestamp, CONVERT(xml, record) AS rec
      FROM sys.dm_os_ring_buffers
      WHERE ring_buffer_type = N'RING_BUFFER_SCHEDULER_MONITOR' AND record LIKE N'%<SystemHealth>%') AS x
CROSS JOIN sys.dm_os_sys_info AS si
ORDER BY x.timestamp DESC
"""
SQL_VOL = """
SELECT DISTINCT vs.volume_mount_point, vs.total_bytes, vs.available_bytes
FROM sys.master_files mf
CROSS APPLY sys.dm_os_volume_stats(mf.database_id, mf.file_id) vs
"""
SQL_DBS = """
SELECT d.database_id, d.name, d.recovery_model_desc, d.state_desc, d.source_database_id,
       CAST(SUM(mf.size) * 8.0 / 1024 / 1024 AS decimal(18, 2)) AS size_gb
FROM sys.databases d
JOIN sys.master_files mf ON mf.database_id = d.database_id
GROUP BY d.database_id, d.name, d.recovery_model_desc, d.state_desc, d.source_database_id
ORDER BY d.name
"""
SQL_IO = """
SELECT DB_NAME(database_id) AS name, SUM(io_stall) AS stall,
       SUM(num_of_reads + num_of_writes) AS ios, SUM(size_on_disk_bytes) AS bytes
FROM sys.dm_io_virtual_file_stats(NULL, NULL)
GROUP BY database_id
"""
SQL_BUF = """
SELECT DB_NAME(database_id) AS name, COUNT_BIG(*) * 8.0 / 1024 / 1024 AS gb
FROM sys.dm_os_buffer_descriptors
GROUP BY database_id
"""
SQL_DBCPU = """
WITH agg AS (
  SELECT CAST(pa.value AS int) AS dbid, SUM(qs.total_worker_time) AS cpu
  FROM sys.dm_exec_query_stats qs
  CROSS APPLY (SELECT value FROM sys.dm_exec_plan_attributes(qs.plan_handle) WHERE attribute = 'dbid') pa
  GROUP BY CAST(pa.value AS int)
)
SELECT DB_NAME(dbid) AS name, 100.0 * cpu / NULLIF(SUM(cpu) OVER (), 0) AS pct FROM agg
"""
SQL_WAITS = """
SELECT
 (SELECT CAST(SUM(signal_wait_time_ms) * 1.0 / NULLIF(SUM(waiting_tasks_count), 0) AS decimal(18, 2))
  FROM sys.dm_os_wait_stats) AS cpu_ms,
 (SELECT CAST(SUM(wait_time_ms) * 1.0 / NULLIF(SUM(waiting_tasks_count), 0) AS decimal(18, 2))
  FROM sys.dm_os_wait_stats WHERE wait_type LIKE 'PAGEIOLATCH%') AS mem_ms
"""
SQL_SPACE = """
SELECT DB_NAME(database_id) AS name,
       SUM(CASE WHEN type = 0 THEN size END) * 8.0 / 1024 / 1024 AS d,
       SUM(CASE WHEN type = 1 THEN size END) * 8.0 / 1024 / 1024 AS l
FROM sys.master_files GROUP BY database_id
"""
SQL_BKDB = """
SELECT database_name AS n,
       CONVERT(varchar(16), MAX(CASE WHEN type = 'D' THEN backup_finish_date END), 120) AS f,
       CONVERT(varchar(16), MAX(CASE WHEN type = 'L' THEN backup_finish_date END), 120) AS l
FROM msdb.dbo.backupset GROUP BY database_name
"""
SQL_BK = "SELECT CONVERT(varchar(16), MAX(backup_finish_date), 120) AS last_bk, COUNT(*) AS n FROM msdb.dbo.backupset"


def conn_string(host, port, user, pwd, encrypt, trust):
    safe = pwd.replace('}', '}}')
    return (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        f'SERVER={host},{port};DATABASE=master;UID={user};PWD={{{safe}}};'
        f"Encrypt={'yes' if encrypt else 'no'};TrustServerCertificate={'yes' if trust else 'no'}"
    )


_cs = conn_string  # compatibilidad


def friendly(e):
    txt = str(e)
    low = txt.lower()
    code = e.args[0] if e.args else ''
    if code == 'IM002':
        return 'No se encontró el ODBC Driver 18 for SQL Server en este equipo.'
    if code == '28000' or 'login failed' in low:
        return 'Usuario o contraseña incorrectos en el servidor SQL.'
    if 'certificate' in low or 'ssl' in low:
        return 'Falló la validación del certificado. Activa «Confiar en el certificado del servidor» en las opciones avanzadas.'
    if code in ('08001', 'HYT00', '08S01') or 'timeout' in low:
        return 'No se pudo conectar: revisa la dirección, el puerto, que TCP/IP esté habilitado en SQL Server y el firewall de la máquina.'
    return 'Error de conexión: ' + txt[:200]


def _q(cur, sql, warns, label):
    try:
        cur.execute(sql)
        return cur.fetchall()
    except pyodbc.Error as e:
        warns.append(f'{label}: {str(e)[:150]}')
        return []


def collect(host, port, user, pwd, encrypt=True, trust=True):
    """Se conecta, lee los datos reales y devuelve un diccionario serializable en JSON.
    Lanza ConnError si no puede conectarse. Las consultas opcionales que fallen
    (por permisos, por ejemplo) se omiten y se anotan en 'warnings'."""
    try:
        cn = pyodbc.connect(conn_string(host, port, user, pwd, encrypt, trust), timeout=8)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e
    w = []
    try:
        cn.timeout = 20
        cur = cn.cursor()
        base = _q(cur, SQL_BASE, w, 'info')
        if not base:
            raise ConnError('Se conectó, pero no se pudo leer la información del servidor. '
                            'Verifica que el usuario tenga el permiso VIEW SERVER STATE.')
        b = base[0]
        osr = _q(cur, SQL_OS, w, 'os')
        mem = _q(cur, SQL_MEM, w, 'memoria')
        pmem = _q(cur, SQL_PMEM, w, 'memoria sql')
        cpuh = _q(cur, SQL_CPUH, w, 'cpu')
        vrows = _q(cur, SQL_VOL, w, 'discos')
        io = {r.name: (r.stall or 0, r.ios or 0, r.bytes or 0) for r in _q(cur, SQL_IO, w, 'io')}
        buf = {r.name: float(r.gb) for r in _q(cur, SQL_BUF, w, 'buffer')}
        cdb = {r.name: float(r.pct) for r in _q(cur, SQL_DBCPU, w, 'cpu por base') if r.pct is not None}
        waits = _q(cur, SQL_WAITS, w, 'esperas')
        bk = _q(cur, SQL_BK, w, 'respaldos (msdb)')
        bkdb = {r.n: (r.f, r.l) for r in _q(cur, SQL_BKDB, w, 'respaldos por base')}
        space = {r.name: (float(r.d or 0), float(r.l or 0)) for r in _q(cur, SQL_SPACE, w, 'espacio')}

        # CPU: la lectura más reciente + historial reciente
        hist = [{'age_s': int((r.age_ms or 0) / 1000), 'sys': max(0, 100 - (r.idle or 0)), 'sql': r.sql_cpu or 0}
                for r in cpuh if r.idle is not None]
        cpu_sys = hist[0]['sys'] if hist else 0
        cpu_sql = hist[0]['sql'] if hist else 0

        mem_total = mem[0].total if mem else (b.physical_memory_kb or 0)
        mem_sys = round((mem_total - mem[0].avail) * 100 / mem_total) if mem and mem_total else 0
        mem_sql = round(pmem[0].used * 100 / mem_total) if pmem and mem_total else 0

        # Almacenamiento por volumen: el riesgo lo marca el volumen más lleno
        vols = []
        for v in sorted(vrows, key=lambda r: r.volume_mount_point):
            if not v.total_bytes:
                continue
            vols.append({'m': v.volume_mount_point, 'total': round(v.total_bytes / GB, 1),
                         'free': round(v.available_bytes / GB, 1),
                         'pct': round((v.total_bytes - v.available_bytes) * 100 / v.total_bytes)})
        disk_total = round(sum(v['total'] for v in vols), 1)
        disk_used = round(sum(v['total'] - v['free'] for v in vols), 1)
        disk_pct = max((v['pct'] for v in vols), default=0)

        dbs = []
        for r in _q(cur, SQL_DBS, w, 'bases'):
            st, ios, nbytes = io.get(r.name, (0, 0, 0))
            es_snap = r.source_database_id is not None
            dbs.append({
                'n': r.name,
                'm': RECOV.get(r.recovery_model_desc, r.recovery_model_desc),
                'on': r.state_desc == 'ONLINE',
                'gb': round(nbytes / GB, 3) if es_snap and nbytes else round(float(r.size_gb), 2),
                'mem': round(buf.get(r.name, 0), 1),
                'cpu': round(cdb.get(r.name, 0)),
                'io': round(st / ios, 1) if ios else 0,
                'dgb': round(space.get(r.name, (0, 0))[0], 3),
                'lgb': round(space.get(r.name, (0, 0))[1], 3),
                'bf': bkdb.get(r.name, (None, None))[0],
                'bl': bkdb.get(r.name, (None, None))[1],
                'sys': r.database_id <= 4,
                'snap': es_snap,
            })
        sql_gb = round(sum(d['gb'] for d in dbs if not d['snap']), 2)
        data_gb = round(sum(d['dgb'] for d in dbs if not d['snap']), 2)
        log_gb = round(sum(d['lgb'] for d in dbs if not d['snap']), 2)
        tot_stall = sum(v[0] for v in io.values())
        tot_ios = sum(v[1] for v in io.values())
        wt = waits[0] if waits else None

        return {
            'server_name': b.server_name,
            'product_version': b.product_version,
            'major': b.major,
            'edition': b.edition,
            'os': osr[0].host_distribution if osr else 'No disponible',
            'cpu_count': b.cpu_count,
            'memory_gb': round((b.physical_memory_kb or 0) / 1024 / 1024, 1),
            'uptime_s': int(b.uptime_s or 0),
            'cpu_sys': cpu_sys, 'cpu_sql': cpu_sql,
            'mem_sys': mem_sys, 'mem_sql': mem_sql,
            'vols': vols,
            'disk_total_gb': disk_total, 'disk_used_gb': disk_used, 'disk_pct': disk_pct,
            'sql_gb': sql_gb, 'data_gb': data_gb, 'log_gb': log_gb,
            'sql_disk_pct': min(100, round(sql_gb * 100 / disk_total)) if disk_total else 0,
            'databases': dbs,
            'lat': {
                'cpu': round(float(wt.cpu_ms), 1) if wt and wt.cpu_ms is not None else 0,
                'mem': round(float(wt.mem_ms), 1) if wt and wt.mem_ms is not None else 0,
                'disk': round(tot_stall / tot_ios, 1) if tot_ios else 0,
            },
            'last_backup': bk[0].last_bk if bk and bk[0].last_bk else None,
            'backup_count': int(bk[0].n) if bk else None,
            'cpu_hist': hist,
            'warnings': w,
        }
    finally:
        cn.close()

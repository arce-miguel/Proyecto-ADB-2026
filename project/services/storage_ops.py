"""Operaciones REALES de almacenamiento sobre SQL Server: copiar, snapshot, mover archivos."""
import re

import pyodbc
from django.conf import settings
from django.utils import timezone

from ..models import Operation
from .sqlserver import conn_string

NAME_RE = re.compile(r'^[A-Za-z0-9_]{1,100}$')
DIR_RE = re.compile(r'^[A-Za-z]:\\[\w\\ .\-]*$')
BS = '\\'


class OpError(Exception):
    """Error de una operación, con mensaje listo para el usuario."""


def _cfg(name, default):
    return getattr(settings, name, default)


def _q(name):
    return '[' + name.replace(']', ']]') + ']'


def _s(text):
    return text.replace("'", "''")


def _clean(e):
    msg = str(e.args[-1]) if e.args else str(e)
    return msg.split('[SQL Server]')[-1].strip()[:300]


def _stamp():
    return timezone.localtime().strftime('%Y%m%d_%H%M%S')


def _safe(text):
    return re.sub(r'[^\w\-]', '_', text)[:60]


def _dir(path, label):
    path = (path or '').strip().rstrip(BS)
    if not DIR_RE.match(path + BS) or '..' in path:
        raise OpError(f'La ruta de {label} no es válida. Usa el formato E:{BS}Carpeta.')
    return path


def _run(cur, sql, params=()):
    """Ejecuta y consume todos los resultados (necesario para BACKUP/RESTORE con pyodbc)."""
    cur.execute(sql, params)
    while True:
        try:
            if not cur.nextset():
                break
        except pyodbc.ProgrammingError:
            break


def _exists(cur, name):
    cur.execute('SELECT 1 FROM sys.databases WHERE name = ?', name)
    return cur.fetchone() is not None


def _filelist(cur, bak):
    cur.execute(f"RESTORE FILELISTONLY FROM DISK = N'{_s(bak)}'")
    return [(r.LogicalName, r.Type) for r in cur.fetchall()]


def _moves(files, prefix, ddir, ldir):
    """Cláusulas MOVE para RESTORE. Solo se admiten archivos de datos (D) y de log (L)."""
    out, n = [], 0
    for logical, tipo in files:
        if tipo == 'D':
            ext = '.mdf' if n == 0 else f'.ndf'
            folder = ddir
            n += 1
        elif tipo == 'L':
            ext, folder = '.ldf', ldir
        else:
            raise OpError('La base tiene archivos FILESTREAM o de texto completo, que esta operación no admite.')
        path = folder + BS + f'{_safe(prefix)}_{_safe(logical)}{ext}'
        out.append(f"MOVE N'{_s(logical)}' TO N'{_s(path)}'")
    return out


def _default_paths(cur):
    cur.execute("SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(260)), "
                "CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(260))")
    d, l = cur.fetchone()
    if not d or not l:
        raise OpError('No se pudo determinar la carpeta de datos del servidor.')
    return d.rstrip(BS), l.rstrip(BS)


def _backup_dir():
    return _dir(_cfg('SQLOPS_BACKUP_DIR', r'G:\SQLBackups'), 'respaldos')


# ------------------------------------------------------------------ operaciones
def _copy(cur, inst, db, info, d):
    new = str(d.get('new_name') or f'{db}_copia').strip()
    if not NAME_RE.match(new):
        raise OpError('El nombre de la copia no es válido (letras, números y guion bajo, hasta 100 caracteres).')
    if _exists(cur, new):
        raise OpError(f'Ya existe una base llamada «{new}».')
    bak = _backup_dir() + BS + f'{_safe(db)}_copy_{_stamp()}.bak'
    _run(cur, f"BACKUP DATABASE {_q(db)} TO DISK = N'{_s(bak)}' WITH COPY_ONLY, INIT, STATS = 25")
    ddir, ldir = _default_paths(cur)
    moves = _moves(_filelist(cur, bak), new, ddir, ldir)
    _run(cur, f"RESTORE DATABASE {_q(new)} FROM DISK = N'{_s(bak)}' WITH {', '.join(moves)}, STATS = 25")
    return f'Copia creada: «{new}». Respaldo intermedio en {bak}.'


def _snapshot(cur, inst, db, info, d):
    cur.execute('SELECT name FROM sys.master_files WHERE database_id = ? AND type = 0 ORDER BY file_id', info.database_id)
    logicos = [r.name for r in cur.fetchall()]
    if not logicos:
        raise OpError('No se encontraron archivos de datos para crear la snapshot.')
    snap = f'{db}_snap_{_stamp()}'[:120]
    folder = _dir(_cfg('SQLOPS_SNAPSHOT_DIR', r'E:\SQLSnapshots'), 'snapshots')
    files = ', '.join(
        f"(NAME = N'{_s(n)}', FILENAME = N'{_s(folder + BS + _safe(snap) + '_' + _safe(n) + '.ss')}')" for n in logicos)
    _run(cur, f'CREATE DATABASE {_q(snap)} ON {files} AS SNAPSHOT OF {_q(db)}')
    return f'Snapshot creada: «{snap}».'


def _drop_snapshot(cur, inst, db, info, d):
    if info.source_database_id is None:
        raise OpError('Solo se pueden eliminar snapshots con esta acción.')
    _run(cur, f'DROP DATABASE {_q(db)}')
    return f'Snapshot «{db}» eliminada.'


def _move(cur, inst, db, info, d):
    if d.get('confirm') != db:
        raise OpError('Para confirmar, escribe el nombre exacto de la base de datos.')
    ddir = _dir(d.get('data_dir') or _cfg('SQLOPS_MOVE_DATA_DIR', r'E:\SQLMove'), 'datos')
    ldir = _dir(d.get('log_dir') or _cfg('SQLOPS_MOVE_LOG_DIR', r'F:\SQLMove'), 'log')
    bak = _backup_dir() + BS + f'{_safe(db)}_move_{_stamp()}.bak'
    _run(cur, f"BACKUP DATABASE {_q(db)} TO DISK = N'{_s(bak)}' WITH COPY_ONLY, INIT, STATS = 25")
    moves = _moves(_filelist(cur, bak), db, ddir, ldir)
    _run(cur, f'ALTER DATABASE {_q(db)} SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
    try:
        _run(cur, f"RESTORE DATABASE {_q(db)} FROM DISK = N'{_s(bak)}' WITH REPLACE, {', '.join(moves)}, STATS = 25")
    except pyodbc.Error:
        try:
            _run(cur, f'ALTER DATABASE {_q(db)} SET MULTI_USER')
        except pyodbc.Error:
            pass
        raise
    return f'Archivos de «{db}» movidos: datos en {ddir}, log en {ldir}. Respaldo de seguridad en {bak}.'


OPS = {'copy': _copy, 'snapshot': _snapshot, 'drop_snapshot': _drop_snapshot, 'move': _move}


def run(inst, user, op, db, d):
    if op not in OPS:
        raise OpError('Operación no válida.')
    log = Operation.objects.create(instance=inst, user=user, kind=op, database=db)
    cn = None
    try:
        try:
            cn = pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                            inst.encrypt, inst.trust_cert), timeout=8, autocommit=True)
        except pyodbc.Error as e:
            raise OpError('No se pudo conectar al servidor: ' + _clean(e)) from e
        cn.timeout = 0
        cur = cn.cursor()
        cur.execute('SELECT database_id, state_desc, source_database_id FROM sys.databases WHERE name = ?', db)
        info = cur.fetchone()
        if info is None:
            raise OpError(f'La base «{db}» no existe en el servidor.')
        if op != 'drop_snapshot':
            if info.database_id <= 4:
                raise OpError('Esta operación no se permite sobre bases del sistema.')
            if info.source_database_id is not None:
                raise OpError('Esta operación no se permite sobre una snapshot.')
        if info.state_desc != 'ONLINE':
            raise OpError(f'La base está en estado {info.state_desc}; debe estar en línea.')
        detail = OPS[op](cur, inst, db, info, d)
        log.status, log.detail = 'ok', detail
        return detail
    except OpError as e:
        log.status, log.detail = 'error', str(e)
        raise
    except pyodbc.Error as e:
        msg = _clean(e)
        log.status, log.detail = 'error', msg
        raise OpError(msg) from e
    finally:
        log.finished_at = timezone.now()
        log.save()
        if cn is not None:
            cn.close()

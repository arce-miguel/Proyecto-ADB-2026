"""Respaldo, restauración y limpieza REALES sobre SQL Server, ejecutados en segundo plano."""
import hashlib
import re
import threading
from datetime import timedelta

import pyodbc
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from ..models import Operation
from .sqlserver import conn_string, friendly
from .storage_ops import (BS, NAME_RE, OpError, _backup_dir, _clean, _default_paths, _exists, _filelist, _moves, _q,
                          _run, _s, _safe, _stamp)

UNC_RE = re.compile(r'^\\\\[\w.\-]+\\[\w.\-$]+(\\[\w .\-]+)*$')
EXT = {'full': 'bak', 'diff': 'dif', 'log': 'trn'}
CERT = 'DBA_BackupCert'
KINDS = ('backup', 'restore', 'cleanup')


# ----------------------------------------------------------------- hilo de ejecución
def _spawn(fn, op_id):
    threading.Thread(target=_exec, args=(fn, op_id), daemon=True).start()


def _exec(fn, op_id):
    close_old_connections()
    try:
        op = Operation.objects.select_related('instance').get(pk=op_id)
        inst, cn = op.instance, None
        try:
            try:
                cn = pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                                inst.encrypt, inst.trust_cert), timeout=8, autocommit=True)
            except pyodbc.Error as e:
                raise OpError(friendly(e)) from e
            cn.timeout = 0
            op.detail = fn(cn.cursor(), op)
            op.status = 'ok'
        except OpError as e:
            op.status, op.detail = 'error', str(e)
        except pyodbc.Error as e:
            op.status, op.detail = 'error', _clean(e)
        except Exception as e:      # el hilo nunca debe morir sin registrar el motivo
            op.status, op.detail = 'error', 'Error inesperado: ' + str(e)[:200]
        finally:
            if cn is not None:
                cn.close()
        op.finished_at = timezone.now()
        op.save()
    finally:
        close_old_connections()


# ----------------------------------------------------------------- respaldo
def _unc(path):
    p = (path or '').strip().rstrip(BS)
    if not UNC_RE.match(p):
        raise OpError(f'La ruta remota debe tener el formato {BS}{BS}servidor{BS}recurso{BS}carpeta.')
    return p


def start_backup(inst, user, d):
    db, kind = str(d.get('db', '')).strip(), d.get('type')
    if not db:
        raise OpError('Selecciona la base de datos.')
    if kind not in EXT:
        raise OpError('Tipo de respaldo no válido.')
    remoto = d.get('dest') == 'remote'
    opts = {
        'dest': 'remote' if remoto else 'local',
        'dest_dir': _unc(d.get('remote_path')) if remoto else _backup_dir(),
        'compression': bool(d.get('compression')),
        'truncate': bool(d.get('truncate', True)),
        'copy_only': bool(d.get('copy_only')) and kind != 'diff',
        'encrypt': bool(d.get('encrypt')),
    }
    op = Operation.objects.create(instance=inst, user=user, kind='backup', bkind=kind, database=db,
                                  status='running', options=opts)
    _spawn(_do_backup, op.id)
    return op


def _ensure_cert(cur):
    """Crea (si no existen) la llave maestra y el certificado para cifrar respaldos."""
    pwd = getattr(settings, 'SQLOPS_CERT_PASSWORD', None) or ('Dba#' + hashlib.sha256(settings.SECRET_KEY.encode()).hexdigest()[:24])
    cur.execute("SELECT 1 FROM master.sys.symmetric_keys WHERE name = '##MS_DatabaseMasterKey##'")
    if not cur.fetchone():
        _run(cur, f"CREATE MASTER KEY ENCRYPTION BY PASSWORD = N'{_s(pwd)}'")
    cur.execute('SELECT 1 FROM master.sys.certificates WHERE name = ?', CERT)
    if cur.fetchone():
        return ''
    _run(cur, f"CREATE CERTIFICATE {CERT} WITH SUBJECT = N'Cifrado de respaldos del panel'")
    base = _backup_dir() + BS + f'{CERT}_{_stamp()}'
    _run(cur, f"BACKUP CERTIFICATE {CERT} TO FILE = N'{_s(base)}.cer' WITH PRIVATE KEY "
              f"(FILE = N'{_s(base)}.pvk', ENCRYPTION BY PASSWORD = N'{_s(pwd)}')")
    return f' Se creó el certificado {CERT} y su copia quedó en {base}.cer/.pvk: guárdala, sin ella no se podrán restaurar estos respaldos en otro servidor.'


def _do_backup(cur, op):
    o, db, kind = op.options, op.database, op.bkind
    cur.execute('SELECT database_id, state_desc, recovery_model_desc, source_database_id FROM sys.databases WHERE name = ?', db)
    r = cur.fetchone()
    if r is None:
        raise OpError(f'La base «{db}» no existe en el servidor.')
    if r.database_id == 2:
        raise OpError('La base tempdb no se puede respaldar.')
    if r.source_database_id is not None:
        raise OpError('Una snapshot no se puede respaldar.')
    if r.state_desc != 'ONLINE':
        raise OpError(f'La base está en estado {r.state_desc}; debe estar en línea.')
    if kind == 'log' and r.recovery_model_desc == 'SIMPLE':
        raise OpError('La base usa el modelo de recuperación Simple y no admite respaldos de log. '
                      'Usa un respaldo completo o diferencial, o cambia el modelo a Completo.')

    nota = _ensure_cert(cur) if o.get('encrypt') else ''
    path = o['dest_dir'] + BS + f'{_safe(db)}_{kind}_{_stamp()}.{EXT[kind]}'
    opts = ['INIT', 'CHECKSUM', 'STATS = 25']
    if o.get('compression'):
        opts.append('COMPRESSION')
    if kind == 'diff':
        opts.append('DIFFERENTIAL')
    if (kind != 'diff' and o.get('copy_only')) or (kind == 'log' and not o.get('truncate', True)):
        opts.append('COPY_ONLY')          # un respaldo de log COPY_ONLY no trunca el log
    if o.get('encrypt'):
        opts.append(f'ENCRYPTION (ALGORITHM = AES_256, SERVER CERTIFICATE = {CERT})')
    verbo = 'BACKUP LOG' if kind == 'log' else 'BACKUP DATABASE'
    _run(cur, f"{verbo} {_q(db)} TO DISK = N'{_s(path)}' WITH {', '.join(opts)}")
    op.path = path
    cur.execute('SELECT TOP 1 COALESCE(compressed_backup_size, backup_size) / 1048576.0 AS mb FROM msdb.dbo.backupset '
                'WHERE database_name = ? ORDER BY backup_finish_date DESC', db)
    s = cur.fetchone()
    op.size_mb = round(float(s.mb), 2) if s and s.mb is not None else None
    return f'Respaldo {dict(full="completo", diff="diferencial", log="de log")[kind]} de «{db}» guardado en {path}.' + nota


# ----------------------------------------------------------------- restauración
def start_restore(inst, user, d):
    try:
        src = Operation.objects.get(pk=int(d.get('op_id')), instance=inst, kind='backup')
    except (TypeError, ValueError, Operation.DoesNotExist):
        raise OpError('No se encontró el respaldo a restaurar.')
    if src.status != 'ok' or not src.path or src.cleaned:
        raise OpError('Ese respaldo ya no está disponible.')
    if src.bkind != 'full':
        raise OpError('Por ahora solo se pueden restaurar respaldos completos; los diferenciales y de log requieren la cadena completa.')
    overwrite = bool(d.get('overwrite'))
    if overwrite:
        if d.get('confirm') != src.database:
            raise OpError('Para sobrescribir, escribe el nombre exacto de la base original.')
        target = src.database
    else:
        target = str(d.get('new_name') or '').strip() or f'{src.database}_restaurada'
        if not NAME_RE.match(target):
            raise OpError('El nombre de la base restaurada no es válido (letras, números y guion bajo, hasta 100 caracteres).')
    op = Operation.objects.create(instance=inst, user=user, kind='restore', bkind='full', database=target,
                                  path=src.path, status='running',
                                  options={'source_id': src.id, 'source_db': src.database, 'overwrite': overwrite})
    _spawn(_do_restore, op.id)
    return op


def _do_restore(cur, op):
    src, target = op.path, op.database
    _run(cur, f"RESTORE VERIFYONLY FROM DISK = N'{_s(src)}'")           # falla pronto si el archivo no sirve
    files = _filelist(cur, src)
    existe = _exists(cur, target)
    if op.options.get('overwrite') and existe:
        _run(cur, f'ALTER DATABASE {_q(target)} SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
        try:
            _run(cur, f"RESTORE DATABASE {_q(target)} FROM DISK = N'{_s(src)}' WITH REPLACE, STATS = 25")
        except pyodbc.Error:
            try:
                _run(cur, f'ALTER DATABASE {_q(target)} SET MULTI_USER')
            except pyodbc.Error:
                pass
            raise
        _run(cur, f'ALTER DATABASE {_q(target)} SET MULTI_USER')
        return f'Base «{target}» restaurada (sobrescrita) desde {src}.'
    if existe:
        raise OpError(f'Ya existe una base llamada «{target}». Elige otro nombre o marca «sobrescribir».')
    ddir, ldir = _default_paths(cur)
    moves = _moves(files, target, ddir, ldir)
    _run(cur, f"RESTORE DATABASE {_q(target)} FROM DISK = N'{_s(src)}' WITH {', '.join(moves)}, STATS = 25")
    return f'Base «{target}» restaurada desde {src}.'


# ----------------------------------------------------------------- limpieza
def start_cleanup(inst, user, d):
    try:
        dias = int(d.get('days'))
        assert 0 <= dias <= 3650
    except (TypeError, ValueError, AssertionError):
        raise OpError('Indica la antigüedad mínima en días (0 a 3650).')
    op = Operation.objects.create(instance=inst, user=user, kind='cleanup', database='(todas)', status='running',
                                  options={'days': dias, 'delete_files': bool(d.get('delete_files', True))})
    _spawn(_do_cleanup, op.id)
    return op


def _do_cleanup(cur, op):
    dias, borrar = op.options['days'], op.options['delete_files']
    corte = timezone.now() - timedelta(days=dias)
    cands = list(op.instance.operations.filter(kind='backup', status='ok', cleaned=False,
                                               finished_at__lt=corte).exclude(path=''))
    if not cands:
        return f'No hay respaldos registrados con más de {dias} día(s) de antigüedad.'
    errores, lineas = [], []
    if borrar:
        cur.execute('SELECT CONVERT(varchar(19), DATEADD(DAY, ?, GETDATE()), 126)', -dias)
        corte_srv = cur.fetchone()[0]
        grupos = {(c.path.rpartition(BS)[0], c.path.rsplit('.', 1)[-1].lower()) for c in cands}
        for carpeta, ext in sorted(grupos):
            try:
                _run(cur, f"EXEC master.dbo.xp_delete_file 0, N'{_s(carpeta)}', N'{_s(ext)}', N'{corte_srv}', 0")
            except pyodbc.Error as e:
                errores.append(f'{carpeta} (*.{ext}): {_clean(e)}')
    hechos = 0
    for c in cands:
        eliminado = True
        if borrar:
            try:
                cur.execute(f"EXEC master.dbo.xp_fileexist N'{_s(c.path)}'")
                fila = cur.fetchone()
                eliminado = not (fila and fila[0] == 1)
            except pyodbc.Error as e:
                eliminado = False
                errores.append(f'No se pudo verificar {c.path}: {_clean(e)}')
        if eliminado:
            c.cleaned = True
            c.save(update_fields=['cleaned'])
            hechos += 1
            lineas.append(('Eliminado: ' if borrar else 'Quitado del historial: ') + c.path)
        elif not any(c.path in e for e in errores):
            errores.append(f'No se pudo eliminar: {c.path}')
    texto = f'Respaldos limpiados: {hechos} de {len(cands)}.'
    if lineas:
        texto += '\n' + '\n'.join(lineas[:15]) + (f'\n… y {len(lineas) - 15} más' if len(lineas) > 15 else '')
    if errores:
        texto += '\nErrores:\n' + '\n'.join(errores[:10])
    if errores and not hechos:
        raise OpError(texto)
    return texto

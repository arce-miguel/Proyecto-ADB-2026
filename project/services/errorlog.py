"""Lee el log de errores de SQL Server (xp_readerrorlog) y guarda los errores con su gravedad."""
import hashlib
import re
from datetime import timedelta

import pyodbc
from django.utils import timezone

from ..models import ErrorEvent
from . import alerts
from .sqlserver import ConnError, conn_string, friendly
from .storage_ops import _clean

SQL_LOG = ("DECLARE @s datetime = DATEADD(DAY, -7, GETDATE()); "
           "EXEC master.dbo.xp_readerrorlog 0, 1, NULL, NULL, @s, NULL, N'asc'")
ERR_RE = re.compile(r'^Error:\s*(\d+),\s*Severity:\s*(\d+),\s*State:\s*(\d+)')


def parse(rows):
    """rows: filas (LogDate, ProcessInfo, Text) en orden ascendente.
    Una entrada de error es la línea 'Error: N, Severity: S, State: X.' seguida de su mensaje."""
    out = []
    for i, r in enumerate(rows):
        m = ERR_RE.match(r.Text or '')
        if not m:
            continue
        msg = ''
        if i + 1 < len(rows) and not ERR_RE.match(rows[i + 1].Text or ''):
            msg = (rows[i + 1].Text or '').strip()
        out.append({'at': r.LogDate, 'src': (r.ProcessInfo or '').strip(), 'no': int(m.group(1)),
                    'sev': int(m.group(2)), 'state': int(m.group(3)), 'msg': msg})
    return out


def sync(inst):
    """Lee el log y guarda los errores nuevos. Devuelve cuántos eran nuevos."""
    try:
        cn = pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                        inst.encrypt, inst.trust_cert), timeout=8)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e
    try:
        cn.timeout = 60
        cur = cn.cursor()
        try:
            cur.execute(SQL_LOG)
            rows = cur.fetchall()
        except pyodbc.Error as e:
            raise ConnError('No se pudo leer el log de errores. El usuario necesita el permiso VIEW ANY ERROR LOG: '
                            + _clean(e)) from e
    finally:
        cn.close()

    eventos = parse(rows)
    nuevos = 0
    if eventos:
        con_clave = []
        for e in eventos:
            at = timezone.make_aware(e['at'])
            k = hashlib.md5(f"{at.isoformat()}|{e['no']}|{e['src']}|{e['msg']}".encode()).hexdigest()
            con_clave.append((k, at, e))
        existentes = set(inst.errors.filter(logged_at__gte=min(c[1] for c in con_clave) - timedelta(minutes=1))
                         .values_list('key', flat=True))
        nuevos_obj = [ErrorEvent(instance=inst, key=k, logged_at=at, source=e['src'], error_no=e['no'],
                                 severity=e['sev'], state=e['state'], message=e['msg'])
                      for k, at, e in con_clave if k not in existentes]
        ErrorEvent.objects.bulk_create(nuevos_obj, ignore_conflicts=True)
        nuevos = len(nuevos_obj)

    ahora = timezone.now()
    inst.last_error_sync = ahora
    inst.save(update_fields=['last_error_sync'])
    severos = inst.errors.filter(severity__gte=17, logged_at__gte=ahora - timedelta(hours=24)).count()
    if severos:
        alerts.set_alert(inst, 'errors', 'crit', f'{severos} error(es) severo(s) (gravedad 17 o más) en las últimas 24 horas.')
    else:
        alerts.clear_alert(inst, 'errors')
    return nuevos

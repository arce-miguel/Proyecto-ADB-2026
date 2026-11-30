"""Convierte una Instance al formato JSON que consume el front (dashboard.js)."""
from datetime import timedelta

from django.utils import timezone

from .services.sqlserver import MARKETING

MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']


def fmt(dt):
    if not dt:
        return '—'
    dt = timezone.localtime(dt)
    return f'{dt.day} {MESES[dt.month - 1]} {dt.year}, {dt:%H:%M}'


def ago(dt):
    if not dt:
        return '—'
    s = max(0, int((timezone.now() - dt).total_seconds()))
    if s < 60:
        return f'Hace {s} segundos'
    m = s // 60
    if m < 60:
        return f'Hace {m} minuto' + ('s' if m != 1 else '')
    h = m // 60
    if h < 24:
        return f'Hace {h} hora' + ('s' if h != 1 else '')
    d = h // 24
    return f'Hace {d} día' + ('s' if d != 1 else '')


def uptime(dt):
    if not dt:
        return '—'
    s = max(0, int((timezone.now() - dt).total_seconds()))
    d, h = s // 86400, (s % 86400) // 3600
    return f'{d} día{"s" if d != 1 else ""} y {h} hora{"s" if h != 1 else ""}'


def monthly(inst):
    """Último valor de cada mes (máximo 12 meses) para la proyección lineal."""
    por_mes = {}
    for p in inst.snapshots.all():
        t = timezone.localtime(p.taken_at)
        por_mes[(t.year, t.month)] = p.used_gb
    return [round(por_mes[k], 1) for k in sorted(por_mes)][-12:]


def _ops(i):
    out = []
    for o in i.operations.select_related('user').exclude(kind__in=['backup', 'restore', 'cleanup'])[:8]:
        out.append({'when': fmt(o.started_at), 'k': o.LABELS.get(o.kind, o.kind), 'db': o.database,
                    'st': o.status, 'by': o.user.username if o.user else '—', 'd': o.detail[:300]})
    return out


def _errores24(i):
    desde = timezone.now() - timedelta(hours=24)
    return [f'{e.error_no}: {e.message[:100]}' for e in i.errors.filter(severity__gte=17, logged_at__gte=desde)[:10]]


def _space(s):
    dbs = [d for d in s.get('databases', []) if not d.get('snap')]
    dbs.sort(key=lambda d: d.get('dgb', 0) + d.get('lgb', 0), reverse=True)
    return {'data': s.get('data_gb', 0), 'log': s.get('log_gb', 0),
            'dbs': [{'n': d['n'], 'd': d.get('dgb', 0), 'l': d.get('lgb', 0)} for d in dbs[:8]]}


def instance_to_ui(i, full=True):
    from .services.alerts import thresholds      # import local: alerts también importa ui
    s = i.snapshot or {}
    lat = s.get('lat', {})
    excluidas = set(i.dbsettings.filter(excluded=True).values_list('name', flat=True))
    dbl = [dict(d, ex=d['n'] in excluidas) for d in s.get('databases', [])]
    major, ver = s.get('major', ''), s.get('product_version', '')
    j = {
        'id': str(i.id),
        'name': i.alias,
        'alias': i.alias,
        'inst': s.get('server_name', '—'),
        'os': s.get('os', '—'),
        'engine': 'SQL Server',
        'version': f"{MARKETING.get(major, major)} ({ver})" if ver else '—',
        'ed': s.get('edition', '—'),
        'plat': dict(i.PLATFORMS).get(i.platform, i.platform),
        'dbs': len(s.get('databases', [])),
        'chk': fmt(i.last_check),
        'proc': f"{s.get('cpu_count', '—')} núcleos lógicos",
        'mem': f"{s.get('memory_gb', '—')} GB",
        'storage': f"{s.get('disk_total_gb', '—')} GB",
        'start': fmt(i.started_at),
        'hb': ago(i.last_check) if i.reachable else 'Sin respuesta',
        'up': uptime(i.started_at),
        'mon': i.monitoring,
        'tags': i.tags,
        'alerts': [a.message for a in i.alerts.filter(resolved=False)],
        'errors': _errores24(i),
        'space': _space(s),
        'res': {'cpu': s.get('cpu_sys', 0), 'ram': s.get('mem_sys', 0), 'disk': s.get('disk_pct', 0)},
        'pg': {'cpu': s.get('cpu_sql', 0), 'ram': s.get('mem_sql', 0), 'disk': s.get('sql_disk_pct', 0)},
        'dbl': dbl,
        'ops': _ops(i),
        'lastbk': s.get('last_backup') or 'Sin datos',
        'bkn': s.get('backup_count') if s.get('backup_count') is not None else '—',
        'cap': {'cores': s.get('cpu_count', 0), 'mem': s.get('memory_gb', 0), 'disk': s.get('disk_total_gb', 0),
                'disk_used': s.get('disk_used_gb', 0), 'vols': s.get('vols', []),
                'lat': [lat.get('cpu', 0), lat.get('mem', 0), lat.get('disk', 0)]},
        'hs': monthly(i),
        'cfg': thresholds(i),
    }
    if full:
        j['conn'] = {'host': i.host, 'port': i.port, 'platform': i.platform, 'username': i.username,
                     'encrypt': i.encrypt, 'trust': i.trust_cert, 'os_user': i.os_user}
    return j

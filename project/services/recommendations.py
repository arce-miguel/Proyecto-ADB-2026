"""Recomendaciones: reglas propias sobre los datos que ya lee el sistema."""
from datetime import datetime, timedelta

from django.utils import timezone

from ..models import Metric

ORDEN = {'alta': 0, 'media': 1, 'baja': 2}


def _dias(texto):
    """Días desde una fecha 'AAAA-MM-DD HH:MM' (None si no hay fecha)."""
    if not texto:
        return None
    return (datetime.now() - datetime.strptime(texto, '%Y-%m-%d %H:%M')).total_seconds() / 86400


def build(inst):
    s = inst.snapshot or {}
    t = inst.config or {}
    recs = []

    def add(prio, area, titulo, detalle, accion, ir=None):
        recs.append({'prio': prio, 'area': area, 'title': titulo, 'detail': detalle, 'action': accion, 'go': ir})

    if not inst.reachable:
        add('alta', 'Disponibilidad', 'El servidor no responde',
            'La última lectura falló, así que los datos mostrados pueden estar desactualizados.',
            'Revisa que el servicio esté activo y que la dirección y el puerto sean correctos. Si cambió la IP, edítala en Configuración.', 'config')
    if not inst.monitoring:
        add('baja', 'Monitoreo', 'El monitoreo está en pausa',
            'Con el monitoreo en pausa el recolector no registra lecturas ni genera alertas.',
            'Actívalo desde el Overview cuando termines el mantenimiento.', 'server')

    excluidas = set(inst.dbsettings.filter(excluded=True).values_list('name', flat=True))
    dias_resp = t.get('backup_days', 7)
    for d in s.get('databases', []):
        if d.get('sys') or d.get('snap') or d['n'] in excluidas:
            continue
        n = d['n']
        if not d['on']:
            add('media', 'Disponibilidad', f'La base «{n}» está fuera de línea',
                'Una base fuera de línea no atiende consultas.', 'Verifica si es intencional; si no, ponla en línea.', 'dbs')
            continue
        bf, bl = d.get('bf'), d.get('bl')
        df = _dias(bf)
        if bf is None:
            add('alta', 'Respaldos', f'La base «{n}» nunca ha tenido un respaldo completo',
                'Sin respaldos no hay forma de recuperarla ante una falla.',
                'Haz un respaldo completo en Respaldo y recuperación.', 'backup')
        elif df > dias_resp:
            add('media', 'Respaldos', f'La base «{n}» no tiene respaldo completo hace {int(df)} días',
                f'El límite configurado es de {dias_resp} días.', 'Programa o ejecuta un respaldo completo.', 'backup')
        dl = _dias(bl)
        if d['m'] == 'Completo' and (dl is None or dl > 1):
            add('media', 'Respaldos', f'La base «{n}» usa el modelo Completo sin respaldos de log recientes',
                'En el modelo Completo el log no se libera hasta respaldarlo, y puede llenar el disco.',
                'Respalda el log con frecuencia, o cambia el modelo a Simple si no necesitas recuperar a un punto en el tiempo.', 'backup')
        if d.get('lgb', 0) >= 0.5 and d.get('lgb', 0) > 2 * max(d.get('dgb', 0), 0.001):
            add('media', 'Almacenamiento', f'El log de «{n}» es mucho mayor que sus datos',
                f"Log: {d['lgb']} GB, datos: {d['dgb']} GB. Suele indicar un log que no se está liberando.",
                'Revisa el modelo de recuperación y los respaldos de log.', 'dbs')

    crit, warn = t.get('disk_crit', 85), t.get('disk_warn', 70)
    for v in s.get('vols', []):
        if v['pct'] >= crit:
            add('alta', 'Almacenamiento', f"El volumen {v['m']} está al {v['pct']} %",
                f"Quedan {v['free']} GB libres de {v['total']} GB.", 'Libera espacio o amplía el volumen; revisa Planeación de capacidad.', 'cap')
        elif v['pct'] >= warn:
            add('media', 'Almacenamiento', f"El volumen {v['m']} está al {v['pct']} %",
                f"Quedan {v['free']} GB libres de {v['total']} GB.", 'Planea la ampliación antes de llegar al umbral crítico.', 'cap')

    if s.get('mem_sql', 0) >= 80:
        add('media', 'Memoria', f"SQL Server usa el {s['mem_sql']} % de la memoria del servidor",
            'Si no se limita, puede dejar sin memoria al sistema operativo.',
            'Define «max server memory» dejando memoria libre para el sistema.', 'cap')
    elif s.get('mem_sys', 0) >= 90:
        add('media', 'Memoria', f"La memoria del servidor está al {s['mem_sys']} %",
            'Poca memoria libre aumenta las lecturas a disco.', 'Revisa qué consume memoria o amplíala.', 'cap')

    cpu = list(Metric.objects.filter(instance=inst, taken_at__gte=timezone.now() - timedelta(hours=1))
               .values_list('cpu_sys', flat=True))
    if len(cpu) >= 5 and sum(cpu) / len(cpu) >= 80:
        add('media', 'Procesador', f'El procesador promedia {round(sum(cpu) / len(cpu))} % en la última hora',
            'Una carga alta sostenida degrada el tiempo de respuesta.', 'Revisa las consultas con más CPU en Desempeño.', 'perf')

    pesadas = inst.analyses.filter(pct__gte=50).count()
    if pesadas:
        add('media', 'Consultas', f'Hay {pesadas} hallazgo(s) con 50 % o más de mejora estimada',
            'Son consultas o índices con alto potencial de optimización.', 'Revisa las recomendaciones en Consultas optimizadas.', 'queries')
    graves = inst.errors.filter(severity__gte=17, logged_at__gte=timezone.now() - timedelta(hours=24)).count()
    if graves:
        add('alta', 'Errores', f'Hay {graves} error(es) severo(s) en las últimas 24 horas',
            'Los errores de gravedad 17 o más suelen indicar problemas de recursos o de integridad.',
            'Revisa el detalle en Errores severos.', 'errors')

    try:
        if int(s.get('major', 99)) <= 14:
            add('baja', 'Versión', f"SQL Server {s.get('product_version')} es una versión antigua",
                'Las versiones anteriores a SQL Server 2019 tienen soporte limitado.', 'Planea una actualización.', None)
    except ValueError:
        pass

    recs.sort(key=lambda r: ORDEN[r['prio']])
    return recs

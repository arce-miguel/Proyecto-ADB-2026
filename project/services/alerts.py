"""Reglas propias de alertas. Cada lectura del servidor las evalúa y abre o resuelve alertas."""
from datetime import datetime

from django.utils import timezone

from .. import ui
from ..models import Alert


DEFAULTS = {'disk_warn': 70, 'disk_crit': 85, 'cpu_crit': 90, 'mem_crit': 95, 'backup_days': 7}


def thresholds(inst):
    """Umbrales de la instancia: los guardados en Configuración, completados con los valores por defecto."""
    return {k: (inst.config or {}).get(k, v) for k, v in DEFAULTS.items()}


def set_alert(inst, key, level, message):
    a = inst.alerts.filter(key=key, resolved=False).first()
    if a:
        if a.level != level or a.message != message:
            a.level, a.message = level, message
            a.save(update_fields=['level', 'message'])
        return a
    return Alert.objects.create(instance=inst, key=key, level=level, message=message)


def clear_alert(inst, key):
    inst.alerts.filter(key=key, resolved=False).update(resolved=True, resolved_at=timezone.now())


def months_to_full(inst):
    """Meses para llenar el almacenamiento según la tendencia lineal mensual (None si no hay datos suficientes)."""
    vals = ui.monthly(inst)
    total = (inst.snapshot or {}).get('disk_total_gb') or 0
    n = len(vals)
    if n < 3 or not total:
        return None
    mx, my = (n - 1) / 2, sum(vals) / n
    sxx = sum((i - mx) ** 2 for i in range(n))
    sxy = sum((i - mx) * (v - my) for i, v in enumerate(vals))
    b = sxy / sxx
    return (total - vals[-1]) / b if b > 0 else None


def evaluate(inst, snap):
    t = thresholds(inst)
    # Volúmenes: advertencia y crítica según los umbrales de la instancia
    vistos = set()
    for v in snap.get('vols', []):
        key, p = f"disk:{v['m']}", v['pct']
        vistos.add(key)
        if p >= t['disk_crit']:
            set_alert(inst, key, 'crit', f"El volumen {v['m']} está al {p} % de uso ({v['free']} GB libres).")
        elif p >= t['disk_warn']:
            set_alert(inst, key, 'warn', f"El volumen {v['m']} está al {p} % de uso ({v['free']} GB libres).")
        else:
            clear_alert(inst, key)
    for a in inst.alerts.filter(resolved=False, key__startswith='disk:'):
        if a.key not in vistos:
            clear_alert(inst, a.key)

    cpu, mem = snap.get('cpu_sys', 0), snap.get('mem_sys', 0)
    if cpu >= t['cpu_crit']:
        set_alert(inst, 'cpu', 'crit', f'El procesador del servidor está al {cpu} %.')
    else:
        clear_alert(inst, 'cpu')
    if mem >= t['mem_crit']:
        set_alert(inst, 'mem', 'crit', f'La memoria del servidor está al {mem} %.')
    else:
        clear_alert(inst, 'mem')

    # Respaldos (solo si se pudo leer msdb)
    if snap.get('backup_count') is not None:
        lb, antiguo = snap.get('last_backup'), False
        if not lb:
            antiguo, texto = True, 'No hay respaldos registrados en el servidor.'
        else:
            dias = (datetime.now() - datetime.strptime(lb, '%Y-%m-%d %H:%M')).days
            antiguo, texto = dias > t['backup_days'], f'El último respaldo es de hace {dias} días.'
        if antiguo:
            set_alert(inst, 'backup', 'warn', texto)
        else:
            clear_alert(inst, 'backup')

    # Predicción: ¿cuándo se llena el almacenamiento?
    meses = months_to_full(inst)
    if meses is not None and meses < 12:
        set_alert(inst, 'proj', 'crit' if meses < 6 else 'warn',
                  f'Según la tendencia, el almacenamiento se llenaría en ~{max(0, round(meses))} meses.')
    else:
        clear_alert(inst, 'proj')

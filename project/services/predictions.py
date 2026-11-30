"""Advertencias y predicciones: proyección lineal simple de almacenamiento, errores y CPU."""
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from .. import ui


def pendiente(vals):
    """Pendiente de la recta de mínimos cuadrados (por posición)."""
    n = len(vals)
    if n < 2:
        return 0.0
    mx, my = (n - 1) / 2, sum(vals) / n
    sxx = sum((i - mx) ** 2 for i in range(n))
    return sum((i - mx) * (v - my) for i, v in enumerate(vals)) / sxx


def _tendencia(b, umbral):
    return 'sube' if b > umbral else 'baja' if b < -umbral else 'estable'


def build(inst):
    s = inst.snapshot or {}
    out = []

    # 1) Almacenamiento (meses para llenarlo)
    vals, total = ui.monthly(inst), s.get('disk_total_gb') or 0
    if len(vals) >= 3 and total:
        b = pendiente(vals)
        meses = (total - vals[-1]) / b if b > 0 else None
        nivel = 'ok' if meses is None or meses > 12 else 'warn' if meses >= 6 else 'bad'
        out.append({'name': 'Almacenamiento', 'now': f'{vals[-1]} GB de {total} GB', 'trend': _tendencia(b, 0.01),
                    'pred': f'Se llenaría en ~{round(meses)} meses' if meses is not None else 'Sin crecimiento previsible',
                    'level': nivel})
    else:
        out.append({'name': 'Almacenamiento', 'now': '—', 'trend': '—',
                    'pred': 'Necesita al menos 3 meses de histórico (usa seed_historico para una demostración).', 'level': 'ok'})

    # 2) Errores por día (últimos 14 días)
    hoy = timezone.localdate()
    por_dia = defaultdict(int)
    for e in inst.errors.filter(severity__gte=11, logged_at__gte=timezone.now() - timedelta(days=14)):
        por_dia[timezone.localtime(e.logged_at).date()] += 1
    serie = [por_dia.get(hoy - timedelta(days=k), 0) for k in range(13, -1, -1)]
    b = pendiente(serie)
    pred = max(0, round(serie[-1] + b * 7, 1))
    nivel = 'ok' if pred <= serie[-1] or pred < 5 else 'warn' if pred < 20 else 'bad'
    out.append({'name': 'Errores por día', 'now': f'{serie[-1]} hoy ({sum(serie)} en 14 días)', 'trend': _tendencia(b, 0.05),
                'pred': f'~{pred} por día dentro de 7 días', 'level': nivel})

    # 3) CPU diaria (promedio de los últimos 7 días)
    medias = defaultdict(list)
    for t, c in inst.metrics.filter(taken_at__gte=timezone.now() - timedelta(days=7)).values_list('taken_at', 'cpu_sys'):
        medias[timezone.localtime(t).date()].append(c)
    dias = [sum(v) / len(v) for _, v in sorted(medias.items())]
    if len(dias) >= 3:
        b = pendiente(dias)
        pred = min(100, max(0, round(dias[-1] + b * 7)))
        nivel = 'bad' if pred >= 90 else 'warn' if pred >= 75 else 'ok'
        out.append({'name': 'CPU del servidor', 'now': f'{round(dias[-1])} % (promedio de hoy)', 'trend': _tendencia(b, 0.5),
                    'pred': f'~{pred} % dentro de 7 días', 'level': nivel})
    else:
        out.append({'name': 'CPU del servidor', 'now': '—', 'trend': '—',
                    'pred': 'Necesita lecturas de al menos 3 días (deja corriendo collect_all).', 'level': 'ok'})
    return out

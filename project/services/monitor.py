"""Guarda las lecturas del servidor: instancia, métricas e histórico de almacenamiento."""
import logging
from datetime import timedelta

from django.utils import timezone

from ..models import Metric, StorageSnapshot
from . import alerts, sqlserver

log = logging.getLogger(__name__)


def save_reading(inst, snap):
    hist = snap.pop('cpu_hist', [])
    now = timezone.now()
    for aviso in snap.get('warnings', []):
        log.warning('Lectura parcial de %s: %s', inst.alias, aviso)
    inst.apply_snapshot(snap)
    inst.save()

    # Primera vez: recupera el CPU de las últimas horas para que la gráfica no empiece vacía
    if hist and not inst.metrics.exists():
        Metric.objects.bulk_create([
            Metric(instance=inst, taken_at=now - timedelta(seconds=h['age_s']), cpu_sys=h['sys'], cpu_sql=h['sql'])
            for h in hist
        ])
    Metric.objects.create(instance=inst, taken_at=now, cpu_sys=snap.get('cpu_sys', 0), cpu_sql=snap.get('cpu_sql', 0),
                          mem_sys=snap.get('mem_sys'), mem_sql=snap.get('mem_sql'))

    # Histórico de almacenamiento: una lectura cada 10 minutos como máximo
    last = inst.snapshots.order_by('-taken_at').first()
    if not last or now - last.taken_at >= timedelta(minutes=10):
        StorageSnapshot.objects.create(instance=inst, used_gb=snap.get('sql_gb', 0), total_gb=snap.get('disk_total_gb', 0))
    inst.metrics.filter(taken_at__lt=now - timedelta(days=30)).delete()
    alerts.clear_alert(inst, 'down')
    alerts.evaluate(inst, snap)


def poll(inst):
    snap = sqlserver.collect(inst.host, inst.port, inst.username, inst.get_password(), inst.encrypt, inst.trust_cert)
    save_reading(inst, snap)
    return snap


def mark_down(inst, motivo=''):
    inst.reachable = False
    inst.save(update_fields=['reachable'])
    alerts.set_alert(inst, 'down', 'crit', 'El servidor no responde.' + (f' {motivo}' if motivo else ''))

from datetime import timedelta
import random

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from project.models import Instance, StorageSnapshot


class Command(BaseCommand):
    help = ('Genera 12 meses de histórico de almacenamiento DE DEMOSTRACIÓN para una instancia, '
            'a partir de su uso actual. Úsalo solo para probar la proyección de crecimiento.')

    def add_arguments(self, parser):
        parser.add_argument('instance_id', type=int)
        parser.add_argument('--crecimiento', type=float, default=3.0, help='Crecimiento mensual aproximado en %% (por defecto 3)')

    def handle(self, *args, **o):
        try:
            inst = Instance.objects.get(pk=o['instance_id'])
        except Instance.DoesNotExist:
            raise CommandError('No existe esa instancia')
        s = inst.snapshot or {}
        used, total = s.get('sql_gb'), s.get('disk_total_gb')
        if not used or not total:
            raise CommandError('La instancia aún no tiene lecturas de disco. Actualiza sus datos primero.')
        inst.snapshots.filter(demo=True).delete()
        rate = o['crecimiento'] / 100
        random.seed(inst.id)
        for k in range(11, 0, -1):
            v = used / (1 + rate) ** k * random.uniform(0.985, 1.015)
            StorageSnapshot.objects.create(instance=inst, used_gb=round(v, 2), total_gb=total, demo=True,
                                           taken_at=timezone.now() - timedelta(days=30 * k))
        self.stdout.write(self.style.SUCCESS(f'Histórico de demostración creado para «{inst.alias}».'))

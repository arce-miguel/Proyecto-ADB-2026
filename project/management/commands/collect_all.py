import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from project.models import Instance
from project.services import errorlog, monitor, sqlserver


class Command(BaseCommand):
    help = 'Consulta todas las instancias con monitoreo activo y guarda las métricas (heartbeat real).'

    def add_arguments(self, parser):
        parser.add_argument('--cada', type=int, default=0, help='Repetir cada N segundos (0 = una sola vez)')

    def handle(self, *args, **o):
        while True:
            for inst in Instance.objects.filter(monitoring=True):
                hora = timezone.localtime().strftime('%H:%M:%S')
                try:
                    monitor.poll(inst)
                    try:
                        nuevos = errorlog.sync(inst)
                    except sqlserver.ConnError as e:
                        nuevos = f'log no leído ({e})'
                    self.stdout.write(f'[{hora}] {inst.alias}: OK, errores nuevos: {nuevos}')
                except sqlserver.ConnError as e:
                    monitor.mark_down(inst, str(e))
                    self.stdout.write(self.style.ERROR(f'[{hora}] {inst.alias}: sin respuesta ({e})'))
            if not o['cada']:
                break
            time.sleep(o['cada'])

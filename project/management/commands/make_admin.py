from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from project.security import profile_of


class Command(BaseCommand):
    help = 'Asigna el rol de administrador a un usuario y lo habilita. Úsalo si ningún usuario quedó como administrador.'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **o):
        User = get_user_model()
        try:
            u = User.objects.get(username__iexact=o['username'])
        except User.DoesNotExist:
            raise CommandError('No existe ese usuario')
        p = profile_of(u)
        p.role, p.expires_at = 'admin', None
        p.save()
        u.is_active = True
        u.save(update_fields=['is_active'])
        self.stdout.write(self.style.SUCCESS(f'«{u.username}» ahora es administrador.'))

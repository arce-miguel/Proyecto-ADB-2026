from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from . import crypto


class Instance(models.Model):
    PLATFORMS = [('onpremise', 'On-premise'), ('cloud', 'Nube'), ('container', 'Contenedor')]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='instances')
    alias = models.CharField(max_length=80)
    host = models.CharField(max_length=255)
    port = models.PositiveIntegerField(default=1433)
    platform = models.CharField(max_length=12, choices=PLATFORMS, default='onpremise')
    access_mode = models.CharField(max_length=10, default='direct')
    auth_type = models.CharField(max_length=10, default='sql')
    username = models.CharField(max_length=128)
    password_enc = models.TextField()
    encrypt = models.BooleanField(default=True)
    trust_cert = models.BooleanField(default=True)
    os_user = models.CharField(max_length=128, blank=True)
    os_password_enc = models.TextField(blank=True)

    monitoring = models.BooleanField(default=True)
    reachable = models.BooleanField(default=True)
    tags = models.JSONField(default=list, blank=True)
    snapshot = models.JSONField(default=dict, blank=True)   # última lectura real del servidor
    last_check = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    last_error_sync = models.DateTimeField(null=True, blank=True)
    config = models.JSONField(default=dict, blank=True)         # umbrales de alertas propios de la instancia
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('owner', 'alias')
        ordering = ['alias']

    def __str__(self):
        return self.alias

    def set_password(self, raw):
        self.password_enc = crypto.encrypt(raw)

    def get_password(self):
        return crypto.decrypt(self.password_enc)

    def apply_snapshot(self, snap):
        self.snapshot = snap
        self.last_check = timezone.now()
        self.started_at = timezone.now() - timedelta(seconds=snap.get('uptime_s', 0))
        self.reachable = True


class StorageSnapshot(models.Model):
    """Histórico de uso de almacenamiento; alimenta la proyección de crecimiento."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='snapshots')
    taken_at = models.DateTimeField(default=timezone.now)
    used_gb = models.FloatField()
    total_gb = models.FloatField()
    demo = models.BooleanField(default=False)

    class Meta:
        ordering = ['taken_at']


class Metric(models.Model):
    """Una lectura del recolector: alimenta las gráficas de CPU en el tiempo."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='metrics')
    taken_at = models.DateTimeField(default=timezone.now, db_index=True)
    cpu_sys = models.PositiveSmallIntegerField(default=0)
    cpu_sql = models.PositiveSmallIntegerField(default=0)
    mem_sys = models.PositiveSmallIntegerField(null=True, blank=True)
    mem_sql = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['taken_at']


class DbSetting(models.Model):
    """Ajustes por base de datos (por ahora: excluida del monitoreo)."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='dbsettings')
    name = models.CharField(max_length=128)
    excluded = models.BooleanField(default=False)

    class Meta:
        unique_together = ('instance', 'name')


class Operation(models.Model):
    """Bitácora de operaciones de administración (almacenamiento y, después, respaldos)."""
    LABELS = {
        'copy': 'Copiar base', 'snapshot': 'Snapshot', 'move': 'Mover archivos',
        'drop_snapshot': 'Eliminar snapshot', 'exclude': 'Excluir del monitoreo',
        'include': 'Incluir en el monitoreo', 'backup': 'Respaldo', 'restore': 'Restauración',
        'cleanup': 'Limpieza',
    }
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='operations')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=20)
    database = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=10, default='running')   # running | ok | error
    detail = models.TextField(blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    # Respaldo y recuperación
    path = models.CharField(max_length=500, blank=True)        # ubicación del archivo generado
    bkind = models.CharField(max_length=10, blank=True)        # full | diff | log
    size_mb = models.FloatField(null=True, blank=True)
    options = models.JSONField(default=dict, blank=True)
    cleaned = models.BooleanField(default=False)               # el archivo ya fue eliminado

    class Meta:
        ordering = ['-started_at']


class QueryAnalysis(models.Model):
    """Resultado del análisis de consultas (reglas heurísticas propias)."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='analyses')
    key = models.CharField(max_length=64)
    kind = models.CharField(max_length=40)
    db = models.CharField(max_length=128)
    obj = models.CharField(max_length=300)
    pct = models.PositiveSmallIntegerField(default=0)
    recommendation = models.TextField(blank=True)
    analyzed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('instance', 'key')
        ordering = ['-pct', 'obj']


class Alert(models.Model):
    """Alerta generada por las reglas propias del sistema. Una abierta por (instancia, clave)."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='alerts')
    key = models.CharField(max_length=60)
    level = models.CharField(max_length=5, default='warn')      # warn | crit
    message = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']


class ErrorEvent(models.Model):
    """Error leído del log de errores de SQL Server."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='errors')
    key = models.CharField(max_length=40)
    logged_at = models.DateTimeField(db_index=True)
    source = models.CharField(max_length=60, blank=True)
    error_no = models.IntegerField()
    severity = models.PositiveSmallIntegerField()
    state = models.PositiveSmallIntegerField(default=0)
    message = models.TextField(blank=True)

    class Meta:
        unique_together = ('instance', 'key')
        ordering = ['-logged_at']


class TraceEvent(models.Model):
    """Evento capturado con Extended Events y correlacionado con objetos de la base."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='traces')
    key = models.CharField(max_length=40)
    at = models.DateTimeField(db_index=True)
    kind = models.CharField(max_length=30)
    db = models.CharField(max_length=128, blank=True)
    objects_involved = models.CharField(max_length=500, blank=True)    # separados por coma
    user = models.CharField(max_length=128, blank=True)
    app = models.CharField(max_length=128, blank=True)
    summary = models.TextField(blank=True)
    detail = models.TextField(blank=True)

    class Meta:
        unique_together = ('instance', 'key')
        ordering = ['-at']


class UserProfile(models.Model):
    """Rol y vigencia de la cuenta (la contraseña y el estado habilitado viven en el User de Django)."""
    ROLES = [('admin', 'Administrador'), ('user', 'Usuario')]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='userprofile')
    role = models.CharField(max_length=5, choices=ROLES, default='user')
    expires_at = models.DateField(null=True, blank=True)
    must_change = models.BooleanField(default=False)     # contraseña temporal: debe cambiarla al entrar

    def expired(self):
        return bool(self.expires_at and self.expires_at < timezone.localdate())


class InstanceAccess(models.Model):
    """Qué instancias puede ver un usuario (además de las que él mismo enroló)."""
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE, related_name='access')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='instance_access')

    class Meta:
        unique_together = ('instance', 'user')


class ActivityLog(models.Model):
    """Bitácora de actividad: inicios de sesión, cambios de configuración y operaciones críticas."""
    KINDS = {'sesion': 'Sesión', 'config': 'Configuración', 'critica': 'Operación crítica', 'usuarios': 'Usuarios'}
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    username = models.CharField(max_length=150, blank=True)
    kind = models.CharField(max_length=10)
    action = models.TextField()
    instance = models.ForeignKey(Instance, null=True, blank=True, on_delete=models.SET_NULL)
    instance_name = models.CharField(max_length=80, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']


# ---- señales de Django: registran los inicios y cierres de sesión
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed  # noqa: E402
from django.dispatch import receiver  # noqa: E402


def _ip(request):
    return request.META.get('REMOTE_ADDR') if request is not None else None


@receiver(user_logged_in)
def _al_iniciar_sesion(sender, request, user, **kwargs):
    ActivityLog.objects.create(user=user, username=user.get_username(), kind='sesion',
                               action='Inicio de sesión', ip=_ip(request))


@receiver(user_logged_out)
def _al_cerrar_sesion(sender, request, user, **kwargs):
    if user is not None:
        ActivityLog.objects.create(user=user, username=user.get_username(), kind='sesion',
                                   action='Cierre de sesión', ip=_ip(request))


@receiver(user_login_failed)
def _al_fallar_sesion(sender, credentials, request=None, **kwargs):
    ActivityLog.objects.create(username=str(credentials.get('username', ''))[:150], kind='sesion',
                               action='Intento de inicio de sesión fallido', ip=_ip(request))

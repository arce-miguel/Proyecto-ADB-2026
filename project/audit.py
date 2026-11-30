"""Registro en la bitácora de actividad."""
from .models import ActivityLog


def log(request, kind, action, inst=None, user=None):
    u = user
    if u is None and request is not None and request.user.is_authenticated:
        u = request.user
    ActivityLog.objects.create(
        user=u, username=u.get_username() if u else '', kind=kind, action=str(action)[:2000],
        instance=inst, instance_name=inst.alias if inst else '',
        ip=request.META.get('REMOTE_ADDR') if request is not None else None)

"""Roles, vigencia de cuentas y decoradores de acceso."""
from functools import wraps

from django.contrib.auth import logout as auth_logout
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.utils import timezone  # noqa: F401

from .models import UserProfile


def profile_of(user):
    """Perfil del usuario. Si no existe se crea: el primero en entrar cuando no hay administradores queda como administrador."""
    try:
        return user.userprofile
    except UserProfile.DoesNotExist:
        hay_admin = UserProfile.objects.filter(role='admin').exists()
        rol = 'admin' if (user.is_superuser or not hay_admin) else 'user'
        return UserProfile.objects.create(user=user, role=rol)


def is_admin(user):
    return bool(user.is_authenticated and (user.is_superuser or profile_of(user).role == 'admin'))


def _es_api(request):
    return request.path.startswith('/api/')


def secure(view):
    """Exige sesión iniciada y cuenta vigente (no expirada)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        u = request.user
        if not u.is_authenticated:
            if _es_api(request):
                return JsonResponse({'error': 'Tu sesión terminó. Vuelve a iniciar sesión.'}, status=401)
            return redirect_to_login(request.get_full_path())
        if profile_of(u).expired():
            auth_logout(request)
            if _es_api(request):
                return JsonResponse({'error': 'Tu cuenta expiró.'}, status=401)
            return redirect_to_login('/')
        return view(request, *args, **kwargs)
    return wrapper


def admin_required(view):
    """Solo administradores."""
    @wraps(view)
    def inner(request, *args, **kwargs):
        if not is_admin(request.user):
            return JsonResponse({'error': 'Esta acción requiere permisos de administrador.'}, status=403)
        return view(request, *args, **kwargs)
    return secure(inner)

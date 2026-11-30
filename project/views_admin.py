"""Administración de usuarios de la plataforma, acceso por instancia y bitácora (Unidad 6)."""
import secrets
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model, update_session_auth_hash
from django.db import IntegrityError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import audit
from .models import ActivityLog, Instance, InstanceAccess
from .security import admin_required, profile_of, secure
from .ui import fmt
from .views import EMAIL_RE, _json, _password_errors

User = get_user_model()


def _temp_password():
    return 'Tmp' + secrets.token_urlsafe(8) + '7'


def _user_json(u, acceso):
    p = profile_of(u)
    return {
        'id': u.id, 'username': u.username, 'full_name': f'{u.first_name} {u.last_name}'.strip(), 'email': u.email,
        'role': p.role, 'active': u.is_active,
        'expires': p.expires_at.isoformat() if p.expires_at else '', 'expired': p.expired(),
        'last_login': fmt(u.last_login) if u.last_login else 'Nunca', 'instances': sorted(acceso.get(u.id, [])),
        'is_me': False,
    }


def _payload(request):
    acceso = {}
    for ia in InstanceAccess.objects.all():
        acceso.setdefault(ia.user_id, []).append(ia.instance_id)
    users = []
    for u in User.objects.order_by('username'):
        j = _user_json(u, acceso)
        j['is_me'] = u.id == request.user.id
        users.append(j)
    hoy = timezone.localdate()
    pronto = hoy + timedelta(days=14)
    resumen = {
        'total': len(users),
        'activos': sum(1 for x in users if x['active'] and not x['expired']),
        'deshabilitados': sum(1 for x in users if not x['active']),
        'expirados': sum(1 for x in users if x['expired']),
        'por_expirar': sum(1 for x in users if x['expires'] and hoy <= datetime.strptime(x['expires'], '%Y-%m-%d').date() <= pronto),
        'roles': {'admin': sum(1 for x in users if x['role'] == 'admin'), 'user': sum(1 for x in users if x['role'] == 'user')},
    }
    instancias = [{'id': i.id, 'alias': i.alias, 'owner': i.owner.username}
                  for i in Instance.objects.select_related('owner').order_by('alias')]
    return {'usuarios': users, 'resumen': resumen, 'instancias': instancias}


@admin_required
@require_GET
def api_users(request):
    return JsonResponse(_payload(request))


def _otro_admin_activo(excluyendo):
    return User.objects.filter(is_active=True).exclude(pk=excluyendo.pk).filter(
        Q(is_superuser=True) | Q(userprofile__role='admin')).exists()


@admin_required
@require_POST
def api_user_save(request):
    d = _json(request)
    uid = d.get('id')
    username, email = str(d.get('username', '')).strip(), str(d.get('email', '')).strip()
    full = str(d.get('full_name', '')).strip()
    role = d.get('role')
    active = bool(d.get('active', True))
    password = str(d.get('password', ''))
    errs = []
    if not full:
        errs.append('Nombre requerido')
    if not username:
        errs.append('Usuario requerido')
    if not email:
        errs.append('Correo requerido')
    elif not EMAIL_RE.match(email):
        errs.append('Correo no válido')
    if role not in ('admin', 'user'):
        errs.append('Rol no válido')
    expira = None
    if d.get('expires'):
        try:
            expira = datetime.strptime(str(d['expires']), '%Y-%m-%d').date()
        except ValueError:
            errs.append('Fecha de expiración no válida')
    editando = bool(uid)
    objetivo = get_object_or_404(User, pk=uid) if editando else None
    if username and User.objects.filter(username__iexact=username).exclude(pk=uid or 0).exists():
        errs.append('Ese usuario ya existe')
    if email and User.objects.filter(email__iexact=email).exclude(pk=uid or 0).exists():
        errs.append('Ese correo ya está registrado')
    if password and not editando:
        errs += [e for e in _password_errors(password, password)]
    if editando and objetivo.pk == request.user.pk and (not active or role != 'admin'):
        errs.append('No puedes deshabilitar tu cuenta ni quitarte el rol de administrador.')
    if (editando and (not active or role != 'admin') and profile_of(objetivo).role == 'admin'
            and objetivo.is_active and not _otro_admin_activo(objetivo)):
        errs.append('Debe quedar al menos un administrador activo.')
    if errs:
        return JsonResponse({'error': ' · '.join(errs)}, status=400)

    nombre, _, apellido = full.partition(' ')
    temporal = None
    if editando:
        u = objetivo
        u.username, u.email, u.first_name, u.last_name, u.is_active = username, email, nombre, apellido, active
        u.save()
    else:
        temporal = password or _temp_password()
        u = User.objects.create_user(username=username, email=email, password=temporal,
                                     first_name=nombre, last_name=apellido, is_active=active)
    p = profile_of(u)
    p.role, p.expires_at = role, expira
    if not editando:
        p.must_change = True
    p.save()

    ids = {int(i) for i in d.get('instances', []) if str(i).isdigit()}
    validos = set(Instance.objects.filter(pk__in=ids).values_list('pk', flat=True))
    u.instance_access.exclude(instance_id__in=validos).delete()
    for iid in validos:
        InstanceAccess.objects.get_or_create(instance_id=iid, user=u)

    accion = 'Edición' if editando else 'Alta'
    audit.log(request, 'usuarios', f'{accion} de usuario «{u.username}»: rol {p.role}, '
              f'{"habilitado" if u.is_active else "deshabilitado"}, expira {p.expires_at or "nunca"}, '
              f'{len(validos)} instancia(s) asignada(s).')
    return JsonResponse({'ok': True, 'password': temporal})


@admin_required
@require_POST
def api_user_toggle(request, pk):
    u = get_object_or_404(User, pk=pk)
    activo = bool(_json(request).get('active'))
    if not activo:
        if u.pk == request.user.pk:
            return JsonResponse({'error': 'No puedes deshabilitar tu propia cuenta.'}, status=400)
        if profile_of(u).role == 'admin' and u.is_active and not _otro_admin_activo(u):
            return JsonResponse({'error': 'Debe quedar al menos un administrador activo.'}, status=400)
    u.is_active = activo
    u.save(update_fields=['is_active'])
    audit.log(request, 'usuarios', f'Usuario «{u.username}» {"habilitado" if activo else "deshabilitado"}.')
    return JsonResponse({'ok': True})


@admin_required
@require_POST
def api_user_reset(request, pk):
    u = get_object_or_404(User, pk=pk)
    temporal = _temp_password()
    u.set_password(temporal)
    u.save(update_fields=['password'])
    p = profile_of(u)
    p.must_change = True
    p.save(update_fields=['must_change'])
    audit.log(request, 'usuarios', f'Restablecimiento de contraseña de «{u.username}» (contraseña temporal).')
    return JsonResponse({'ok': True, 'password': temporal})


@admin_required
@require_POST
def api_user_delete(request, pk):
    u = get_object_or_404(User, pk=pk)
    if u.pk == request.user.pk:
        return JsonResponse({'error': 'No puedes eliminar tu propia cuenta.'}, status=400)
    if profile_of(u).role == 'admin' and u.is_active and not _otro_admin_activo(u):
        return JsonResponse({'error': 'Debe quedar al menos un administrador activo.'}, status=400)
    # Los servidores que enroló pasan a quien hace la baja, para no perderlos
    for inst in Instance.objects.filter(owner=u):
        inst.owner = request.user
        if Instance.objects.filter(owner=request.user, alias__iexact=inst.alias).exists():
            inst.alias = f'{inst.alias} ({u.username})'[:80]
        try:
            inst.save(update_fields=['owner', 'alias'])
        except IntegrityError:
            inst.alias = f'{inst.alias[:60]}-{inst.pk}'
            inst.save(update_fields=['owner', 'alias'])
    nombre = u.username
    u.delete()
    audit.log(request, 'usuarios', f'Baja del usuario «{nombre}». Sus servidores pasaron a «{request.user.username}».')
    return JsonResponse({'ok': True})


@admin_required
@require_GET
def api_audit(request):
    qs = ActivityLog.objects.all()
    kind, q = request.GET.get('kind', ''), request.GET.get('q', '').strip()
    if kind in ActivityLog.KINDS:
        qs = qs.filter(kind=kind)
    if q:
        qs = qs.filter(Q(action__icontains=q) | Q(username__icontains=q) | Q(instance_name__icontains=q))
    filas = [{'id': a.id, 'when': fmt(a.created_at), 'user': a.username or '—', 'kind': a.kind,
              'kl': ActivityLog.KINDS.get(a.kind, a.kind), 'action': a.action, 'inst': a.instance_name or '—',
              'ip': a.ip or '—'} for a in qs[:300]]
    return JsonResponse({'registros': filas})


@secure
@require_POST
def api_change_password(request):
    d = _json(request)
    if not request.user.check_password(str(d.get('current', ''))):
        return JsonResponse({'error': 'La contraseña actual no es correcta.'}, status=400)
    nueva = str(d.get('new', ''))
    errs = _password_errors(nueva, str(d.get('confirm', '')))
    if nueva and nueva == str(d.get('current', '')):
        errs.append('La nueva contraseña debe ser distinta de la actual.')
    if errs:
        return JsonResponse({'error': ' · '.join(errs)}, status=400)
    request.user.set_password(nueva)
    request.user.save(update_fields=['password'])
    update_session_auth_hash(request, request.user)
    p = profile_of(request.user)
    p.must_change = False
    p.save(update_fields=['must_change'])
    audit.log(request, 'sesion', 'Cambio de contraseña propio.')
    return JsonResponse({'ok': True})

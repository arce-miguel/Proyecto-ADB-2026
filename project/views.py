import json
import logging
import re

from datetime import datetime, timedelta

import pyodbc
from django.contrib import messages
from django.db.models import Q
from django.contrib.auth import authenticate, get_user_model, login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_GET, require_POST

from .models import Alert, DbSetting, Instance, Operation
from .services import analysis, backup_ops, errorlog, monitor, sqlserver, storage_ops, trace
from .ui import fmt, instance_to_ui
from . import audit
from .security import admin_required, is_admin, profile_of, secure

log = logging.getLogger(__name__)
User = get_user_model()
EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


# ----------------------------------------------------------------- autenticación
def _page(request, start='login', errors=None, values=None):
    return render(request, 'practica/login.html', {'start': start, 'errors': errors or {}, 'values': values or {}})


def _password_errors(p1, p2):
    errs = []
    if not p1:
        return ['Contraseña requerida']
    if len(p1) < 8 or not re.search(r'[A-ZÁÉÍÓÚÑ]', p1) or not re.search(r'\d', p1):
        errs.append('La contraseña no cumple los requisitos')
    if p1 != p2:
        errs.append('Las contraseñas no coinciden')
    if not errs:
        try:
            validate_password(p1)
        except ValidationError as e:
            errs.extend(e.messages)
    return errs


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        ident = request.POST.get('username', '').strip()
        pwd = request.POST.get('password', '')
        if not ident:
            error = 'Usuario requerido'
        elif not pwd:
            error = 'Contraseña requerida'
        else:
            cand = User.objects.filter(Q(username__iexact=ident) | Q(email__iexact=ident)).first()
            if cand and not cand.is_active and cand.check_password(pwd):
                error = 'La cuenta está deshabilitada. Contacta a un administrador.'
                audit.log(request, 'sesion', 'Inicio de sesión rechazado: cuenta deshabilitada.', user=cand)
            else:
                user = authenticate(request, username=ident, password=pwd)
                if user and profile_of(user).expired():
                    error = 'La cuenta expiró. Contacta a un administrador.'
                    audit.log(request, 'sesion', 'Inicio de sesión rechazado: cuenta expirada.', user=user)
                elif user:
                    auth_login(request, user)
                    return redirect('home')
                else:
                    error = 'Usuario o contraseña incorrectos'
        return _page(request, 'login', {'login': error}, {'username': ident})
    return _page(request)


def register_view(request):
    if request.method != 'POST':
        return redirect('login')
    full = request.POST.get('full_name', '').strip()
    uname = request.POST.get('username', '').strip()
    email = request.POST.get('email', '').strip()
    p1, p2 = request.POST.get('password', ''), request.POST.get('password2', '')
    errs = []
    if not full:
        errs.append('Nombre requerido')
    if not uname:
        errs.append('Usuario requerido')
    elif not re.match(r'^[\w.]{4,}$', uname):
        errs.append('El usuario debe tener al menos 4 caracteres: letras, números, punto o guion bajo')
    elif User.objects.filter(username__iexact=uname).exists():
        errs.append('Ese usuario ya existe')
    if not email:
        errs.append('Correo requerido')
    elif not EMAIL_RE.match(email):
        errs.append('Correo no válido')
    elif User.objects.filter(email__iexact=email).exists():
        errs.append('Ese correo ya está registrado')
    errs += _password_errors(p1, p2)
    if errs:
        return _page(request, 'registro', {'registro': errs}, {'full_name': full, 'username': uname, 'email': email})
    nombre, _, apellido = full.partition(' ')
    nuevo = User.objects.create_user(username=uname, email=email, password=p1, first_name=nombre, last_name=apellido)
    audit.log(request, 'usuarios', f'Alta de cuenta por registro: «{uname}».', user=nuevo)
    messages.success(request, 'Cuenta creada. Ya puedes iniciar sesión.')
    return redirect('login')


def recover_view(request):
    if request.method != 'POST':
        return redirect(reverse('login') + '#recuperar')
    email = request.POST.get('email', '').strip()
    if not EMAIL_RE.match(email):
        return _page(request, 'recuperar', {'recuperar': 'Correo no válido'})
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user:
        audit.log(request, 'sesion', 'Solicitud de recuperación de contraseña.', user=user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        link = request.build_absolute_uri(reverse('reset_confirm', args=[uid, default_token_generator.make_token(user)]))
        send_mail('Restablecer tu contraseña',
                  f'Para restablecer tu contraseña abre este enlace:\n\n{link}\n\nSi no lo solicitaste, ignora este mensaje.',
                  None, [user.email])
    # Mensaje neutro: no revela si el correo existe.
    messages.info(request, 'Si el correo está registrado, recibirás las instrucciones para restablecer tu contraseña.')
    return redirect(reverse('login') + '#recuperar')


def reset_confirm(request, uidb64, token):
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(uidb64).decode())
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    valid = user is not None and default_token_generator.check_token(user, token)
    errs = []
    if valid and request.method == 'POST':
        errs = _password_errors(request.POST.get('password', ''), request.POST.get('password2', ''))
        if not errs:
            user.set_password(request.POST['password'])
            user.save()
            perfil = profile_of(user)
            perfil.must_change = False
            perfil.save(update_fields=['must_change'])
            audit.log(request, 'sesion', 'Contraseña restablecida mediante enlace.', user=user)
            messages.success(request, 'Contraseña actualizada. Ya puedes iniciar sesión.')
            return redirect('login')
    return render(request, 'practica/reset.html', {'valid': valid, 'errors': errs})


# ----------------------------------------------------------------- panel
@secure
def home(request):
    p = profile_of(request.user)
    return render(request, 'practica/index.html',
                  {'role': 'admin' if is_admin(request.user) else 'user', 'must_change': p.must_change})


# ----------------------------------------------------------------- API de instancias
def _mis_instancias(request):
    qs = Instance.objects.prefetch_related('snapshots')
    if is_admin(request.user):
        return qs
    return qs.filter(Q(owner=request.user) | Q(access__user=request.user)).distinct()


def _json(request):
    try:
        return json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        return {}


@secure
@require_GET
def api_list(request):
    adm = is_admin(request.user)
    return JsonResponse({'instancias': [instance_to_ui(i, adm) for i in _mis_instancias(request)]})


@admin_required
@require_POST
def api_enroll(request):
    d = _json(request)
    alias, host = str(d.get('alias', '')).strip(), str(d.get('host', '')).strip()
    user, pwd = str(d.get('username', '')).strip(), str(d.get('password', ''))
    try:
        port = int(d.get('port'))
        assert 1 <= port <= 65535
    except (TypeError, ValueError, AssertionError):
        return JsonResponse({'error': 'Puerto no válido (1 a 65535)'}, status=400)
    if not (alias and host and user and pwd):
        return JsonResponse({'error': 'Alias, dirección, usuario y contraseña son obligatorios'}, status=400)
    if d.get('platform') not in dict(Instance.PLATFORMS):
        return JsonResponse({'error': 'Plataforma no válida'}, status=400)
    if d.get('access_mode', 'direct') != 'direct' or d.get('auth_type', 'sql') != 'sql':
        return JsonResponse({'error': 'Por ahora solo se admite conexión directa con autenticación de SQL Server'}, status=400)
    if Instance.objects.filter(owner=request.user, alias__iexact=alias).exists():
        return JsonResponse({'error': 'Ya tienes un servidor enrolado con ese alias'}, status=400)

    encrypt, trust = bool(d.get('encrypt', True)), bool(d.get('trust_cert', True))
    try:
        snap = sqlserver.collect(host, port, user, pwd, encrypt, trust)
    except sqlserver.ConnError as e:
        return JsonResponse({'error': str(e)}, status=400)

    inst = Instance(owner=request.user, alias=alias, host=host, port=port, platform=d['platform'],
                    username=user, encrypt=encrypt, trust_cert=trust, os_user=str(d.get('os_user', '')).strip())
    inst.set_password(pwd)
    if d.get('os_password'):
        from . import crypto
        inst.os_password_enc = crypto.encrypt(str(d['os_password']))
    inst.save()
    monitor.save_reading(inst, snap)
    audit.log(request, 'critica', f'Servidor enrolado: «{alias}» ({host}:{port}).', inst)
    return JsonResponse({'instancia': instance_to_ui(inst, is_admin(request.user))}, status=201)


@secure
@require_POST
def api_refresh(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    try:
        monitor.poll(inst)
    except sqlserver.ConnError as e:
        monitor.mark_down(inst)
        return JsonResponse({'error': str(e)}, status=502)
    return JsonResponse({'instancia': instance_to_ui(inst, is_admin(request.user))})


@admin_required
@require_POST
def api_update(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    d = _json(request)
    if 'tags' in d and isinstance(d['tags'], list):
        limpias = []
        for t in d['tags']:
            t = str(t).strip()[:40]
            if t and t not in limpias:
                limpias.append(t)
        inst.tags = limpias[:10]
    if 'mon' in d:
        inst.monitoring = bool(d['mon'])
    inst.save(update_fields=['tags', 'monitoring'])
    audit.log(request, 'config', f'Configuración de «{inst.alias}»: etiquetas {inst.tags}, monitoreo {"activo" if inst.monitoring else "en pausa"}.', inst)
    return JsonResponse({'ok': True})


@admin_required
@require_POST
def api_ops(request, pk):
    """Operaciones de almacenamiento sobre una base: copy, snapshot, drop_snapshot, move, exclude, include."""
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    d = _json(request)
    op, db = d.get('op'), str(d.get('db', '')).strip()
    if not db:
        return JsonResponse({'error': 'Falta indicar la base de datos'}, status=400)

    if op in ('exclude', 'include'):
        DbSetting.objects.update_or_create(instance=inst, name=db, defaults={'excluded': op == 'exclude'})
        msg = (f'«{db}» excluida del monitoreo.' if op == 'exclude'
               else f'«{db}» incluida de nuevo en el monitoreo.')
        Operation.objects.create(instance=inst, user=request.user, kind=op, database=db, status='ok',
                                 detail=msg, finished_at=timezone.now())
        audit.log(request, 'config', msg, inst)
        return JsonResponse({'instancia': instance_to_ui(inst, is_admin(request.user)), 'mensaje': msg})

    try:
        msg = storage_ops.run(inst, request.user, op, db, d)
    except storage_ops.OpError as e:
        audit.log(request, 'critica', f'Falló «{op}» sobre «{db}»: {e}', inst)
        return JsonResponse({'error': str(e)}, status=400)
    audit.log(request, 'critica', msg, inst)
    try:
        monitor.poll(inst)          # refresca la lista de bases con el resultado real
    except sqlserver.ConnError:
        pass
    return JsonResponse({'instancia': instance_to_ui(inst, is_admin(request.user)), 'mensaje': msg})


# ----------------------------------------------------------------- Consultas optimizadas (Unidad 4)
def _consultas_json(inst):
    return [{'id': a.id, 'obj': a.obj, 'db': a.db, 'pct': a.pct, 'when': fmt(a.analyzed_at),
             'kind': a.kind, 'rec': a.recommendation} for a in inst.analyses.all()]


@secure
@require_GET
def api_queries(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    return JsonResponse({'consultas': _consultas_json(inst)})


@secure
@require_POST
def api_queries_run(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    try:
        n = analysis.analyze(inst)
    except sqlserver.ConnError as e:
        return JsonResponse({'error': str(e)}, status=502)
    return JsonResponse({'consultas': _consultas_json(inst), 'total': n})


# ----------------------------------------------------------------- Respaldo y recuperación (Unidad 5)
BK_KIND = {'full': 'Completo', 'diff': 'Diferencial', 'log': 'De log'}


def _op_json(o):
    return {
        'id': o.id, 'kind': o.kind, 'kl': o.LABELS.get(o.kind, o.kind), 'bk': BK_KIND.get(o.bkind, ''),
        'db': o.database, 'by': o.user.username if o.user else '—', 'when': fmt(o.started_at),
        'start': int(o.started_at.timestamp() * 1000), 'st': o.status,
        'size': o.size_mb, 'path': o.path, 'd': o.detail[:1500], 'cleaned': o.cleaned,
        'can_restore': o.kind == 'backup' and o.status == 'ok' and o.bkind == 'full' and bool(o.path) and not o.cleaned,
    }


def _insight(inst):
    ahora = timezone.now()
    desde = ahora - timedelta(days=30)
    qs = inst.operations.filter(started_at__gte=desde)
    size = sum(o.size_mb or 0 for o in inst.operations.filter(kind='backup', status='ok', cleaned=False))
    ultimos, conectado = {}, True
    try:
        cn = pyodbc.connect(sqlserver.conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                                  inst.encrypt, inst.trust_cert), timeout=6)
        try:
            cur = cn.cursor()
            cur.execute("""
                SELECT bs.database_name AS n,
                  CONVERT(varchar(16), MAX(CASE WHEN bs.type = 'D' THEN bs.backup_finish_date END), 120) AS f,
                  CONVERT(varchar(16), MAX(CASE WHEN bs.type = 'I' THEN bs.backup_finish_date END), 120) AS d,
                  CONVERT(varchar(16), MAX(CASE WHEN bs.type = 'L' THEN bs.backup_finish_date END), 120) AS l
                FROM msdb.dbo.backupset bs GROUP BY bs.database_name""")
            ultimos = {r.n: (r.f, r.d, r.l) for r in cur.fetchall()}
        finally:
            cn.close()
    except pyodbc.Error:
        conectado = False
    bases, sin = [], 0
    hoy = datetime.now()
    for d in (inst.snapshot or {}).get('databases', []):
        if d.get('snap') or d['n'] == 'tempdb':
            continue
        f, di, lg = ultimos.get(d['n'], (None, None, None))
        if f is None:
            st = 'bad'
        else:
            st = 'ok' if (hoy - datetime.strptime(f, '%Y-%m-%d %H:%M')).days <= 7 else 'warn'
        sin += st != 'ok'
        bases.append({'n': d['n'], 'rm': d['m'], 'full': f or '—', 'diff': di or '—', 'log': lg or '—', 'st': st})
    return {
        'ok': qs.filter(kind='backup', status='ok').count(), 'err': qs.filter(kind='backup', status='error').count(),
        'restores': qs.filter(kind='restore', status='ok').count(), 'cleanups': qs.filter(kind='cleanup', status='ok').count(),
        'size_gb': round(size / 1024, 2), 'sin': sin, 'bases': bases, 'conectado': conectado,
    }


@secure
@require_GET
def api_backups(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    # operaciones que quedaron "en curso" por un reinicio del servidor web
    inst.operations.filter(kind__in=backup_ops.KINDS, status='running',
                           started_at__lt=timezone.now() - timedelta(minutes=30)).update(
        status='error', detail='Interrumpida: el servicio se reinició o no respondió.', finished_at=timezone.now())
    ops = inst.operations.select_related('user').filter(kind__in=backup_ops.KINDS)
    data = {
        'activas': [_op_json(o) for o in ops.filter(status='running')],
        'historial': [_op_json(o) for o in ops.exclude(status='running')[:60]],
    }
    if not request.GET.get('ligero'):
        data['insight'] = _insight(inst)
    return JsonResponse(data)


def _bk_action(request, pk, fn, etiqueta):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    try:
        op = fn(inst, request.user, _json(request))
    except storage_ops.OpError as e:
        audit.log(request, 'critica', f'{etiqueta} rechazada: {e}', inst)
        return JsonResponse({'error': str(e)}, status=400)
    audit.log(request, 'critica', f'{etiqueta} iniciada sobre «{op.database}».', inst)
    return JsonResponse({'operacion': _op_json(op)}, status=202)


@admin_required
@require_POST
def api_backup_new(request, pk):
    return _bk_action(request, pk, backup_ops.start_backup, 'Respaldo')


@admin_required
@require_POST
def api_backup_restore(request, pk):
    return _bk_action(request, pk, backup_ops.start_restore, 'Restauración')


@admin_required
@require_POST
def api_backup_cleanup(request, pk):
    return _bk_action(request, pk, backup_ops.start_cleanup, 'Limpieza de respaldos')


# ----------------------------------------------------------------- Monitoreo y auditoría (Unidad 6)
def _alert_json(a):
    return {'id': a.id, 'level': a.level, 'msg': a.message, 'when': fmt(a.created_at), 'resolved': a.resolved,
            'rwhen': fmt(a.resolved_at) if a.resolved_at else '', 'read': a.read}


@secure
@require_GET
def api_alerts(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    return JsonResponse({'alertas': [_alert_json(a) for a in inst.alerts.all()[:100]]})


@secure
@require_GET
def api_errors(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    aviso = ''
    if request.GET.get('sync') and (inst.last_error_sync is None
                                    or timezone.now() - inst.last_error_sync > timedelta(seconds=120)
                                    or request.GET.get('sync') == 'forzar'):
        try:
            errorlog.sync(inst)
        except sqlserver.ConnError as e:
            aviso = str(e)
    errores = [{'id': e.id, 'src': e.source, 'no': e.error_no, 'sev': e.severity, 'when': fmt(e.logged_at),
                'msg': e.message} for e in inst.errors.all()[:500]]
    return JsonResponse({'errores': errores, 'aviso': aviso,
                         'sync': fmt(inst.last_error_sync) if inst.last_error_sync else ''})


@secure
@require_GET
def api_cpu(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    try:
        horas = min(max(int(request.GET.get('h', 2)), 1), 720)
    except ValueError:
        horas = 2
    filas = list(inst.metrics.filter(taken_at__gte=timezone.now() - timedelta(hours=horas))
                 .values_list('taken_at', 'cpu_sys', 'cpu_sql'))
    paso = max(1, -(-len(filas) // 200))                 # a lo más ~200 puntos
    puntos = []
    for i in range(0, len(filas), paso):
        g = filas[i:i + paso]
        puntos.append({'t': int(sum(x[0].timestamp() for x in g) / len(g) * 1000),
                       'sys': round(sum(x[1] for x in g) / len(g)), 'sql': round(sum(x[2] for x in g) / len(g))})
    return JsonResponse({'puntos': puntos})


def _trace_json(t):
    return {'id': t.id, 'when': fmt(t.at), 'kind': t.kind, 'db': t.db,
            'objs': [o for o in t.objects_involved.split(',') if o], 'user': t.user, 'app': t.app,
            'sum': t.summary, 'det': t.detail}


@secure
@require_GET
def api_trace(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    aviso = ''
    try:
        estado = trace.status(inst)
    except sqlserver.ConnError as e:
        aviso, estado = str(e), {'exists': False, 'running': False, 'error': True}
    return JsonResponse({'estado': estado, 'aviso': aviso, 'eventos': [_trace_json(t) for t in inst.traces.all()[:300]]})


@admin_required
@require_POST
def api_trace_action(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    accion = _json(request).get('accion')
    try:
        if accion == 'leer':
            msg = f'Eventos nuevos guardados: {trace.read(inst)}.'
        elif accion in ('iniciar', 'detener', 'eliminar'):
            msg = trace.action(inst, accion)
        else:
            return JsonResponse({'error': 'Acción no válida'}, status=400)
    except sqlserver.ConnError as e:
        return JsonResponse({'error': str(e)}, status=400)
    audit.log(request, 'config', f'Captura de trazas: {accion}.', inst)
    return JsonResponse({'mensaje': msg})


@secure
@require_GET
def api_notifications(request):
    qs = Alert.objects.filter(instance__in=_mis_instancias(request)).select_related('instance')
    items = [{'id': a.id, 'inst': a.instance.alias, 'iid': str(a.instance_id), 'level': a.level, 'msg': a.message,
              'when': fmt(a.created_at), 'read': a.read, 'resolved': a.resolved} for a in qs[:20]]
    return JsonResponse({'no_leidas': qs.filter(read=False).count(), 'items': items})


@secure
@require_POST
def api_notifications_read(request):
    d = _json(request)
    qs = Alert.objects.filter(instance__in=_mis_instancias(request), read=False)
    if d.get('instancia'):
        qs = qs.filter(instance_id=d['instancia'])
    elif d.get('id'):
        qs = qs.filter(pk=d['id'])
    qs.update(read=True)
    return JsonResponse({'ok': True})

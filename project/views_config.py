"""Configuración de instancias (editar, umbrales, eliminar) y módulos de Recomendaciones,
Desempeño, Clasificación de datos y Predicciones."""
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_POST

from . import audit
from .models import Instance
from .security import admin_required, is_admin, secure
from .services import alerts, classification, monitor, performance, predictions, recommendations, sqlserver
from .services.storage_ops import OpError
from .ui import instance_to_ui
from .views import _json, _mis_instancias


def _ui(request, inst):
    return instance_to_ui(inst, is_admin(request.user))


# ----------------------------------------------------------------- Configuración
@admin_required
@require_POST
def api_instance_edit(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    d = _json(request)
    alias, host = str(d.get('alias', '')).strip(), str(d.get('host', '')).strip()
    user, pwd = str(d.get('username', '')).strip(), str(d.get('password', ''))
    try:
        port = int(d.get('port'))
        assert 1 <= port <= 65535
    except (TypeError, ValueError, AssertionError):
        return JsonResponse({'error': 'Puerto no válido (1 a 65535)'}, status=400)
    if not (alias and host and user):
        return JsonResponse({'error': 'Alias, dirección y usuario son obligatorios'}, status=400)
    if d.get('platform') not in dict(Instance.PLATFORMS):
        return JsonResponse({'error': 'Plataforma no válida'}, status=400)
    if Instance.objects.filter(owner=inst.owner, alias__iexact=alias).exclude(pk=inst.pk).exists():
        return JsonResponse({'error': 'Ya existe otro servidor con ese alias'}, status=400)

    encrypt, trust = bool(d.get('encrypt', True)), bool(d.get('trust_cert', True))
    clave = pwd or inst.get_password()
    snap = None
    if not d.get('sin_probar'):
        try:
            snap = sqlserver.collect(host, port, user, clave, encrypt, trust)
        except sqlserver.ConnError as e:
            return JsonResponse({'error': f'{e} Si el servidor está apagado, puedes guardar sin probar la conexión.'}, status=400)

    cambios = [c for c, a, b in (('dirección', inst.host, host), ('puerto', inst.port, port),
                                 ('usuario', inst.username, user), ('alias', inst.alias, alias)) if a != b]
    inst.alias, inst.host, inst.port, inst.platform, inst.username = alias, host, port, d['platform'], user
    inst.encrypt, inst.trust_cert = encrypt, trust
    inst.os_user = str(d.get('os_user', '')).strip()
    if pwd:
        inst.set_password(pwd)
        cambios.append('contraseña')
    if d.get('os_password'):
        from . import crypto
        inst.os_password_enc = crypto.encrypt(str(d['os_password']))
    inst.save()
    if snap is not None:
        monitor.save_reading(inst, snap)           # además resuelve la alerta de «sin respuesta»
    audit.log(request, 'config', f'Conexión de «{inst.alias}» editada ({", ".join(cambios) or "sin cambios en los datos"})'
              f'{"" if snap is not None else "; guardada sin probar la conexión"}.', inst)
    return JsonResponse({'instancia': _ui(request, inst)})


@admin_required
@require_POST
def api_instance_thresholds(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    d = _json(request)
    if d.get('reset'):
        inst.config = {}
    else:
        try:
            v = {k: int(d[k]) for k in alerts.DEFAULTS}
        except (KeyError, TypeError, ValueError):
            return JsonResponse({'error': 'Todos los umbrales deben ser números enteros.'}, status=400)
        for k in ('disk_warn', 'disk_crit', 'cpu_crit', 'mem_crit'):
            if not 1 <= v[k] <= 99:
                return JsonResponse({'error': 'Los porcentajes deben estar entre 1 y 99.'}, status=400)
        if v['disk_warn'] >= v['disk_crit']:
            return JsonResponse({'error': 'El umbral de advertencia del disco debe ser menor que el crítico.'}, status=400)
        if not 1 <= v['backup_days'] <= 365:
            return JsonResponse({'error': 'Los días sin respaldo deben estar entre 1 y 365.'}, status=400)
        inst.config = v
    inst.save(update_fields=['config'])
    audit.log(request, 'config', f'Umbrales de alertas de «{inst.alias}» ' + ('restablecidos.' if d.get('reset') else f'cambiados: {inst.config}.'), inst)
    return JsonResponse({'instancia': _ui(request, inst)})


@admin_required
@require_POST
def api_instance_delete(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    if _json(request).get('confirm') != inst.alias:
        return JsonResponse({'error': 'Para eliminar, escribe el alias exacto del servidor.'}, status=400)
    alias = inst.alias
    inst.delete()
    audit.log(request, 'critica', f'Servidor eliminado de la plataforma: «{alias}» (no se modificó el servidor SQL).')
    return JsonResponse({'ok': True})


# ----------------------------------------------------------------- Recomendaciones
@secure
@require_GET
def api_recs(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    return JsonResponse({'recomendaciones': recommendations.build(inst)})


# ----------------------------------------------------------------- Desempeño
@secure
@require_GET
def api_perf(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    try:
        return JsonResponse(performance.read(inst))
    except sqlserver.ConnError as e:
        return JsonResponse({'error': str(e)}, status=502)


# ----------------------------------------------------------------- Clasificación de datos
@secure
@require_GET
def api_classify(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    excluidas = set(inst.dbsettings.filter(excluded=True).values_list('name', flat=True))
    try:
        return JsonResponse(classification.read(inst, excluidas))
    except sqlserver.ConnError as e:
        return JsonResponse({'error': str(e)}, status=502)


@admin_required
@require_POST
def api_classify_action(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    d = _json(request)
    campos = [str(d.get(k, '')).strip() for k in ('db', 'sch', 'tbl', 'col')]
    if not all(campos):
        return JsonResponse({'error': 'Faltan datos de la columna.'}, status=400)
    try:
        if d.get('accion') == 'clasificar':
            msg = classification.clasificar(inst, *campos, str(d.get('label', '')), str(d.get('info', '')), str(d.get('rank', '')))
        elif d.get('accion') == 'quitar':
            msg = classification.quitar(inst, *campos)
        else:
            return JsonResponse({'error': 'Acción no válida.'}, status=400)
    except (OpError, sqlserver.ConnError) as e:
        audit.log(request, 'config', f'Falló la clasificación de datos en «{campos[0]}»: {e}', inst)
        return JsonResponse({'error': str(e)}, status=400)
    audit.log(request, 'config', f'{msg} (base «{campos[0]}»)', inst)
    return JsonResponse({'mensaje': msg})


# ----------------------------------------------------------------- Advertencias y predicciones
@secure
@require_GET
def api_predictions(request, pk):
    inst = get_object_or_404(_mis_instancias(request), pk=pk)
    return JsonResponse({'predicciones': predictions.build(inst)})

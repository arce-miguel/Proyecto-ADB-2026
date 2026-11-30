"""Análisis de trazas con Extended Events: captura errores, deadlocks y consultas lentas,
y los correlaciona con los objetos de la base de datos involucrados."""
import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime

import pyodbc
from django.utils import timezone

from ..models import TraceEvent
from .sqlserver import ConnError, conn_string, friendly
from .storage_ops import _clean, _q, _run

SESSION = 'dba_panel_trace'
SLOW_US = 1_000_000          # 1 segundo

SQL_CREATE = f"""
CREATE EVENT SESSION [{SESSION}] ON SERVER
ADD EVENT sqlserver.error_reported(
    ACTION(sqlserver.database_name, sqlserver.sql_text, sqlserver.username, sqlserver.client_app_name)
    WHERE ([severity] >= 11)),
ADD EVENT sqlserver.xml_deadlock_report(ACTION(sqlserver.database_name)),
ADD EVENT sqlserver.sql_batch_completed(
    ACTION(sqlserver.database_name, sqlserver.username, sqlserver.client_app_name)
    WHERE ([duration] >= {SLOW_US} AND [sqlserver].[database_id] > 4)),
ADD EVENT sqlserver.rpc_completed(
    ACTION(sqlserver.database_name, sqlserver.username, sqlserver.client_app_name)
    WHERE ([duration] >= {SLOW_US} AND [sqlserver].[database_id] > 4))
ADD TARGET package0.ring_buffer(SET max_memory = (4096))
WITH (MAX_MEMORY = 4096 KB, EVENT_RETENTION_MODE = ALLOW_SINGLE_EVENT_LOSS, MAX_DISPATCH_LATENCY = 5 SECONDS, STARTUP_STATE = OFF)
"""
SQL_EXISTS = f"SELECT 1 FROM sys.server_event_sessions WHERE name = '{SESSION}'"
SQL_RUNNING = f"SELECT 1 FROM sys.dm_xe_sessions WHERE name = '{SESSION}'"
SQL_BUFFER = f"""
SELECT CAST(t.target_data AS nvarchar(max)) AS xml_data
FROM sys.dm_xe_sessions s
JOIN sys.dm_xe_session_targets t ON t.event_session_address = s.address
WHERE s.name = '{SESSION}' AND t.target_name = 'ring_buffer'
"""
SQL_OBJECTS = """
SELECT s.name AS sch, o.name AS obj
FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id
WHERE o.is_ms_shipped = 0 AND o.type IN ('U', 'V', 'P', 'FN', 'IF', 'TF') AND LEN(o.name) >= 3
"""


# ----------------------------------------------------------------- funciones puras (con prueba)
def match_objects(texto, objetos):
    """Objetos (schema.nombre) cuyo nombre aparece como palabra completa en el texto de la consulta."""
    if not texto:
        return []
    found = []
    for sch, nombre in objetos:
        if re.search(r'(?<![\w.])(?:\[?' + re.escape(sch) + r'\]?\.)?\[?' + re.escape(nombre) + r'\]?(?!\w)', texto, re.I):
            found.append(f'{sch}.{nombre}')
    return found[:6]


def _vals(ev, tag):
    out = {}
    for d in ev.findall(tag):
        v = d.find('value')
        if v is not None:
            out[d.get('name')] = v if len(v) else (v.text or '')
    return out


def parse_events(xml_text):
    """Convierte el XML del ring_buffer en una lista de eventos simples."""
    if not xml_text:
        return []
    root = ET.fromstring(xml_text)
    out = []
    for ev in root.iter('event'):
        name = ev.get('name')
        ts = ev.get('timestamp', '')
        data, acts = _vals(ev, 'data'), _vals(ev, 'action')
        e = {'name': name, 'ts': ts, 'db': acts.get('database_name', ''), 'user': acts.get('username', ''),
             'app': acts.get('client_app_name', ''), 'text': '', 'objs': []}
        if name == 'error_reported':
            e.update(kind='Error', text=acts.get('sql_text', ''),
                     summary=f"Error {data.get('error_number', '?')} (gravedad {data.get('severity', '?')}): "
                             f"{(data.get('message') or '').strip()[:200]}")
        elif name == 'xml_deadlock_report':
            rep = data.get('xml_report')
            objs, textos = [], []
            if isinstance(rep, ET.Element):
                for el in rep.iter():
                    on = el.get('objectname')
                    if on:
                        objs.append('.'.join(on.split('.')[-2:]))
                    if el.tag == 'inputbuf' and (el.text or '').strip():
                        textos.append(' '.join(el.text.split()))
            e.update(kind='Deadlock', summary='Interbloqueo (deadlock) detectado entre sesiones.',
                     text=' | '.join(textos), objs=sorted(set(objs)))
        elif name in ('sql_batch_completed', 'rpc_completed'):
            dur = int(data.get('duration') or 0) // 1000
            e.update(kind='Consulta lenta', text=data.get('batch_text') or data.get('statement') or '',
                     summary=f"Duración {dur:,} ms, {int(data.get('logical_reads') or 0):,} lecturas lógicas.")
            if data.get('object_name'):
                e['objs'] = [data['object_name']]
        else:
            continue
        out.append(e)
    return out


# ----------------------------------------------------------------- acceso al servidor
def _connect(inst):
    try:
        return pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                          inst.encrypt, inst.trust_cert), timeout=8, autocommit=True)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e


def status(inst):
    cn = _connect(inst)
    try:
        cur = cn.cursor()
        cur.execute(SQL_EXISTS)
        existe = cur.fetchone() is not None
        cur.execute(SQL_RUNNING)
        return {'exists': existe, 'running': cur.fetchone() is not None}
    except pyodbc.Error as e:
        raise ConnError(_clean(e)) from e
    finally:
        cn.close()


def action(inst, accion):
    """iniciar | detener | eliminar. Devuelve un mensaje."""
    cn = _connect(inst)
    try:
        cur = cn.cursor()
        try:
            cur.execute(SQL_EXISTS)
            existe = cur.fetchone() is not None
            if accion == 'iniciar':
                if not existe:
                    _run(cur, SQL_CREATE)
                cur.execute(SQL_RUNNING)
                if cur.fetchone() is None:
                    _run(cur, f'ALTER EVENT SESSION [{SESSION}] ON SERVER STATE = START')
                return 'Captura iniciada: errores, deadlocks y consultas de más de 1 segundo.'
            if accion == 'detener':
                cur.execute(SQL_RUNNING)
                if cur.fetchone() is not None:
                    _run(cur, f'ALTER EVENT SESSION [{SESSION}] ON SERVER STATE = STOP')
                return 'Captura detenida.'
            if accion == 'eliminar':
                if existe:
                    cur.execute(SQL_RUNNING)
                    if cur.fetchone() is not None:
                        _run(cur, f'ALTER EVENT SESSION [{SESSION}] ON SERVER STATE = STOP')
                    _run(cur, f'DROP EVENT SESSION [{SESSION}] ON SERVER')
                return 'Sesión de captura eliminada del servidor.'
            raise ConnError('Acción no válida.')
        except pyodbc.Error as e:
            raise ConnError(_clean(e)) from e
    finally:
        cn.close()


def read(inst):
    """Lee el ring_buffer, correlaciona con objetos y guarda los eventos nuevos. Devuelve cuántos eran nuevos."""
    cn = _connect(inst)
    try:
        cur = cn.cursor()
        try:
            cur.execute(SQL_BUFFER)
            fila = cur.fetchone()
        except pyodbc.Error as e:
            raise ConnError(_clean(e)) from e
        if fila is None:
            raise ConnError('La captura no está en ejecución. Inicia la captura primero.')
        eventos = parse_events(fila.xml_data)
        cache = {}

        def objetos(db):
            if db not in cache:
                try:
                    cur.execute('USE ' + _q(db))
                    cur.execute(SQL_OBJECTS)
                    cache[db] = [(r.sch, r.obj) for r in cur.fetchall()]
                except pyodbc.Error:
                    cache[db] = []
                finally:
                    try:
                        cur.execute('USE master')
                    except pyodbc.Error:
                        pass
            return cache[db]

        existentes = set(inst.traces.values_list('key', flat=True))
        nuevos = []
        for e in eventos:
            try:
                at = datetime.fromisoformat(e['ts'].replace('Z', '+00:00'))
            except ValueError:
                at = timezone.now()
            objs = list(e['objs'])
            if e['db'] and e['db'].lower() not in ('master', 'tempdb', 'model', 'msdb'):
                for o in match_objects(e['text'], objetos(e['db'])):
                    if o not in objs:
                        objs.append(o)
            k = hashlib.md5(f"{e['name']}|{e['ts']}|{e['db']}|{e['summary']}|{e['text'][:120]}".encode()).hexdigest()
            if k in existentes:
                continue
            existentes.add(k)
            nuevos.append(TraceEvent(instance=inst, key=k, at=at, kind=e['kind'], db=e['db'],
                                     objects_involved=','.join(objs)[:500], user=e['user'], app=e['app'],
                                     summary=e['summary'], detail=' '.join(e['text'].split())[:1500]))
        TraceEvent.objects.bulk_create(nuevos, ignore_conflicts=True)
        return len(nuevos)
    finally:
        cn.close()

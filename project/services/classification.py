"""Clasificación de datos sensibles: usa la clasificación nativa de SQL Server (2019 o posterior)
y sugiere columnas sensibles por su nombre."""
import re

import pyodbc

from .sqlserver import ConnError, conn_string, friendly
from .storage_ops import OpError, _clean, _q, _run

# (patrón sobre el nombre de la columna, categoría, tipo de información, etiqueta, rango)
REGLAS = [
    (r'pass|contrase|pwd|secret|token|clave_(acceso|usuario)', 'Credenciales', 'Credentials', 'Highly Confidential', 'CRITICAL'),
    (r'tarjeta|card|cvv|cvc|credit', 'Tarjeta de crédito', 'Credit Card', 'Highly Confidential', 'CRITICAL'),
    (r'iban|clabe|cuenta_banc|bank|banco', 'Datos bancarios', 'Banking', 'Highly Confidential', 'HIGH'),
    (r'curp|rfc|nss|ssn|dni|pasaporte|passport|(^|_)ine($|_)', 'Identificación personal', 'National ID', 'Highly Confidential', 'HIGH'),
    (r'diagnostic|enfermedad|medic|salud|health|padecimiento', 'Salud', 'Health', 'Highly Confidential', 'HIGH'),
    (r'salario|sueldo|salary|ingreso|income|nomina', 'Financiero', 'Financial', 'Confidential', 'HIGH'),
    (r'email|e_mail|correo|mail|telefono|phone|celular|movil|direccion|address|domicilio', 'Contacto', 'Contact Info', 'Confidential', 'MEDIUM'),
    (r'nacimiento|birth|fecha_nac|(^|_)dob($|_)', 'Fecha de nacimiento', 'Date Of Birth', 'Confidential', 'MEDIUM'),
]
_COMP = [(re.compile(p, re.I), c, i, l, r) for p, c, i, l, r in REGLAS]
INFO = {'Contact Info', 'Credentials', 'Credit Card', 'Banking', 'Financial', 'Health', 'National ID', 'Date Of Birth', 'Other'}
LABEL = {'Public', 'General', 'Confidential', 'Highly Confidential'}
RANK = {'NONE', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'}

SQL_DBS = ("SELECT name FROM sys.databases WHERE database_id > 4 AND state_desc = 'ONLINE' "
           "AND source_database_id IS NULL ORDER BY name")
SQL_EXIST = """
SELECT SCHEMA_NAME(o.schema_id) AS sch, o.name AS tbl, c.name AS col, sc.label, sc.information_type AS info, sc.rank_desc AS rnk
FROM sys.sensitivity_classifications sc
JOIN sys.objects o ON o.object_id = sc.major_id
JOIN sys.columns c ON c.object_id = sc.major_id AND c.column_id = sc.minor_id
"""
SQL_COLS = """
SELECT SCHEMA_NAME(t.schema_id) AS sch, t.name AS tbl, c.name AS col, ty.name AS typ
FROM sys.columns c
JOIN sys.tables t ON t.object_id = c.object_id
JOIN sys.types ty ON ty.user_type_id = c.user_type_id
WHERE t.is_ms_shipped = 0
"""


def sugerir(nombre):
    """(categoría, tipo, etiqueta, rango) sugeridos para una columna, o None."""
    for rx, cat, info, label, rank in _COMP:
        if rx.search(nombre or ''):
            return cat, info, label, rank
    return None


def _connect(inst, autocommit=False):
    try:
        return pyodbc.connect(conn_string(inst.host, inst.port, inst.username, inst.get_password(),
                                          inst.encrypt, inst.trust_cert), timeout=8, autocommit=autocommit)
    except pyodbc.Error as e:
        raise ConnError(friendly(e)) from e


def read(inst, excluidas=()):
    cn = _connect(inst)
    existentes, sugeridas, aviso = [], [], ''
    try:
        cn.timeout = 60
        cur = cn.cursor()
        cur.execute(SQL_DBS)
        dbs = [r.name for r in cur.fetchall() if r.name not in excluidas]
        for db in dbs:
            try:
                cur.execute('USE ' + _q(db))
                clasif = set()
                try:
                    cur.execute(SQL_EXIST)
                    for r in cur.fetchall():
                        clasif.add((r.sch, r.tbl, r.col))
                        existentes.append({'db': db, 'sch': r.sch, 'tbl': r.tbl, 'col': r.col, 'label': r.label or '—',
                                           'info': r.info or '—', 'rank': r.rnk or '—'})
                except pyodbc.Error:
                    aviso = 'Esta versión de SQL Server no admite la clasificación nativa de columnas (se requiere SQL Server 2019 o posterior).'
                cur.execute(SQL_COLS)
                for r in cur.fetchall():
                    s = sugerir(r.col)
                    if s and (r.sch, r.tbl, r.col) not in clasif:
                        sugeridas.append({'db': db, 'sch': r.sch, 'tbl': r.tbl, 'col': r.col, 'typ': r.typ,
                                          'cat': s[0], 'info': s[1], 'label': s[2], 'rank': s[3]})
            except pyodbc.Error:
                continue
            finally:
                try:
                    cur.execute('USE master')
                except pyodbc.Error:
                    pass
    finally:
        cn.close()
    return {'existentes': existentes[:500], 'sugeridas': sugeridas[:500], 'aviso': aviso}


def _ejecutar(inst, db, sql_fn):
    cn = _connect(inst, autocommit=True)
    try:
        cur = cn.cursor()
        cur.execute('SELECT 1 FROM sys.databases WHERE name = ? AND database_id > 4', db)
        if cur.fetchone() is None:
            raise OpError('La base de datos no existe o es una base del sistema.')
        try:
            _run(cur, 'USE ' + _q(db))
            _run(cur, sql_fn())
        except pyodbc.Error as e:
            raise OpError(_clean(e)) from e
    finally:
        cn.close()


def clasificar(inst, db, sch, tbl, col, label, info, rank):
    if label not in LABEL or info not in INFO or rank not in RANK:
        raise OpError('Etiqueta, tipo de información o rango no válidos.')
    obj = f'{_q(sch)}.{_q(tbl)}.{_q(col)}'
    _ejecutar(inst, db, lambda: f"ADD SENSITIVITY CLASSIFICATION TO {obj} WITH (LABEL = '{label}', "
                                f"INFORMATION_TYPE = '{info}', RANK = {rank})")
    return f'Columna {sch}.{tbl}.{col} clasificada como «{label}» ({info}, rango {rank}).'


def quitar(inst, db, sch, tbl, col):
    obj = f'{_q(sch)}.{_q(tbl)}.{_q(col)}'
    _ejecutar(inst, db, lambda: f'DROP SENSITIVITY CLASSIFICATION FROM {obj}')
    return f'Se quitó la clasificación de {sch}.{tbl}.{col}.'

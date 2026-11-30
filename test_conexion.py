import pyodbc

cn = pyodbc.connect(
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=192.168.1.140,1433;"
    "UID=dba_monitor;PWD=admin123!;"
    "Encrypt=yes;TrustServerCertificate=yes",
    timeout=5,
)
cur = cn.cursor()
print(cur.execute("SELECT @@VERSION").fetchone()[0])
print(cur.execute("SELECT name, recovery_model_desc, state_desc FROM sys.databases").fetchall())
import os
from contextlib import contextmanager
import pyodbc

SERVER_NAME = os.getenv("DB_SERVER", "(local)")
DATABASE_NAME = os.getenv("DB_NAME", "library_db")
DRIVERS = [os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server"), "ODBC Driver 17 for SQL Server"]

class DatabaseError(Exception):
    pass

def get_connection():
    last_error = None
    for driver in dict.fromkeys(DRIVERS):
        conn_str = (
            f"Driver={{{driver}}};Server={SERVER_NAME};Database={DATABASE_NAME};"
            f"TrustServerCertificate={os.getenv('DB_TRUST_CERT', 'yes')};"
        )
        user = os.getenv("DB_USER")
        if user:
            def quote(value):
                return "{" + value.replace("}", "}}") + "}"
            conn_str += f"UID={quote(user)};PWD={quote(os.getenv('DB_PASSWORD', ''))};"
        else:
            conn_str += "Trusted_Connection=yes;"
        try:
            return pyodbc.connect(conn_str, timeout=5, autocommit=False)
        except pyodbc.Error as exc:
            last_error = exc
    raise DatabaseError("Database connection failed. Check configuration.") from last_error

@contextmanager
def transaction():
    conn = get_connection()
    try:
        yield conn.cursor()
        conn.commit()
    except pyodbc.Error as exc:
        conn.rollback()
        raise DatabaseError("Database operation failed. Check data and existing relationships.") from exc
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def fetch_all(sql, params=()):
    with transaction() as cursor:
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description] if cursor.description else []
        return columns, cursor.fetchall()

def execute_query(sql, params=()):
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.rowcount

def require_changed(cursor):
    if cursor.rowcount != 1:
        raise ValueError("Record not found or changed by another operation.")

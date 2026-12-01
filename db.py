import pyodbc

SERVER_NAME = "(local)"
DATABASE_NAME = "library_db"

DRIVERS = [
    "{ODBC Driver 18 for SQL Server}",
    "{ODBC Driver 17 for SQL Server}",
    "{SQL Server}",
]


class DatabaseError(Exception):
    pass


def get_connection():
    last_error = None
    for driver in DRIVERS:
        conn_str = (
            f"Driver={driver};"
            f"Server={SERVER_NAME};"
            f"Database={DATABASE_NAME};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        try:
            return pyodbc.connect(conn_str, timeout=5)
        except pyodbc.Error as ex:
            last_error = ex

    raise DatabaseError(
        f"Failed to connect to database '{DATABASE_NAME}' on server '{SERVER_NAME}'. "
        f"Verify SQL Server service status and server name. Details: {last_error}"
    )


def fetch_all(sql, params=()):
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            return columns, rows
    except DatabaseError:
        raise
    except pyodbc.Error as ex:
        raise DatabaseError(f"Failed to fetch data from database: {ex}") from ex


def execute_query(sql, params=()):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        return cursor.rowcount
    except DatabaseError:
        if conn:
            conn.rollback()
        raise
    except pyodbc.Error as ex:
        if conn:
            conn.rollback()
        raise DatabaseError(f"Failed to execute database operation: {ex}") from ex
    finally:
        if conn:
            conn.close()
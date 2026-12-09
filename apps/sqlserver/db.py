"""Direct pyodbc database layer for MS SQL Server (RestaurantChainDB - BTL2)."""
from contextlib import contextmanager
import re
import sys
from typing import Any

from django.conf import settings
import pyodbc

_ANSI_GREEN = '\033[92m'
_ANSI_RESET = '\033[0m'


def _enable_windows_ansi() -> None:
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


_enable_windows_ansi()

_TRIGGER_TABLE_LABELS = (
    ('EMPLOYEE_TABLE', 'R2: trg_EmployeeTable_CheckBranch'),
    ('EMPLOYEE_SHIFT', 'R6: trg_EmployeeShift_CheckBranch'),
    ('EMPLOYEE', 'R1: trg_Employee_CheckSupervisor'),
    ('DINING_SESSION', 'R3: UX_DINING_SESSION_active_table'),
    ('ORDER_DETAIL', 'R5/2.2.2: trg_OrderDetail_*'),
    ('ORDERS', 'R4/2.2.1/2.2.2: trg_Orders_*'),
)


def _classify_sql(sql: str) -> str:
    upper = ' '.join(sql.strip().split()).upper()
    if upper.startswith('EXEC ') or ' EXEC ' in upper:
        return 'SQL PROC'
    if 'DBO.FN_' in upper:
        return 'SQL FUNC'
    if any(upper.startswith(op) or f' {op} ' in upper for op in ('INSERT', 'UPDATE', 'DELETE')):
        for tbl, label in _TRIGGER_TABLE_LABELS:
            if re.search(rf'(?:INTO|UPDATE|FROM)\s+(?:DBO\.)?{tbl}\b', upper):
                return f'SQL DML + TRIGGER ({label})'
    return 'SQL'


def log_sql_green(sql: str, params: Any = None) -> None:
    """Print executed SQL procedure, function, trigger-DML, or query to terminal in green."""
    compact_sql = ' '.join(sql.strip().split())
    tag = _classify_sql(compact_sql)
    params_part = f' | params={list(params)}' if params else ''
    print(f'{_ANSI_GREEN}[{tag}] {compact_sql}{params_part}{_ANSI_RESET}', file=sys.stdout, flush=True)


class _LoggingCursor:
    def __init__(self, raw_cursor: pyodbc.Cursor):
        self._cur = raw_cursor

    def execute(self, sql: str, *args, **kwargs):
        params = args[0] if args else kwargs.get('params')
        log_sql_green(sql, params)
        return self._cur.execute(sql, *args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._cur, name)


class _LoggingConnection:
    def __init__(self, raw_conn: pyodbc.Connection):
        self._conn = raw_conn

    def cursor(self) -> _LoggingCursor:
        return _LoggingCursor(self._conn.cursor())

    def __getattr__(self, name: str):
        return getattr(self._conn, name)


class SQLBusinessError(Exception):
    """Raised when a SQL Server stored procedure, trigger, or constraint rejects an operation."""

    def __init__(self, message: str, raw_error: Exception | None = None):
        super().__init__(message)
        self.message = message
        self.raw_error = raw_error


def build_connection_string(database: str | None = None) -> str:
    cfg = getattr(settings, 'MSSQL_CONFIG', {})
    driver = cfg.get('DRIVER', 'ODBC Driver 18 for SQL Server')
    server = cfg.get('SERVER', 'localhost')
    db_name = database or cfg.get('DATABASE', 'RestaurantChainDB')
    user = cfg.get('USER', '')
    password = cfg.get('PASSWORD', '')
    trusted = cfg.get('TRUSTED_CONNECTION', not bool(user))
    trust_cert = cfg.get('TRUST_CERT', 'yes')

    parts = [
        f'DRIVER={{{driver}}}',
        f'SERVER={server}',
        f'DATABASE={db_name}',
        f'TrustServerCertificate={trust_cert}',
    ]
    if trusted:
        parts.append('Trusted_Connection=yes')
    else:
        parts.append(f'UID={user}')
        parts.append(f'PWD={password}')
    return ';'.join(parts)


def extract_sql_error(exc: Exception) -> str:
    """Extract clean Vietnamese error message from SQL Server THROW 50001 / constraint errors."""
    raw = str(exc)
    # Typical pyodbc message:
    # ('42000', '[42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Tên món không được để trống. (50001) (SQLExecDirectW)')
    if isinstance(exc, pyodbc.Error) and len(exc.args) >= 2:
        raw = str(exc.args[1])

    # Strip driver prefixes like [42000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]
    cleaned = re.sub(r'^(\[[^\]]*\]\s*)+', '', raw).strip()
    # Strip trailing SQL Server error code / ODBC function tags like (50001) (SQLExecDirectW)
    cleaned = re.sub(r'\s*\(\d+\)\s*\([A-Za-z0-9_]+\)\s*$', '', cleaned).strip()
    # If multiple lines or chained trigger rollback notices appear, keep the first meaningful sentence
    if '; ' in cleaned and 'The transaction ended in the trigger' in cleaned:
        cleaned = cleaned.split('; ')[0].strip()
    cleaned = re.sub(r'\s*\(50001\)\s*$', '', cleaned).strip()
    return cleaned or 'Đã xảy ra lỗi khi thao tác với cơ sở dữ liệu SQL Server.'


@contextmanager
def get_conn(autocommit: bool = False):
    conn = pyodbc.connect(build_connection_string(), autocommit=autocommit, timeout=10)
    try:
        yield _LoggingConnection(conn)
        if not autocommit:
            conn.commit()
    except pyodbc.Error as exc:
        if not autocommit:
            try:
                conn.rollback()
            except Exception:
                pass
        clean_msg = extract_sql_error(exc)
        print(f'{_ANSI_GREEN}[SQL TRIGGER/PROC MSG] {clean_msg}{_ANSI_RESET}', file=sys.stdout, flush=True)
        raise SQLBusinessError(clean_msg, raw_error=exc) from exc
    except Exception:
        if not autocommit:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    finally:
        conn.close()


def _rows_to_dicts(cursor: pyodbc.Cursor) -> list[dict[str, Any]]:
    if not cursor.description:
        return []
    cols = [col[0] for col in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def query_all(sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    with get_conn(autocommit=True) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return _rows_to_dicts(cur)


def query_one(sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
    rows = query_all(sql, params)
    return rows[0] if rows else None


def query_scalar(sql: str, params: tuple | list = ()) -> Any:
    with get_conn(autocommit=True) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row else None


def execute_dml(sql: str, params: tuple | list = ()) -> int:
    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.rowcount


def exec_proc(sql: str, params: tuple | list = (), fetch: bool = True) -> list[dict[str, Any]]:
    """Execute a stored procedure and return the first result set (if any)."""
    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        if not fetch:
            return []
        while cur.description is None:
            if not cur.nextset():
                return []
        return _rows_to_dicts(cur)

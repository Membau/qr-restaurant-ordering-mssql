"""Middleware to print Django ORM SQL DML statements in green to terminal in DEBUG mode."""
import sys
from django.conf import settings
from django.db import connection

_ANSI_GREEN = '\033[92m'
_ANSI_RESET = '\033[0m'


def _enable_windows_ansi() -> None:
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


_enable_windows_ansi()


def _green_sql_wrapper(execute, sql, params, many, context):
    compact = ' '.join((sql or '').strip().split())
    upper = compact.upper()
    if (
        any(upper.startswith(op) for op in ('INSERT', 'UPDATE', 'DELETE'))
        and 'DJANGO_SESSION' not in upper
        and 'DJANGO_MIGRATIONS' not in upper
    ):
        params_str = f' | params={list(params)}' if params else ''
        print(f'{_ANSI_GREEN}[ORM SQL] {compact}{params_str}{_ANSI_RESET}', file=sys.stdout, flush=True)
    return execute(sql, params, many, context)


class GreenSQLLoggerMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, 'DEBUG', False):
            with connection.execute_wrapper(_green_sql_wrapper):
                return self.get_response(request)
        return self.get_response(request)

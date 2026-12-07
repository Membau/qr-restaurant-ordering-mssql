"""Initialize RestaurantChainDB on MS SQL Server in the exact BTL2 script order."""
import os
import re
import sys
from pathlib import Path

import environ
import pyodbc

BASE_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = BASE_DIR / 'sql'

env = environ.Env()
env_file = BASE_DIR / '.env'
if env_file.exists():
    environ.Env.read_env(str(env_file))

SCRIPTS_IN_ORDER = [
    '01_create_tables.sql',
    '02_insert_sample_data.sql',
    '03_triggers_Le_Gia_Thuan.sql',
    '03_triggers_Kpa_Bin.sql',
    '03_triggers_Nguyen_Thanh_Long.sql',
    '04_procedures_2_1_Thuan.sql',
    '04_procedure_2_3_1_Tai.sql',
    '04_procedure_2_3_2_Bao.sql',
    '05_functions_2_4_Long.sql',
]


def build_conn_str(database: str = 'master') -> str:
    driver = env('MSSQL_DRIVER', default='ODBC Driver 18 for SQL Server')
    server = env('MSSQL_SERVER', default='localhost')
    user = env('MSSQL_USER', default='')
    password = env('MSSQL_PASSWORD', default='')
    trusted = env.bool('MSSQL_TRUSTED_CONNECTION', default=(not bool(user)))
    trust_cert = env('MSSQL_TRUST_CERT', default='yes')

    parts = [
        f'DRIVER={{{driver}}}',
        f'SERVER={server}',
        f'DATABASE={database}',
        f'TrustServerCertificate={trust_cert}',
    ]
    if trusted:
        parts.append('Trusted_Connection=yes')
    else:
        parts.append(f'UID={user}')
        parts.append(f'PWD={password}')
    return ';'.join(parts)


def split_go_batches(sql_text: str) -> list[str]:
    batches = re.split(r'^\s*GO\s*$', sql_text, flags=re.IGNORECASE | re.MULTILINE)
    return [b.strip() for b in batches if b.strip()]


def run_script(cursor: pyodbc.Cursor, path: Path) -> None:
    text = path.read_text(encoding='utf-8-sig')
    batches = split_go_batches(text)
    for idx, batch in enumerate(batches, start=1):
        try:
            cursor.execute(batch)
            while cursor.nextset():
                pass
        except pyodbc.Error as exc:
            print(f'[ERROR] {path.name} batch #{idx}: {exc}', file=sys.stderr)
            raise


def main() -> int:
    conn = pyodbc.connect(build_conn_str('master'), autocommit=True)
    try:
        cursor = conn.cursor()
        for name in SCRIPTS_IN_ORDER:
            script_path = SQL_DIR / name
            if not script_path.exists():
                print(f'[MISSING] {script_path}', file=sys.stderr)
                return 1
            print(f'Running {name}...')
            if name != '01_create_tables.sql':
                cursor.execute('USE RestaurantChainDB;')
            run_script(cursor, script_path)
            print(f'  OK: {name}')

        # Verify table count & key procedures/functions
        cursor.execute('USE RestaurantChainDB;')
        table_count = cursor.execute(
            "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'"
        ).fetchone()[0]
        proc_count = cursor.execute(
            "SELECT COUNT(*) FROM sys.procedures WHERE is_ms_shipped = 0"
        ).fetchone()[0]
        trig_count = cursor.execute(
            "SELECT COUNT(*) FROM sys.triggers WHERE is_ms_shipped = 0"
        ).fetchone()[0]
        func_count = cursor.execute(
            "SELECT COUNT(*) FROM sys.objects WHERE type IN ('FN', 'TF', 'IF') AND is_ms_shipped = 0"
        ).fetchone()[0]
        print(
            f'\nVerification: {table_count} tables, {trig_count} triggers, '
            f'{proc_count} procedures, {func_count} functions.'
        )
    finally:
        conn.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

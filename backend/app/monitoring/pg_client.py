import ipaddress
import socket
import time
from contextlib import contextmanager
from typing import Iterator, Optional

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.core.encryption import get_encryptor
from app.core.logging import redact_sensitive_text
from app.models.connection import DatabaseConnection
from app.schemas.connection import ConnectionTestResult


class SSRFBlockedError(ValueError):
    """Raised when a target host resolves to a restricted network address."""


def validate_target_host(host: str) -> None:
    """Resolve hostname and block cloud metadata, link-local, and restricted CIDRs."""
    settings = get_settings()
    cleaned = host.strip()
    if not cleaned:
        raise SSRFBlockedError("Database host cannot be empty")

    blocked_networks = [ipaddress.ip_network(cidr, strict=False) for cidr in settings.blocked_cidr_list]

    try:
        addr_infos = socket.getaddrinfo(cleaned, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        # Allow DNS failure to be handled cleanly by connection error path unless it's a literal IP
        try:
            ip_obj = ipaddress.ip_address(cleaned)
            addr_infos = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (str(ip_obj), 0))]
        except ValueError:
            return

    for info in addr_infos:
        ip_str = info[4][0].split("%")[0]
        ip_obj = ipaddress.ip_address(ip_str)

        for network in blocked_networks:
            if ip_obj in network:
                raise SSRFBlockedError(f"Connection target resolves to a blocked network range ({network})")

        if ip_obj.is_multicast or ip_obj.is_unspecified:
            raise SSRFBlockedError("Connection target resolves to an invalid multicast/unspecified address")

        if not settings.ssrf_allow_private_networks:
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                raise SSRFBlockedError(
                    "Private, loopback, and link-local database hosts are disabled by security policy"
                )


def _connect_pg(
    host: str,
    port: int,
    database_name: str,
    username: str,
    password: str,
    ssl_mode: str,
    connect_timeout: int,
    statement_timeout_ms: int,
    read_only: bool = True,
) -> psycopg.Connection:
    validate_target_host(host)
    conn = psycopg.connect(
        host=host,
        port=port,
        dbname=database_name,
        user=username,
        password=password,
        sslmode=ssl_mode,
        connect_timeout=connect_timeout,
        row_factory=dict_row,
        application_name="QueryLens",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(f"SET statement_timeout = {int(statement_timeout_ms)}")
            if read_only:
                cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        conn.commit()
    except Exception:
        conn.close()
        raise
    return conn


@contextmanager
def open_monitored_connection(
    connection: DatabaseConnection,
    statement_timeout_ms: Optional[int] = None,
    read_only: bool = True,
) -> Iterator[psycopg.Connection]:
    settings = get_settings()
    encryptor = get_encryptor()
    plaintext_password = encryptor.decrypt(connection.encrypted_password)
    timeout_ms = statement_timeout_ms or settings.monitor_statement_timeout_ms

    pg_conn = _connect_pg(
        host=connection.host,
        port=connection.port,
        database_name=connection.database_name,
        username=connection.username,
        password=plaintext_password,
        ssl_mode=connection.ssl_mode,
        connect_timeout=settings.monitor_connect_timeout_seconds,
        statement_timeout_ms=timeout_ms,
        read_only=read_only,
    )
    try:
        yield pg_conn
    finally:
        pg_conn.close()


def test_pg_credentials(
    host: str,
    port: int,
    database_name: str,
    username: str,
    password: str,
    ssl_mode: str,
) -> ConnectionTestResult:
    settings = get_settings()
    started = time.perf_counter()
    try:
        pg_conn = _connect_pg(
            host=host,
            port=port,
            database_name=database_name,
            username=username,
            password=password,
            ssl_mode=ssl_mode,
            connect_timeout=settings.monitor_connect_timeout_seconds,
            statement_timeout_ms=settings.monitor_statement_timeout_ms,
            read_only=True,
        )
    except SSRFBlockedError as exc:
        return ConnectionTestResult(success=False, status="error", error=str(exc))
    except Exception as exc:
        return ConnectionTestResult(
            success=False,
            status="error",
            error=redact_sensitive_text(str(exc)),
        )

    try:
        with pg_conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    version() AS pg_version,
                    current_database() AS database_name,
                    pg_encoding_to_char(encoding) AS server_encoding
                FROM pg_database
                WHERE datname = current_database()
                """
            )
            info = cur.fetchone() or {}

            pg_stat_available = False
            pg_stat_msg = "pg_stat_statements is not installed"
            try:
                cur.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'")
                if cur.fetchone() is not None:
                    cur.execute("SELECT 1 FROM pg_stat_statements LIMIT 1")
                    pg_stat_available = True
                    pg_stat_msg = "pg_stat_statements is enabled and readable"
            except Exception as ext_exc:
                pg_conn.rollback()
                pg_stat_msg = redact_sensitive_text(str(ext_exc))

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return ConnectionTestResult(
            success=True,
            status="connected",
            pg_version=info.get("pg_version"),
            database_name=info.get("database_name"),
            server_encoding=info.get("server_encoding"),
            pg_stat_statements_available=pg_stat_available,
            pg_stat_statements_message=pg_stat_msg,
            latency_ms=latency_ms,
        )
    except Exception as exc:
        return ConnectionTestResult(
            success=False,
            status="error",
            error=redact_sensitive_text(str(exc)),
        )
    finally:
        pg_conn.close()

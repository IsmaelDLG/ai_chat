import ssl
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects.postgresql.asyncpg import dialect

from app.dataaccess.db import build_connect_args, build_database_url


@pytest.mark.parametrize(
    ("db_host", "host", "port"),
    [
        ("db:5432", "db", 5432),
        (
            "example.postgres.database.azure.com",
            "example.postgres.database.azure.com",
            None,
        ),
    ],
)
def test_database_url_supports_special_characters(db_host, host, port):
    password = "p@ss:w/rd%40#?+ ñ"
    url = build_database_url(
        SimpleNamespace(
            db_user="us@er", db_password=password, db_host=db_host, db_name="chat"
        )
    )

    _, connect_args = dialect().create_connect_args(url)

    assert connect_args["user"] == "us@er"
    assert connect_args["password"] == password
    assert connect_args["host"] == host
    assert connect_args.get("port") == port
    assert connect_args["database"] == "chat"
    assert password not in str(url)


def test_connect_args_without_ssl_verification():
    assert build_connect_args(SimpleNamespace(db_ssl_verify=False)) == {}


def test_connect_args_validate_certificate_and_hostname():
    context = build_connect_args(SimpleNamespace(db_ssl_verify=True))["ssl"]

    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True

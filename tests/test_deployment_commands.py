import os
from uuid import uuid4

from sqlalchemy import select

from app.extensions import db
from app.models import Category, User


def test_init_db_is_repeatable_and_seeds_categories(app, mysql_transaction):
    runner = app.test_cli_runner()

    first = runner.invoke(args=["init-db"])
    second = runner.invoke(args=["init-db"])

    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    assert db.session.scalar(select(db.func.count(Category.id))) == 5


def test_create_admin_prompts_for_a_private_password(app, mysql_transaction):
    email = f"test-admin-{uuid4().hex}@example.com"
    result = app.test_cli_runner().invoke(
        args=["create-admin"],
        input=f"{email}\nPortfolioPass123!\nPortfolioPass123!\n",
    )

    assert result.exit_code == 0, result.output
    admin = db.session.execute(
        select(User).where(User.email == email)
    ).scalar_one()
    assert admin.role == "admin"
    assert admin.check_password("PortfolioPass123!")


def test_demo_seeder_refuses_hosted_database(app, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/database")
    result = app.test_cli_runner().invoke(args=["seed-demo"])

    assert result.exit_code != 0
    assert "disabled for hosted databases" in result.output


def test_product_uploads_fail_explicitly_when_storage_is_disabled(
    app, monkeypatch
):
    from io import BytesIO

    import pytest
    from werkzeug.datastructures import FileStorage

    from app.services.images import ImageValidationError, save_product_image

    monkeypatch.setitem(app.config, "UPLOADS_ENABLED", False)
    image = FileStorage(stream=BytesIO(b"image"), filename="product.jpg")

    with app.app_context(), pytest.raises(
        ImageValidationError, match="unavailable on this serverless deployment"
    ):
        save_product_image(image)


def test_neon_url_uses_psycopg_driver_in_a_fresh_process():
    import subprocess
    import sys

    environment = os.environ.copy()
    environment["DATABASE_URL"] = "postgresql://user:pass@example.invalid/db"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import config; "
                "assert config.Config.SQLALCHEMY_DATABASE_URI.drivername "
                "== 'postgresql+psycopg'"
            ),
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_model_tables_compile_for_postgresql():
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    for table in db.metadata.sorted_tables:
        CreateTable(table).compile(dialect=postgresql.dialect())

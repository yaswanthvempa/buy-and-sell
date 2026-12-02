import os

from sqlalchemy import URL, make_url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    _database_url = os.environ.get("DATABASE_URL")
    if _database_url:
        _database_url = make_url(_database_url)
        if _database_url.drivername in {"postgres", "postgresql"}:
            _database_url = _database_url.set(drivername="postgresql+psycopg")
        SQLALCHEMY_DATABASE_URI = _database_url
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    else:
        SQLALCHEMY_DATABASE_URI = URL.create(
            "mysql+mysqlconnector",
            username=os.environ.get("DB_USER", "root"),
            password=os.environ.get("DB_PASSWORD", ""),
            host=os.environ.get("DB_HOST", "localhost"),
            port=int(os.environ.get("DB_PORT", "3306")),
            database=os.environ.get("DB_NAME", "buy_and_sell"),
        )
        SQLALCHEMY_ENGINE_OPTIONS = {
            "connect_args": {"use_pure": True},
            "pool_pre_ping": True,
        }
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("VERCEL") == "1"
        or os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    )
    REMEMBER_COOKIE_HTTPONLY = True
    UPLOAD_FOLDER = os.path.join(
        os.path.dirname(__file__), "app", "static", "uploads"
    )
    UPLOADS_ENABLED = os.environ.get("VERCEL") != "1"
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

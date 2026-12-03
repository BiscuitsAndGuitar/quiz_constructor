from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


def is_test_database_url(value: str | None) -> bool:
    """Проверяет адрес без подключения к базе и без чтения окружения."""
    if not value:
        return False
    try:
        url = make_url(value)
    except (ArgumentError, ValueError, TypeError):
        return False
    # dbname и service могут подменить базу из пути в параметрах psycopg.
    if 'dbname' in url.query or 'service' in url.query:
        return False
    return (url.drivername in {'postgresql', 'postgresql+psycopg'}
            and bool(url.database) and url.database.endswith('_test'))

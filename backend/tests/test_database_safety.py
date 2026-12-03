import pytest

from database_safety import is_test_database_url


@pytest.mark.parametrize('url, allowed', [
    ('postgresql+psycopg://postgres:password@localhost/quiz_constructor', False),
    ('postgresql+psycopg://postgres:password@localhost/quiz_constructor_test', True),
    ('postgresql://postgres:password@localhost/quiz_constructor_test', True),
    ('', False),
    (None, False),
    ('postgresql+psycopg://postgres:password@localhost', False),
    ('postgresql+psycopg://postgres:password@localhost/', False),
    ('postgresql+psycopg://postgres@localhost/quiz_test_backup', False),
    ('not a database URL', False),
    ('postgresql+psycopg://postgres@localhost/quiz_test?dbname=quiz_constructor', False),
    ('postgresql+psycopg://postgres@localhost/quiz_test?service=production', False),
])
def test_database_name_guard(url, allowed):
    assert is_test_database_url(url) is allowed

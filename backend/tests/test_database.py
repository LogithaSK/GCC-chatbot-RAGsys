
# backend/tests/test_database.py

def test_database_configuration():
    from config import MYSQL_DATABASE

    assert MYSQL_DATABASE

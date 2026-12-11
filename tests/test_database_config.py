from sqlalchemy.engine import make_url

from config import Settings


def test_derived_database_url_escapes_special_characters():
    settings = Settings(
        db_user="labx_user",
        db_password="password@with:/reserved",
        db_host="database.local",
        db_port=5432,
        db_name="labx",
    )

    url = make_url(settings.get_database_url())

    assert url.host == "database.local"
    assert url.port == 5432
    assert url.username == "labx_user"
    assert url.password == "password@with:/reserved"
    assert url.database == "labx"

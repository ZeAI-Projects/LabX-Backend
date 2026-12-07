"""Use non-production placeholder DB settings during app import in tests."""

import os

for _key, _value in {
    "DB_USER": "test_user",
    "DB_PASSWORD": "test_password",
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "5432",
    "DB_NAME": "test_database",
}.items():
    os.environ.setdefault(_key, _value)

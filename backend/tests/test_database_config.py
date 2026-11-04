"""Provider URL compatibility without making any database connections."""
import pytest
from app import create_app
from app.extensions import db


@pytest.mark.parametrize('scheme', ['postgres', 'postgresql', 'postgresql+psycopg'])
def test_provider_urls_use_installed_driver(scheme):
    app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI':
                      f'{scheme}://example:example@localhost/example?sslmode=require'})
    with app.app_context():
        assert db.engine.url.drivername == 'postgresql+psycopg'
        assert db.engine.url.query['sslmode'] == 'require'
        assert db.engine.url.password == 'example'
        db.engine.dispose()

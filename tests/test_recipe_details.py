import pytest
from app import app


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def test_recipe_detail_page_returns_200(client):
    response = client.get('/recipe/1')
    assert response.status_code == 200

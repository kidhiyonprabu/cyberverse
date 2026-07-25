import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app


def test_index_page():
    client = app.test_client()
    response = client.get('/')
    assert response.status_code == 200


def test_register_and_login():
    client = app.test_client()
    # register
    resp = client.post('/register', data={'username':'testuser','email':'t@t.com','password':'pass'}, follow_redirects=True)
    assert resp.status_code == 200
    # login
    resp = client.post('/login', data={'username':'testuser','password':'pass'}, follow_redirects=True)
    assert resp.status_code == 200

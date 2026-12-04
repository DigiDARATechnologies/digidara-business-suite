"""Manual smoke against an isolated Nginx/Gunicorn stack; never production.

Requires explicit PHASE_B_SMOKE_URL and test-only seed credentials in the
container environment. Prints statuses only, never returned credentials.
"""
import datetime
import os

import jwt
import requests

from config import Config


def main():
    assert Config.ENVIRONMENT == 'testing' and Config.DB_NAME == 'people_phase_b_smoke'
    base = os.environ['PHASE_B_SMOKE_URL']
    assert base == 'http://frontend'
    client = requests.Session()
    client.trust_env = False

    def request(method, path, expected, **kwargs):
        response = client.request(method, base + path, timeout=10, **kwargs)
        assert response.status_code == expected, (path, response.status_code)
        print(f'{method} {path}: {response.status_code}')
        return response

    request('GET', '/', 200)
    session = request('POST', '/api/login', 200,
        json={'email': Config.ADMIN_EMAIL, 'password': Config.ADMIN_PASSWORD}).json()
    request('GET', '/api/session', 200, headers={'Authorization': 'Bearer ' + session['token']})
    claims = jwt.decode(session['token'], Config.JWT_SECRET, algorithms=['HS256'], options={'verify_aud': False})
    claims['exp'] = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=1)
    expired = jwt.encode(claims, Config.JWT_SECRET, algorithm='HS256')
    request('GET', '/api/session', 401, headers={'Authorization': 'Bearer ' + expired})
    replacement = request('POST', '/api/refresh-token', 200,
        json={'refresh_token': session['refresh_token']}).json()
    assert replacement['refresh_token'] != session['refresh_token']
    request('GET', '/api/session', 200, headers={'Authorization': 'Bearer ' + replacement['token']})
    request('POST', '/api/logout', 200, json={'refresh_token': replacement['refresh_token']})
    request('POST', '/api/refresh-token', 401, json={'refresh_token': replacement['refresh_token']})
    request('GET', '/api/session', 401, headers={'Authorization': 'Bearer ' + replacement['token']})
    print('Isolated runtime session smoke passed (9 HTTP checks).')


if __name__ == '__main__':
    main()

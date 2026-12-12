import functools
import json

from asgiref.sync import async_to_sync
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.messaging.views import ReadAllowance

JSON = "application/json"
NOT_AUTHENTICATED = {"code": "not_authenticated"}
NOT_FOUND = {"code": "not_found"}
MISSING_ID = "00000000-0000-4000-8000-000000000001"
CONVERSATIONS = "/api/v1/conversations/"
UNREAD = "/api/v1/me/unread-conversations/"


def conversation_url(conversation_id):
    return f"{CONVERSATIONS}{conversation_id}/"


def messages_url(conversation_id):
    return f"{CONVERSATIONS}{conversation_id}/messages/"


def read_url(conversation_id):
    return f"{CONVERSATIONS}{conversation_id}/read/"


def logged_in(user, **extra):
    client = Client(**extra)
    client.force_login(user)
    return client


def post_json(client, url, body, **extra):
    content = body if isinstance(body, (str, bytes)) else json.dumps(body)
    return client.post(url, content, content_type=JSON, **extra)


def messaging_queries(captured):
    return [query for query in captured if "messaging_" in query["sql"]]


def queries_of(action):
    with CaptureQueriesContext(connection) as captured:
        response = action()
    return response, captured


def snapshot(response):
    # Todo lo que un cliente podría usar para distinguir dos respuestas
    return (
        response.status_code,
        response.content,
        tuple(
            sorted((name.lower(), value) for name, value in response.headers.items())
        ),
    )


class FakeTimer:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def use_timer(monkeypatch):
    timer = FakeTimer()
    # staticmethod: una función normal recibiría la instancia como primer argumento
    monkeypatch.setattr(ReadAllowance, "timer", staticmethod(timer))
    return timer


def scenario(function):
    # Un escenario asíncrono por test, sin pytest-asyncio
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        async_to_sync(function)(*args, **kwargs)

    return wrapper

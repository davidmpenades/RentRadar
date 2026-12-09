import pytest
from django.conf import settings
from django.contrib.auth import authenticate
from django.test import RequestFactory

from apps.users.backends import EmailPasswordBackend
from apps.users.models import User

pytestmark = pytest.mark.django_db

EMAIL = "ana@correo.es"
PASSWORD = "vela roja en el puerto"


def create(**fields):
    user = User.objects.create(email=EMAIL, **fields)
    user.set_password(PASSWORD)
    user.save()
    return user


def test_it_is_the_only_authentication_backend():
    assert settings.AUTHENTICATION_BACKENDS == [
        "apps.users.backends.EmailPasswordBackend"
    ]


def test_an_inactive_account_is_returned_only_with_its_password():
    inactive = create(is_active=False)
    request = RequestFactory().post("/")

    assert authenticate(request, email=EMAIL, password=PASSWORD) == inactive
    assert authenticate(request, email=EMAIL, password="otra contraseña") is None


def test_get_user_returns_only_active_accounts():
    inactive = create(is_active=False)
    backend = EmailPasswordBackend()

    assert backend.get_user(inactive.pk) is None

    inactive.is_active = True
    inactive.save()
    assert backend.get_user(inactive.pk) == inactive


def test_an_inactive_account_has_no_permissions():
    staff = create(is_active=False, is_staff=True, is_superuser=True)

    assert EmailPasswordBackend().has_perm(staff, "users.change_user") is False

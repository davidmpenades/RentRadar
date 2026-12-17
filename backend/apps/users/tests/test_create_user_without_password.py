import pytest
from django.contrib.auth import authenticate

from apps.core.errors import DomainValidationError
from apps.users.services import create_user_without_password

pytestmark = pytest.mark.django_db


def test_the_account_is_active_ordinary_and_cannot_sign_in():
    user = create_user_without_password(email="Demo@Example.COM")

    assert user.email == "demo@example.com"
    assert user.is_active
    assert not user.is_staff
    assert not user.is_superuser
    assert not user.has_usable_password()
    assert authenticate(email=user.email, password="") is None


def test_a_taken_email_is_refused_with_the_usual_error():
    create_user_without_password(email="demo@example.com")

    with pytest.raises(DomainValidationError) as error:
        create_user_without_password(email="DEMO@example.com")

    assert "email" in error.value.error_dict

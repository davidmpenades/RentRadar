import pytest
from django.contrib import admin
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Permission
from django.core import mail
from django.test import Client
from django.urls import reverse

from apps.users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "vela roja en el puerto"
LIST_URL = "/backoffice/users/user/"
LOGIN_URL = "/backoffice/login/"
SESSION_URL = "/api/v1/auth/session/"
API_LOGIN_URL = "/api/v1/auth/login/"
TOKEN = "a1B2c3D4" * 4


def make(email, **fields):
    return User.objects.create(email=email, password=make_password(PASSWORD), **fields)


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def boss():
    return make("jefe@correo.es", is_staff=True, is_superuser=True)


@pytest.fixture
def pending():
    return make("nueva@correo.es", is_active=False)


def change_url(user):
    return f"{LIST_URL}{user.pk}/change/"


def approve(client, *users):
    return client.post(
        LIST_URL,
        {"action": "approve", "_selected_action": [user.pk for user in users]},
    )


def staff_with(*codenames):
    staff = make("personal@correo.es", is_staff=True)
    staff.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    return staff


# --- Dirección y alcance ------------------------------------------------------


def test_the_panel_lives_at_backoffice_and_the_default_address_is_404():
    assert reverse("admin:index") == "/backoffice/"
    assert Client().get("/admin/").status_code == 404
    assert Client().get("/admin/login/").status_code == 404


def test_the_only_model_in_the_panel_is_the_account():
    assert set(admin.site._registry) == {User}


# --- Permisos -----------------------------------------------------------------


def test_an_anonymous_visitor_is_sent_to_the_panel_login():
    for url in ("/backoffice/", LIST_URL):
        response = Client().get(url)

        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_URL)


def test_an_account_that_is_not_staff_is_sent_to_the_panel_login():
    response = logged_in(make("ana@correo.es")).get(LIST_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)


def test_staff_without_permissions_sees_the_panel_but_not_the_accounts(pending):
    client = logged_in(make("personal@correo.es", is_staff=True))

    index = client.get("/backoffice/")
    listing = client.get(LIST_URL)
    detail = client.get(change_url(pending))

    assert index.status_code == 200
    assert LIST_URL not in index.content.decode()
    assert listing.status_code == 403
    assert detail.status_code == 403


def test_a_superuser_sees_the_list_with_email_state_and_date(boss, pending):
    response = logged_in(boss).get(LIST_URL)

    body = response.content.decode()
    assert response.status_code == 200
    assert pending.email in body
    assert "column-is_active" in body
    assert "column-date_joined" in body


def test_pending_accounts_come_first(boss):
    make("a-activa@correo.es")
    make("z-pendiente@correo.es", is_active=False)

    body = logged_in(boss).get(LIST_URL).content.decode()

    assert body.index("z-pendiente@correo.es") < body.index("a-activa@correo.es")


def test_the_list_filters_by_active_and_searches_by_email(boss, pending):
    active = make("ana@correo.es")
    client = logged_in(boss)

    only_pending = client.get(LIST_URL, {"is_active__exact": "0"}).content.decode()
    searched = client.get(LIST_URL, {"q": "ana@"}).content.decode()

    assert pending.email in only_pending
    assert active.email not in only_pending
    assert active.email in searched
    assert pending.email not in searched


def test_a_pending_account_cannot_enter_the_panel():
    boss = make("jefe@correo.es", is_staff=True, is_superuser=True, is_active=False)
    client = Client()

    response = client.post(
        LOGIN_URL,
        {"username": boss.email, "password": PASSWORD, "next": "/backoffice/"},
    )

    assert response.status_code == 200
    assert "_auth_user_id" not in client.session
    assert client.get(LIST_URL).status_code == 302


# --- Acciones y edición -------------------------------------------------------


def test_the_approve_action_activates_the_selected_accounts_without_email(boss):
    first = make("uno@correo.es", is_active=False)
    second = make("dos@correo.es", is_active=False)
    untouched = make("tres@correo.es", is_active=False)

    response = approve(logged_in(boss), first, second)

    assert response.status_code == 302
    for user in (first, second):
        user.refresh_from_db()
        assert user.is_active is True
    untouched.refresh_from_db()
    assert untouched.is_active is False
    assert mail.outbox == []


def test_an_approved_account_can_log_in_through_the_api(boss, pending):
    approve(logged_in(boss), pending)

    response = Client().post(
        API_LOGIN_URL,
        {"email": pending.email, "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == 200


def test_without_the_change_permission_the_approve_action_does_nothing(pending):
    client = logged_in(staff_with("view_user"))

    page = client.get(LIST_URL)
    forced = client.post(
        LIST_URL,
        {"action": "approve", "_selected_action": [pending.pk], "index": 0},
    )

    assert page.status_code == 200
    assert 'value="approve"' not in page.content.decode()
    assert 'value="approve"' not in forced.content.decode()
    assert forced.status_code == 200
    pending.refresh_from_db()
    assert pending.is_active is False


def test_staff_with_the_change_permission_is_offered_the_action():
    client = logged_in(staff_with("view_user", "change_user"))

    assert 'value="approve"' in client.get(LIST_URL).content.decode()


def test_the_standard_delete_action_is_never_offered_not_even_to_a_superuser(
    boss, pending
):
    body = logged_in(boss).get(LIST_URL).content.decode()

    assert 'value="delete_selected"' not in body


def test_the_standard_delete_page_is_closed_to_everyone_and_nothing_is_added(
    boss, pending
):
    for user in (boss, staff_with("view_user", "change_user", "delete_user")):
        client = logged_in(user)

        assert client.get("/backoffice/users/user/add/").status_code == 403
        assert client.get(f"{LIST_URL}{pending.pk}/delete/").status_code == 403
        assert (
            client.post(f"{LIST_URL}{pending.pk}/delete/", {"post": "yes"}).status_code
            == 403
        )
    assert User.objects.filter(pk=pending.pk).exists()


def test_only_is_active_is_editable_in_the_form(boss, pending):
    response = logged_in(boss).get(change_url(pending))

    assert list(response.context["adminform"].form.fields) == ["is_active"]


def test_other_posted_fields_are_ignored(boss, pending):
    logged_in(boss).post(
        change_url(pending),
        {
            "is_active": "on",
            "is_staff": "on",
            "is_superuser": "on",
            "email": "otro@correo.es",
            "password": "x",
            "_save": "Guardar",
        },
    )

    pending.refresh_from_db()
    assert pending.is_active is True
    assert pending.is_staff is False
    assert pending.is_superuser is False
    assert pending.email == "nueva@correo.es"
    assert pending.password == make_password(
        PASSWORD, salt=pending.password.split("$")[1]
    )


def test_withdrawing_the_approval_closes_the_open_session(boss):
    member = make("ana@correo.es")
    member_client = logged_in(member)
    assert member_client.get(SESSION_URL).json() == {"user": {"email": member.email}}

    logged_in(boss).post(change_url(member), {"_save": "Guardar"})

    member.refresh_from_db()
    assert member.is_active is False
    assert member_client.get(SESSION_URL).json() == {"user": None}
    login = Client().post(
        API_LOGIN_URL,
        {"email": member.email, "password": PASSWORD},
        content_type="application/json",
    )
    assert login.status_code == 400
    assert login.json()["params"] == {"non_field": ["account_inactive"]}


# --- CSRF ---------------------------------------------------------------------


def test_a_post_to_the_panel_without_a_token_is_rejected(boss, pending):
    client = Client(enforce_csrf_checks=True)
    client.force_login(boss)

    response = approve(client, pending)

    assert response.status_code == 403
    pending.refresh_from_db()
    assert pending.is_active is False

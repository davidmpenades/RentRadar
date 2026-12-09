import pytest
from django.contrib import admin
from django.http import HttpResponse
from django.urls import URLResolver, get_resolver, include, path
from django.views import View
from rest_framework import viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.routers import SimpleRouter
from rest_framework.views import APIView

from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.users.views import LoginView, LogoutView, RegisterView

UNSAFE_METHODS = ("post", "put", "patch", "delete")
ADMIN_APP = "admin"


def callbacks(patterns):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            # El panel de Django tiene su propio CSRF y se prueba aparte
            if pattern.app_name == ADMIN_APP:
                continue
            yield from callbacks(pattern.url_patterns)
        else:
            yield pattern.callback


def unsafe_methods_served(callback):
    view_class = callback.view_class
    # as_view() puede cambiar los métodos admitidos sin tocar la clase
    names = callback.view_initkwargs.get(
        "http_method_names", view_class.http_method_names
    )
    return [m for m in UNSAFE_METHODS if m in names and hasattr(view_class, m)]


def check_views(patterns):
    checked, unguarded = [], []
    for callback in callbacks(patterns):
        view_class = getattr(callback, "view_class", None)
        # De una función no se sabe qué métodos atiende: no puede darse por segura
        if view_class is None:
            unguarded.append(callback)
        elif unsafe_methods_served(callback):
            checked.append(view_class)
            if not issubclass(view_class, CsrfEnforcedMixin):
                unguarded.append(view_class)
    return checked, unguarded


def served_by_csrf_first_authentication(patterns):
    # La autenticación no comprueba el token: si el mixin no lo hace, nadie lo hace
    misconfigured = []
    for callback in callbacks(patterns):
        view_class = getattr(callback, "view_class", None)
        if view_class is None:
            continue
        kwargs = callback.view_initkwargs
        classes = kwargs.get(
            "authentication_classes", view_class.authentication_classes
        )
        if not any(issubclass(cls, SessionAfterCsrfAuthentication) for cls in classes):
            continue
        before = kwargs.get(
            "csrf_before_authentication",
            getattr(view_class, "csrf_before_authentication", False),
        )
        if before is not True or not issubclass(view_class, CsrfEnforcedMixin):
            misconfigured.append(view_class)
    return misconfigured


def resolvers_skipped(patterns):
    return [
        pattern.app_name
        for pattern in patterns
        if isinstance(pattern, URLResolver) and pattern.app_name == ADMIN_APP
    ]


def project_patterns():
    return get_resolver("config.urls").url_patterns


def test_every_project_view_that_changes_state_has_the_explicit_csrf_check():
    _, unguarded = check_views(project_patterns())

    assert unguarded == []


def test_the_walk_skips_only_the_admin_resolver():
    patterns = project_patterns()

    assert resolvers_skipped(patterns) == [ADMIN_APP]
    assert [
        pattern.app_name
        for pattern in patterns
        if isinstance(pattern, URLResolver) and pattern.app_name
    ] == [ADMIN_APP]


def test_the_walk_reaches_the_registration_view():
    checked, _ = check_views(project_patterns())

    assert RegisterView in checked


def test_the_walk_reaches_the_logout_view():
    checked, _ = check_views(project_patterns())

    assert LogoutView in checked


def test_the_walk_reaches_the_login_view():
    checked, _ = check_views(project_patterns())

    assert LoginView in checked


def test_every_project_view_with_the_csrf_first_authentication_declares_it():
    assert served_by_csrf_first_authentication(project_patterns()) == []


def test_the_walk_reaches_the_photo_upload_view_and_it_is_guarded():
    from apps.photos.views import AssetPhotoListView

    checked, unguarded = check_views(project_patterns())

    assert AssetPhotoListView in checked
    assert AssetPhotoListView not in unguarded


def test_the_photo_upload_view_declares_the_csrf_first_authentication():
    from apps.photos.views import AssetPhotoListView

    assert issubclass(AssetPhotoListView, CsrfEnforcedMixin)
    assert AssetPhotoListView.csrf_before_authentication is True
    assert any(
        issubclass(cls, SessionAfterCsrfAuthentication)
        for cls in AssetPhotoListView.authentication_classes
    )
    assert AssetPhotoListView not in served_by_csrf_first_authentication(
        project_patterns()
    )


def test_the_walk_reaches_the_photo_preview_view_and_it_is_guarded():
    from apps.photos.views import AssetPhotoPreviewView

    checked, unguarded = check_views(project_patterns())

    assert AssetPhotoPreviewView in checked
    assert AssetPhotoPreviewView not in unguarded


def test_the_photo_preview_view_declares_the_csrf_first_authentication():
    from apps.photos.views import AssetPhotoPreviewView

    assert issubclass(AssetPhotoPreviewView, CsrfEnforcedMixin)
    assert AssetPhotoPreviewView.csrf_before_authentication is True
    assert any(
        issubclass(cls, SessionAfterCsrfAuthentication)
        for cls in AssetPhotoPreviewView.authentication_classes
    )
    assert AssetPhotoPreviewView not in served_by_csrf_first_authentication(
        project_patterns()
    )


def test_the_walk_reaches_the_photo_delete_view_and_it_is_guarded():
    from apps.photos.views import AssetPhotoView

    checked, unguarded = check_views(project_patterns())

    assert AssetPhotoView in checked
    assert AssetPhotoView not in unguarded


def test_the_photo_delete_view_declares_the_csrf_first_authentication():
    from apps.photos.views import AssetPhotoView

    assert issubclass(AssetPhotoView, CsrfEnforcedMixin)
    assert AssetPhotoView.csrf_before_authentication is True
    assert any(
        issubclass(cls, SessionAfterCsrfAuthentication)
        for cls in AssetPhotoView.authentication_classes
    )
    assert AssetPhotoView not in served_by_csrf_first_authentication(project_patterns())


# Vistas sintéticas: prueban la guarda sin tocar el URLconf real


class Anonymous:
    authentication_classes = []
    permission_classes = []


class UnguardedPost(Anonymous, APIView):
    def post(self, request):
        return HttpResponse()


class UnguardedDelete(Anonymous, APIView):
    def delete(self, request):
        return HttpResponse()


class GuardedPost(Anonymous, CsrfEnforcedMixin, APIView):
    def post(self, request):
        return HttpResponse()


class ReadOnly(Anonymous, APIView):
    def get(self, request):
        return HttpResponse()


class HandlerNotListed(Anonymous, APIView):
    http_method_names = ["get"]

    def get(self, request):
        return HttpResponse()

    def post(self, request):
        return HttpResponse()


class DjangoPost(View):
    def post(self, request):
        return HttpResponse()


def function_view(request):
    return HttpResponse()


class GuardedViewSet(Anonymous, CsrfEnforcedMixin, viewsets.ViewSet):
    def create(self, request):
        return HttpResponse()


def test_the_guard_flags_a_state_changing_view_without_the_mixin():
    _, unguarded = check_views([path("a/", UnguardedPost.as_view())])

    assert unguarded == [UnguardedPost]


def test_the_guard_looks_inside_nested_includes():
    patterns = [
        path(
            "outer/",
            include([path("inner/", include([path("b/", UnguardedDelete.as_view())]))]),
        )
    ]

    _, unguarded = check_views(patterns)

    assert unguarded == [UnguardedDelete]


def test_the_guard_flags_a_plain_django_view_that_accepts_post():
    _, unguarded = check_views([path("a/", DjangoPost.as_view())])

    assert unguarded == [DjangoPost]


def test_the_guard_flags_a_function_view_it_cannot_inspect():
    _, unguarded = check_views([path("a/", function_view)])

    assert unguarded == [function_view]


def test_the_guard_flags_a_viewset_even_with_the_mixin():
    # Una ViewSet no expone view_class: sin poder inspeccionarla no se da por segura
    router = SimpleRouter()
    router.register("things", GuardedViewSet, basename="things")

    _, unguarded = check_views(router.urls)

    assert [callback.cls for callback in unguarded] == [GuardedViewSet]


def test_the_guard_accepts_views_with_the_mixin_or_without_unsafe_methods():
    patterns = [
        path("guarded/", GuardedPost.as_view()),
        path("read-only/", ReadOnly.as_view()),
        path("not-listed/", HandlerNotListed.as_view()),
        path("narrowed/", UnguardedPost.as_view(http_method_names=["get"])),
    ]

    checked, unguarded = check_views(patterns)

    assert unguarded == []
    assert checked == [GuardedPost]


class CsrfFirstAuthentication:
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = []


class WithoutTheAttribute(CsrfFirstAuthentication, CsrfEnforcedMixin, APIView):
    def get(self, request):
        return HttpResponse()


class AttributeOff(CsrfFirstAuthentication, CsrfEnforcedMixin, APIView):
    csrf_before_authentication = False

    def get(self, request):
        return HttpResponse()


class WithoutTheMixin(CsrfFirstAuthentication, APIView):
    csrf_before_authentication = True

    def get(self, request):
        return HttpResponse()


class CsrfFirstReadOnly(CsrfFirstAuthentication, CsrfEnforcedMixin, APIView):
    csrf_before_authentication = True

    def get(self, request):
        return HttpResponse()


class PlainSession(CsrfEnforcedMixin, APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = []

    def get(self, request):
        return HttpResponse()


@pytest.mark.parametrize("view", [WithoutTheAttribute, AttributeOff, WithoutTheMixin])
def test_the_authentication_guard_flags_a_view_that_does_not_check_first(view):
    misconfigured = served_by_csrf_first_authentication([path("a/", view.as_view())])

    assert misconfigured == [view]


def test_the_authentication_guard_flags_even_a_view_with_only_safe_methods():
    patterns = [path("a/", WithoutTheAttribute.as_view(http_method_names=["get"]))]

    assert served_by_csrf_first_authentication(patterns) == [WithoutTheAttribute]


def test_the_authentication_guard_sees_the_attribute_switched_off_in_as_view():
    patterns = [path("a/", CsrfFirstReadOnly.as_view(csrf_before_authentication=False))]

    assert served_by_csrf_first_authentication(patterns) == [CsrfFirstReadOnly]


def test_the_authentication_guard_sees_the_authentication_set_in_as_view():
    patterns = [
        path(
            "a/",
            PlainSession.as_view(
                authentication_classes=[SessionAfterCsrfAuthentication]
            ),
        )
    ]

    assert served_by_csrf_first_authentication(patterns) == [PlainSession]


def test_the_authentication_guard_looks_inside_nested_includes():
    patterns = [path("outer/", include([path("b/", AttributeOff.as_view())]))]

    assert served_by_csrf_first_authentication(patterns) == [AttributeOff]


def test_the_authentication_guard_accepts_the_declared_view_and_other_sessions():
    patterns = [
        path("ok/", CsrfFirstReadOnly.as_view()),
        path("plain/", PlainSession.as_view()),
    ]

    assert served_by_csrf_first_authentication(patterns) == []


def test_the_walk_still_flags_an_unguarded_view_next_to_the_admin():
    patterns = [
        path("backoffice/", admin.site.urls),
        path("x/", include([path("y/", UnguardedPost.as_view())])),
    ]

    _, unguarded = check_views(patterns)

    assert unguarded == [UnguardedPost]

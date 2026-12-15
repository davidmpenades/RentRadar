import logging
import re

from django.contrib import admin, messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse

from apps.photos.storage import photo_storage
from apps.users import deletion_texts
from apps.users.deletion import (
    AccountGone,
    StaffAccount,
    delete_account,
    deletion_summary,
    is_protected_account,
)
from apps.users.deletion_texts import deletion_lines, kept_line, result_message
from apps.users.models import User

logger = logging.getLogger(__name__)

# El panel solo sirve para aprobar cuentas: los grupos no se gestionan aquí
admin.site.unregister(Group)

# Los identificadores caben en un entero de 4 bytes; el bloqueo de la cuenta lo exige
ACCOUNT_ID = re.compile(r"[0-9]{1,10}", re.ASCII)
MAX_ACCOUNT_ID = 2**31


def _account_id(raw):
    if ACCOUNT_ID.fullmatch(raw) is None or int(raw) >= MAX_ACCOUNT_ID:
        return None
    return int(raw)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "date_joined")
    list_filter = ("is_active",)
    search_fields = ("email",)
    # Las pendientes primero: False va antes que True
    ordering = ("is_active", "-date_joined")
    fields = (
        "email",
        "is_active",
        "is_staff",
        "is_superuser",
        "date_joined",
        "last_login",
    )
    # Solo is_active se edita: lo demás pasa por los servicios o por consola
    readonly_fields = (
        "email",
        "is_staff",
        "is_superuser",
        "date_joined",
        "last_login",
    )
    actions = ["approve", "delete_account"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        # Sin esto Django ofrecería su borrado, que las claves protegidas pararían
        return False

    def has_delete_account_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    @admin.action(description=deletion_texts.ACTION, permissions=["delete_account"])
    def delete_account(self, request, queryset):
        chosen = list(queryset.values_list("pk", flat=True)[:2])
        if len(chosen) != 1:
            self.message_user(request, deletion_texts.TOO_MANY, level=messages.ERROR)
            return None
        return HttpResponseRedirect(self._delete_account_url(chosen[0]))

    def changelist_view(self, request, extra_context=None):
        # Django contesta a una selección vacía antes de llamar a la acción
        if (
            request.method == "POST"
            and request.POST.get("action") == "delete_account"
            and not request.POST.getlist(admin.helpers.ACTION_CHECKBOX_NAME)
            and self.has_delete_account_permission(request)
        ):
            self.message_user(
                request, deletion_texts.NOTHING_SELECTED, level=messages.ERROR
            )
            return HttpResponseRedirect(request.path)
        return super().changelist_view(request, extra_context)

    def get_urls(self):
        return [
            path(
                "<path:object_id>/delete-account/",
                self.admin_site.admin_view(self.delete_account_view),
                name="users_user_delete_account",
            ),
            *super().get_urls(),
        ]

    def render_change_form(
        self, request, context, add=False, change=False, form_url="", obj=None
    ):
        can_delete = bool(
            obj is not None
            and self.has_delete_account_permission(request)
            and not is_protected_account(
                is_staff=obj.is_staff, is_superuser=obj.is_superuser
            )
        )
        context.update(
            can_delete_account=can_delete,
            delete_account_label=deletion_texts.ACTION,
            delete_account_url=self._delete_account_url(obj.pk) if can_delete else "",
        )
        return super().render_change_form(request, context, add, change, form_url, obj)

    def _delete_account_url(self, account_id):
        return reverse("admin:users_user_delete_account", args=[account_id])

    def _back_to_list(self):
        return HttpResponseRedirect(reverse("admin:users_user_changelist"))

    def delete_account_view(self, request, object_id):
        if not self.has_delete_account_permission(request):
            raise PermissionDenied
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        account_id = _account_id(object_id)
        if account_id is None:
            return self._refuse(request, deletion_texts.GONE)
        if request.method == "POST":
            return self._confirmed(request, account_id)
        return self._confirmation_page(request, account_id)

    def _refuse(self, request, text):
        self.message_user(request, text, level=messages.ERROR)
        return self._back_to_list()

    def _confirmation_page(self, request, account_id):
        try:
            summary = deletion_summary(user_id=account_id)
        except AccountGone:
            return self._refuse(request, deletion_texts.GONE)
        except StaffAccount:
            return self._refuse(request, deletion_texts.STAFF)
        back_url = reverse("admin:users_user_change", args=[account_id])
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": deletion_texts.TITLE,
            "email": summary.email,
            "account_label": str(User(pk=account_id)),
            "will_delete": deletion_texts.WILL_DELETE,
            "lines": deletion_lines(summary),
            "kept": kept_line(summary.conversations_kept),
            "notice": deletion_texts.FIGURES_NOTICE,
            "reminder": deletion_texts.REMINDER,
            "confirm": deletion_texts.CONFIRM,
            "cancel": deletion_texts.CANCEL,
            "back_url": back_url,
        }
        return TemplateResponse(
            request, "admin/users/user/delete_account.html", context
        )

    def _confirmed(self, request, account_id):
        try:
            failed_files = delete_account(
                user_id=account_id, actor_id=request.user.pk, storage=photo_storage()
            )
        except AccountGone:
            return self._refuse(request, deletion_texts.GONE)
        except StaffAccount:
            return self._refuse(request, deletion_texts.STAFF)
        except DatabaseError as error:
            # Solo la clase: el mensaje del error puede traer el correo o el texto
            logger.error("account deletion failed: %s", type(error).__name__)
            return self._refuse(request, deletion_texts.FAILURE)
        level = messages.WARNING if failed_files else messages.SUCCESS
        self.message_user(request, result_message(failed_files), level=level)
        return self._back_to_list()

    @admin.action(
        description="Aprobar las cuentas seleccionadas", permissions=["change"]
    )
    def approve(self, request, queryset):
        approved = queryset.filter(is_active=False).update(is_active=True)
        self.message_user(
            request, f"Cuentas aprobadas: {approved}.", level=messages.SUCCESS
        )

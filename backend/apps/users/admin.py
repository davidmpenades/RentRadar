from django.contrib import admin, messages
from django.contrib.auth.models import Group

from apps.users.models import User

# El panel solo sirve para aprobar cuentas: los grupos no se gestionan aquí
admin.site.unregister(Group)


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
    actions = ["approve"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(
        description="Aprobar las cuentas seleccionadas", permissions=["change"]
    )
    def approve(self, request, queryset):
        approved = queryset.filter(is_active=False).update(is_active=True)
        self.message_user(
            request, f"Cuentas aprobadas: {approved}.", level=messages.SUCCESS
        )

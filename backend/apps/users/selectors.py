from apps.users.models import User


def notice_recipients():
    # El responsable es quien tiene todos los permisos y puede entrar
    return list(
        User.objects.filter(is_superuser=True, is_active=True)
        .order_by("email")
        .values_list("email", flat=True)
    )

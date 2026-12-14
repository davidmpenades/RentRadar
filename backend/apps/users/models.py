import unicodedata

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower

from apps.core.text import reject_control_characters


class UserManager(BaseUserManager):
    @classmethod
    def normalize_email(cls, email):
        email = email.strip()
        email = unicodedata.normalize("NFKC", email)
        return email.lower()

    def get_by_natural_key(self, email):
        return super().get_by_natural_key(self.normalize_email(email))

    def create_user(self, *, email, password):
        # Import diferido: services importa User de este módulo
        from apps.users import services

        return services.create_user(email=email, password=password)

    def create_superuser(self, *, email, password):
        # Import diferido: services importa User de este módulo
        from apps.users import services

        return services.create_superuser(email=email, password=password)


class User(AbstractUser):
    username = None
    email = models.EmailField(
        max_length=254,
        unique=True,
        validators=[reject_control_characters],
    )

    # Nombre que ve la otra parte en la mensajería; vacío si la cuenta no lo ha puesto
    display_name = models.CharField(max_length=30, default="", blank=True)
    # Cuándo decidió sobre el alias (guardarlo, vaciarlo o «Ahora no»); nulo si aún no
    display_name_decided_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="users_user_email_lower_unique",
                violation_error_code="email_taken",
            ),
        ]

    def __str__(self):
        return f"User {self.pk}"

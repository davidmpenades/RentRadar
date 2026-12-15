import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

KEYS = ("asset_id", "interested_id", "owner_id")


def delete_detached_conversations(apps, schema_editor):
    # Volver a «no nulo» exige que ninguna conversación haya perdido una clave
    alias = schema_editor.connection.alias
    conversation_model = apps.get_model("messaging", "Conversation")
    message_model = apps.get_model("messaging", "Message")
    detached = conversation_model.objects.using(alias).filter(
        Q(asset__isnull=True) | Q(interested__isnull=True) | Q(owner__isnull=True)
    )
    message_model.objects.using(alias).filter(conversation__in=detached).delete()
    detached.delete()
    # Las claves diferidas dejan comprobaciones pendientes y PostgreSQL no admite
    # un ALTER TABLE con ellas en la misma transacción
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


def nullable_key(target):
    return models.ForeignKey(
        null=True,
        on_delete=django.db.models.deletion.PROTECT,
        related_name="+",
        to=target,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("assets", "0005_asset_title_folded"),
        ("messaging", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Un AlterField de Django suelta y recrea también cada restricción de clave
        # foránea: aquí solo cambia la admisión de nulos, sin tocar las restricciones
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=[
                        f'ALTER TABLE "messaging_conversation" ALTER COLUMN "{key}" DROP NOT NULL'
                        for key in KEYS
                    ],
                    reverse_sql=[
                        f'ALTER TABLE "messaging_conversation" ALTER COLUMN "{key}" SET NOT NULL'
                        for key in KEYS
                    ],
                ),
            ],
            state_operations=[
                migrations.AlterField(
                    model_name="conversation",
                    name="asset",
                    field=nullable_key("assets.asset"),
                ),
                migrations.AlterField(
                    model_name="conversation",
                    name="interested",
                    field=nullable_key(settings.AUTH_USER_MODEL),
                ),
                migrations.AlterField(
                    model_name="conversation",
                    name="owner",
                    field=nullable_key(settings.AUTH_USER_MODEL),
                ),
            ],
        ),
        # Va la última: al revertir se ejecuta antes de volver a «no nulo»
        migrations.RunPython(
            migrations.RunPython.noop, reverse_code=delete_detached_conversations
        ),
    ]

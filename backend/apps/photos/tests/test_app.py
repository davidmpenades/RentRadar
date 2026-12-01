from io import StringIO

from django.apps import apps
from django.conf import settings
from django.core.management import call_command


def test_the_photos_app_is_installed():
    assert "apps.photos" in settings.INSTALLED_APPS
    config = apps.get_app_config("photos")
    assert config.name == "apps.photos"
    assert type(config).__name__ == "PhotosConfig"


def test_manage_check_passes():
    output = StringIO()
    call_command("check", stdout=output)
    assert "no issues" in output.getvalue()

import django

from config.env import configure_settings_module

configure_settings_module()
django.setup()

# El consumer importa modelos: solo con las apps ya cargadas
from apps.messaging.realtime.routing import build_application  # noqa: E402

application = build_application()

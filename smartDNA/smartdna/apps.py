

from django.apps import AppConfig
from django.utils.translation import ugettext_lazy as _


class smartdnaConfig(AppConfig):
    name = 'smartdna'
    verbose_name = 'Default'

    def ready(self):
        import smartdna.signals

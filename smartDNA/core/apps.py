from __future__ import unicode_literals


from django.apps import AppConfig
#import checks

class coreConfig(AppConfig):
    name = 'core'
    verbose_name = 'Core application'

    def ready(self):
        print ("App started........")
        from .alerts import start
        start()
        pass

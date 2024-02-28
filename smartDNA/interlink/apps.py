from django.apps import AppConfig


class InterlinkConfig(AppConfig):
    name = 'interlink'

    def ready(self):
        print ("INterlink App started........")
        from .alerts import start
        start()
        pass


from django.apps import AppConfig


class MlExperimentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ml_experiments'

    def ready(self):
        import ml_experiments.signals

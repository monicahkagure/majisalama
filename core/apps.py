from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        from django.db.models.signals import post_migrate

        from .sample_data import post_migrate_handler

        post_migrate.connect(post_migrate_handler, dispatch_uid="majisalama_sample_data")

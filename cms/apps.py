from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite_pragmas(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA journal_mode=WAL;')
            cursor.execute('PRAGMA synchronous=NORMAL;')
            cursor.execute('PRAGMA temp_store=MEMORY;')
            cursor.execute('PRAGMA cache_size=-16000;')


class CmsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'cms'
    verbose_name = 'JKKMCT Admin Console & CMS'

    def ready(self):
        connection_created.connect(_configure_sqlite_pragmas, dispatch_uid='jkkmct_sqlite_wal')
        from .signals import register_cms_signals

        register_cms_signals()

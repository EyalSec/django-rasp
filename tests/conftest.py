import django
from django.conf import settings


def pytest_configure():
    settings.configure(
        DEBUG=False,
        SECRET_KEY="test",
        ALLOWED_HOSTS=["*"],
        ROOT_URLCONF="testapp",
        MIDDLEWARE=["django_rasp.middleware.RASPMiddleware"],
        INSTALLED_APPS=[],
        DATABASES={},
    )
    django.setup()

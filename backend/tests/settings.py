"""Isolated database/API tests; no deployed services or provider credentials."""
SECRET_KEY = 'offline-test-key'
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'rest_framework', 'apps.procurement']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True
ROOT_URLCONF = 'tests.urls'
AGENT_API_URL = 'http://offline-agent'
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': []}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

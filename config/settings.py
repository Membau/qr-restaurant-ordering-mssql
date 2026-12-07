import os
import environ
from datetime import timedelta
from pathlib import Path

env = environ.Env(
    DEBUG=(bool, False)
)

BASE_DIR = Path(__file__).resolve().parent.parent

# Read .env file
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

SECRET_KEY = env('SECRET_KEY', default='django-insecure-test-key-membau')

DEBUG = env('DEBUG')

ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['*'])

INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
    'simple_history',  # SEC-015: Audit log for Order, OrderItem, Product

    # Local apps
    'apps.core',
    'apps.accounts',
    'apps.tenants',
    'apps.branches',
    'apps.catalog',
    'apps.inventory',
    'apps.promotions',
    'apps.orders',
    'apps.realtime',
    'apps.sqlserver',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Tenant Middleware
    'apps.tenants.middleware.TenantMiddleware',
    # SEC-015: Captures request.user for HistoricalRecords automatically
    'simple_history.middleware.HistoryRequestMiddleware',
    # Green SQL terminal logger in DEBUG mode
    'apps.core.middleware.GreenSQLLoggerMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
            'builtins': [
                'apps.core.templatetags.currency',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer' if env('REDIS_URL', default=None) else 'channels.layers.InMemoryChannelLayer',
        'CONFIG': {
            "hosts": [env('REDIS_URL', default='redis://127.0.0.1:6379/0')],
        } if env('REDIS_URL', default=None) else {},
    },
}

DATABASES = {
    'default': env.db('DATABASE_URL', default=f'sqlite:///{BASE_DIR}/db.sqlite3')
}

# MS SQL Server (BTL2 - RestaurantChainDB) direct pyodbc configuration
MSSQL_CONFIG = {
    'DRIVER': env('MSSQL_DRIVER', default='ODBC Driver 18 for SQL Server'),
    'SERVER': env('MSSQL_SERVER', default='localhost'),
    'DATABASE': env('MSSQL_DATABASE', default='RestaurantChainDB'),
    'USER': env('MSSQL_USER', default=''),
    'PASSWORD': env('MSSQL_PASSWORD', default=''),
    'TRUSTED_CONNECTION': env.bool('MSSQL_TRUSTED_CONNECTION', default=False),
    'TRUST_CERT': env('MSSQL_TRUST_CERT', default='yes'),
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'vi'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]

MEDIA_URL = 'media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'MemBau QR Ordering API',
    'DESCRIPTION': 'SaaS QR Ordering Platform',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}

CELERY_BROKER_URL = env('CELERY_BROKER_URL', default='redis://localhost:6379/1')
CELERY_RESULT_BACKEND = env('CELERY_BROKER_URL', default='redis://localhost:6379/1')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache" if env('REDIS_URL', default=None) else "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": env('REDIS_URL', default="unique-snowflake"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        } if env('REDIS_URL', default=None) else {}
    }
}

# SEC-013: Restrict CORS in production — only allow known origins
CORS_ALLOW_ALL_ORIGINS = DEBUG  # True only in dev; False in production
CORS_ALLOWED_ORIGINS = [
    "https://membau.site",
    "https://www.membau.site",
]
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https://[\w-]+\.membau\.site$",  # all subdomains in production
]

# Session settings
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# Cookie domain cho phép share session giữa các subdomain
SESSION_COOKIE_DOMAIN = env('SESSION_COOKIE_DOMAIN', default=None)
CSRF_COOKIE_DOMAIN = env('CSRF_COOKIE_DOMAIN', default=None)

if not DEBUG:
    SESSION_COOKIE_DOMAIN = env('SESSION_COOKIE_DOMAIN', default='.membau.site')
    CSRF_COOKIE_DOMAIN = env('CSRF_COOKIE_DOMAIN', default='.membau.site')
    # HTTP server (không có SSL) — phải False, nếu True browser sẽ không gửi cookie qua HTTP
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    # Lax cho phép cookie được gửi khi navigate giữa các page cùng site
    SESSION_COOKIE_SAMESITE = 'Lax'
    CSRF_COOKIE_SAMESITE = 'Lax'

# Nhận đúng Host và Protocol từ Cloudflare Tunnel / Nginx reverse proxy
USE_X_FORWARDED_HOST = True
# Cloudflare forward X-Forwarded-Proto: https → Django nhận ra request là HTTPS
# mà không cần SSL trực tiếp trên server
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

CSRF_TRUSTED_ORIGINS = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'http://membau.site',
    'http://*.membau.site',
    'https://membau.site',
    'https://*.membau.site',
]

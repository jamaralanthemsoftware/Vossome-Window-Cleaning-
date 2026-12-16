from .development import *  # noqa: F403

ENABLE_ANTHEM_FORM_DELIVERY = False
ENABLE_RECAPTCHA = False
EMM_AUTO_REGISTER = False

STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
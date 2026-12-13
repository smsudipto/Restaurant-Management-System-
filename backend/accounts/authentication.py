from datetime import timedelta

from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class ExpiringTokenAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if is_token_expired(token):
            token.delete()
            raise AuthenticationFailed("Authentication credentials were invalid or expired.")
        return user, token


TOKEN_LIFETIME = timedelta(hours=24)


def is_token_expired(token, now=None):
    now = now or timezone.now()
    return token.created < now - TOKEN_LIFETIME

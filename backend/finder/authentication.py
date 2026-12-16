from rest_framework.authentication import SessionAuthentication


class SessionAuthentication401(SessionAuthentication):
    """Return HTTP 401 instead of 403 for unauthenticated API requests."""

    def authenticate_header(self, request):
        return 'Session realm="api"'

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

User = get_user_model()

LOCKOUT_LIMIT = 5
LOCKOUT_TTL_SECONDS = 15 * 60  # 15 minutes


def _client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _lockout_keys(username: str, ip: str) -> tuple[str, str]:
    return (
        f"tf_login_fail:user:{username.lower()}",
        f"tf_login_fail:ip:{ip}",
    )


def _user_payload(user) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
    }


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfCookieView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


class AuthConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"allow_registration": bool(getattr(settings, "ALLOW_REGISTRATION", True))})


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if not getattr(settings, "ALLOW_REGISTRATION", True):
            return Response(
                {"detail": "Registration is disabled."},
                status=status.HTTP_403_FORBIDDEN,
            )

        username = (request.data.get("username") or "").strip()
        email = (request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        password2 = request.data.get("password2") or ""

        if not username or not email or not password or not password2:
            return Response(
                {"detail": "Username, email, password, and confirm password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_email(email)
        except DjangoValidationError:
            return Response(
                {"detail": "Please enter a valid email address."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if password != password2:
            return Response(
                {"detail": "Passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Never reveal whether an email or username already exists
        if (
            User.objects.filter(username__iexact=username).exists()
            or User.objects.filter(email__iexact=email).exists()
        ):
            return Response(
                {"detail": "Registration could not be completed with those details."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(password, user=User(username=username, email=email))
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(username=username, email=email, password=password)
        login(request, user)
        return Response({"user": _user_payload(user)}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""

        if not username or not password:
            return Response(
                {"detail": "Username and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ip = _client_ip(request)
        user_key, ip_key = _lockout_keys(username, ip)
        user_fails = int(cache.get(user_key, 0) or 0)
        ip_fails = int(cache.get(ip_key, 0) or 0)

        if user_fails >= LOCKOUT_LIMIT or ip_fails >= LOCKOUT_LIMIT:
            return Response(
                {"detail": "Too many failed login attempts. Please try again in 15 minutes."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            cache.set(user_key, user_fails + 1, LOCKOUT_TTL_SECONDS)
            cache.set(ip_key, ip_fails + 1, LOCKOUT_TTL_SECONDS)
            return Response(
                {"detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        cache.delete(user_key)
        cache.delete(ip_key)
        login(request, user)  # Rotates session key automatically
        return Response({"user": _user_payload(user)})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"user": _user_payload(request.user)})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        old_password = request.data.get("old_password") or ""
        new_password = request.data.get("new_password") or ""
        new_password2 = request.data.get("new_password2")

        if not old_password or not new_password:
            return Response(
                {"detail": "Current password and new password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_password2 is not None and new_password != new_password2:
            return Response(
                {"detail": "New passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(old_password):
            return Response(
                {"detail": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return Response({"detail": "Password updated successfully."})


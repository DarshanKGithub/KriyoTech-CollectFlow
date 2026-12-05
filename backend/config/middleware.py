import logging
import time
import uuid
from http import HTTPStatus

from django.conf import settings
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger('request')


class WhiteLabelDomainMiddleware(MiddlewareMixin):
    """
    Resolve tenant from custom domain and inject into request.
    Runs before RequestLoggingMiddleware to ensure proper tenant context.
    """

    def process_request(self, request):
        host = request.get_host().split(':')[0]

        # Skip core KriyoPay domains
        if host in settings.KRIYOPAY_CORE_DOMAINS:
            return None

        # Check custom domain
        from config.models import WhiteLabelConfig

        wl = WhiteLabelConfig.objects.filter(custom_domain=host, domain_verified=True).select_related('tenant').first()

        if wl:
            request.whitelabel_tenant = wl.tenant
            request.whitelabel_config = wl
            # Set X-Workspace header for downstream middleware/views
            request.META['HTTP_X_WORKSPACE'] = wl.tenant.workspace_key

        return None


class RequestLoggingMiddleware(MiddlewareMixin):
    """
    Middleware to log HTTP requests and responses in structured JSON format.
    Logs: method, path, status_code, latency_ms, request_id, user_id (if authenticated)
    """

    def process_request(self, request):
        request._start_time = time.monotonic()
        request._request_id = request.headers.get('X-Request-ID') or str(uuid.uuid4())

    def process_response(self, request, response):
        if not hasattr(request, '_start_time'):
            return response

        latency_ms = round((time.monotonic() - request._start_time) * 1000, 2)
        request_id = getattr(request, '_request_id', '-')

        user_id = '-'
        if hasattr(request, 'user') and request.user.is_authenticated:
            user_id = str(request.user.id)

        workspace = request.headers.get('X-Workspace', '-')
        branch = request.headers.get('X-Branch', '-')

        log_data = {
            'request_id': request_id,
            'method': request.method,
            'path': request.path,
            'status_code': response.status_code,
            'latency_ms': latency_ms,
            'user_id': user_id,
            'workspace': workspace,
            'branch': branch,
            'client_ip': self._get_client_ip(request),
        }

        if response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            logger.error(
                'HTTP %s %s %s %sms', request.method, request.path, response.status_code, latency_ms, extra=log_data
            )
        elif response.status_code >= HTTPStatus.BAD_REQUEST:
            logger.warning(
                'HTTP %s %s %s %sms', request.method, request.path, response.status_code, latency_ms, extra=log_data
            )
        else:
            logger.info(
                'HTTP %s %s %s %sms', request.method, request.path, response.status_code, latency_ms, extra=log_data
            )

        response['X-Request-ID'] = request_id
        return response

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '-')


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Middleware to add security headers to all responses.
    Configurable via Django settings.
    """

    def process_response(self, request, response):
        # Content Security Policy
        csp = getattr(settings, 'SECURITY_CSP', None)
        if csp:
            response['Content-Security-Policy'] = csp
        elif not settings.DEBUG:
            # Default restrictive CSP for production
            response['Content-Security-Policy'] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self' https:; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            )

        # HTTP Strict Transport Security (HSTS)
        if not settings.DEBUG:
            hsts_max_age = getattr(settings, 'SECURITY_HSTS_MAX_AGE', 31536000)  # 1 year
            hsts_include_subdomains = getattr(settings, 'SECURITY_HSTS_INCLUDE_SUBDOMAINS', True)
            hsts_preload = getattr(settings, 'SECURITY_HSTS_PRELOAD', True)

            hsts_value = f'max-age={hsts_max_age}'
            if hsts_include_subdomains:
                hsts_value += '; includeSubDomains'
            if hsts_preload:
                hsts_value += '; preload'
            response['Strict-Transport-Security'] = hsts_value

        # X-Content-Type-Options
        response['X-Content-Type-Options'] = 'nosniff'

        # X-Frame-Options
        x_frame_options = getattr(settings, 'SECURITY_X_FRAME_OPTIONS', 'DENY')
        response['X-Frame-Options'] = x_frame_options

        # Referrer-Policy
        referrer_policy = getattr(settings, 'SECURITY_REFERRER_POLICY', 'strict-origin-when-cross-origin')
        response['Referrer-Policy'] = referrer_policy

        # Permissions-Policy (formerly Feature-Policy)
        permissions_policy = getattr(settings, 'SECURITY_PERMISSIONS_POLICY', None)
        if permissions_policy:
            response['Permissions-Policy'] = permissions_policy
        elif not settings.DEBUG:
            # Restrictive default
            response['Permissions-Policy'] = (
                'accelerometer=(), '
                'camera=(), '
                'geolocation=(), '
                'gyroscope=(), '
                'magnetometer=(), '
                'microphone=(), '
                'payment=(), '
                'usb=()'
            )

        # Cross-Origin-Opener-Policy
        coop = getattr(settings, 'SECURITY_CROSS_ORIGIN_OPENER_POLICY', 'same-origin')
        response['Cross-Origin-Opener-Policy'] = coop

        # Cross-Origin-Resource-Policy
        corp = getattr(settings, 'SECURITY_CROSS_ORIGIN_RESOURCE_POLICY', 'same-origin')
        response['Cross-Origin-Resource-Policy'] = corp

        # Cross-Origin-Embedder-Policy
        coep = getattr(settings, 'SECURITY_CROSS_ORIGIN_EMBEDDER_POLICY', 'require-corp')
        response['Cross-Origin-Embedder-Policy'] = coep

        return response


class RateLimitHeadersMiddleware(MiddlewareMixin):
    """
    Middleware to add rate limit headers to responses.
    Adds X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset, Retry-After.
    """

    def process_response(self, request, response):
        # Get throttle info from request (set by DRF throttling)
        throttle_limit = getattr(request, '_throttle_limit', None)
        throttle_remaining = getattr(request, '_throttle_remaining', None)
        throttle_reset = getattr(request, '_throttle_reset', None)

        if throttle_limit is not None:
            response['X-RateLimit-Limit'] = str(throttle_limit)
        if throttle_remaining is not None:
            response['X-RateLimit-Remaining'] = str(throttle_remaining)
        if throttle_reset is not None:
            response['X-RateLimit-Reset'] = str(int(throttle_reset))

        # Add Retry-After for 429 responses
        if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
            retry_after = getattr(request, '_retry_after', 60)
            response['Retry-After'] = str(retry_after)

        return response

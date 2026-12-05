from django.conf import settings
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class MutatingEndpointThrottle(UserRateThrottle):
    """
    Stricter rate limiting for mutating endpoints (POST, PATCH, PUT, DELETE).
    Applied via view-level throttle_classes.
    """

    scope = 'mutating'

    def get_rate(self):
        return getattr(settings, 'API_THROTTLE_MUTATING_RATE', '200/hour')


class MutatingAnonThrottle(AnonRateThrottle):
    """
    Stricter rate limiting for anonymous mutating endpoints.
    """

    scope = 'mutating_anon'

    def get_rate(self):
        return getattr(settings, 'API_THROTTLE_MUTATING_ANON_RATE', '20/hour')


class BurstThrottle(UserRateThrottle):
    """
    Short burst protection for sensitive operations.
    """

    scope = 'burst'

    def get_rate(self):
        return getattr(settings, 'API_THROTTLE_BURST_RATE', '60/minute')


class BurstAnonThrottle(AnonRateThrottle):
    scope = 'burst_anon'

    def get_rate(self):
        return getattr(settings, 'API_THROTTLE_BURST_ANON_RATE', '10/minute')

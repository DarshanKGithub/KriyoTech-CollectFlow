"""
Legacy URL handlers.
"""

from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponseRedirect
from django.views.decorators.http import require_GET


@require_GET
def legacy_invitation_page(request):
    """Forward previously emailed backend links to the frontend acceptance page."""
    query = urlencode({'token': request.GET.get('token', '')})
    response = HttpResponseRedirect(f'{settings.FRONTEND_BASE_URL}/invite/accept?{query}')
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response

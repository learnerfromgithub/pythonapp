from django.utils import timezone
from django.shortcuts import redirect
from django.contrib.auth import logout

class GuestExpiryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Only check if user is authenticated and is a guest
        if request.user.is_authenticated:
            if getattr(request.user, 'status', None) == 'GUEST_ACTIVE':
                if request.user.guest_expiry_time and request.user.guest_expiry_time < timezone.now():
                    request.user.status = 'GUEST_EXPIRED'
                    request.user.save()
                    logout(request)
                    return redirect('guest_expired_page')  # Optional page for expired guests

        return self.get_response(request)

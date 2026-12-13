"""Authentication, session-version, role-based access, and noindex decorators for /admin/."""

from functools import wraps
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from cms.models import AdminUserProfile
from cms.services import get_user_role

ALL_CMS_ROLES = {
    AdminUserProfile.ROLE_SUPER_ADMIN,
    AdminUserProfile.ROLE_ADMIN,
    AdminUserProfile.ROLE_EDITOR,
    AdminUserProfile.ROLE_VIEWER,
}

CONTENT_ROLES = {
    AdminUserProfile.ROLE_SUPER_ADMIN,
    AdminUserProfile.ROLE_ADMIN,
    AdminUserProfile.ROLE_EDITOR,
}

ADMIN_ONLY_ROLES = {
    AdminUserProfile.ROLE_SUPER_ADMIN,
    AdminUserProfile.ROLE_ADMIN,
}

SUPER_ONLY_ROLES = {
    AdminUserProfile.ROLE_SUPER_ADMIN,
}


def cms_access(allowed_roles=None, read_roles=None, is_api=False):
    """
    Enforce authentication, active status, session_version (logout all devices),
    role permissions, and X-Robots-Tag: noindex, nofollow on every admin view/API.
    `read_roles` defaults to `allowed_roles` if omitted; for POST requests `allowed_roles` applies.
    """
    write_set = set(allowed_roles) if allowed_roles else set(ALL_CMS_ROLES)
    read_set = set(read_roles) if read_roles else write_set

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated or not request.user.is_active:
                if is_api:
                    return JsonResponse({'error': 'Authentication required.'}, status=401)
                login_url = reverse('cms:login')
                return redirect(f'{login_url}?next={request.get_full_path()}')

            # Verify session version matches AdminUserProfile (supports logout on all devices)
            if hasattr(request.user, 'cms_profile'):
                sv = request.session.get('cms_sv')
                if sv is not None and sv != request.user.cms_profile.session_version:
                    from django.contrib.auth import logout
                    logout(request)
                    if is_api:
                        return JsonResponse({'error': 'Session expired.'}, status=401)
                    return redirect('cms:login')

            role = get_user_role(request.user)
            required = read_set if request.method in ('GET', 'HEAD') else write_set
            if role not in required:
                if is_api:
                    return JsonResponse({'error': 'Insufficient permissions for your role.'}, status=403)
                resp = render(request, 'cms/forbidden.html', {'role': role, 'required_roles': sorted(required)}, status=403)
                resp['X-Robots-Tag'] = 'noindex, nofollow'
                return resp

            response = view_func(request, *args, **kwargs)
            response['X-Robots-Tag'] = 'noindex, nofollow'
            return response

        return _wrapped

    return decorator

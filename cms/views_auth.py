from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from cms.decorators import ALL_CMS_ROLES, cms_access
from cms.models import AdminUserProfile
from cms.services import get_client_ip, log_audit


def _noindex(response):
    response['X-Robots-Tag'] = 'noindex, nofollow'
    return response


def _ensure_profile(user: User) -> AdminUserProfile:
    profile = getattr(user, 'cms_profile', None)
    if profile is None:
        role = AdminUserProfile.ROLE_SUPER_ADMIN if user.is_superuser else AdminUserProfile.ROLE_VIEWER
        profile, _ = AdminUserProfile.objects.get_or_create(
            user=user,
            defaults={
                'full_name': user.get_full_name() or user.username or user.email,
                'role': role,
            },
        )
    return profile


def login_view(request):
    if request.user.is_authenticated:
        profile = _ensure_profile(request.user)
        if request.session.get('cms_session_version') == profile.session_version:
            return redirect('cms:dashboard')

    error = ''
    next_url = request.GET.get('next') or request.POST.get('next') or ''
    if next_url and not next_url.startswith('/admin'):
        next_url = ''

    if request.method == 'POST':
        identifier = (request.POST.get('email') or request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        remember_me = request.POST.get('remember_me') == 'on'

        candidate = User.objects.filter(Q(email__iexact=identifier) | Q(username__iexact=identifier)).first()
        user = authenticate(request, username=candidate.username, password=password) if candidate else None

        if user is not None and user.is_active:
            profile = _ensure_profile(user)
            login(request, user)
            request.session['cms_session_version'] = profile.session_version
            request.session.set_expiry(1209600 if remember_me else 0)
            profile.last_login_ip = get_client_ip(request)
            profile.save(update_fields=['last_login_ip', 'updated_at'])
            log_audit(request, 'login', 'User', user.id, f'Signed in as {profile.get_role_display()}')
            return redirect(next_url or 'cms:dashboard')
        error = 'Invalid email/username or password, or your CMS account is inactive.'

    resp = render(request, 'cms/login.html', {'error': error, 'next_url': next_url})
    return _noindex(resp)


def logout_view(request):
    if request.user.is_authenticated:
        log_audit(request, 'logout', 'User', request.user.id, 'Signed out of JKKMCT Admin Console')
    logout(request)
    messages.info(request, 'You have been signed out cleanly.')
    return redirect('cms:login')


@cms_access(ALL_CMS_ROLES)
def logout_all_devices(request):
    if request.method == 'POST':
        profile = _ensure_profile(request.user)
        profile.session_version += 1
        profile.save(update_fields=['session_version', 'updated_at'])
        log_audit(request, 'logout_all', 'AdminUserProfile', profile.id, 'Invalidated all active CMS sessions')
        logout(request)
        messages.success(request, 'Signed out from all devices. Please log in again.')
        return redirect('cms:login')
    return redirect('cms:dashboard')


def forgot_password_view(request):
    sent = False
    debug_reset_url = ''
    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            rel_path = reverse('cms:reset_password', kwargs={'uidb64': uidb64, 'token': token})
            reset_url = request.build_absolute_uri(rel_path)
            send_mail(
                subject='[JKKMCT CMS] Password Reset Link',
                message=(
                    f'Hello {user.get_full_name() or user.username},\n\n'
                    f'Use the link below to reset your JKKMCT Admin Console password:\n{reset_url}\n\n'
                    'If you did not request this reset, please ignore this email.'
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
            if settings.DEBUG:
                debug_reset_url = rel_path
        sent = True

    resp = render(
        request,
        'cms/forgot_password.html',
        {'sent': sent, 'debug_reset_url': debug_reset_url},
    )
    return _noindex(resp)


def reset_password_view(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.filter(pk=uid, is_active=True).first()
    except (TypeError, ValueError, OverflowError):
        user = None

    valid_link = user is not None and default_token_generator.check_token(user, token)
    error = ''
    done = False

    if valid_link and request.method == 'POST':
        p1 = request.POST.get('password') or ''
        p2 = request.POST.get('confirm_password') or ''
        if len(p1) < 8:
            error = 'Password must be at least 8 characters long.'
        elif p1 != p2:
            error = 'Passwords do not match.'
        else:
            user.set_password(p1)
            user.save()
            profile = _ensure_profile(user)
            profile.session_version += 1
            profile.save(update_fields=['session_version', 'updated_at'])
            log_audit(request, 'password_reset', 'User', user.id, f'Password reset completed for {user.email}')
            done = True

    resp = render(
        request,
        'cms/reset_password.html',
        {'valid_link': valid_link, 'error': error, 'done': done},
    )
    return _noindex(resp)

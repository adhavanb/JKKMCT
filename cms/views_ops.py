import io
import json
import zipfile
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify

from cms.decorators import (
    ALL_CMS_ROLES,
    ADMIN_ONLY_ROLES,
    CONTENT_ROLES,
    SUPER_ONLY_ROLES,
    cms_access,
)
from cms.models import (
    AdminUserProfile,
    AuditLog,
    CampusEvent,
    ContentRevision,
    Department,
    DocumentAsset,
    FormSubmission,
    HomeSection,
    HomeSlide,
    MediaAsset,
    NavigationMenuItem,
    NewsArticle,
    PageContent,
    PageSEO,
    SiteSetting,
)
from cms.services import (
    build_daily_backup_if_needed,
    export_queryset_csv,
    invalidate_public_caches,
    log_audit,
    save_revision,
)
from cms.views_cms import _render_cms, _safe_int, cms_base_context


# ---------------------------------------------------------------------------
# 1. Unified Inquiries & Forms Inbox (Admin + Super Admin only for PII)
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=ADMIN_ONLY_ROLES, read_roles=ADMIN_ONLY_ROLES)
def inquiries_inbox(request, form_type='contact'):
    valid_types = [c[0] for c in FormSubmission.TYPE_CHOICES]
    if form_type not in valid_types:
        form_type = FormSubmission.TYPE_CONTACT

    if request.GET.get('export') == 'csv':
        qs = FormSubmission.objects.filter(form_type=form_type)
        csv_bytes = export_queryset_csv(
            ['ID', 'Type', 'Name', 'Email', 'Phone', 'Subject', 'Status', 'Created', 'Notes', 'Details JSON'],
            [
                [
                    s.id, s.form_type, s.name, s.email, s.phone, s.subject,
                    s.status, s.created_at.isoformat(), s.internal_notes, json.dumps(s.payload_json),
                ]
                for s in qs
            ],
        )
        log_audit(request, 'export', 'FormSubmission', form_type, f'Exported {form_type} inbox CSV')
        resp = HttpResponse(csv_bytes, content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="jkkmct_{form_type}_inbox.csv"'
        return resp

    if request.method == 'POST':
        action = request.POST.get('action') or 'update_status'
        sub = get_object_or_404(FormSubmission, id=_safe_int(request.POST.get('sub_id')))

        if action == 'update_status':
            sub.status = request.POST.get('status') or sub.status
            sub.internal_notes = request.POST.get('internal_notes', sub.internal_notes)
            sub.is_read = True
            sub.save()
            log_audit(request, 'update', 'FormSubmission', sub.id, f'Marked {sub.form_type} submission #{sub.id} as {sub.status}')
            messages.success(request, f'Updated submission #{sub.id} ({sub.name}).')
            return redirect(f'/admin/inquiries/{form_type}/?open={sub.id}')

        if action == 'send_reply':
            reply_msg = (request.POST.get('reply_message') or '').strip()
            if not sub.email:
                messages.error(request, 'Cannot send email reply because this submission has no email address.')
            elif not reply_msg:
                messages.error(request, 'Reply message cannot be empty.')
            else:
                send_mail(
                    subject=f'Re: {sub.subject or "Your enquiry to J.K.K. Munirajah College of Technology"}',
                    message=reply_msg,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[sub.email],
                    fail_silently=True,
                )
                history = list(sub.reply_history_json or [])
                history.append({
                    'sent_by': request.user.email or request.user.username,
                    'sent_at': timezone.now().isoformat(),
                    'message': reply_msg,
                })
                sub.reply_history_json = history
                if sub.status == FormSubmission.STATUS_NEW:
                    sub.status = FormSubmission.STATUS_CONTACTED
                sub.is_read = True
                sub.save()
                log_audit(request, 'reply', 'FormSubmission', sub.id, f'Replied via email to {sub.email}')
                messages.success(request, f'Email reply sent to {sub.email}.')
            return redirect(f'/admin/inquiries/{form_type}/?open={sub.id}')

        if action == 'delete_spam':
            if sub.status == FormSubmission.STATUS_SPAM or request.POST.get('confirm_delete') == '1':
                sid = sub.id
                name = sub.name
                sub.delete()
                log_audit(request, 'delete', 'FormSubmission', sid, f'Deleted inquiry #{sid} ({name})')
                messages.success(request, f'Deleted submission "{name}".')
            return redirect(f'/admin/inquiries/{form_type}/')

    q = (request.GET.get('q') or '').strip()
    status_filter = (request.GET.get('status') or '').strip()
    qs = FormSubmission.objects.filter(form_type=form_type)
    if status_filter:
        qs = qs.filter(status=status_filter)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q) | Q(subject__icontains=q))
    page_obj = Paginator(qs, 25).get_page(request.GET.get('page') or 1)
    open_id = _safe_int(request.GET.get('open'))
    opened = FormSubmission.objects.filter(id=open_id, form_type=form_type).first() if open_id else None
    if opened and not opened.is_read:
        opened.is_read = True
        opened.save(update_fields=['is_read'])

    nav_key = f'inquiries_{form_type}' if form_type in ('contact', 'admission') else 'inquiries_feedback'
    counts = {t[0]: FormSubmission.objects.filter(form_type=t[0]).count() for t in FormSubmission.TYPE_CHOICES}
    unread_counts = {t[0]: FormSubmission.objects.filter(form_type=t[0], is_read=False).count() for t in FormSubmission.TYPE_CHOICES}

    ctx = cms_base_context(request, nav_key, 'Inquiries & Forms Inbox', 'Admission, Contact, Feedback, Alumni & Grievance submissions with email replies & CSV export')
    ctx.update({
        'form_type': form_type,
        'type_choices': FormSubmission.TYPE_CHOICES,
        'status_choices': FormSubmission.STATUS_CHOICES,
        'counts': counts,
        'unread_counts': unread_counts,
        'submissions_page': page_obj,
        'opened': opened,
        'q': q,
        'status_filter': status_filter,
    })
    return _render_cms(request, 'cms/inquiries_inbox.html', ctx)


# ---------------------------------------------------------------------------
# 2. Menu Builder
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def menu_builder(request):
    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_order':
            for item in NavigationMenuItem.objects.all():
                item.order = max(1, _safe_int(request.POST.get(f'order_{item.id}'), item.order))
                item.is_visible = request.POST.get(f'visible_{item.id}') == 'on'
                item.label_en = (request.POST.get(f'label_en_{item.id}') or item.label_en).strip()
                item.label_ta = (request.POST.get(f'label_ta_{item.id}') or '').strip()
                item.url = (request.POST.get(f'url_{item.id}') or item.url).strip()
                item.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'NavigationMenuItem', 'bulk', 'Updated navigation menu order & labels')
            messages.success(request, 'Navigation menu saved.')
            return redirect('cms:menus')

        if action == 'add_item':
            loc = request.POST.get('location') or NavigationMenuItem.LOC_HEADER
            label_en = (request.POST.get('label_en') or '').strip()
            url = (request.POST.get('url') or '').strip()
            if not label_en or not url:
                messages.error(request, 'Label and URL are required.')
            else:
                obj = NavigationMenuItem.objects.create(
                    location=loc,
                    parent_label=(request.POST.get('parent_label') or '').strip(),
                    label_en=label_en,
                    label_ta=(request.POST.get('label_ta') or '').strip(),
                    url=url,
                    order=max(1, _safe_int(request.POST.get('order'), 50)),
                    is_visible=True,
                )
                invalidate_public_caches()
                log_audit(request, 'create', 'NavigationMenuItem', obj.id, f'Added {loc} menu link: {label_en}')
                messages.success(request, f'Added menu item "{label_en}".')
            return redirect('cms:menus')

        if action == 'delete_item':
            item = get_object_or_404(NavigationMenuItem, id=_safe_int(request.POST.get('item_id')))
            lbl = item.label_en
            iid = item.id
            item.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'NavigationMenuItem', iid, f'Deleted menu link: {lbl}')
            messages.success(request, f'Removed menu link "{lbl}".')
            return redirect('cms:menus')

    ctx = cms_base_context(request, 'menus', 'Menu Builder', 'Configure Header Dropdowns, Submenus & Footer Quick Links dynamically')
    ctx.update({
        'header_items': NavigationMenuItem.objects.filter(location=NavigationMenuItem.LOC_HEADER),
        'footer_items': NavigationMenuItem.objects.filter(location=NavigationMenuItem.LOC_FOOTER),
    })
    return _render_cms(request, 'cms/menu_builder.html', ctx)


# ---------------------------------------------------------------------------
# 3. Page Builder & Revisions Restore
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def page_builder(request):
    if request.method == 'POST':
        action = request.POST.get('action') or 'save_page'
        if action == 'save_page':
            pid = _safe_int(request.POST.get('page_id'))
            page = get_object_or_404(PageContent, id=pid) if pid else PageContent(is_custom_page=True, group='custom')
            if pid:
                save_revision(request, 'PageContent', page.id, page.title_en, {
                    'title_en': page.title_en, 'title_ta': page.title_ta,
                    'subtitle_en': page.subtitle_en, 'body_en': page.body_en,
                    'body_ta': page.body_ta, 'sections_json': page.sections_json,
                    'status': page.status,
                }, 'Pre-edit snapshot')

            page.title_en = (request.POST.get('title_en') or '').strip()
            if not page.title_en:
                messages.error(request, 'Page Title is required.')
                return redirect('cms:pages')
            raw_slug = (request.POST.get('slug') or '').strip() or page.slug or slugify(page.title_en)
            page.slug = slugify(raw_slug)[:115] or 'custom-page'
            page.title_ta = (request.POST.get('title_ta') or '').strip()
            page.subtitle_en = (request.POST.get('subtitle_en') or '').strip()
            page.subtitle_ta = (request.POST.get('subtitle_ta') or '').strip()
            page.body_en = (request.POST.get('body_en') or '').strip()
            page.body_ta = (request.POST.get('body_ta') or '').strip()
            page.status = request.POST.get('status') or PageContent.STATUS_PUBLISHED
            pub_raw = (request.POST.get('publish_at') or '').strip()
            page.publish_at = parse_datetime(pub_raw) if pub_raw else None
            img_id = _safe_int(request.POST.get('banner_image_id'))
            page.banner_image = MediaAsset.objects.filter(id=img_id).first() if img_id else None

            sections = []
            sec_titles = request.POST.getlist('sec_title')
            sec_bodies = request.POST.getlist('sec_body')
            for i, st in enumerate(sec_titles):
                if st.strip() or (i < len(sec_bodies) and sec_bodies[i].strip()):
                    sections.append({
                        'title': st.strip(),
                        'body': sec_bodies[i].strip() if i < len(sec_bodies) else '',
                    })
            if sections or request.POST.get('has_sections_editor') == '1':
                page.sections_json = sections

            page.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'PageContent', page.id, f'Saved page /p/{page.slug}/ ({page.status})')
            messages.success(request, f'Saved page "{page.title_en}" (/p/{page.slug}/).')
            return redirect(f'/admin/pages/?edit={page.id}')

        if action == 'delete_page':
            page = get_object_or_404(PageContent, id=_safe_int(request.POST.get('page_id')), is_custom_page=True)
            title = page.title_en
            pid = page.id
            page.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'PageContent', pid, f'Deleted custom page "{title}"')
            messages.success(request, f'Deleted page "{title}".')
            return redirect('cms:pages')

    edit_id = _safe_int(request.GET.get('edit'))
    pages = PageContent.objects.all()
    editing = PageContent.objects.filter(id=edit_id).first() if edit_id else None
    revisions = ContentRevision.objects.filter(content_type='PageContent', object_id=str(editing.id))[:10] if editing else []

    ctx = cms_base_context(request, 'pages', 'Page Builder & Content Revisions', 'Build custom landing pages (/p/<slug>/), compose sections, schedule publishing & restore revisions')
    ctx.update({
        'custom_pages': pages.filter(is_custom_page=True),
        'system_pages': pages.filter(is_custom_page=False),
        'editing': editing,
        'revisions': revisions,
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/page_builder.html', ctx)


@cms_access(allowed_roles=CONTENT_ROLES, read_roles=CONTENT_ROLES)
def restore_revision(request, rev_id):
    if request.method != 'POST':
        return redirect('cms:dashboard')
    rev = get_object_or_404(ContentRevision, id=rev_id)
    data = rev.snapshot_json or {}
    next_url = request.POST.get('next') or '/admin/'

    if rev.content_type == 'HomeSection':
        obj = get_object_or_404(HomeSection, id=_safe_int(rev.object_id))
        for field in ('order', 'is_visible', 'eyebrow_en', 'eyebrow_ta', 'title_en', 'title_ta',
                      'subtitle_en', 'subtitle_ta', 'body_en', 'body_ta', 'cta_label', 'cta_url', 'image_id'):
            if field in data:
                setattr(obj, field, data[field])
        obj.save()
        next_url = f'/admin/home/sections/?edit={obj.id}'
    elif rev.content_type == 'PageContent':
        obj = get_object_or_404(PageContent, id=_safe_int(rev.object_id))
        for field in ('title_en', 'title_ta', 'subtitle_en', 'subtitle_ta', 'body_en', 'body_ta',
                      'banner_image_id', 'sections_json', 'is_confirmed', 'status'):
            if field in data:
                setattr(obj, field, data[field])
        obj.save()
    elif rev.content_type == 'Department':
        obj = get_object_or_404(Department, id=_safe_int(rev.object_id))
        for field in ('name_en', 'name_ta', 'overview_en', 'overview_ta', 'peo_pso', 'publications_text'):
            if field in data:
                setattr(obj, field, data[field])
        obj.save()
    elif rev.content_type == 'NewsArticle':
        obj = get_object_or_404(NewsArticle, id=_safe_int(rev.object_id))
        for field in ('title', 'category', 'department', 'published_date', 'summary', 'status'):
            if field in data:
                setattr(obj, field, data[field])
        obj.save()
    elif rev.content_type == 'HomeSlide':
        obj = get_object_or_404(HomeSlide, id=_safe_int(rev.object_id))
        for field in ('slide_type', 'title_en', 'title_ta', 'link_url', 'image_id', 'order', 'is_active'):
            if field in data:
                setattr(obj, field, data[field])
        obj.save()

    invalidate_public_caches()
    log_audit(request, 'restore', rev.content_type, rev.object_id, f'Restored revision #{rev.id} ({rev.title_snapshot})')
    messages.success(request, f'Restored revision #{rev.id} cleanly.')
    return redirect(next_url if next_url.startswith('/admin') else 'cms:dashboard')


# ---------------------------------------------------------------------------
# 4. Site Settings & Theme Settings
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=ADMIN_ONLY_ROLES, read_roles=ALL_CMS_ROLES)
def site_settings(request):
    s = SiteSetting.get_solo()
    privacy_page = PageContent.objects.filter(slug='privacy-policy').first()

    if request.method == 'POST':
        action = request.POST.get('action') or 'save_settings'
        if action == 'save_settings':
            save_revision(request, 'SiteSetting', s.id, s.college_name, {
                'college_name': s.college_name,
                'office_phone': s.office_phone,
                'admission_helpline': s.admission_helpline,
                'whatsapp_number': s.whatsapp_number,
                'general_email': s.general_email,
                'notification_emails': s.notification_emails,
            }, 'Pre-edit settings snapshot')
            for field in (
                'college_name', 'college_name_ta', 'tagline', 'tagline_ta',
                'tnea_code', 'campus_acres', 'campus_acres_alt',
                'office_phone', 'admission_landline', 'admission_helpline', 'whatsapp_number',
                'placement_officer_name', 'placement_officer_phone', 'placement_email',
                'coe_name', 'coe_email', 'coe_phone', 'general_email', 'notification_emails',
                'address_en', 'address_ta', 'working_hours', 'radio_station',
                'footer_about_en', 'footer_about_ta', 'google_maps_embed',
            ):
                val = request.POST.get(field)
                if val is not None:
                    setattr(s, field, val.strip())

            s.tnea_confirmed = request.POST.get('tnea_confirmed') == 'on'
            s.campus_confirmed = request.POST.get('campus_confirmed') == 'on'
            s.intro_enabled = request.POST.get('intro_enabled') == 'on'
            s.poster_enabled = request.POST.get('poster_enabled') == 'on'
            s.campus_3d_ready = request.POST.get('campus_3d_ready') == 'on'

            l_light = _safe_int(request.POST.get('logo_light_id'))
            l_dark = _safe_int(request.POST.get('logo_dark_id'))
            if l_light:
                s.logo_light = MediaAsset.objects.filter(id=l_light).first()
            if l_dark:
                s.logo_dark = MediaAsset.objects.filter(id=l_dark).first()

            social = dict(s.social_links_json or {})
            for sk in ('facebook', 'instagram', 'youtube', 'linkedin', 'x'):
                sv = request.POST.get(f'social_{sk}')
                if sv is not None:
                    social[sk] = sv.strip()
            s.social_links_json = social
            s.save()

            if privacy_page and request.POST.get('privacy_body_en') is not None:
                privacy_page.body_en = request.POST.get('privacy_body_en', '').strip()
                privacy_page.body_ta = request.POST.get('privacy_body_ta', '').strip()
                privacy_page.save()

            invalidate_public_caches()
            log_audit(request, 'update', 'SiteSetting', s.id, 'Updated global JKKMCT Site Settings & Contact Details')
            messages.success(request, 'Site Settings updated across public header, footer, admissions & contact pages.')
            return redirect('cms:settings')

    ctx = cms_base_context(request, 'settings', 'Site Settings & Identity', 'Logos, Contacts, Address, Social Links, TNEA/Campus Flags, Intro & Privacy Policy')
    ctx.update({
        'settings_obj': s,
        'privacy_page': privacy_page,
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/site_settings.html', ctx)


@cms_access(allowed_roles=SUPER_ONLY_ROLES, read_roles=SUPER_ONLY_ROLES)
def theme_settings(request):
    s = SiteSetting.get_solo()
    if request.method == 'POST':
        if request.POST.get('reset_default') == '1':
            navy, gold = '#1B2A4A', '#C9A227'
        else:
            navy = (request.POST.get('brand_navy_hex') or '#1B2A4A').strip().upper()
            gold = (request.POST.get('brand_gold_hex') or '#C9A227').strip().upper()
        if not navy.startswith('#') or len(navy) not in (4, 7):
            navy = '#1B2A4A'
        if not gold.startswith('#') or len(gold) not in (4, 7):
            gold = '#C9A227'
        s.brand_navy_hex = navy
        s.brand_gold_hex = gold
        s.save(update_fields=['brand_navy_hex', 'brand_gold_hex', 'updated_at'])
        invalidate_public_caches()
        log_audit(request, 'update', 'SiteSetting', s.id, f'Verified Theme Tokens: Navy {navy}, Gold {gold}')
        messages.success(request, f'Theme applied live across the website ({navy} / {gold}). Refresh the public site with Ctrl+F5 to view.')
        return redirect('cms:theme')

    ctx = cms_base_context(request, 'theme', 'Theme Settings (Super Admin)', 'Locked JKKMCT Navy (#1B2A4A) + Gold (#C9A227) & Inter / Noto Sans Tamil Design System')
    ctx['settings_obj'] = s
    return _render_cms(request, 'cms/theme_settings.html', ctx)


# ---------------------------------------------------------------------------
# 5. SEO & Technical Tools
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=ADMIN_ONLY_ROLES, read_roles=ALL_CMS_ROLES)
def seo_technical(request):
    broken_report = None
    sitemap_status = None

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_seo':
            path = (request.POST.get('path') or '/').strip()
            if not path.startswith('/'):
                path = '/' + path
            obj, _ = PageSEO.objects.get_or_create(path=path, defaults={'meta_title': 'J.K.K. Munirajah College of Technology'})
            obj.meta_title = (request.POST.get('meta_title') or '').strip() or obj.meta_title
            obj.meta_description = (request.POST.get('meta_description') or '').strip()
            og_id = _safe_int(request.POST.get('og_image_id'))
            obj.og_image = MediaAsset.objects.filter(id=og_id).first() if og_id else None
            obj.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageSEO', obj.id, f'Updated SEO metadata for {obj.path}')
            messages.success(request, f'Saved SEO metadata for {obj.path}.')
            return redirect('cms:seo')

        if action == 'delete_seo':
            obj = get_object_or_404(PageSEO, id=_safe_int(request.POST.get('seo_id')))
            spath, sid = obj.path, obj.id
            obj.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'PageSEO', sid, f'Deleted SEO entry {spath}')
            messages.success(request, f'Deleted SEO metadata for "{spath}".')
            return redirect('cms:seo')

        if action == 'reindex_search':
            from core.search_engine import MasterSearchEngine
            MasterSearchEngine.reset()
            MasterSearchEngine.get_instance()
            log_audit(request, 'reindex', 'MasterSearchEngine', 'all', 'Rebuilt global site search index from CMS data')
            messages.success(request, 'Master site search index rebuilt cleanly from latest CMS data.')
            return redirect('cms:seo')

        if action == 'run_link_check':
            issues = []
            for doc in DocumentAsset.objects.filter(status=DocumentAsset.STATUS_PUBLISHED):
                if not doc.href:
                    issues.append(f'Document #{doc.id} "{doc.title}" has missing PDF file/URL')
                elif doc.file and not Path(doc.file.path).exists():
                    issues.append(f'Document #{doc.id} "{doc.title}" file missing on disk')
            for asset in MediaAsset.objects.filter(is_active=True):
                if asset.file and not Path(asset.file.path).exists():
                    issues.append(f'Media #{asset.id} "{asset.title}" missing on disk')
            for nav in NavigationMenuItem.objects.filter(is_visible=True):
                if not nav.url or nav.url == '#':
                    issues.append(f'Menu "{nav.label_en}" points to empty or "#" link')
            broken_report = {
                'checked_docs': DocumentAsset.objects.filter(status=DocumentAsset.STATUS_PUBLISHED).count(),
                'checked_media': MediaAsset.objects.filter(is_active=True).count(),
                'checked_menus': NavigationMenuItem.objects.filter(is_visible=True).count(),
                'issues': issues,
            }
            log_audit(request, 'check_links', 'SEO', 'all', f'Ran broken-link audit ({len(issues)} issue(s) found)')

        if action == 'check_sitemap':
            sitemap_status = {
                'static_routes': 34,
                'departments': Department.objects.count(),
                'events': CampusEvent.objects.filter(status=CampusEvent.STATUS_PUBLISHED).count(),
                'custom_pages': PageContent.objects.filter(is_custom_page=True, status=PageContent.STATUS_PUBLISHED).count(),
                'robots_rule': 'Disallow: /admin/ • Sitemap: /sitemap.xml',
            }

    ctx = cms_base_context(request, 'seo', 'SEO & Technical Console', 'Meta Tags, OG Images, Broken-Link Checker, Sitemap/Robots & Master Search Reindex')
    ctx.update({
        'seo_items': PageSEO.objects.select_related('og_image').all(),
        'broken_report': broken_report,
        'sitemap_status': sitemap_status,
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/seo_technical.html', ctx)


# ---------------------------------------------------------------------------
# 6. Users & Roles + Immutable Audit Logs + Database Backup Download
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=SUPER_ONLY_ROLES, read_roles=SUPER_ONLY_ROLES)
def users_roles(request):
    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'create_user':
            email = (request.POST.get('email') or '').strip().lower()
            full_name = (request.POST.get('full_name') or '').strip()
            role = request.POST.get('role') or AdminUserProfile.ROLE_VIEWER
            password = request.POST.get('password') or ''
            if not email or not full_name or len(password) < 8:
                messages.error(request, 'Valid email, full name, and password (8+ chars) are required.')
            elif User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
                messages.error(request, f'A user with email {email} already exists.')
            else:
                u = User.objects.create_user(
                    username=email,
                    email=email,
                    password=password,
                    first_name=full_name,
                    is_staff=(role in (AdminUserProfile.ROLE_SUPER_ADMIN, AdminUserProfile.ROLE_ADMIN)),
                    is_superuser=(role == AdminUserProfile.ROLE_SUPER_ADMIN),
                )
                AdminUserProfile.objects.create(
                    user=u,
                    full_name=full_name,
                    role=role,
                    department=(request.POST.get('department') or '').strip(),
                    phone=(request.POST.get('phone') or '').strip(),
                )
                log_audit(request, 'create', 'AdminUserProfile', u.id, f'Created CMS user {email} as {role}')
                messages.success(request, f'Created CMS user {full_name} ({role}).')
            return redirect('cms:users')

        if action == 'update_user':
            profile = get_object_or_404(AdminUserProfile, id=_safe_int(request.POST.get('profile_id')))
            u = profile.user
            new_role = request.POST.get('role') or profile.role
            new_active = request.POST.get('is_active') == 'on'

            if u.id == request.user.id and (new_role != AdminUserProfile.ROLE_SUPER_ADMIN or not new_active):
                messages.error(request, 'You cannot downgrade or deactivate your own active Super Admin session.')
                return redirect('cms:users')

            old_role = profile.role
            profile.full_name = (request.POST.get('full_name') or profile.full_name).strip()
            profile.role = new_role
            profile.department = (request.POST.get('department') or '').strip()
            profile.phone = (request.POST.get('phone') or '').strip()
            if not new_active:
                profile.session_version += 1
            profile.save()

            u.is_active = new_active
            u.is_staff = new_role in (AdminUserProfile.ROLE_SUPER_ADMIN, AdminUserProfile.ROLE_ADMIN)
            u.is_superuser = new_role == AdminUserProfile.ROLE_SUPER_ADMIN
            u.first_name = profile.full_name
            u.save()

            log_audit(request, 'update', 'AdminUserProfile', u.id, f'Updated {u.email}: role {old_role} -> {new_role}, active={new_active}')
            messages.success(request, f'Updated user "{profile.full_name}".')
            return redirect('cms:users')

        if action == 'delete_user':
            profile = get_object_or_404(AdminUserProfile, id=_safe_int(request.POST.get('profile_id')))
            u = profile.user
            if u.id == request.user.id:
                messages.error(request, 'You cannot delete your own active Super Admin account.')
                return redirect('cms:users')
            email, uid = u.email, u.id
            u.delete()
            log_audit(request, 'delete', 'AdminUserProfile', uid, f'Deleted CMS user {email}')
            messages.success(request, f'Deleted CMS user "{email}".')
            return redirect('cms:users')

    ctx = cms_base_context(request, 'users', 'Users & Role Access Control', 'Manage Super Admin, Admin, Editor & Viewer accounts for JKKMCT Staff')
    ctx.update({
        'profiles': AdminUserProfile.objects.select_related('user').all(),
        'role_choices': AdminUserProfile.ROLE_CHOICES,
    })
    return _render_cms(request, 'cms/users_roles.html', ctx)


@cms_access(allowed_roles=SUPER_ONLY_ROLES, read_roles=SUPER_ONLY_ROLES)
def audit_logs(request):
    if request.GET.get('export') == 'csv':
        qs = AuditLog.objects.all()[:2000]
        csv_bytes = export_queryset_csv(
            ['ID', 'Timestamp', 'Actor Email', 'Role', 'Action', 'Model', 'Object ID', 'Summary', 'IP'],
            [
                [l.id, l.created_at.isoformat(), l.actor_email, l.actor_role, l.action, l.model_name, l.object_id, l.summary, l.ip_address]
                for l in qs
            ],
        )
        resp = HttpResponse(csv_bytes, content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="jkkmct_audit_logs.csv"'
        return resp

    q = (request.GET.get('q') or '').strip()
    action_filter = (request.GET.get('action_type') or '').strip()
    qs = AuditLog.objects.all()
    if action_filter:
        qs = qs.filter(action=action_filter)
    if q:
        qs = qs.filter(Q(actor_email__icontains=q) | Q(summary__icontains=q) | Q(model_name__icontains=q))
    logs_page = Paginator(qs, 40).get_page(request.GET.get('page') or 1)

    ctx = cms_base_context(request, 'audit_logs', 'Audit Log (Immutable Security Trail)', 'Records WHO changed WHAT and WHEN across every CMS screen — cannot be deleted or forged')
    ctx.update({
        'logs_page': logs_page,
        'actions': AuditLog.objects.values_list('action', flat=True).distinct().order_by('action'),
        'q': q,
        'action_filter': action_filter,
    })
    return _render_cms(request, 'cms/audit_logs.html', ctx)


@cms_access(allowed_roles=SUPER_ONLY_ROLES, read_roles=SUPER_ONLY_ROLES)
def backup_download(request):
    backup_path = build_daily_backup_if_needed()
    db_path = Path(settings.DATABASES['default']['NAME'])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        if db_path.exists():
            zf.write(db_path, arcname='db.sqlite3')
        snapshot = {
            'generated_at': timezone.now().isoformat(),
            'counts': {
                'departments': Department.objects.count(),
                'news': NewsArticle.objects.count(),
                'events': CampusEvent.objects.count(),
                'documents': DocumentAsset.objects.count(),
                'media': MediaAsset.objects.count(),
                'submissions': FormSubmission.objects.count(),
            },
        }
        zf.writestr('cms_summary.json', json.dumps(snapshot, indent=2))
    buf.seek(0)
    log_audit(request, 'backup', 'Database', backup_path.name, 'Downloaded full SQLite CMS database backup ZIP')
    resp = HttpResponse(buf.getvalue(), content_type='application/zip')
    resp['Content-Disposition'] = f'attachment; filename="jkkmct_cms_backup_{timezone.now().strftime("%Y-%m-%d")}.zip"'
    return resp

import csv
import io
import json
import zipfile
from datetime import timedelta
from xml.etree import ElementTree as ET

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify

from cms.decorators import ALL_CMS_ROLES, ADMIN_ONLY_ROLES, CONTENT_ROLES, cms_access
from cms.models import (
    AdmissionFieldConfig,
    AuditLog,
    AwardItem,
    BusRoute,
    CampusEvent,
    CampusFacility,
    Committee,
    ContentRevision,
    Department,
    DocumentAsset,
    FAQItem,
    FacultyMember,
    FormSubmission,
    HomeSection,
    HomeSlide,
    MediaAsset,
    MoURecord,
    NewsArticle,
    PageContent,
    Programme,
    Recruiter,
    ResearchItem,
    SiteSetting,
    Testimonial,
    publish_due_scheduled_items,
)
from cms.services import (
    build_daily_backup_if_needed,
    export_queryset_csv,
    find_media_usages,
    get_user_role,
    invalidate_public_caches,
    log_audit,
    process_media_upload,
    save_revision,
    validate_document_upload,
)


def cms_base_context(request, active_nav: str, page_title: str, page_subtitle: str = '') -> dict:
    """Shared context powering sidebar badges, header alerts, and user role UI."""
    settings_obj = SiteSetting.get_solo()
    unread_inquiries = FormSubmission.objects.filter(is_read=False).count()
    draft_items = (
        NewsArticle.objects.filter(status=NewsArticle.STATUS_DRAFT).count()
        + CampusEvent.objects.filter(status=CampusEvent.STATUS_DRAFT).count()
    )
    role = get_user_role(request.user)
    return {
        'active_nav': active_nav,
        'active_menu': active_nav,
        'page_title': page_title,
        'page_subtitle': page_subtitle,
        'cms_role': role,
        'user_role': role,
        'can_edit_content': role in CONTENT_ROLES,
        'is_admin_or_super': role in ADMIN_ONLY_ROLES,
        'is_super_admin': role == 'super_admin',
        'site_settings': settings_obj,
        'unread_inquiries_count': unread_inquiries,
        'draft_items_count': draft_items,
        'notification_count': unread_inquiries + draft_items,
        'all_media_folders': MediaAsset.FOLDER_CHOICES,
    }


def _render_cms(request, template_name: str, context: dict):
    resp = render(request, template_name, context)
    resp['X-Robots-Tag'] = 'noindex, nofollow'
    return resp


def _safe_int(val, default=0) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _parse_json_lines(raw: str) -> list:
    items = []
    for line in (raw or '').splitlines():
        clean = line.strip()
        if clean:
            items.append(clean)
    return items


def _parse_tabular_upload(uploaded_file):
    """Parses CSV or simple .xlsx files without third-party dependencies."""
    name = (uploaded_file.name or '').lower()
    raw_bytes = uploaded_file.read()
    rows = []
    if name.endswith('.xlsx'):
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            shared_strings = []
            if 'xl/sharedStrings.xml' in zf.namelist():
                root = ET.fromstring(zf.read('xl/sharedStrings.xml'))
                for si in root.findall('.//{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si'):
                    parts = [t.text or '' for t in si.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')]
                    shared_strings.append(''.join(parts))
            sheet_candidates = [n for n in sorted(zf.namelist()) if n.startswith('xl/worksheets/sheet') and n.endswith('.xml')]
            if not sheet_candidates:
                return []
            ws_root = ET.fromstring(zf.read(sheet_candidates[0]))
            ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
            raw_table = []
            for row_el in ws_root.findall(f'.//{ns}row'):
                row_vals = []
                for cell in row_el.findall(f'{ns}c'):
                    ctype = cell.attrib.get('t', '')
                    v_el = cell.find(f'{ns}v')
                    inline_el = cell.find(f'{ns}is')
                    if ctype == 's' and v_el is not None and v_el.text is not None:
                        idx = int(v_el.text)
                        row_vals.append(shared_strings[idx] if idx < len(shared_strings) else '')
                    elif ctype == 'inlineStr' and inline_el is not None:
                        row_vals.append(''.join(t.text or '' for t in inline_el.iter(f'{ns}t')))
                    elif v_el is not None and v_el.text is not None:
                        row_vals.append(v_el.text)
                    else:
                        row_vals.append('')
                if any(v.strip() for v in row_vals):
                    raw_table.append(row_vals)
            if len(raw_table) < 2:
                return []
            headers = [h.strip() for h in raw_table[0]]
            for r in raw_table[1:]:
                padded = r + [''] * max(0, len(headers) - len(r))
                rows.append(dict(zip(headers, padded)))
        return rows

    text = raw_bytes.decode('utf-8-sig', errors='replace')
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        rows.append({(k or '').strip(): (v or '').strip() for k, v in row.items()})
    return rows


# ---------------------------------------------------------------------------
# 1. Dashboard Overview & Global Search
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=ALL_CMS_ROLES, read_roles=ALL_CMS_ROLES)
def dashboard(request):
    publish_due_scheduled_items()
    build_daily_backup_if_needed()

    ctx = cms_base_context(
        request,
        active_nav='dashboard',
        page_title='Dashboard Overview',
        page_subtitle='J.K.K. Munirajah College of Technology (Autonomous) • Live CMS Control Centre',
    )
    settings_obj = ctx['site_settings']
    week_ago = timezone.now() - timedelta(days=7)

    unconfirmed_items = []
    if not settings_obj.tnea_confirmed:
        unconfirmed_items.append(f'TNEA Counselling Code {settings_obj.tnea_code} (marked To be confirmed)')
    if not settings_obj.campus_confirmed:
        unconfirmed_items.append(f'Campus Area: {settings_obj.campus_acres} vs {settings_obj.campus_acres_alt}')
    unconfirmed_progs = Programme.objects.filter(intake_confirmed=False).count()
    if unconfirmed_progs:
        unconfirmed_items.append(f'{unconfirmed_progs} Programme intake figure(s) awaiting office verification')
    unconfirmed_committees = Committee.objects.filter(is_confirmed=False).count()
    if unconfirmed_committees:
        unconfirmed_items.append(f'{unconfirmed_committees} Committee / Anti-Ragging roster(s) needing 2026-27 update')

    upcoming_events = CampusEvent.objects.filter(status=CampusEvent.STATUS_PUBLISHED, iso_date__gte='2026-01-01').count()
    total_events = CampusEvent.objects.count()
    admission_week = FormSubmission.objects.filter(
        form_type=FormSubmission.TYPE_ADMISSION, created_at__gte=week_ago
    ).count()
    admission_total = FormSubmission.objects.filter(form_type=FormSubmission.TYPE_ADMISSION).count()

    ctx.update({
        # Row 1: Matches reference dashboard screenshot structure with real JKKMCT counts
        'row1_cards': [
            {
                'label': 'Faculty Members',
                'value': FacultyMember.objects.filter(is_active=True).count(),
                'sub': f'{Department.objects.count()} Academic Departments',
                'url': 'cms:academics_tab',
                'url_arg': 'faculty',
                'accent': 'navy',
            },
            {
                'label': 'News & Announcements',
                'value': NewsArticle.objects.count(),
                'sub': f'{NewsArticle.objects.filter(status="published").count()} published • {NewsArticle.objects.filter(status="draft").count()} drafts',
                'url': 'cms:news_events',
                'url_arg': None,
                'accent': 'gold',
            },
            {
                'label': 'Campus Gallery Photos',
                'value': MediaAsset.objects.filter(media_type='image', is_active=True).count(),
                'sub': 'All assets WebP-optimised with alt text',
                'url': 'cms:media',
                'url_arg': None,
                'accent': 'navy',
            },
            {
                'label': 'Contact Inquiries',
                'value': FormSubmission.objects.filter(form_type=FormSubmission.TYPE_CONTACT).count(),
                'sub': f'{FormSubmission.objects.filter(is_read=False).count()} unread across all inboxes',
                'url': 'cms:inquiries',
                'url_arg': None,
                'accent': 'gold',
            },
        ],
        # Row 2: 6 JKKMCT-specific operational cards
        'row2_cards': [
            {
                'label': 'Programmes',
                'value': Programme.objects.filter(is_active=True).count(),
                'sub': '12 UG + 3 PG (B.E./B.Tech/M.E./MBA/MCA)',
                'url': 'cms:academics_tab',
                'url_arg': 'programmes',
            },
            {
                'label': 'Departments',
                'value': Department.objects.count(),
                'sub': 'Engineering, S&H & Management',
                'url': 'cms:academics',
                'url_arg': None,
            },
            {
                'label': 'Events',
                'value': total_events,
                'sub': f'{upcoming_events} upcoming / recent 2026',
                'url': 'cms:news_events_tab',
                'url_arg': 'events',
            },
            {
                'label': 'Documents in Vault',
                'value': DocumentAsset.objects.count(),
                'sub': 'Mandatory Disclosures, NIRF, Exam & AU',
                'url': 'cms:documents',
                'url_arg': None,
            },
            {
                'label': 'Admission Enquiries',
                'value': admission_week,
                'sub': f'New this week • {admission_total} total',
                'url': 'cms:admissions',
                'url_arg': None,
            },
            {
                'label': 'Placement Records',
                'value': DocumentAsset.objects.filter(category='Placement Records').count(),
                'sub': f'{Recruiter.objects.filter(is_active=True).count()} recruiters • {MoURecord.objects.count()} MoUs',
                'url': 'cms:placement',
                'url_arg': None,
            },
        ],
        'recent_activities': AuditLog.objects.all()[:10],
        'pending_attention': {
            'unread_inquiries': FormSubmission.objects.filter(is_read=False).count(),
            'draft_news': NewsArticle.objects.filter(status=NewsArticle.STATUS_DRAFT).count()
            + CampusEvent.objects.filter(status=CampusEvent.STATUS_DRAFT).count(),
            'pdf_placeholders': DocumentAsset.objects.filter(file='', external_url='').count(),
            'unconfirmed_items': unconfirmed_items,
        },
        'quick_actions': [
            {'title': 'Add / Edit News & Circulars', 'desc': f'{NewsArticle.objects.count()} archive rows + Special Days', 'url': 'cms:news_events', 'arg': None},
            {'title': 'Home Poster & Slider Manager', 'desc': 'Manage Sports Day / Admission popup & hero slides', 'url': 'cms:home_slides', 'arg': None},
            {'title': 'Manage 14 Homepage Sections', 'desc': 'Reorder, toggle visibility, edit EN + TA copy', 'url': 'cms:home_sections', 'arg': None},
            {'title': 'PDF & Document Vault', 'desc': f'{DocumentAsset.objects.count()} verified statutory PDFs & links', 'url': 'cms:documents', 'arg': None},
            {'title': 'Gallery & Media Library', 'desc': 'Upload images (WebP + alt-text) & pick assets', 'url': 'cms:media', 'arg': None},
            {'title': 'Admission & Contact Inboxes', 'desc': 'Review leads, reply via email & export CSV', 'url': 'cms:inquiries', 'arg': None},
            {'title': 'Faculty & Academics', 'desc': f'{FacultyMember.objects.count()} faculty across {Department.objects.count()} depts', 'url': 'cms:academics', 'arg': None},
            {'title': 'Placement, Recruiters & MoUs', 'desc': f'{Recruiter.objects.count()} recruiters & {MoURecord.objects.count()} MoUs', 'url': 'cms:placement', 'arg': None},
        ],
    })
    return _render_cms(request, 'cms/dashboard.html', ctx)


@cms_access(allowed_roles=ALL_CMS_ROLES, read_roles=ALL_CMS_ROLES)
def global_search(request):
    q = (request.GET.get('q') or '').strip()
    ctx = cms_base_context(request, 'dashboard', 'Global CMS Search', f'Results across all JKKMCT content tables for "{q}"')
    results = {}
    if q:
        results = {
            'departments': Department.objects.filter(Q(name_en__icontains=q) | Q(short_code__icontains=q) | Q(overview_en__icontains=q))[:12],
            'faculty': FacultyMember.objects.filter(Q(name__icontains=q) | Q(designation__icontains=q) | Q(department__name_en__icontains=q))[:20],
            'news': NewsArticle.objects.filter(Q(title__icontains=q) | Q(category__icontains=q) | Q(department__icontains=q))[:25],
            'events': CampusEvent.objects.filter(Q(title__icontains=q) | Q(category__icontains=q) | Q(organised_by__icontains=q))[:15],
            'documents': DocumentAsset.objects.filter(Q(title__icontains=q) | Q(category__icontains=q))[:15],
            'pages': PageContent.objects.filter(Q(title_en__icontains=q) | Q(body_en__icontains=q) | Q(slug__icontains=q))[:15],
            'media': MediaAsset.objects.filter(Q(title__icontains=q) | Q(alt_text__icontains=q) | Q(folder__icontains=q))[:15],
        }
    ctx.update({'q': q, 'results': results})
    return _render_cms(request, 'cms/global_search.html', ctx)


# ---------------------------------------------------------------------------
# 2. Home Slider & Posters
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def home_slides(request):
    settings_obj = SiteSetting.get_solo()
    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_behaviour':
            settings_obj.intro_enabled = request.POST.get('intro_enabled') == 'on'
            settings_obj.poster_enabled = request.POST.get('poster_enabled') == 'on'
            settings_obj.poster_once_per_session = request.POST.get('poster_once_per_session') == 'on'
            settings_obj.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'SiteSetting', settings_obj.id, 'Updated homepage intro video & poster dialog toggles')
            messages.success(request, 'Homepage Intro Video & Poster Dialog settings saved.')
            return redirect('cms:home_slides')

        if action == 'save_slide':
            slide_id = _safe_int(request.POST.get('slide_id'))
            slide = HomeSlide.objects.filter(id=slide_id).first() if slide_id else HomeSlide()
            if slide_id and not slide:
                messages.error(request, 'Slide not found.')
                return redirect('cms:home_slides')

            slide.slide_type = request.POST.get('slide_type') or HomeSlide.TYPE_POSTER
            slide.title_en = (request.POST.get('title_en') or '').strip()
            slide.title_ta = (request.POST.get('title_ta') or '').strip()
            slide.link_url = (request.POST.get('link_url') or '/admission/').strip()
            slide.order = max(1, _safe_int(request.POST.get('order'), 1))
            slide.is_active = request.POST.get('is_active') == 'on'
            image_id = _safe_int(request.POST.get('image_id'))
            slide.image = MediaAsset.objects.filter(id=image_id).first() if image_id else None

            try:
                slide.full_clean()
                slide.save()
                save_revision(request, 'HomeSlide', slide.id, slide.title_en, {
                    'slide_type': slide.slide_type,
                    'title_en': slide.title_en,
                    'title_ta': slide.title_ta,
                    'link_url': slide.link_url,
                    'image_id': slide.image_id,
                    'order': slide.order,
                    'is_active': slide.is_active,
                }, 'Saved home slide/poster')
                invalidate_public_caches()
                log_audit(request, 'save', 'HomeSlide', slide.id, f'Saved {slide.get_slide_type_display()}: {slide.title_en}')
                messages.success(request, f'Saved "{slide.title_en}". Public homepage updated.')
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))
            return redirect('cms:home_slides')

        if action == 'delete_slide':
            slide = get_object_or_404(HomeSlide, id=_safe_int(request.POST.get('slide_id')))
            title = slide.title_en
            sid = slide.id
            slide.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'HomeSlide', sid, f'Deleted slide: {title}')
            messages.success(request, f'Deleted slide "{title}".')
            return redirect('cms:home_slides')

    ctx = cms_base_context(request, 'home_slides', 'Home Slider & Posters', 'Manage Intro Preloader, Poster Dialog (Media Library only), Hero Slides & Announcements Ticker')
    ctx.update({
        'poster_slides': HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_POSTER).select_related('image'),
        'hero_slides': HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_HERO).select_related('image'),
        'ticker_slides': HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_TICKER).select_related('image'),
        'slide_types': HomeSlide.TYPE_CHOICES,
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/home_slides.html', ctx)


# ---------------------------------------------------------------------------
# 3. Home Management (14 Ordered Sections)
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def home_sections(request):
    tab = request.GET.get('tab') or 'sections'
    if tab not in ('sections', 'testimonials', 'faqs', 'awards'):
        tab = 'sections'

    if request.method == 'POST':
        action = request.POST.get('action') or 'save_section'
        if action == 'save_testimonial':
            tid = _safe_int(request.POST.get('item_id'))
            t = get_object_or_404(Testimonial, id=tid) if tid else Testimonial()
            t.name = request.POST.get('name', '').strip()
            t.role_or_batch = request.POST.get('role_or_batch', '').strip()
            t.quote = request.POST.get('quote', '').strip()
            t.quote_ta = request.POST.get('quote_ta', '').strip()
            t.initials = request.POST.get('initials', '').strip() or (t.name[:2].upper() if t.name else 'JK')
            t.order = max(1, _safe_int(request.POST.get('order'), 1))
            t.is_active = request.POST.get('is_active', 'on') == 'on'
            img_id = _safe_int(request.POST.get('photo_id'))
            t.photo = MediaAsset.objects.filter(id=img_id).first() if img_id else None
            t.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'Testimonial', t.id, f'Saved testimonial for {t.name}')
            messages.success(request, f'Saved testimonial "{t.name}".')
            return redirect(f'{request.path}?tab=testimonials')

        if action == 'delete_testimonial':
            t = get_object_or_404(Testimonial, id=_safe_int(request.POST.get('item_id')))
            name, tid = t.name, t.id
            t.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'Testimonial', tid, f'Deleted testimonial {name}')
            messages.success(request, f'Removed testimonial "{name}".')
            return redirect(f'{request.path}?tab=testimonials')

        if action == 'save_faq':
            fid = _safe_int(request.POST.get('item_id'))
            fq = get_object_or_404(FAQItem, id=fid) if fid else FAQItem()
            fq.question_en = request.POST.get('question_en', '').strip()
            fq.question_ta = request.POST.get('question_ta', '').strip()
            fq.answer_en = request.POST.get('answer_en', '').strip()
            fq.answer_ta = request.POST.get('answer_ta', '').strip()
            fq.order = max(1, _safe_int(request.POST.get('order'), 1))
            fq.is_active = request.POST.get('is_active', 'on') == 'on'
            fq.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'FAQItem', fq.id, f'Saved FAQ: {fq.question_en[:60]}')
            messages.success(request, 'Saved FAQ item.')
            return redirect(f'{request.path}?tab=faqs')

        if action == 'delete_faq':
            fq = get_object_or_404(FAQItem, id=_safe_int(request.POST.get('item_id')))
            qid = fq.id
            fq.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'FAQItem', qid, 'Deleted FAQ item')
            messages.success(request, 'Removed FAQ item.')
            return redirect(f'{request.path}?tab=faqs')

        if action == 'save_award':
            aid = _safe_int(request.POST.get('item_id'))
            aw = get_object_or_404(AwardItem, id=aid) if aid else AwardItem()
            aw.year = request.POST.get('year', '2026').strip()
            aw.title_en = request.POST.get('title_en', '').strip()
            aw.title_ta = request.POST.get('title_ta', '').strip()
            aw.order = max(1, _safe_int(request.POST.get('order'), 1))
            aw.is_active = request.POST.get('is_active', 'on') == 'on'
            aw.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'AwardItem', aw.id, f'Saved award: {aw.title_en[:60]}')
            messages.success(request, f'Saved award "{aw.title_en}".')
            return redirect(f'{request.path}?tab=awards')

        if action == 'delete_award':
            aw = get_object_or_404(AwardItem, id=_safe_int(request.POST.get('item_id')))
            aid = aw.id
            aw.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'AwardItem', aid, 'Deleted award item')
            messages.success(request, 'Removed award entry.')
            return redirect(f'{request.path}?tab=awards')

        if action == 'reorder_all':
            for section in HomeSection.objects.all():
                new_order = _safe_int(request.POST.get(f'order_{section.id}'), section.order)
                is_vis = request.POST.get(f'visible_{section.id}') == 'on'
                if section.order != new_order or section.is_visible != is_vis:
                    section.order = new_order
                    section.is_visible = is_vis
                    section.save(update_fields=['order', 'is_visible', 'updated_at'])
            invalidate_public_caches()
            log_audit(request, 'reorder', 'HomeSection', 'all', 'Updated homepage section order & visibility')
            messages.success(request, 'Homepage section order & visibility saved.')
            return redirect('cms:home_sections')

        if action == 'create_section':
            label = (request.POST.get('label') or '').strip()
            raw_key = (request.POST.get('key') or label).strip()
            key = slugify(raw_key).replace('-', '_')[:40]
            if not key or not label:
                messages.error(request, 'Section key and label are required.')
                return redirect(request.path)
            if HomeSection.objects.filter(key=key).exists():
                messages.error(request, f'Section key "{key}" already exists.')
                return redirect(request.path)
            sec = HomeSection.objects.create(
                key=key,
                label=label,
                eyebrow_en=request.POST.get('eyebrow_en', '').strip(),
                eyebrow_ta=request.POST.get('eyebrow_ta', '').strip(),
                title_en=request.POST.get('title_en', '').strip() or label,
                title_ta=request.POST.get('title_ta', '').strip(),
                subtitle_en=request.POST.get('subtitle_en', '').strip(),
                subtitle_ta=request.POST.get('subtitle_ta', '').strip(),
                body_en=request.POST.get('body_en', '').strip(),
                body_ta=request.POST.get('body_ta', '').strip(),
                order=max(1, _safe_int(request.POST.get('order'), HomeSection.objects.count() + 1)),
                is_visible=request.POST.get('is_visible', 'on') == 'on',
            )
            invalidate_public_caches()
            log_audit(request, 'create', 'HomeSection', sec.id, f'Created homepage section "{sec.label}"')
            messages.success(request, f'Created homepage section "{sec.label}".')
            return redirect(f'{request.path}?edit={sec.id}')

        if action == 'delete_section':
            sec = get_object_or_404(HomeSection, id=_safe_int(request.POST.get('section_id')))
            label, sid = sec.label, sec.id
            sec.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'HomeSection', sid, f'Deleted homepage section "{label}"')
            messages.success(request, f'Deleted homepage section "{label}".')
            return redirect(request.path)

        sec = get_object_or_404(HomeSection, id=_safe_int(request.POST.get('section_id')))
        save_revision(request, 'HomeSection', sec.id, sec.title_en or sec.label, {
            'order': sec.order,
            'is_visible': sec.is_visible,
            'eyebrow_en': sec.eyebrow_en,
            'eyebrow_ta': sec.eyebrow_ta,
            'title_en': sec.title_en,
            'title_ta': sec.title_ta,
            'subtitle_en': sec.subtitle_en,
            'subtitle_ta': sec.subtitle_ta,
            'body_en': sec.body_en,
            'body_ta': sec.body_ta,
            'cta_label': sec.cta_label,
            'cta_url': sec.cta_url,
            'image_id': sec.image_id,
        }, 'Pre-edit snapshot')
        sec.order = max(1, _safe_int(request.POST.get('order'), sec.order))
        sec.is_visible = request.POST.get('is_visible') == 'on'
        sec.eyebrow_en = request.POST.get('eyebrow_en', '').strip()
        sec.eyebrow_ta = request.POST.get('eyebrow_ta', '').strip()
        sec.title_en = request.POST.get('title_en', '').strip()
        sec.title_ta = request.POST.get('title_ta', '').strip()
        sec.subtitle_en = request.POST.get('subtitle_en', '').strip()
        sec.subtitle_ta = request.POST.get('subtitle_ta', '').strip()
        sec.body_en = request.POST.get('body_en', '').strip()
        sec.body_ta = request.POST.get('body_ta', '').strip()
        sec.cta_label = request.POST.get('cta_label', '').strip()
        sec.cta_url = request.POST.get('cta_url', '').strip()
        img_id = _safe_int(request.POST.get('image_id'))
        sec.image = MediaAsset.objects.filter(id=img_id).first() if img_id else None
        sec.save()
        invalidate_public_caches()
        log_audit(request, 'update', 'HomeSection', sec.id, f'Updated homepage section "{sec.label}"')
        messages.success(request, f'Updated homepage section "{sec.label}".')
        return redirect(f'{request.path}?edit={sec.id}')

    edit_id = _safe_int(request.GET.get('edit'))
    sections = list(HomeSection.objects.select_related('image').all())
    editing = next((s for s in sections if s.id == edit_id), sections[0] if sections else None)
    revisions = ContentRevision.objects.filter(content_type='HomeSection', object_id=str(editing.id))[:10] if editing else []
    ctx = cms_base_context(request, 'home_sections', 'Home Management (14 Sections + Dynamic Lists)', 'Reorder sections, edit EN/TA copy, and manage Alumni Testimonials, FAQs & Awards')
    ctx.update({
        'tab': tab,
        'sections': sections,
        'editing': editing,
        'revisions': revisions,
        'testimonials_list': Testimonial.objects.select_related('photo').all(),
        'faqs_list': FAQItem.objects.all(),
        'awards_list': AwardItem.objects.all(),
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/home_sections.html', ctx)


# ---------------------------------------------------------------------------
# 4. About Us & Institutional Desks
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def about_section(request):
    if request.method == 'POST':
        action = request.POST.get('action') or 'save_page'
        if action == 'save_page':
            page = get_object_or_404(PageContent, id=_safe_int(request.POST.get('page_id')))
            save_revision(request, 'PageContent', page.id, page.title_en, {
                'title_en': page.title_en,
                'title_ta': page.title_ta,
                'subtitle_en': page.subtitle_en,
                'subtitle_ta': page.subtitle_ta,
                'body_en': page.body_en,
                'body_ta': page.body_ta,
                'banner_image_id': page.banner_image_id,
                'is_confirmed': page.is_confirmed,
                'status': page.status,
            }, 'Pre-edit snapshot')
            page.title_en = request.POST.get('title_en', '').strip() or page.title_en
            page.title_ta = request.POST.get('title_ta', '').strip()
            page.subtitle_en = request.POST.get('subtitle_en', '').strip()
            page.subtitle_ta = request.POST.get('subtitle_ta', '').strip()
            page.body_en = request.POST.get('body_en', '').strip()
            page.body_ta = request.POST.get('body_ta', '').strip()
            img_id = _safe_int(request.POST.get('banner_image_id'))
            page.banner_image = MediaAsset.objects.filter(id=img_id).first() if img_id else None
            page.is_confirmed = request.POST.get('is_confirmed') == 'on'
            page.status = request.POST.get('status') or PageContent.STATUS_PUBLISHED
            page.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageContent', page.id, f'Updated About page "{page.title_en}"')
            messages.success(request, f'Saved "{page.title_en}".')
            return redirect(f'{request.path}?slug={page.slug}')

        if action == 'create_page':
            title_en = (request.POST.get('title_en') or '').strip()
            slug_cand = slugify(request.POST.get('slug') or title_en)[:140]
            if not title_en or not slug_cand:
                messages.error(request, 'Page title and slug are required.')
                return redirect(request.path)
            if PageContent.objects.filter(slug=slug_cand).exists():
                messages.error(request, f'Slug "{slug_cand}" already exists.')
                return redirect(request.path)
            page = PageContent.objects.create(
                group='about',
                slug=slug_cand,
                title_en=title_en,
                title_ta=request.POST.get('title_ta', '').strip(),
                subtitle_en=request.POST.get('subtitle_en', '').strip(),
                subtitle_ta=request.POST.get('subtitle_ta', '').strip(),
                body_en=request.POST.get('body_en', '').strip(),
                body_ta=request.POST.get('body_ta', '').strip(),
                status=request.POST.get('status') or PageContent.STATUS_PUBLISHED,
            )
            invalidate_public_caches()
            log_audit(request, 'create', 'PageContent', page.id, f'Created About page "{page.title_en}"')
            messages.success(request, f'Created "{page.title_en}".')
            return redirect(f'{request.path}?slug={page.slug}')

        if action == 'delete_page':
            page = get_object_or_404(PageContent, id=_safe_int(request.POST.get('page_id')))
            title, pid = page.title_en, page.id
            page.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'PageContent', pid, f'Deleted About page "{title}"')
            messages.success(request, f'Deleted "{title}".')
            return redirect(request.path)

        if action == 'save_campus_claim':
            s = SiteSetting.get_solo()
            s.campus_acres = request.POST.get('campus_acres', s.campus_acres).strip()
            s.campus_acres_alt = request.POST.get('campus_acres_alt', s.campus_acres_alt).strip()
            s.campus_confirmed = request.POST.get('campus_confirmed') == 'on'
            s.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'SiteSetting', s.id, 'Updated campus acreage verification status')
            messages.success(request, 'Campus acreage settings updated.')
            return redirect(request.path)

    about_pages = list(PageContent.objects.filter(group='about').select_related('banner_image'))
    sel_slug = request.GET.get('slug') or (about_pages[0].slug if about_pages else '')
    selected_page = next((p for p in about_pages if p.slug == sel_slug), about_pages[0] if about_pages else None)
    revisions = ContentRevision.objects.filter(content_type='PageContent', object_id=str(selected_page.id))[:10] if selected_page else []
    ctx = cms_base_context(request, 'about', 'About Us & Leadership Desks', 'Institution Story, Trust, Vision/Mission, Chairman/Director/Principal Desks, Milestones & Accreditations')
    ctx.update({
        'about_pages': about_pages,
        'selected_page': selected_page,
        'revisions': revisions,
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/about_section.html', ctx)


# ---------------------------------------------------------------------------
# 5. Academics (Departments, Programmes, Syllabus, Faculty, Calendar, Timetable)
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def academics_section(request, tab='departments'):
    valid_tabs = ('departments', 'programmes', 'syllabus', 'faculty', 'calendar', 'timetable')
    if tab not in valid_tabs:
        tab = 'departments'

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_department':
            did = _safe_int(request.POST.get('dept_id'))
            if did:
                dept = get_object_or_404(Department, id=did)
                save_revision(request, 'Department', dept.id, dept.name_en, {
                    'name_en': dept.name_en,
                    'name_ta': dept.name_ta,
                    'overview_en': dept.overview_en,
                    'overview_ta': dept.overview_ta,
                    'peo_pso': dept.peo_pso,
                    'publications_text': dept.publications_text,
                }, 'Pre-edit snapshot')
            else:
                dept = Department()
                raw_name = request.POST.get('name_en', '').strip()
                if not raw_name:
                    messages.error(request, 'Department name is required.')
                    return redirect('/admin/academics/departments/')
                base_slug = slugify(request.POST.get('slug') or raw_name)[:140] or 'department'
                slug_cand = base_slug
                idx = 1
                while Department.objects.filter(slug=slug_cand).exists():
                    idx += 1
                    slug_cand = f'{base_slug[:130]}-{idx}'
                dept.slug = slug_cand
                dept.order = Department.objects.count() + 1
            dept.name_en = request.POST.get('name_en', dept.name_en).strip()
            dept.name_ta = request.POST.get('name_ta', '').strip()
            dept.short_code = request.POST.get('short_code', dept.short_code).strip() or dept.name_en[:8].upper()
            dept.overview_en = request.POST.get('overview_en', '').strip()
            dept.overview_ta = request.POST.get('overview_ta', '').strip()
            dept.peo_pso = request.POST.get('peo_pso', '').strip()
            dept.publications_text = request.POST.get('publications_text', '').strip()
            vm_lines = _parse_json_lines(request.POST.get('vision_mission_lines', ''))
            if vm_lines:
                dept.vision_mission_json = vm_lines
            img_id = _safe_int(request.POST.get('image_id'))
            dept.image = MediaAsset.objects.filter(id=img_id).first() if img_id else dept.image
            dept.save()
            invalidate_public_caches()
            log_audit(request, 'save' if not did else 'update', 'Department', dept.id, f'Saved department {dept.name_en}')
            messages.success(request, f'Saved department "{dept.name_en}".')
            return redirect(f'/admin/academics/departments/?dept={dept.id}')

        if action == 'delete_department':
            dept = get_object_or_404(Department, id=_safe_int(request.POST.get('dept_id')))
            dname, did = dept.name_en, dept.id
            dept.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'Department', did, f'Deleted department {dname}')
            messages.success(request, f'Deleted department "{dname}".')
            return redirect('/admin/academics/departments/')

        if action == 'save_programme':
            pid = _safe_int(request.POST.get('prog_id'))
            prog = get_object_or_404(Programme, id=pid) if pid else Programme()
            prog.department_id = _safe_int(request.POST.get('department_id')) or None
            prog.name = request.POST.get('name', '').strip()
            prog.degree_level = request.POST.get('degree_level') or Programme.LEVEL_UG
            prog.intake_seats = max(1, _safe_int(request.POST.get('intake_seats'), 60))
            prog.intake_alt_claim = request.POST.get('intake_alt_claim', '').strip()
            prog.intake_confirmed = request.POST.get('intake_confirmed') == 'on'
            prog.started_year = request.POST.get('started_year', '').strip()
            prog.duration = request.POST.get('duration', '').strip()
            prog.regulation = request.POST.get('regulation', '').strip()
            prog.eligibility = request.POST.get('eligibility', '').strip()
            prog.is_active = request.POST.get('is_active') == 'on'
            prog.order = max(1, _safe_int(request.POST.get('order'), 1))
            prog.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'Programme', prog.id, f'Saved programme {prog.name} (intake {prog.intake_seats})')
            messages.success(request, f'Saved programme "{prog.name}".')
            return redirect('/admin/academics/programmes/')

        if action == 'delete_programme':
            prog = get_object_or_404(Programme, id=_safe_int(request.POST.get('prog_id')))
            pname, pid = prog.name, prog.id
            prog.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'Programme', pid, f'Deleted programme {pname}')
            messages.success(request, f'Deleted programme "{pname}".')
            return redirect('/admin/academics/programmes/')

        if action == 'save_syllabus':
            dept = get_object_or_404(Department, id=_safe_int(request.POST.get('dept_id')))
            regs = []
            lines = _parse_json_lines(request.POST.get('regulations_lines', ''))
            for ln in lines:
                parts = [p.strip() for p in ln.split('|')]
                regs.append({'regulation': parts[0], 'status': parts[1] if len(parts) > 1 else 'Active', 'pdf_url': parts[2] if len(parts) > 2 else ''})
            dept.syllabus_regulations_json = regs
            dept.save(update_fields=['syllabus_regulations_json'])
            invalidate_public_caches()
            log_audit(request, 'update', 'Department', dept.id, f'Updated syllabus regulations for {dept.name_en}')
            messages.success(request, f'Saved syllabus regulations for {dept.short_code}.')
            return redirect('/admin/academics/syllabus/')

        if action == 'save_faculty':
            fid = _safe_int(request.POST.get('faculty_id'))
            fac = get_object_or_404(FacultyMember, id=fid) if fid else FacultyMember()
            fac.department_id = _safe_int(request.POST.get('department_id')) or None
            fac.sno = max(1, _safe_int(request.POST.get('sno'), 1))
            fac.name = request.POST.get('name', '').strip()
            fac.designation = request.POST.get('designation', '').strip()
            fac.qualification = request.POST.get('qualification', '').strip()
            fac.experience = request.POST.get('experience', '').strip()
            fac.email = request.POST.get('email', '').strip()
            fac.phone = request.POST.get('phone', '').strip()
            fac.subjects = request.POST.get('subjects', '').strip()
            fac.is_hod = request.POST.get('is_hod') == 'on'
            fac.is_active = request.POST.get('is_active', 'on') == 'on'
            photo_id = _safe_int(request.POST.get('photo_id'))
            fac.photo = MediaAsset.objects.filter(id=photo_id).first() if photo_id else None
            fac.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'FacultyMember', fac.id, f'Saved faculty member {fac.name}')
            messages.success(request, f'Saved faculty profile "{fac.name}".')
            return redirect('/admin/academics/faculty/')

        if action == 'delete_faculty':
            fac = get_object_or_404(FacultyMember, id=_safe_int(request.POST.get('faculty_id')))
            name = fac.name
            fac_id = fac.id
            fac.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'FacultyMember', fac_id, f'Deleted faculty {name}')
            messages.success(request, f'Deleted faculty member "{name}".')
            return redirect('/admin/academics/faculty/')

        if action == 'save_academic_doc':
            page = get_object_or_404(PageContent, slug=request.POST.get('page_slug'))
            page.body_en = request.POST.get('body_en', '').strip()
            page.body_ta = request.POST.get('body_ta', '').strip()
            page.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageContent', page.id, f'Updated {page.title_en}')
            messages.success(request, f'Updated "{page.title_en}".')
            return redirect(f'/admin/academics/{tab}/')

    ctx = cms_base_context(request, 'academics', 'Academics Manager', '12 Departments, 15 Programmes (12 UG + 3 PG), Syllabus, 103 Faculty, Calendar & Timetable')
    departments = list(Department.objects.all())
    sel_dept_id = _safe_int(request.GET.get('dept'))
    selected_dept = next((d for d in departments if d.id == sel_dept_id), departments[0] if departments else None)

    q = (request.GET.get('q') or '').strip()
    dept_filter = _safe_int(request.GET.get('dept_filter'))
    faculty_qs = FacultyMember.objects.select_related('department', 'photo').all()
    if dept_filter:
        faculty_qs = faculty_qs.filter(department_id=dept_filter)
    if q:
        faculty_qs = faculty_qs.filter(Q(name__icontains=q) | Q(designation__icontains=q) | Q(qualification__icontains=q))
    faculty_page = Paginator(faculty_qs, 25).get_page(request.GET.get('page') or 1)

    ctx.update({
        'tab': tab,
        'departments': departments,
        'selected_dept': selected_dept,
        'programmes': Programme.objects.select_related('department').all(),
        'faculty_page': faculty_page,
        'faculty_total': FacultyMember.objects.count(),
        'dept_filter': dept_filter,
        'q': q,
        'calendar_docs': DocumentAsset.objects.filter(category__in=['Academic Calendar', 'Examinations']),
        'timetable_page': PageContent.objects.filter(slug='academic-timetable').first()
        or PageContent.objects.filter(group='academics').first(),
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/academics_section.html', ctx)


# ---------------------------------------------------------------------------
# 6. Admissions & Fees
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def admissions_section(request, tab='enquiries'):
    valid_tabs = ('enquiries', 'form_fields', 'fees', 'tnea', 'eligibility')
    if tab not in valid_tabs:
        tab = 'enquiries'

    role = get_user_role(request.user)
    if tab == 'enquiries' and role not in ADMIN_ONLY_ROLES:
        # Editors/Viewers cannot read admission enquiry PII; send them to form_fields or return 403
        if request.GET.get('strict') == '1':
            return _render_cms(request, 'cms/forbidden.html', cms_base_context(request, 'admissions', 'Access Denied'))
        return redirect('/admin/admissions/form_fields/')

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'update_enquiry':
            if role not in ADMIN_ONLY_ROLES:
                resp = _render_cms(request, 'cms/forbidden.html', cms_base_context(request, 'admissions', 'Access Denied'))
                resp.status_code = 403
                return resp
            sub = get_object_or_404(FormSubmission, id=_safe_int(request.POST.get('sub_id')), form_type=FormSubmission.TYPE_ADMISSION)
            sub.status = request.POST.get('status') or sub.status
            sub.internal_notes = request.POST.get('internal_notes', '')
            sub.is_read = True
            sub.save()
            log_audit(request, 'update', 'FormSubmission', sub.id, f'Updated admission enquiry for {sub.name} -> {sub.status}')
            messages.success(request, f'Enquiry for {sub.name} marked {sub.get_status_display()}.')
            return redirect('/admin/admissions/enquiries/')

        if action == 'delete_enquiry':
            if role not in ADMIN_ONLY_ROLES:
                resp = _render_cms(request, 'cms/forbidden.html', cms_base_context(request, 'admissions', 'Access Denied'))
                resp.status_code = 403
                return resp
            sub = get_object_or_404(FormSubmission, id=_safe_int(request.POST.get('sub_id')), form_type=FormSubmission.TYPE_ADMISSION)
            sname, sid = sub.name, sub.id
            sub.delete()
            log_audit(request, 'delete', 'FormSubmission', sid, f'Deleted admission enquiry for {sname}')
            messages.success(request, f'Deleted admission enquiry for "{sname}".')
            return redirect('/admin/admissions/enquiries/')

        if action == 'save_field':
            fid = _safe_int(request.POST.get('field_id'))
            cfg = get_object_or_404(AdmissionFieldConfig, id=fid) if fid else AdmissionFieldConfig()
            cfg.field_name = slugify(request.POST.get('field_name', cfg.field_name)).replace('-', '_')
            cfg.label_en = request.POST.get('label_en', '').strip()
            cfg.label_ta = request.POST.get('label_ta', '').strip()
            cfg.field_type = request.POST.get('field_type') or 'text'
            cfg.options_csv = request.POST.get('options_csv', '').strip()
            cfg.is_required = request.POST.get('is_required') == 'on'
            cfg.is_visible = request.POST.get('is_visible') == 'on'
            cfg.order = max(1, _safe_int(request.POST.get('order'), 1))
            cfg.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'AdmissionFieldConfig', cfg.id, f'Updated admission field {cfg.field_name}')
            messages.success(request, f'Saved admission field "{cfg.label_en}".')
            return redirect('/admin/admissions/form_fields/')

        if action == 'delete_field':
            cfg = get_object_or_404(AdmissionFieldConfig, id=_safe_int(request.POST.get('field_id')))
            lbl, fid = cfg.label_en, cfg.id
            cfg.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'AdmissionFieldConfig', fid, f'Deleted admission field {lbl}')
            messages.success(request, f'Deleted admission field "{lbl}".')
            return redirect('/admin/admissions/form_fields/')

        if action == 'save_fees':
            page = get_object_or_404(PageContent, slug='admission-fees')
            page.title_en = request.POST.get('title_en', page.title_en).strip()
            page.subtitle_en = request.POST.get('subtitle_en', '').strip()
            page.body_en = request.POST.get('body_en', '').strip()
            page.body_ta = request.POST.get('body_ta', '').strip()
            page.is_confirmed = request.POST.get('is_confirmed') == 'on'
            page.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageContent', page.id, 'Updated Admissions Fee Structure & Scholarships')
            messages.success(request, 'Fee structure & scholarship details saved.')
            return redirect('/admin/admissions/fees/')

        if action == 'save_tnea':
            s = SiteSetting.get_solo()
            s.tnea_code = request.POST.get('tnea_code', s.tnea_code).strip()
            s.tnea_confirmed = request.POST.get('tnea_confirmed') == 'on'
            s.admission_helpline = request.POST.get('admission_helpline', s.admission_helpline).strip()
            s.admission_landline = request.POST.get('admission_landline', s.admission_landline).strip()
            s.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'SiteSetting', s.id, f'Updated TNEA code {s.tnea_code} (confirmed={s.tnea_confirmed})')
            messages.success(request, 'TNEA Counselling Code & Admission Helpline saved.')
            return redirect('/admin/admissions/tnea/')

    if request.GET.get('export') == 'csv' and tab == 'enquiries' and role in ADMIN_ONLY_ROLES:
        subs = FormSubmission.objects.filter(form_type=FormSubmission.TYPE_ADMISSION)
        csv_bytes = export_queryset_csv(
            ['ID', 'Name', 'Email', 'Phone', 'Subject', 'Status', 'Created', 'Payload'],
            [[s.id, s.name, s.email, s.phone, s.subject, s.status, s.created_at.isoformat(), json.dumps(s.payload_json)] for s in subs],
        )
        resp = HttpResponse(csv_bytes, content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="jkkmct_admission_enquiries.csv"'
        return resp

    ctx = cms_base_context(request, 'admissions', 'Admissions & Fees', 'Enquiries Inbox, 17-Field Form Builder, Fee Structure, TNEA Code 2758 & Eligibility')
    ctx.update({
        'tab': tab,
        'enquiries': FormSubmission.objects.filter(form_type=FormSubmission.TYPE_ADMISSION)[:100] if role in ADMIN_ONLY_ROLES else [],
        'field_configs': AdmissionFieldConfig.objects.all(),
        'fees_page': PageContent.objects.filter(slug='admission-fees').first(),
        'eligibility_docs': DocumentAsset.objects.filter(category__in=['Eligibility', 'Mandatory Disclosure']),
    })
    return _render_cms(request, 'cms/admissions_section.html', ctx)


# ---------------------------------------------------------------------------
# 7. Research
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def research_section(request, tab='policy'):
    tab_kind_map = {
        'policy': ResearchItem.KIND_OBJECTIVE,
        'publications': ResearchItem.KIND_PUBLICATION,
        'patents': ResearchItem.KIND_PATENT,
        'funding': ResearchItem.KIND_FUNDING,
        'phd': ResearchItem.KIND_PHD,
        'projects': ResearchItem.KIND_STUDENT_PROJECT,
    }
    if tab not in tab_kind_map:
        tab = 'policy'
    kind = tab_kind_map[tab]

    if request.method == 'POST':
        action = request.POST.get('action') or 'save_item'
        if action == 'save_item':
            rid = _safe_int(request.POST.get('item_id'))
            item = get_object_or_404(ResearchItem, id=rid) if rid else ResearchItem(kind=kind)
            item.year_or_code = request.POST.get('year_or_code', '').strip()
            item.title = request.POST.get('title', '').strip()
            item.details = request.POST.get('details', '').strip()
            item.order = max(1, _safe_int(request.POST.get('order'), 1))
            item.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'ResearchItem', item.id, f'Saved {item.get_kind_display()}: {item.title[:60]}')
            messages.success(request, 'Research entry saved.')
            return redirect(f'/admin/research/{tab}/')

        if action == 'delete_item':
            item = get_object_or_404(ResearchItem, id=_safe_int(request.POST.get('item_id')))
            item_id = item.id
            title = item.title
            item.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'ResearchItem', item_id, f'Deleted research item: {title[:60]}')
            messages.success(request, 'Research entry removed.')
            return redirect(f'/admin/research/{tab}/')

    ctx = cms_base_context(request, 'research', 'Research & Innovation', 'R&D Policy, Publications (173+ WoS/Scopus), Patents (11), Funded Projects (Rs. 5.55L), Ph.D. Scholars & Student Projects')
    ctx.update({
        'tab': tab,
        'kind': kind,
        'items': ResearchItem.objects.filter(kind=kind),
        'research_docs': DocumentAsset.objects.filter(category='Research'),
    })
    return _render_cms(request, 'cms/research_section.html', ctx)


# ---------------------------------------------------------------------------
# 8. Placement
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def placement_section(request, tab='officer'):
    valid_tabs = ('officer', 'recruiters', 'records', 'training', 'mous')
    if tab not in valid_tabs:
        tab = 'officer'

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_officer':
            s = SiteSetting.get_solo()
            s.placement_officer_name = request.POST.get('placement_officer_name', s.placement_officer_name).strip()
            s.placement_officer_phone = request.POST.get('placement_officer_phone', s.placement_officer_phone).strip()
            s.placement_email = request.POST.get('placement_email', s.placement_email).strip()
            s.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'SiteSetting', s.id, f'Updated Placement Officer: {s.placement_officer_name}')
            messages.success(request, 'Placement Officer details saved.')
            return redirect('/admin/placement/officer/')

        if action == 'save_recruiter':
            rid = _safe_int(request.POST.get('recruiter_id'))
            rec = get_object_or_404(Recruiter, id=rid) if rid else Recruiter()
            rec.name = request.POST.get('name', '').strip()
            rec.sector = request.POST.get('sector', '').strip()
            rec.order = max(1, _safe_int(request.POST.get('order'), 1))
            rec.is_active = request.POST.get('is_active', 'on') == 'on'
            logo_id = _safe_int(request.POST.get('logo_id'))
            rec.logo = MediaAsset.objects.filter(id=logo_id).first() if logo_id else None
            rec.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'Recruiter', rec.id, f'Saved recruiter: {rec.name}')
            messages.success(request, f'Saved recruiter "{rec.name}".')
            return redirect('/admin/placement/recruiters/')

        if action == 'delete_recruiter':
            rec = get_object_or_404(Recruiter, id=_safe_int(request.POST.get('recruiter_id')))
            name = rec.name
            rid = rec.id
            rec.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'Recruiter', rid, f'Deleted recruiter {name}')
            messages.success(request, f'Removed recruiter "{name}".')
            return redirect('/admin/placement/recruiters/')

        if action == 'save_mou':
            mid = _safe_int(request.POST.get('mou_id'))
            mou = get_object_or_404(MoURecord, id=mid) if mid else MoURecord()
            mou.sno = request.POST.get('sno', '').strip() or str(MoURecord.objects.count() + 1)
            mou.partner = request.POST.get('partner', '').strip()
            mou.department = request.POST.get('department', '').strip()
            mou.year = request.POST.get('year', '').strip()
            mou.activity = request.POST.get('activity', '').strip()
            mou.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'MoURecord', mou.id, f'Saved MoU with {mou.partner}')
            messages.success(request, f'Saved MoU "{mou.partner}".')
            return redirect('/admin/placement/mous/')

        if action == 'delete_mou':
            mou = get_object_or_404(MoURecord, id=_safe_int(request.POST.get('mou_id')))
            partner, mid = mou.partner, mou.id
            mou.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'MoURecord', mid, f'Deleted MoU {partner}')
            messages.success(request, f'Deleted MoU "{partner}".')
            return redirect('/admin/placement/mous/')

        if action == 'save_training':
            page = get_object_or_404(PageContent, slug='placement-training')
            page.body_en = request.POST.get('body_en', '').strip()
            page.body_ta = request.POST.get('body_ta', '').strip()
            page.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageContent', page.id, 'Updated Placement Training Modules')
            messages.success(request, 'Placement Training Modules updated.')
            return redirect('/admin/placement/training/')

    officer_name = SiteSetting.get_solo().placement_officer_name or 'Mr.M.K.SATHISH'
    ctx = cms_base_context(request, 'placement', 'Placement & Corporate Relations', f'Officer {officer_name}, Recruiters, Placement Record PDFs, Training Modules & MoUs')
    ctx.update({
        'tab': tab,
        'recruiters': Recruiter.objects.select_related('logo').all(),
        'placement_docs': DocumentAsset.objects.filter(category='Placement Records'),
        'mous': MoURecord.objects.all(),
        'training_page': PageContent.objects.filter(slug='placement-training').first(),
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/placement_section.html', ctx)


# ---------------------------------------------------------------------------
# 9. Quality & Committees
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def quality_section(request, tab='iqac'):
    valid_tabs = ('iqac', 'naac', 'nba', 'committees', 'anti_ragging', 'grievance')
    if tab not in valid_tabs:
        tab = 'iqac'

    if request.method == 'POST':
        action = request.POST.get('action') or 'save_committee'
        if action == 'save_committee':
            cid = _safe_int(request.POST.get('committee_id'))
            comm = get_object_or_404(Committee, id=cid) if cid else Committee()
            comm.name = request.POST.get('name', '').strip()
            comm.category = request.POST.get('category', 'Statutory Committee').strip()
            comm.intro = request.POST.get('intro', '').strip()
            comm.objectives_json = _parse_json_lines(request.POST.get('objectives_lines', ''))
            comm.members_json = _parse_json_lines(request.POST.get('members_lines', ''))
            comm.is_confirmed = request.POST.get('is_confirmed') == 'on'
            comm.order = max(1, _safe_int(request.POST.get('order'), 1))
            comm.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'Committee', comm.id, f'Saved committee: {comm.name}')
            messages.success(request, f'Saved committee "{comm.name}".')
            return redirect(f'/admin/quality/{tab}/')

        if action == 'delete_committee':
            comm = get_object_or_404(Committee, id=_safe_int(request.POST.get('committee_id')))
            cname, cid = comm.name, comm.id
            comm.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'Committee', cid, f'Deleted committee {cname}')
            messages.success(request, f'Deleted committee "{cname}".')
            return redirect(f'/admin/quality/{tab}/')

        if action == 'save_quality_page':
            page = get_object_or_404(PageContent, slug=request.POST.get('page_slug'))
            page.body_en = request.POST.get('body_en', '').strip()
            page.body_ta = request.POST.get('body_ta', '').strip()
            page.is_confirmed = request.POST.get('is_confirmed') == 'on'
            page.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'PageContent', page.id, f'Updated {page.title_en}')
            messages.success(request, f'Saved "{page.title_en}".')
            return redirect(f'/admin/quality/{tab}/')

    ctx = cms_base_context(request, 'quality', 'Quality & Statutory Committees', 'IQAC, NAAC (3.09 A Grade), NBA, Statutory Cells, Anti-Ragging Roster & Grievance Portal')
    ctx.update({
        'tab': tab,
        'committees': Committee.objects.all(),
        'quality_docs': DocumentAsset.objects.filter(category__in=['AQAR', 'SSR & Criteria', 'Approvals', 'Mandatory Disclosure', 'NIRF']),
        'quality_pages': PageContent.objects.filter(group='quality'),
        'grievance_submissions': FormSubmission.objects.filter(form_type=FormSubmission.TYPE_GRIEVANCE)[:50],
    })
    return _render_cms(request, 'cms/quality_section.html', ctx)


# ---------------------------------------------------------------------------
# 10. Campus Life & Bus Routes
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def campus_life_section(request, tab='facilities'):
    valid_tabs = ('facilities', 'bus_routes')
    if tab not in valid_tabs:
        tab = 'facilities'

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_facility':
            fid = _safe_int(request.POST.get('facility_id'))
            fac = get_object_or_404(CampusFacility, id=fid) if fid else CampusFacility()
            fac.name_en = request.POST.get('name_en', '').strip()
            fac.name_ta = request.POST.get('name_ta', '').strip()
            fac.category = request.POST.get('category', 'Facility').strip()
            fac.description = request.POST.get('description', '').strip()
            fac.order = max(1, _safe_int(request.POST.get('order'), 1))
            img_id = _safe_int(request.POST.get('image_id'))
            fac.image = MediaAsset.objects.filter(id=img_id).first() if img_id else None
            fac.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'CampusFacility', fac.id, f'Saved facility: {fac.name_en}')
            messages.success(request, f'Saved "{fac.name_en}".')
            return redirect('/admin/campus-life/facilities/')

        if action == 'delete_facility':
            fac = get_object_or_404(CampusFacility, id=_safe_int(request.POST.get('facility_id')))
            fname, fid = fac.name_en, fac.id
            fac.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'CampusFacility', fid, f'Deleted facility {fname}')
            messages.success(request, f'Deleted facility "{fname}".')
            return redirect('/admin/campus-life/facilities/')

        if action == 'save_bus_route':
            bid = _safe_int(request.POST.get('route_id'))
            br = get_object_or_404(BusRoute, id=bid) if bid else BusRoute()
            br.route_no = request.POST.get('route_no', '').strip()
            br.route_name = request.POST.get('route_name', '').strip()
            br.stops = request.POST.get('stops', '').strip()
            br.timings = request.POST.get('timings', '').strip()
            br.order = max(1, _safe_int(request.POST.get('order'), 1))
            br.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'BusRoute', br.id, f'Saved Bus Route {br.route_no}')
            messages.success(request, f'Saved route "{br.route_no} - {br.route_name}".')
            return redirect('/admin/campus-life/bus_routes/')

        if action == 'delete_bus_route':
            br = get_object_or_404(BusRoute, id=_safe_int(request.POST.get('route_id')))
            rlabel, bid = f'{br.route_no} - {br.route_name}', br.id
            br.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'BusRoute', bid, f'Deleted bus route {rlabel}')
            messages.success(request, f'Deleted bus route "{rlabel}".')
            return redirect('/admin/campus-life/bus_routes/')

    ctx = cms_base_context(request, 'campus_life', 'Campus Life & Transport', '22 Campus Facilities, Clubs, NSS, Sports, Hostel, Library, Community Radio 89.6 MHz & Bus Routes')
    ctx.update({
        'tab': tab,
        'facilities': CampusFacility.objects.select_related('image').all(),
        'bus_routes': BusRoute.objects.all(),
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/campus_life_section.html', ctx)


# ---------------------------------------------------------------------------
# 11. News & Events (Archive, Events Collage, Special Days, Preview, CSV Import/Export)
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def news_events_section(request, tab='news'):
    publish_due_scheduled_items()
    valid_tabs = ('news', 'events', 'special_days', 'import_export')
    if tab not in valid_tabs:
        tab = 'news'

    # Handle Preview Mode cleanly before POST/GET mutations
    preview_news_id = _safe_int(request.GET.get('preview_news'))
    if preview_news_id:
        art = get_object_or_404(NewsArticle, id=preview_news_id)
        return _render_cms(request, 'cms/news_preview.html', {
            **cms_base_context(request, 'news_events', f'Preview: {art.title}'),
            'article': art,
        })

    if request.GET.get('export') == 'news_csv':
        qs = NewsArticle.objects.all()
        csv_bytes = export_queryset_csv(
            ['title', 'title_ta', 'category', 'department', 'published_date', 'summary', 'external_pdf_url', 'status', 'is_special_day'],
            [[n.title, n.title_ta, n.category, n.department, n.published_date, n.summary, n.pdf_href, n.status, n.is_special_day] for n in qs],
        )
        resp = HttpResponse(csv_bytes, content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="jkkmct_news_archive.csv"'
        return resp

    if request.method == 'POST':
        action = request.POST.get('action') or ''
        if action == 'save_news':
            nid = _safe_int(request.POST.get('news_id'))
            art = get_object_or_404(NewsArticle, id=nid) if nid else NewsArticle()
            if nid:
                save_revision(request, 'NewsArticle', art.id, art.title, {
                    'title': art.title, 'category': art.category, 'department': art.department,
                    'published_date': art.published_date, 'summary': art.summary, 'status': art.status,
                }, 'Pre-edit snapshot')
            art.title = request.POST.get('title', '').strip()
            if not art.title:
                messages.error(request, 'Validation error: Headline/Title is required.')
                return redirect(f'/admin/news-events/{tab}/')
            art.title_ta = request.POST.get('title_ta', '').strip()
            art.category = request.POST.get('category', 'News').strip()
            art.department = request.POST.get('department', 'JKKMCT').strip()
            art.published_date = request.POST.get('published_date', '').strip() or timezone.now().strftime('%d %b %Y')
            art.summary = request.POST.get('summary', '').strip()
            art.body_html = request.POST.get('body_html', '').strip()
            art.body_ta = request.POST.get('body_ta', '').strip()
            art.external_pdf_url = request.POST.get('external_pdf_url', '').strip()
            art.is_special_day = request.POST.get('is_special_day') == 'on' or tab == 'special_days'
            status_val = request.POST.get('status') or NewsArticle.STATUS_PUBLISHED
            if status_val == 'preview':
                status_val = NewsArticle.STATUS_DRAFT
            art.status = status_val
            pub_at_raw = (request.POST.get('publish_at') or '').strip()
            art.publish_at = parse_datetime(pub_at_raw) if pub_at_raw else None
            img_id = _safe_int(request.POST.get('featured_image_id'))
            art.featured_image = MediaAsset.objects.filter(id=img_id).first() if img_id else None
            doc_id = _safe_int(request.POST.get('pdf_document_id'))
            art.pdf_document = DocumentAsset.objects.filter(id=doc_id).first() if doc_id else None

            if not art.slug:
                base_slug = slugify(art.title)[:175] or 'news-item'
                slug_cand = base_slug
                suffix = 1
                while NewsArticle.objects.filter(slug=slug_cand).exclude(id=art.id).exists():
                    suffix += 1
                    slug_cand = f'{base_slug[:165]}-{suffix}'
                art.slug = slug_cand

            art.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'NewsArticle', art.id, f'{art.status.upper()} news: {art.title[:70]}')
            messages.success(request, f'Saved "{art.title}" ({art.get_status_display()}).')
            if request.POST.get('save_and_preview') == '1':
                return redirect(f'/admin/news-events/{tab}/?preview_news={art.id}')
            return redirect(f'/admin/news-events/{tab}/')

        if action == 'delete_news':
            art = get_object_or_404(NewsArticle, id=_safe_int(request.POST.get('news_id')))
            title, nid = art.title, art.id
            art.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'NewsArticle', nid, f'Deleted news "{title[:70]}"')
            messages.success(request, f'Deleted "{title}".')
            return redirect(f'/admin/news-events/{tab}/')

        if action == 'bulk_news':
            ids = [_safe_int(x) for x in request.POST.getlist('selected_ids') if _safe_int(x)]
            op = request.POST.get('bulk_op') or ''
            if ids and op in ('publish', 'draft', 'delete'):
                qs = NewsArticle.objects.filter(id__in=ids)
                cnt = qs.count()
                if op == 'publish':
                    qs.update(status=NewsArticle.STATUS_PUBLISHED)
                elif op == 'draft':
                    qs.update(status=NewsArticle.STATUS_DRAFT)
                elif op == 'delete':
                    qs.delete()
                invalidate_public_caches()
                log_audit(request, f'bulk_{op}', 'NewsArticle', f'{cnt} items', f'Bulk {op} on {cnt} news rows')
                messages.success(request, f'Applied "{op}" to {cnt} selected news item(s).')
            return redirect(f'/admin/news-events/{tab}/')

        if action == 'save_event':
            eid = _safe_int(request.POST.get('event_id'))
            ev = get_object_or_404(CampusEvent, id=eid) if eid else CampusEvent()
            ev.title = request.POST.get('title', '').strip()
            if not ev.title:
                messages.error(request, 'Event title is required.')
                return redirect('/admin/news-events/events/')
            ev.title_ta = request.POST.get('title_ta', '').strip()
            ev.date_display = request.POST.get('date_display', '').strip() or '[To be confirmed by college]'
            ev.iso_date = request.POST.get('iso_date', '').strip() or '2026-01-01'
            ev.date_confirmed = request.POST.get('date_confirmed') == 'on'
            ev.time_display = request.POST.get('time_display', '').strip() or '[To be confirmed by college]'
            ev.venue = request.POST.get('venue', '').strip() or '[To be confirmed by college]'
            ev.category = request.POST.get('category', 'Academic').strip()
            ev.organised_by = request.POST.get('organised_by', 'JKKMCT').strip()
            ev.summary = request.POST.get('summary', '').strip()
            ev.description = request.POST.get('description', '').strip()
            ev.collage_slot = request.POST.get('collage_slot', '').strip()
            ev.status = request.POST.get('status') or CampusEvent.STATUS_PUBLISHED
            img_id = _safe_int(request.POST.get('hero_image_id'))
            ev.hero_image = MediaAsset.objects.filter(id=img_id).first() if img_id else None
            ev.is_placeholder_photo = False if ev.hero_image else (request.POST.get('is_placeholder_photo') == 'on')
            if not ev.slug:
                base_slug = slugify(ev.title)[:160] or 'event'
                slug_cand = base_slug
                i = 1
                while CampusEvent.objects.filter(slug=slug_cand).exclude(id=ev.id).exists():
                    i += 1
                    slug_cand = f'{base_slug[:150]}-{i}'
                ev.slug = slug_cand
            ev.save()
            invalidate_public_caches()
            log_audit(request, 'save', 'CampusEvent', ev.id, f'Saved event: {ev.title}')
            messages.success(request, f'Saved event "{ev.title}".')
            return redirect('/admin/news-events/events/')

        if action == 'delete_event':
            ev = get_object_or_404(CampusEvent, id=_safe_int(request.POST.get('event_id')))
            etitle, eid = ev.title, ev.id
            ev.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'CampusEvent', eid, f'Deleted event "{etitle[:70]}"')
            messages.success(request, f'Deleted event "{etitle}".')
            return redirect('/admin/news-events/events/')

        if action == 'import_news_file':
            uploaded = request.FILES.get('import_file')
            if not uploaded:
                messages.error(request, 'Please select a CSV or Excel (.xlsx) file to import.')
                return redirect('/admin/news-events/import_export/')
            try:
                parsed_rows = _parse_tabular_upload(uploaded)
            except Exception as exc:
                messages.error(request, f'Could not parse file: {exc}')
                return redirect('/admin/news-events/import_export/')
            created_cnt = 0
            skipped_dup = 0
            for idx, r in enumerate(parsed_rows, start=1):
                title = (r.get('title') or r.get('Title') or '').strip()
                if not title:
                    continue
                if NewsArticle.objects.filter(title__iexact=title).exists():
                    skipped_dup += 1
                    continue
                base_slug = slugify(title)[:175] or f'import-{idx}'
                slug_cand = base_slug
                suf = 1
                while NewsArticle.objects.filter(slug=slug_cand).exists():
                    suf += 1
                    slug_cand = f'{base_slug[:165]}-{suf}'
                NewsArticle.objects.create(
                    slug=slug_cand,
                    title=title,
                    title_ta=r.get('title_ta') or '',
                    category=(r.get('category') or r.get('Category') or 'News').strip(),
                    department=(r.get('department') or r.get('Department') or 'JKKMCT').strip(),
                    published_date=(r.get('published_date') or r.get('Date') or timezone.now().strftime('%d %b %Y')).strip(),
                    summary=(r.get('summary') or r.get('Summary') or '').strip(),
                    external_pdf_url=(r.get('external_pdf_url') or r.get('pdf_url') or '').strip(),
                    status=NewsArticle.STATUS_DRAFT if r.get('status') == 'draft' else NewsArticle.STATUS_PUBLISHED,
                )
                created_cnt += 1
            invalidate_public_caches()
            log_audit(request, 'import', 'NewsArticle', created_cnt, f'Imported {created_cnt} news rows ({skipped_dup} duplicates skipped)')
            messages.success(request, f'Imported {created_cnt} row(s). Skipped {skipped_dup} duplicate title(s).')
            return redirect('/admin/news-events/news/')

    q = (request.GET.get('q') or '').strip()
    cat_filter = (request.GET.get('category') or '').strip()
    status_filter = (request.GET.get('status') or '').strip()

    news_qs = NewsArticle.objects.select_related('featured_image', 'pdf_document').all()
    if tab == 'special_days':
        news_qs = news_qs.filter(is_special_day=True)
    if cat_filter:
        news_qs = news_qs.filter(category__iexact=cat_filter)
    if status_filter:
        news_qs = news_qs.filter(status=status_filter)
    if q:
        news_qs = news_qs.filter(Q(title__icontains=q) | Q(department__icontains=q) | Q(published_date__icontains=q))

    news_page = Paginator(news_qs, 25).get_page(request.GET.get('page') or 1)
    edit_news_id = _safe_int(request.GET.get('edit_news'))
    edit_news = NewsArticle.objects.filter(id=edit_news_id).first() if edit_news_id else None
    edit_event_id = _safe_int(request.GET.get('edit_event'))
    edit_event = CampusEvent.objects.filter(id=edit_event_id).first() if edit_event_id else None

    ctx = cms_base_context(request, 'news_events', 'News & Events Hub', f'{NewsArticle.objects.count()} News Archive Rows • {CampusEvent.objects.count()} Events • Special Days & CSV/Excel Import')
    ctx.update({
        'tab': tab,
        'news_page': news_page,
        'events_list': CampusEvent.objects.select_related('hero_image').all(),
        'edit_news': edit_news,
        'edit_event': edit_event,
        'q': q,
        'cat_filter': cat_filter,
        'status_filter': status_filter,
        'categories': NewsArticle.objects.values_list('category', flat=True).distinct().order_by('category'),
        'docs_list': DocumentAsset.objects.filter(status=DocumentAsset.STATUS_PUBLISHED)[:80],
        'media_options': MediaAsset.objects.filter(media_type='image', is_active=True)[:60],
    })
    return _render_cms(request, 'cms/news_events_section.html', ctx)


# ---------------------------------------------------------------------------
# 12. PDF & Document Vault
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def documents_vault(request):
    if request.method == 'POST':
        action = request.POST.get('action') or 'save_doc'
        if action == 'save_doc':
            did = _safe_int(request.POST.get('doc_id'))
            doc = get_object_or_404(DocumentAsset, id=did) if did else DocumentAsset()
            doc.title = request.POST.get('title', '').strip()
            doc.category = request.POST.get('category') or 'General'
            doc.academic_year = request.POST.get('academic_year', '').strip()
            doc.external_url = request.POST.get('external_url', '').strip()
            doc.version = request.POST.get('version', doc.version or '1.0').strip()
            doc.is_public = request.POST.get('is_public') == 'on'
            doc.status = request.POST.get('status') or DocumentAsset.STATUS_PUBLISHED

            uploaded = request.FILES.get('file')
            if uploaded:
                try:
                    validate_document_upload(uploaded)
                except ValidationError as exc:
                    messages.error(request, '; '.join(exc.messages))
                    return redirect('cms:documents')
                doc.file = uploaded
                if did:
                    try:
                        major, minor = (doc.version or '1.0').split('.')[:2]
                        doc.version = f'{major}.{int(minor) + 1}'
                    except ValueError:
                        pass

            try:
                doc.full_clean()
                doc.save()
                invalidate_public_caches()
                log_audit(request, 'save', 'DocumentAsset', doc.id, f'Saved vault document: {doc.title} (v{doc.version})')
                messages.success(request, f'Saved document "{doc.title}".')
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))
            return redirect('cms:documents')

        if action == 'delete_doc':
            doc = get_object_or_404(DocumentAsset, id=_safe_int(request.POST.get('doc_id')))
            title = doc.title
            did = doc.id
            doc.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'DocumentAsset', did, f'Deleted vault document: {title}')
            messages.success(request, f'Deleted document "{title}".')
            return redirect('cms:documents')

    q = (request.GET.get('q') or '').strip()
    cat = (request.GET.get('category') or '').strip()
    qs = DocumentAsset.objects.all()
    if cat:
        qs = qs.filter(category=cat)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(academic_year__icontains=q))
    page_obj = Paginator(qs, 25).get_page(request.GET.get('page') or 1)

    ctx = cms_base_context(request, 'documents', 'PDF & Document Vault', 'Mandatory Disclosures, NIRF, Exam Manuals, Placement Records & Verified PDFs (No coming-soon placeholders)')
    ctx.update({
        'docs_page': page_obj,
        'categories': DocumentAsset.CATEGORY_CHOICES,
        'q': q,
        'cat_filter': cat,
    })
    return _render_cms(request, 'cms/documents_vault.html', ctx)


# ---------------------------------------------------------------------------
# 13. Gallery & Media Library (+ JSON Picker API)
# ---------------------------------------------------------------------------

@cms_access(allowed_roles=CONTENT_ROLES, read_roles=ALL_CMS_ROLES)
def media_library(request):
    if request.method == 'POST':
        action = request.POST.get('action') or 'upload'
        if action == 'upload':
            uploaded = request.FILES.get('file')
            alt_text = (request.POST.get('alt_text') or '').strip()
            title = (request.POST.get('title') or '').strip()
            folder = request.POST.get('folder') or MediaAsset.FOLDER_GALLERY
            caption = (request.POST.get('caption') or '').strip()
            focal_point = request.POST.get('focal_point') or 'center'
            crop_box = None
            cx, cy, cw, ch = request.POST.get('crop_x'), request.POST.get('crop_y'), request.POST.get('crop_w'), request.POST.get('crop_h')
            if cx and cy and cw and ch:
                x, y, w, h = _safe_int(cx), _safe_int(cy), _safe_int(cw), _safe_int(ch)
                if w > 0 and h > 0:
                    crop_box = (x, y, x + w, y + h)
            try:
                asset = process_media_upload(
                    uploaded,
                    alt_text=alt_text,
                    folder=folder,
                    title=title,
                    caption=caption,
                    focal_point=focal_point,
                    crop_box=crop_box,
                    uploaded_by=request.user,
                )
                invalidate_public_caches()
                log_audit(request, 'upload', 'MediaAsset', asset.id, f'Uploaded media "{asset.title}" to {asset.folder}')
                messages.success(request, f'Uploaded "{asset.title}" cleanly ({asset.width}x{asset.height}).')
            except ValidationError as exc:
                messages.error(request, '; '.join(exc.messages))
            return redirect('cms:media')

        if action == 'update_asset':
            asset = get_object_or_404(MediaAsset, id=_safe_int(request.POST.get('asset_id')))
            alt_text = (request.POST.get('alt_text') or '').strip()
            if not alt_text:
                messages.error(request, 'Alt text is required for accessibility and cannot be blank.')
                return redirect('cms:media')
            asset.title = request.POST.get('title', asset.title).strip() or asset.title
            asset.alt_text = alt_text
            asset.caption = request.POST.get('caption', '').strip()
            asset.folder = request.POST.get('folder') or asset.folder
            asset.focal_point = request.POST.get('focal_point') or 'center'
            asset.save()
            invalidate_public_caches()
            log_audit(request, 'update', 'MediaAsset', asset.id, f'Updated metadata for "{asset.title}"')
            messages.success(request, f'Updated "{asset.title}".')
            return redirect('cms:media')

        if action == 'delete_asset':
            asset = get_object_or_404(MediaAsset, id=_safe_int(request.POST.get('asset_id')))
            usages = find_media_usages(asset)
            if usages:
                messages.error(
                    request,
                    f'Cannot delete "{asset.title}" because it is currently used in: {", ".join(usages)}. Replace or unlink it first.',
                )
                return redirect('cms:media')
            title = asset.title
            aid = asset.id
            asset.delete()
            invalidate_public_caches()
            log_audit(request, 'delete', 'MediaAsset', aid, f'Deleted unused media asset "{title}"')
            messages.success(request, f'Deleted "{title}".')
            return redirect('cms:media')

    folder = (request.GET.get('folder') or '').strip()
    q = (request.GET.get('q') or '').strip()
    view_mode = request.GET.get('view') or 'grid'
    qs = MediaAsset.objects.filter(is_active=True)
    if folder:
        qs = qs.filter(folder=folder)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(alt_text__icontains=q) | Q(caption__icontains=q))
    media_page = Paginator(qs, 24).get_page(request.GET.get('page') or 1)

    ctx = cms_base_context(request, 'media', 'Gallery & Media Library', 'Centralised Image/Video Manager with Auto-WebP Compression, Crop & Usage Guard')
    ctx.update({
        'media_page': media_page,
        'folder_filter': folder,
        'q': q,
        'view_mode': view_mode,
        'folders': MediaAsset.FOLDER_CHOICES,
    })
    return _render_cms(request, 'cms/media_library.html', ctx)


@cms_access(allowed_roles=ALL_CMS_ROLES, read_roles=ALL_CMS_ROLES, is_api=True)
def media_picker_json(request):
    q = (request.GET.get('q') or '').strip()
    folder = (request.GET.get('folder') or '').strip()
    qs = MediaAsset.objects.filter(is_active=True, media_type='image')
    if folder:
        qs = qs.filter(folder=folder)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(alt_text__icontains=q))
    items = [
        {
            'id': m.id,
            'title': m.title,
            'folder': m.folder,
            'alt': m.alt_text,
            'alt_text': m.alt_text,
            'url': m.url,
            'width': m.width,
            'height': m.height,
        }
        for m in qs[:60]
    ]
    return JsonResponse({'items': items})

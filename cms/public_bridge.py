"""Bridges live CMS database tables into the public site with sub-millisecond cached snapshots."""

from django.core.cache import cache
from django.db import connection
from django.db.models import Count, Max
from cms.models import (
    AdmissionFieldConfig,
    AuditLog,
    AwardItem,
    BusRoute,
    CampusEvent,
    CampusFacility,
    Committee,
    Department,
    DocumentAsset,
    FAQItem,
    FacultyMember,
    HomeSection,
    HomeSlide,
    MoURecord,
    NavigationMenuItem,
    NewsArticle,
    PageContent,
    PageSEO,
    Programme,
    Recruiter,
    ResearchItem,
    SiteSetting,
    Testimonial,
    publish_due_scheduled_items,
)
from cms.seed import ensure_cms_seeded

_TABLES_READY_CACHE = False
_CMS_CACHE_EPOCH = 0


def bump_cms_cache_version():
    """Invalidate the cached CMS overlay snapshot and search index cleanly."""
    global _CMS_CACHE_EPOCH
    _CMS_CACHE_EPOCH += 1
    try:
        cache.delete('jkkmct_cms_overlay_snapshot_v3')
        cache.delete('jkkmct_cms_sched_tick')
    except Exception:
        pass
    try:
        from core.search_engine import MasterSearchEngine

        MasterSearchEngine._indexed = False
        MasterSearchEngine._index = []
    except Exception:
        pass


def _tables_ready() -> bool:
    global _TABLES_READY_CACHE
    if _TABLES_READY_CACHE:
        return True
    try:
        if 'cms_sitesetting' in connection.introspection.table_names():
            _TABLES_READY_CACHE = True
            return True
    except Exception:
        pass
    return False


def _current_cms_signature():
    return (
        _CMS_CACHE_EPOCH,
        AuditLog.objects.order_by('-id').values_list('id', flat=True).first(),
        SiteSetting.objects.values_list('id', 'updated_at', 'brand_navy_hex', 'brand_gold_hex', 'tnea_confirmed').first(),
        tuple(HomeSection.objects.aggregate(c=Count('id'), u=Max('updated_at')).values()),
        tuple(PageContent.objects.aggregate(c=Count('id'), u=Max('updated_at')).values()),
        tuple(NewsArticle.objects.aggregate(c=Count('id'), u=Max('updated_at')).values()),
        tuple(DocumentAsset.objects.aggregate(c=Count('id'), u=Max('updated_at')).values()),
        tuple(PageSEO.objects.aggregate(c=Count('id'), u=Max('updated_at')).values()),
        Department.objects.count(),
        CampusEvent.objects.count(),
        Testimonial.objects.count(),
        FAQItem.objects.count(),
        AwardItem.objects.count(),
        Recruiter.objects.count(),
        Programme.objects.count(),
        FacultyMember.objects.count(),
        HomeSlide.objects.count(),
        NavigationMenuItem.objects.count(),
    )


def overlay_cms_into_site_data(data: dict) -> dict:
    """Merge live CMS database rows over baseline JSON data using a fast invalidated snapshot."""
    if not _tables_ready():
        return data

    if not cache.get('jkkmct_cms_sched_tick'):
        ensure_cms_seeded()
        publish_due_scheduled_items()
        cache.set('jkkmct_cms_sched_tick', 1, 30)

    sig = _current_cms_signature()
    cached = cache.get('jkkmct_cms_overlay_snapshot_v3')
    if cached and cached.get('sig') == sig:
        snap = cached['payload']
        for k, v in snap.items():
            if isinstance(v, dict) and isinstance(data.get(k), dict):
                merged = dict(data[k])
                merged.update(v)
                data[k] = merged
            else:
                data[k] = v
        return data

    ensure_cms_seeded()
    sig = _current_cms_signature()

    s = SiteSetting.get_solo()
    data['cms_settings'] = s
    data['home_sections'] = {hs.key: hs for hs in HomeSection.objects.select_related('image').all()}
    data['home_sections_ordered'] = list(HomeSection.objects.filter(is_visible=True).select_related('image').order_by('order', 'id'))
    data['poster_slides'] = list(HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_POSTER, is_active=True).select_related('image'))
    data['hero_slides'] = list(HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_HERO, is_active=True).select_related('image'))
    data['ticker_slides'] = list(HomeSlide.objects.filter(slide_type=HomeSlide.TYPE_TICKER, is_active=True))
    data['admission_fields'] = list(AdmissionFieldConfig.objects.filter(is_visible=True).order_by('order', 'id'))
    data['header_menu'] = list(NavigationMenuItem.objects.filter(location=NavigationMenuItem.LOC_HEADER, is_visible=True).order_by('order', 'id'))
    data['footer_menu'] = list(NavigationMenuItem.objects.filter(location=NavigationMenuItem.LOC_FOOTER, is_visible=True).order_by('order', 'id'))
    data['page_seo_map'] = {seo.path: seo for seo in PageSEO.objects.select_related('og_image').all()}
    # Overlay PageContent (About Us, Desks & Custom Pages)
    about_pages = data.setdefault('about_pages', {})
    pg_qs = PageContent.objects.filter(status=PageContent.STATUS_PUBLISHED).select_related('banner_image')
    data['cms_pages'] = {pg.slug: pg for pg in pg_qs}
    if 'about-trust' in data['cms_pages']:
        about_pages.setdefault('about_trust', {})['text'] = data['cms_pages']['about-trust'].body_en
    if 'vision-mission' in data['cms_pages']:
        vm_body = data['cms_pages']['vision-mission'].body_en or ''
        if 'Mission:' in vm_body:
            vis_part, mis_part = vm_body.split('Mission:', 1)
            about_pages['vision_and_mission'] = {
                'text': vis_part.replace('Vision:', '').strip(),
                'secondary_text': mis_part.strip(),
            }
        elif vm_body.strip():
            about_pages.setdefault('vision_and_mission', {})['text'] = vm_body.strip()
    if 'founder-desk' in data['cms_pages']:
        about_pages.setdefault('chairman_desk', {})['text'] = data['cms_pages']['founder-desk'].body_en
    if 'chairman-desk' in data['cms_pages']:
        about_pages.setdefault('founder_desk', {})['text'] = data['cms_pages']['chairman-desk'].body_en
    if 'secretary-desk' in data['cms_pages']:
        about_pages.setdefault('secretary_desk', {})['text'] = data['cms_pages']['secretary-desk'].body_en
    if 'principal-desk' in data['cms_pages']:
        about_pages.setdefault('principal_desk', {})['text'] = data['cms_pages']['principal-desk'].body_en
    if 'library' in data['cms_pages'] and data['cms_pages']['library'].body_en:
        about_pages.setdefault('learning_centre_library', {})['text'] = data['cms_pages']['library'].body_en
    if 'placement-training' in data['cms_pages'] and data['cms_pages']['placement-training'].body_en:
        pt = dict(data.get('placement_training') or {})
        pt['training'] = data['cms_pages']['placement-training'].body_en
        data['placement_training'] = pt

    # Overlay News Articles (published only; newest first)
    news_qs = NewsArticle.objects.filter(status=NewsArticle.STATUS_PUBLISHED).select_related('pdf_document', 'featured_image')
    if news_qs.exists():
        data['all_events'] = [
            {
                'id': n.ext_id or n.id,
                'slug': n.slug,
                'title': n.title,
                'title_ta': n.title_ta,
                'category': n.category,
                'department': n.department,
                'date': n.published_date,
                'pdf': n.pdf_href,
                'summary': n.summary,
                'body_html': n.body_html,
                'is_special_day': n.is_special_day,
                'image_url': n.featured_image.url if n.featured_image else '',
            }
            for n in news_qs
        ]
        data['recent_events'] = [e for e in data['all_events'] if not e['is_special_day']][:6]

    # Overlay Programmes
    prog_qs = Programme.objects.filter(is_active=True).order_by('degree_level', 'order', 'name')
    if prog_qs.exists():
        courses = [
            {
                'id': p.id,
                'name': p.name,
                'level': p.degree_level,
                'intake': str(p.intake_seats),
                'intake_alt_claim': p.intake_alt_claim,
                'intake_confirmed': p.intake_confirmed,
                'started_year': p.started_year,
                'duration': p.duration,
                'regulation': p.regulation,
                'eligibility': p.eligibility,
                'department_id': p.department_id,
            }
            for p in prog_qs
        ]
        data['courses'] = courses
        data['ug_courses'] = [c for c in courses if c['level'] == 'UG']
        data['pg_courses'] = [c for c in courses if c['level'] == 'PG']

    # Overlay Departments & Faculty
    dept_qs = Department.objects.select_related('image').prefetch_related('faculty_members', 'programmes').order_by('order', 'name_en')
    if dept_qs.exists():
        depts_out = []
        for d_obj in dept_qs:
            fac_list = []
            hod = None
            for f in d_obj.faculty_members.filter(is_active=True).order_by('sno', 'id'):
                words = [p for p in f.name.replace('Dr.', '').replace('Mr.', '').replace('Mrs.', '').replace('Ms.', '').strip().split() if p]
                init = ''.join(w[0].upper() for w in words[:2]) or 'JK'
                item = {
                    'sno': str(f.sno),
                    'name': f.name,
                    'designation': f.designation,
                    'qualification': f.qualification,
                    'experience': f.experience,
                    'email': f.email,
                    'phone': f.phone,
                    'subjects': f.subjects,
                    'photo_url': f.photo.url if f.photo else '',
                    'initials': init,
                    'is_hod': f.is_hod,
                }
                fac_list.append(item)
                if f.is_hod and not hod:
                    hod = item
            extra = d_obj.extra_json or {}
            matching = [
                {
                    'name': p.name,
                    'level': p.degree_level,
                    'intake': str(p.intake_seats),
                    'started_year': p.started_year,
                }
                for p in d_obj.programmes.filter(is_active=True)
            ]
            depts_out.append({
                'id': d_obj.ext_id or d_obj.id,
                'slug': d_obj.slug,
                'short': d_obj.short_code,
                'name_en': d_obj.name_en,
                'name_ta': d_obj.name_ta or d_obj.name_en,
                'image': d_obj.image.static_path if (d_obj.image and d_obj.image.static_path) else (d_obj.image.url if d_obj.image else 'img/campus-main.webp'),
                'image_url': d_obj.image.url if d_obj.image else '/static/img/campus-main.webp',
                'overview': d_obj.overview_en,
                'overview_ta': d_obj.overview_ta,
                'vision_mission_peo': d_obj.vision_mission_json,
                'peo_pso': d_obj.peo_pso,
                'syllabus_regulations': d_obj.syllabus_regulations_json,
                'publications': d_obj.publications_text,
                'matching_courses': matching,
                'faculty': fac_list,
                'hod': hod,
                'bos_minutes': extra.get('bos_minutes', []),
                'brochures': extra.get('brochures', []),
                'stu_achievements': extra.get('stu_achievements', []),
                'faculty_achievements': extra.get('faculty_achievements', []),
                'syllabus_pdfs': extra.get('syllabus_pdfs', []),
            })
        data['departments'] = depts_out

    # Overlay Documents by category
    doc_qs = DocumentAsset.objects.filter(status=DocumentAsset.STATUS_PUBLISHED, is_public=True)
    if doc_qs.exists():
        data['vault_documents'] = list(doc_qs)
        data['placement_record_pdfs'] = [
            {'title': doc.title, 'pdf': doc.href}
            for doc in doc_qs.filter(category='Placement Records').order_by('-academic_year', '-title')
        ]

    # Overlay Recruiters -> partner_logos + recruiters_cms
    rec_qs = Recruiter.objects.filter(is_active=True).select_related('logo').order_by('order', 'id')
    if rec_qs.exists():
        data['recruiters_cms'] = list(rec_qs)
        logos = [
            (r.logo.static_path if (r.logo and r.logo.static_path) else r.logo.url)
            for r in data['recruiters_cms']
            if r.logo
        ]
        if logos:
            data['partner_logos'] = logos

    # Overlay MoUs
    mou_qs = MoURecord.objects.all()
    if mou_qs.exists():
        data['mou_rows'] = [
            {'sno': m.sno, 'partner': m.partner, 'department': m.department, 'year': m.year, 'activity': m.activity}
            for m in mou_qs
        ]

    # Overlay Committees, Bus Routes, Facilities
    comm_qs = Committee.objects.all()
    if comm_qs.exists():
        data['committees'] = [
            {'name': c.name, 'intro': c.intro, 'objectives': c.objectives_json, 'members': c.members_json, 'is_confirmed': c.is_confirmed}
            for c in comm_qs
        ]
    bus_qs = BusRoute.objects.all()
    if bus_qs.exists():
        data['bus_routes'] = [{'route_no': b.route_no, 'name': b.route_name, 'stops': b.stops, 'timings': b.timings} for b in bus_qs]
    fac_qs = CampusFacility.objects.select_related('image').all()
    if fac_qs.exists():
        data['facilities_cms'] = list(fac_qs)
        data['facilities'] = [f.name_en for f in data['facilities_cms']]

    # Overlay Research Items (Policy, Publications, Patents, Funding, Student Projects)
    obj_qs = ResearchItem.objects.filter(kind=ResearchItem.KIND_OBJECTIVE).order_by('order', 'id')
    if obj_qs.exists():
        data.setdefault('research', {})['policy_objectives'] = [o.details or o.title for o in obj_qs]

    pub_qs = ResearchItem.objects.filter(kind=ResearchItem.KIND_PUBLICATION).order_by('order', 'id')
    if pub_qs.exists():
        data['research_work_rows'] = [
            r.metrics_json if r.metrics_json else {'year': r.year_or_code or '2026', 'conf': '-', 'nat': '-', 'intl': r.title, 'total': '-'}
            for r in pub_qs
        ]

    pat_qs = ResearchItem.objects.filter(kind=ResearchItem.KIND_PATENT).order_by('order', 'id')
    if pat_qs.exists():
        data['patents_rows'] = [
            r.metrics_json if r.metrics_json else {'year': r.year_or_code or '2026', 'title': r.title, 'applied': '1', 'published': '-', 'granted': '-', 'details': r.details}
            for r in pat_qs
        ]

    fund_qs = ResearchItem.objects.filter(kind=ResearchItem.KIND_FUNDING).order_by('order', 'id')
    if fund_qs.exists():
        data['funding_projects_rows'] = [
            r.metrics_json if r.metrics_json else {'year': r.year_or_code or '2026', 'title': r.title, 'agency': r.details or 'Extramural', 'sanctioned': '-'}
            for r in fund_qs
        ]

    sp_qs = ResearchItem.objects.filter(kind=ResearchItem.KIND_STUDENT_PROJECT).order_by('order', 'id')
    if sp_qs.exists():
        data['student_projects_rows'] = [item.metrics_json for item in sp_qs if item.metrics_json]
        data.setdefault('research', {})['student_projects_rows'] = data['student_projects_rows']

    # Overlay Testimonials, FAQs & Awards Ledger
    test_qs = Testimonial.objects.filter(is_active=True).select_related('photo').order_by('order', 'id')
    if test_qs.exists():
        data['testimonials'] = [
            {
                'name': t.name,
                'role': t.role_or_batch,
                'quote': t.quote,
                'quote_ta': t.quote_ta or t.quote,
                'initials': t.initials or 'JK',
                'image': t.photo.static_path if (t.photo and t.photo.static_path) else '',
                'photo_url': t.photo.url if t.photo else '',
            }
            for t in test_qs
        ]

    faq_qs = FAQItem.objects.filter(is_active=True).order_by('order', 'id')
    if faq_qs.exists():
        data['faqs'] = [
            {
                'q_en': f.question_en,
                'q_ta': f.question_ta or f.question_en,
                'a_en': f.answer_en,
                'a_ta': f.answer_ta or f.answer_en,
            }
            for f in faq_qs
        ]

    award_qs = AwardItem.objects.filter(is_active=True).order_by('-year', 'order', 'id')
    if award_qs.exists():
        data['awards_ledger'] = [
            (a.year, a.title_en, a.title_ta or a.title_en)
            for a in award_qs
        ]

    # Store compiled snapshot for sub-millisecond subsequent requests
    payload = {}
    cms_only_keys = {
        'cms_settings', 'home_sections', 'home_sections_ordered', 'poster_slides', 'hero_slides',
        'ticker_slides', 'admission_fields', 'header_menu', 'footer_menu', 'page_seo_map',
        'cms_pages', 'all_events', 'recent_events', 'courses', 'ug_courses', 'pg_courses',
        'departments', 'vault_documents', 'placement_record_pdfs', 'placement_training',
        'recruiters_cms', 'partner_logos',
        'mou_rows', 'committees', 'bus_routes', 'facilities_cms', 'facilities', 'research_work_rows',
        'patents_rows', 'funding_projects_rows', 'student_projects_rows', 'testimonials', 'faqs',
        'awards_ledger', 'about_pages', 'research',
    }
    for k in cms_only_keys:
        if k in data:
            payload[k] = data[k]
    cache.set('jkkmct_cms_overlay_snapshot_v3', {'sig': sig, 'payload': payload}, 300)
    return data

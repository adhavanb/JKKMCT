"""Idempotent seeder loading verified JKKMCT data into CMS database tables (Rule 0 compliant)."""

from pathlib import Path
try:
    from PIL import Image
except ImportError:
    Image = None
from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils.text import slugify

from core.data_loader import load_site_data
from core.events_catalog import EVENTS_CATALOG
from cms.models import (
    AdminUserProfile,
    AdmissionFieldConfig,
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
    MediaAsset,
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
)


def _infer_folder(filename: str) -> str:
    low = filename.lower()
    if low.startswith('partner-'):
        return MediaAsset.FOLDER_RECRUITERS
    if low.startswith('logo') or 'crest' in low or 'banner' in low or 'favicon' in low:
        return MediaAsset.FOLDER_LOGO
    if low.startswith('hero-') or low.startswith('slider-'):
        return MediaAsset.FOLDER_HERO
    if low.startswith('popup-'):
        return MediaAsset.FOLDER_EVENTS
    if low.startswith('alumni-') or low.startswith('leader-'):
        return MediaAsset.FOLDER_FACULTY
    return MediaAsset.FOLDER_GALLERY


def ensure_cms_seeded(force: bool = False) -> None:
    """Populate the CMS tables from verified JKKMCT files if empty (or when forced)."""
    if (
        not force
        and SiteSetting.objects.exists()
        and Department.objects.exists()
        and Testimonial.objects.exists()
        and FAQItem.objects.exists()
        and AwardItem.objects.exists()
        and PageContent.objects.filter(slug='admission-fees').exists()
        and PageContent.objects.filter(slug='placement-training').exists()
    ):
        return

    raw = load_site_data()
    with transaction.atomic():
        # 1. Default Super Admin account (never overwrites password if already set)
        super_email = 'admin@jkkmct.edu.in'
        su, created = User.objects.get_or_create(
            username='admin@jkkmct.edu.in',
            defaults={'email': super_email, 'is_staff': True, 'is_superuser': True},
        )
        if created:
            su.set_password('JKKMCT@Admin2026')
            su.save()
        AdminUserProfile.objects.get_or_create(
            user=su,
            defaults={
                'full_name': 'JKKMCT Super Admin',
                'role': AdminUserProfile.ROLE_SUPER_ADMIN,
                'department': 'Administration',
            },
        )

        # 2. Media Library from verified static/img/
        img_dir = Path(settings.BASE_DIR) / 'static' / 'img'
        media_by_static = {}
        for m in MediaAsset.objects.exclude(static_path=''):
            media_by_static[m.static_path] = m

        if img_dir.exists():
            for fp in sorted(img_dir.iterdir()):
                if fp.suffix.lower() not in ('.webp', '.png', '.jpg', '.jpeg'):
                    continue
                rel = f'img/{fp.name}'
                if rel in media_by_static:
                    continue
                w, h = 0, 0
                if Image is not None:
                    try:
                        with Image.open(fp) as im:
                            w, h = im.size
                    except Exception:
                        pass
                title = fp.stem.replace('-', ' ').replace('_', ' ').title()
                alt = f'J.K.K. Munirajah College of Technology — {title}'
                if fp.name == 'popup-sports-day-2026.webp':
                    alt = 'J.K.K. Munirajah College of Technology Sports Day 2026 celebration'
                asset = MediaAsset.objects.create(
                    title=title,
                    folder=_infer_folder(fp.name),
                    static_path=rel,
                    alt_text=alt,
                    caption='',
                    width=w,
                    height=h,
                    size_bytes=fp.stat().st_size,
                    media_type='image',
                )
                media_by_static[rel] = asset

        # Video drone & preloader entries
        for vid_name, title, alt in [
            ('video/campus-drone.mp4', 'Campus Aerial Drone Video', 'Aerial drone view of JKKMCT campus'),
            ('video/jkkmct-preloader.mp4', 'Intro Preloader Animation', 'JKKMCT Crest intro animation'),
        ]:
            vpath = Path(settings.BASE_DIR) / 'static' / vid_name
            if vpath.exists() and vid_name not in media_by_static:
                asset = MediaAsset.objects.create(
                    title=title,
                    folder=MediaAsset.FOLDER_CAMPUS,
                    static_path=vid_name,
                    alt_text=alt,
                    media_type='video',
                    size_bytes=vpath.stat().st_size,
                )
                media_by_static[vid_name] = asset

        # 3. SiteSetting (singleton)
        s = SiteSetting.get_solo()
        if not s.logo_light and 'img/jkkmct-crest.png' in media_by_static:
            s.logo_light = media_by_static['img/jkkmct-crest.png']
        if not s.logo_dark and 'img/logo-header.png' in media_by_static:
            s.logo_dark = media_by_static['img/logo-header.png']
        s.social_links_json = {
            'whatsapp': 'https://wa.me/919789339900',
            'youtube': 'https://www.youtube.com/@jkkmct',
            'linkedin': 'https://www.linkedin.com/school/jkk-munirajah-college-of-technology',
            'facebook': 'https://facebook.com/jkkmct',
        }
        s.save()

        # 4. Home Slides (Poster Dialog + Hero Carousel)
        if not HomeSlide.objects.exists():
            poster_img = media_by_static.get('img/popup-sports-day-2026.webp') or media_by_static.get('img/campus-main.webp')
            if poster_img:
                HomeSlide.objects.create(
                    slide_type=HomeSlide.TYPE_POSTER,
                    title_en='JKKMCT Sports Day 2026',
                    image=poster_img,
                    link_url='/events/sports-day-2026/',
                    order=1,
                    is_active=True,
                )
            for idx, (st_path, title, url) in enumerate([
                ('img/campus-main.webp', 'JKKMCT Green Eco-Campus', '/about/trust/'),
                ('img/hero-aerial.webp', 'T.N. Palayam Autonomous Campus', '/campus-3d/'),
                ('img/slider-placement.webp', 'Training & Placement Highlights', '/placement/records/'),
                ('img/slider-sports.webp', 'Campus Sports & Athletics', '/events/sports-day-2026/'),
            ], start=1):
                if st_path in media_by_static:
                    HomeSlide.objects.create(
                        slide_type=HomeSlide.TYPE_HERO,
                        title_en=title,
                        image=media_by_static[st_path],
                        link_url=url,
                        order=idx,
                        is_active=True,
                    )

        # 5. HomeSections (14 sections — Programmes positioned cleanly right after About!)
        if not HomeSection.objects.exists():
            default_sections = [
                ('hero', 'Hero Banner & Stats Strip', 1, '', '', 'Rural Roots. Global Engineers.', 'கிராமத்திலிருந்து உலகம் வரை', 'img/campus-main.webp', 'Apply Now', '/admission/'),
                ('accreditation', 'Accreditation Ribbon', 2, '', '', "NAAC ‘A’ (3.09) • AICTE Approved • Autonomous (2024–34)", '', '', 'View Accreditations', '/about/ranking-accreditation/'),
                ('about', 'About the Campus', 3, 'About the Campus', 'வளாகம் பற்றி', 'J.K.K. Munirajah College of Technology', 'ஜே.கே.கே. முனிராஜா தொழில்நுட்பக் கல்லூரி', 'img/about-campus.webp', 'Read About Trust', '/about/trust/'),
                ('programmes', 'Programmes Offered (15)', 4, 'Programmes Offered', 'பாடப்பிரிவுகள்', '15 Programmes (9 UG + 6 PG)', '15 பாடப்பிரிவுகள் (9 இளங்கலை + 6 முதுகலை)', '', 'All Programmes & Approvals', '/academics/programmes/'),
                ('updates', 'Campus Updates (News, Events & COE)', 5, 'Campus Updates', 'வளாக அறிவிப்புகள்', 'News, Events & Examinations', 'செய்திகள், நிகழ்வுகள் & தேர்வுகள்', '', 'View All Events', '/events/'),
                ('research', 'Research & Innovation', 6, 'Research & Innovation', 'ஆராய்ச்சி & புத்தாக்கம்', 'RESEARCH & INNOVATION', 'ஆராய்ச்சி & புத்தாக்கம்', 'img/news-project-1.webp', 'Research Policy', '/research/policy/'),
                ('why_choose_us', 'Why Choose Us (Awards & Library)', 7, 'Why Choose Us', 'ஏன் JKKMCT?', 'Awards, Rankings & Campus Strengths', 'விருதுகள், தரவரிசை மற்றும் சிறப்புகள்', 'img/fac-library.webp', 'View More', '/about/ranking-accreditation/'),
                ('in_focus', 'In Focus — Career Readiness', 8, 'In Focus', 'சிறப்புப் பயிற்சி', 'In Focus — Career Readiness', 'சிறப்புப் பயிற்சி பிரிவுகள்', 'img/focus-03.webp', '', '/placement/training/'),
                ('placements', 'Placement Highlights', 9, 'Placements', 'வேலைவாய்ப்பு', 'Placement Highlights', 'வேலைவாய்ப்பு சாதனைகள்', 'img/placement-banner.webp', 'Placement Records', '/placement/records/'),
                ('partners', 'Recruiting & Industry Partners (20)', 10, 'Partners', 'கூட்டாளர் நிறுவனங்கள்', 'Our Recruiting & Industry Partners', 'வேலைவாய்ப்பு கூட்டாளர் நிறுவனங்கள்', '', 'All Recruiters', '/placement/recruiters/'),
                ('media', 'What Media Says', 11, 'What Media Says', 'ஊடகக் காணொளிகள்', 'What Media Says', 'ஊடகக் காணொளிகள்', 'img/video-01.webp', '', '/life-at-jkkmct/'),
                ('testimonials', 'Alumni Voices & Testimonials', 12, 'Testimonials', 'முன்னாள் மாணவர் கருத்துகள்', 'Alumni Voices & Testimonials', 'முன்னாள் மாணவர் கருத்துகள்', 'img/alumni-alagar.webp', 'Alumni Registration', '/support/alumni/'),
                ('faq', 'Frequently Asked Questions', 13, 'Admissions & Campus Help', 'உதவி', 'Frequently Asked Questions', 'அடிக்கடி கேட்கப்படும் கேள்விகள்', '', '', '/admission/'),
                ('cta', 'Admissions CTA Banner', 14, 'Academic Year 2026–2027', 'மாணவர் சேர்க்கை', 'Admissions Open — Join JKKMCT (Autonomous)', 'மாணவர் சேர்க்கை — JKKMCT (தன்னாட்சி)', '', 'Apply Now', '/admission/'),
            ]
            for key, label, order, eb_en, eb_ta, t_en, t_ta, img_p, cta_l, cta_u in default_sections:
                HomeSection.objects.create(
                    key=key,
                    label=label,
                    order=order,
                    eyebrow_en=eb_en,
                    eyebrow_ta=eb_ta,
                    title_en=t_en,
                    title_ta=t_ta,
                    image=media_by_static.get(img_p),
                    cta_label=cta_l,
                    cta_url=cta_u,
                )

        # 6. Departments & Faculty Directory
        if not Department.objects.exists():
            for order, d in enumerate(raw['departments'], start=1):
                dept_obj = Department.objects.create(
                    ext_id=d.get('id') or order,
                    slug=d['slug'],
                    short_code=d['short'],
                    name_en=d['name_en'],
                    name_ta=d['name_ta'],
                    overview_en=d.get('overview', ''),
                    vision_mission_json=d.get('vision_mission_peo', []),
                    peo_pso=d.get('peo_pso', ''),
                    syllabus_regulations_json=d.get('syllabus_regulations', []),
                    publications_text=d.get('publications', ''),
                    image=media_by_static.get(d.get('image', '')),
                    extra_json={
                        'bos_minutes': d.get('bos_minutes', []),
                        'brochures': d.get('brochures', []),
                        'stu_achievements': d.get('stu_achievements', []),
                        'faculty_achievements': d.get('faculty_achievements', []),
                        'syllabus_pdfs': d.get('syllabus_pdfs', []),
                    },
                    order=order,
                )
                for f in d.get('faculty', []):
                    try:
                        sno_i = int(f.get('sno') or 1)
                    except ValueError:
                        sno_i = 1
                    FacultyMember.objects.create(
                        department=dept_obj,
                        sno=sno_i,
                        name=f.get('name', ''),
                        designation=f.get('designation', ''),
                        qualification=f.get('qualification', ''),
                        experience=f.get('experience', ''),
                        is_hod=bool(f.get('is_hod')),
                    )

        # 7. Programmes (15)
        if not Programme.objects.exists():
            depts = list(Department.objects.all())
            for idx, c in enumerate(raw['courses'], start=1):
                matched_dept = None
                for d_obj in depts:
                    if d_obj.short_code.lower() in c['name'].lower() or d_obj.name_en.split()[-1].lower() in c['name'].lower():
                        matched_dept = d_obj
                        break
                try:
                    seats = int(c.get('intake') or 60)
                except ValueError:
                    seats = 60
                unconfirmed_90 = any(k in c['name'].lower() for k in ('artificial intelligence', 'computer science and engineering', 'information technology')) and 'cyber' not in c['name'].lower() and 'm.e' not in c['name'].lower()
                Programme.objects.create(
                    department=matched_dept,
                    name=c['name'],
                    degree_level=c['level'] if c['level'] in ('UG', 'PG') else 'UG',
                    intake_seats=seats,
                    intake_alt_claim='90 seats on live dept page (unconfirmed)' if unconfirmed_90 else '',
                    intake_confirmed=not unconfirmed_90,
                    started_year=str(c.get('started_year') or '2008'),
                    duration='2 Years' if c['level'] == 'PG' else '4 Years',
                    eligibility=c.get('eligibility', ''),
                    order=idx,
                )

        # 8. Document Vault (ALL verified PDFs — ZERO placeholder titles without files!)
        if not DocumentAsset.objects.exists():
            docs = [
                ('Mandatory Disclosure 2025–26', 'Mandatory Disclosure', '2025–26', 'https://jkkmct.edu.in/software/uploads/about/Mandatory%20Disclosure_JKKMCT-2025-26.pdf'),
                ('JKKMCT NIRF 2026 Institutional Data', 'NIRF', '2026', 'https://jkkmct.edu.in/JKKMCT-NIRF2026.pdf'),
                ('Anna University Affiliated Faculty List (7312)', 'AU Faculty', '2025–26', 'https://jkkmct.edu.in/7312_JKKMCT_AU_AFFILATIONS_FACULTY_LIST.pdf'),
                ('AICTE IDEA Lab Equipment & Tender List', 'Research', '2025–26', 'https://jkkmct.edu.in/AICTE_IDEA_LAB_Equpment_List.pdf'),
                ('JKKMCT Research Promotion Policy', 'Research', '2024–25', raw['research'].get('policy_pdf', '')),
                ('Institutional Strategic Plan (2023–2027)', 'Strategic Plan', '2023–27', 'https://jkkmct.edu.in/software/uploads/plans/7edd87afe57cb4cc0f20f447b18dd984.pdf'),
                ('NAAC Grade A Accreditation Certificate (3.09 CGPA)', 'SSR & Criteria', '2022', raw['naac_links'].get('certificate', '')),
                ('NAAC Self-Study Report (SSR)', 'SSR & Criteria', '2022', raw['naac_links'].get('ssr', '')),
                ('NAAC Institutional Distinctiveness', 'SSR & Criteria', '2022', raw['naac_links'].get('distinctiveness', '')),
            ]
            for cr in raw['naac_links'].get('criteria_docs', []):
                if cr.get('pdf'):
                    docs.append((cr['title'], 'SSR & Criteria', '2022', cr['pdf']))
            for doc_group, cat in [('aqar', 'AQAR'), ('annual_report', 'Annual Reports'), ('composition', 'AQAR'), ('best_practices', 'SSR & Criteria'), ('academic_calendar', 'Academic Calendar')]:
                for item in raw['iqac_links'].get(doc_group, []):
                    if item.get('pdf'):
                        docs.append((item['title'], cat, '2022–24', item['pdf']))
            for ap in raw.get('approvals_list', []):
                if ap.get('aicte_pdf'):
                    docs.append((f"AICTE EOA Approval ({ap['year']})", 'Approvals', ap['year'], ap['aicte_pdf']))
                if ap.get('au_pdf'):
                    docs.append((f"Anna University Affiliation ({ap['year']})", 'Approvals', ap['year'], ap['au_pdf']))
            for reg in raw.get('coe_regulations', []):
                if reg.get('pdf'):
                    docs.append((reg['title'], 'Examinations', '2024', reg['pdf']))
            for dl in raw.get('coe_downloads', []):
                if dl.get('pdf'):
                    docs.append((dl['title'], 'Examinations', '2024–25', dl['pdf']))
            for cal in raw.get('coe_calendars', []):
                if cal.get('pdf'):
                    docs.append((cal['title'], 'Academic Calendar', '2026–27', cal['pdf']))
            for pr in raw.get('placement_record_pdfs', []):
                if pr.get('pdf'):
                    docs.append((pr['title'], 'Placement Records', pr['title'][-9:] if '-' in pr['title'] else '2024–25', pr['pdf']))
            for el in raw.get('eligibility_pdfs', []):
                if el.get('pdf'):
                    docs.append((f"Eligibility: {el['title']}", 'Eligibility', '2026–27', el['pdf']))
            for title, cat, yr, url in docs:
                if url:
                    DocumentAsset.objects.create(title=title, category=cat, academic_year=yr, external_url=url, status='published', is_public=True)

        # 9. Campus Events (16 verified dated events + YUGEN FEST 2K26 draft awaiting confirmation)
        if not CampusEvent.objects.exists():
            for ev in EVENTS_CATALOG:
                CampusEvent.objects.create(
                    slug=ev['slug'],
                    title=ev['title'],
                    date_display=ev['date'],
                    iso_date=ev['iso_date'],
                    date_confirmed=True,
                    time_display=ev['time'],
                    venue=ev['venue'],
                    category=ev['category'],
                    organised_by=ev['organised_by'],
                    summary=ev['summary'],
                    description=ev['description'],
                    highlights_json=ev.get('highlights', []),
                    hero_image=media_by_static.get(ev['image']),
                    gallery_static_json=ev.get('gallery', []),
                    is_placeholder_photo=ev.get('is_placeholder_photo', True),
                    external_pdf_url=ev.get('pdf_url', ''),
                    collage_slot=ev.get('collage_slot') or '',
                    status=CampusEvent.STATUS_PUBLISHED,
                )
            CampusEvent.objects.create(
                slug='yugen-fest-2k26',
                title='YUGEN FEST 2K26',
                date_display='[To be confirmed by college]',
                iso_date='2026-03-26',
                date_confirmed=False,
                category='Cultural',
                organised_by='JKKMCT',
                summary='Annual cultural fest — kept as draft/archive until the college office confirms official display date.',
                description='Cultural fest circular archived in News Archive; move to Published showcase once confirmed by college.',
                external_pdf_url='https://jkkmct.edu.in/software/uploads/events/9169e5fec4cc2789f8b9a4127e56045d.pdf',
                status=CampusEvent.STATUS_DRAFT,
            )

        # 10. News Archive (all 387 live SQL rows)
        if not NewsArticle.objects.exists():
            seen_slugs = set()
            for idx, ev in enumerate(raw['all_events'], start=1):
                title = ev.get('title', 'Campus Update').strip()
                base_slug = slugify(title)[:140] or f'news-{idx}'
                cand = f'{base_slug}-{ev.get("id") or idx}'
                while cand in seen_slugs:
                    cand = f'{cand}-x'
                seen_slugs.add(cand)
                cat = ev.get('category', 'Events') or 'Events'
                dept = ev.get('department', 'JKKMCT') or 'JKKMCT'
                is_sd = 'special day' in (cat + ' ' + dept).lower()
                NewsArticle.objects.create(
                    ext_id=int(ev['id']) if str(ev.get('id', '')).isdigit() else idx,
                    slug=cand,
                    title=title,
                    category=cat,
                    department=dept,
                    published_date=ev.get('date', ''),
                    external_pdf_url=ev.get('pdf', ''),
                    is_special_day=is_sd,
                    status=NewsArticle.STATUS_PUBLISHED,
                )

        # 11. Recruiters (20), MoUs (9), Research, Committees, Facilities (22), Bus Routes
        if not Recruiter.objects.exists():
            for idx, logo_path in enumerate(raw['partner_logos'], start=1):
                Recruiter.objects.create(
                    name=f'Industry Partner {idx:02d}',
                    sector='Industry / Technology Partner',
                    logo=media_by_static.get(logo_path),
                    order=idx,
                )

        if not MoURecord.objects.exists():
            for m in raw.get('mou_rows', []):
                MoURecord.objects.create(
                    sno=m['sno'],
                    partner=m['partner'],
                    department=m['department'],
                    year=m['year'],
                    activity=m['activity'],
                )

        if not ResearchItem.objects.exists():
            for idx, obj in enumerate(raw['research'].get('policy_objectives', []), start=1):
                ResearchItem.objects.create(kind=ResearchItem.KIND_OBJECTIVE, year_or_code=f'OBJ-{idx:02d}', title=obj[:300], details=obj, order=idx)
            for idx, r in enumerate(raw.get('research_work_rows', []), start=1):
                ResearchItem.objects.create(kind=ResearchItem.KIND_PUBLICATION, year_or_code=r['year'], title=f"Publications {r['year']}", metrics_json=r, order=idx)
            for idx, r in enumerate(raw.get('patents_rows', []), start=1):
                ResearchItem.objects.create(kind=ResearchItem.KIND_PATENT, year_or_code=r['year'], title=f"Patents {r['year']}", metrics_json=r, order=idx)
            for idx, r in enumerate(raw.get('funding_projects_rows', []), start=1):
                ResearchItem.objects.create(kind=ResearchItem.KIND_FUNDING, year_or_code=r['year'], title=f"Funding {r['year']} (₹{r['sanctioned']})", metrics_json=r, order=idx)
            for idx, r in enumerate(raw.get('student_projects_rows', []), start=1):
                ResearchItem.objects.create(kind=ResearchItem.KIND_STUDENT_PROJECT, year_or_code=r['degree'], title=r['course'], metrics_json=r, order=idx)

        if not Committee.objects.exists():
            for idx, cm in enumerate(raw.get('committees', []), start=1):
                Committee.objects.create(
                    name=cm['name'],
                    intro=cm.get('intro', ''),
                    objectives_json=cm.get('objectives', []),
                    members_json=cm.get('members', []),
                    is_confirmed='2026' not in cm['name'],
                    order=idx,
                )

        if not CampusFacility.objects.exists():
            for idx, fac in enumerate(raw.get('facilities', []), start=1):
                name = fac.get('name', fac) if isinstance(fac, dict) else str(fac)
                desc = fac.get('description', '') if isinstance(fac, dict) else ''
                CampusFacility.objects.create(name_en=name[:195], description=desc, order=idx)

        if not BusRoute.objects.exists():
            for idx, br in enumerate(raw.get('bus_routes', []), start=1):
                if isinstance(br, dict):
                    BusRoute.objects.create(route_no=str(br.get('route_no', idx)), route_name=br.get('name', br.get('route', f'Route {idx}')), stops=br.get('stops', ''), order=idx)
                else:
                    BusRoute.objects.create(route_no=str(idx), route_name=str(br)[:200], order=idx)

        # 12. PageContent (editable rich pages & desks & unconfirmed fee notices)
        if not PageContent.objects.exists():
            ap = raw.get('about_pages', {})
            seed_pages = [
                ('about-trust', 'about', 'Annai J.K.K. Sampoorani Ammal Charitable Trust', ap.get('about_trust', {}).get('text', ''), True),
                ('vision-mission', 'about', 'Vision & Mission', f"Vision:\n{ap.get('vision_and_mission', {}).get('text', '')}\n\nMission:\n{ap.get('vision_and_mission', {}).get('secondary_text', '')}", True),
                ('founder-desk', 'about', "Founder's Desk — Dr. J.K.K. Munirajah", ap.get('chairman_desk', {}).get('text', ''), True),
                ('chairman-desk', 'about', "Chairman's Desk — Mrs. Vasanthakumari Munirajah", ap.get('founder_desk', {}).get('text', ''), True),
                ('secretary-desk', 'about', "Secretary's Desk — Mrs. M. Kasthuripriya", ap.get('secretary_desk', {}).get('text', ''), True),
                ('principal-desk', 'about', "Principal's Desk — Dr. K. Sridharan", ap.get('principal_desk', {}).get('text', ''), True),
                ('library', 'campus', 'Central Library & Learning Centre (25,000 Volumes, 12,500 Titles, 264 Journals)', ap.get('learning_centre_library', {}).get('text', ''), True),
                ('college-fees', 'admissions', 'College Fees Structure', 'Governed by Tamil Nadu Committee on Fixation of Fee in respect of Self-Financing Professional Colleges. [To be confirmed by college]', False),
                ('hostel-fees', 'admissions', 'Hostel Fees Structure', 'Covers boys and girls hostel accommodation and dining mess facilities. [To be confirmed by college]', False),
                ('admission-fees', 'admissions', 'College Fees & Scholarships', 'Governed by Tamil Nadu Committee on Fixation of Fee in respect of Self-Financing Professional Colleges. First Graduate & Merit Scholarships available. [To be confirmed by college office: 04285-260755]', False),
                ('placement-training', 'placement', 'Placement Training Methodology', raw.get('placement_training', {}).get('overview', 'Structured employability training across Soft Skills, Quantitative Aptitude, Verbal Reasoning, Logical Reasoning, Technical Training & Mock Interviews.'), True),
                ('privacy-policy', 'legal', 'Privacy Policy & DPDP Compliance', 'J.K.K. Munirajah College of Technology collects personal enquiry details solely for academic admission, placement, alumni, and grievance communication under India DPDP Act 2023.', True),
            ]
            for sl, grp, title, body, conf in seed_pages:
                PageContent.objects.get_or_create(slug=sl, defaults={'group': grp, 'title_en': title, 'body_en': body, 'is_confirmed': conf, 'status': 'published'})
        else:
            for sl, grp, title, body, conf in [
                ('admission-fees', 'admissions', 'College Fees & Scholarships', 'Governed by Tamil Nadu Committee on Fixation of Fee in respect of Self-Financing Professional Colleges. First Graduate & Merit Scholarships available. [To be confirmed by college office: 04285-260755]', False),
                ('placement-training', 'placement', 'Placement Training Methodology', 'Structured employability training across Soft Skills, Quantitative Aptitude, Verbal Reasoning, Logical Reasoning, Technical Training & Mock Interviews.', True),
            ]:
                PageContent.objects.get_or_create(slug=sl, defaults={'group': grp, 'title_en': title, 'body_en': body, 'is_confirmed': conf, 'status': 'published'})

        # 13. Admission Form Fields (Live 17 fields editable from CMS!)
        if not AdmissionFieldConfig.objects.exists():
            fields = [
                ('name', 'Student Name', 'text', '', True, 1),
                ('father_name', 'Father / Guardian Name', 'text', '', True, 2),
                ('dob', 'Date of Birth', 'date', '', True, 3),
                ('gender', 'Gender', 'select', 'Male,Female,Other', True, 4),
                ('register_no', '12th / Diploma / UG Register No.', 'text', '', False, 5),
                ('email', 'Email Address', 'email', '', True, 6),
                ('phone', 'Student Mobile Number', 'tel', '', True, 7),
                ('parent_phone', 'Parent Mobile Number', 'tel', '', True, 8),
                ('community', 'Community', 'select', 'OC,BC,BCM,MBC/DNC,SC,SCA,ST', True, 9),
                ('first_graduate', 'First Graduate', 'select', 'No,Yes (First Graduate)', True, 10),
                ('address', 'Residential Address', 'text', '', True, 11),
                ('city', 'City / Town', 'text', '', True, 12),
                ('district', 'District', 'text', '', True, 13),
                ('state', 'State', 'text', '', True, 14),
                ('course', 'Course Selection (15 Programmes)', 'course_select', '', True, 15),
                ('comments', 'Other Comments / Hostel / Transport Requirement', 'textarea', '', False, 16),
                ('captcha_answer', 'Security Math Check (Captcha)', 'captcha', '', True, 17),
            ]
            for fn, lbl, ft, opt, req, ord_i in fields:
                AdmissionFieldConfig.objects.create(field_name=fn, label_en=lbl, field_type=ft, options_csv=opt, is_required=req, order=ord_i)

        # 14. Default Menu Builder items
        if not NavigationMenuItem.objects.exists():
            header_items = [
                ('header', '', 'Home', 'முகப்பு', '/', 1),
                ('header', '', 'About Us', 'எங்களைப் பற்றி', '/about/trust/', 2),
                ('header', '', 'Academics', 'கல்வி', '/academics/departments/', 3),
                ('header', '', 'Admission', 'சேர்க்கை', '/admission/', 4),
                ('header', '', 'Examinations', 'தேர்வுகள்', '/examinations/', 5),
                ('header', '', 'Placement', 'வேலைவாய்ப்பு', '/placement/training/', 6),
                ('header', '', 'Research', 'ஆராய்ச்சி', '/research/policy/', 7),
                ('header', '', 'Support Corner', 'உதவிப் பிரிவு', '/support/grievance/', 8),
                ('header', '', 'Events', 'நிகழ்வுகள்', '/events/', 9),
                ('header', '', 'Contact Us', 'தொடர்புக்கு', '/contact/', 10),
            ]
            for loc, par, l_en, l_ta, url, ord_i in header_items:
                NavigationMenuItem.objects.create(location=loc, parent_label=par, label_en=l_en, label_ta=l_ta, url=url, order=ord_i)

        # 15. PageSEO seeds
        if not PageSEO.objects.exists():
            seo_rows = [
                ('/', 'J.K.K. Munirajah College of Technology (Autonomous) | Gobichettipalayam, Erode', 'Official portal of J.K.K. Munirajah College of Technology (Autonomous), NAAC A Grade 3.09 CGPA, AICTE Approved & Anna University Affiliated.'),
                ('/events/', 'Events & Activities — J.K.K. Munirajah College of Technology (Autonomous)', 'Verified campus events, academic convocations, technical summits, workshops, sports day, and news archive.'),
                ('/admission/', 'Admission 2026–27 — Application Form, Eligibility & Fees | JKKMCT', 'Apply for UG & PG engineering admissions at JKKMCT. Helpline 7010262520, Landline 04285-260755.'),
                ('/documents/', 'Document Centre — Mandatory Disclosure, NIRF 2026, AQAR & Statutory Records | JKKMCT', 'Download official Mandatory Disclosure, NIRF 2026, AU Faculty List, AQAR, NAAC SSR, and Approvals.'),
            ]
            for path, mt, md in seo_rows:
                PageSEO.objects.create(path=path, meta_title=mt, meta_description=md)

        # 16. Testimonials, FAQs & Awards (Full Dynamic Homepage Collections)
        if not Testimonial.objects.exists():
            for idx, t in enumerate(raw.get('testimonials', []), start=1):
                img_path = t.get('image', '')
                Testimonial.objects.create(
                    name=t.get('name', 'JKKMCT Alumni'),
                    quote=t.get('quote', ''),
                    photo=media_by_static.get(img_path) if img_path else None,
                    initials=t.get('initials', 'JK'),
                    order=idx,
                )

        if not FAQItem.objects.exists():
            for idx, fq in enumerate(raw.get('faqs', []), start=1):
                FAQItem.objects.create(
                    question_en=fq.get('q_en', ''),
                    question_ta=fq.get('q_ta', ''),
                    answer_en=fq.get('a_en', ''),
                    answer_ta=fq.get('a_ta', ''),
                    order=idx,
                )

        if not AwardItem.objects.exists():
            awards_seed = [
                ('2025', 'Diamond Band – Green Ranking / Institutional Sustainability', 'வைரத் தரம் – பசுமை வளாகத் தரவரிசை'),
                ('2025', 'District Eco-SDG Champion Award (A+ Gold Grade)', 'மாவட்ட சுற்றுச்சூழல்-SDG சாதனையாளர் விருது'),
                ('2024', 'Gold Band in India Academia Rankings', 'இந்தியா அகாடமியா தரவரிசை – தங்கத் தரம்'),
                ('2024', 'Gold Band in Employability & Startup Ecosystem Rankings', 'வேலைவாய்ப்பு மற்றும் ஸ்டார்ட்அப் தரவரிசை – தங்கத் தரம்'),
                ('2023', 'Green Ranking Award for Green Campus', 'பசுமை வளாக விருது 2023'),
                ('2023', 'NSS Best Unit Award', 'சிறந்த நாட்டு நலப்பணித் திட்ட பிரிவு (NSS) விருது 2023'),
                ('2023', "South India Region – India's Education Award 2023", 'தென்னிந்திய கல்வி விருது 2023'),
                ('2023', "District Eco-SDG Champion 2023 (Outstanding Performance Grade 'S')", "மாவட்ட சுற்றுச்சூழல்-SDG சாதனையாளர் 2023 (தரம் 'S')"),
            ]
            for idx, (yr, en_l, ta_l) in enumerate(awards_seed, start=1):
                AwardItem.objects.create(year=yr, title_en=en_l, title_ta=ta_l, order=idx)

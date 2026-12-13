"""Real, verified dated events catalog for /events/ and /events/<slug>/ (Rule 0 compliant)."""

from datetime import date as _date

EVENTS_UPLOAD_BASE = 'https://jkkmct.edu.in/software/uploads/events/'

EVENT_CATEGORIES = [
    'All',
    'Academic',
    'Cultural',
    'Sports',
    'Technical',
    'Workshops',
    'Conferences',
    'Placement',
    'NSS & Clubs',
]

# Only the verified real events from Section 5 of the Events Page Master Prompt.
# PDF links are attached ONLY when present in data/live_sql_active.json -> manage_events.
EVENTS_CATALOG = [
    {
        'slug': 'annual-day-2026',
        'title': 'Annual Day 2026 — Night Party with DJ LASH + Hari Prasath (Sa Re Ga Ma Pa Season 5)',
        'date': '30 Oct 2026',
        'iso_date': '2026-10-30',
        'day': '30',
        'month': 'OCT',
        'year': '2026',
        'category': 'Cultural',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Annual Day 2026 evening cultural celebration featuring DJ LASH and Hari Prasath (Sa Re Ga Ma Pa Season 5).',
        'description': (
            'Annual Day 2026 brought together students, faculty, and campus leadership for J.K.K. Munirajah '
            'College of Technology\'s flagship annual cultural celebration, anchored by the evening concert with '
            'DJ LASH and playback singer Hari Prasath of Sa Re Ga Ma Pa Season 5.'
        ),
        'highlights': [
            'Official Annual Day 2026 campus cultural celebration held on 30 October 2026',
            'Live musical performance featuring DJ LASH and Hari Prasath (Sa Re Ga Ma Pa Season 5)',
            'Student cultural showcases and institutional recognition awards',
        ],
        'image': 'img/hero-aerial.webp',
        'gallery': ['img/hero-aerial.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Annual Day 2026 — Night Party with DJ LASH + Hari Prasath',
        'alt': 'JKKMCT campus grounds representing the Annual Day 2026 celebration',
        'pdf_url': '',
        'collage_slot': 'side-top-right',
    },
    {
        'slug': 'sports-day-2026',
        'title': 'Sports Day 2026',
        'date': '29 Oct 2026',
        'iso_date': '2026-10-29',
        'day': '29',
        'month': 'OCT',
        'year': '2026',
        'category': 'Sports',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Annual Inter-Departmental Sports Day celebrations and athletic competitions held on 29 October 2026.',
        'description': (
            'J.K.K. Munirajah College of Technology (Autonomous) hosted Sports Day 2026 on 29 October 2026, '
            'bringing student athletes together across track, field, and team events presided over by college '
            'leadership and invited sports guests.'
        ),
        'highlights': [
            'Annual Sports Day hosted at JKKMCT campus on 29 October 2026',
            'Presidential address and prize distribution on the main campus stage',
            'Student athletics and inter-departmental championship participation',
        ],
        'image': 'img/popup-sports-day-2026.webp',
        'gallery': ['img/popup-sports-day-2026.webp', 'img/slider-sports.webp', 'img/sports-ground.webp'],
        'is_placeholder_photo': False,
        'photo_todo': '',
        'alt': 'J.K.K. Munirajah College of Technology Sports Day 2026 stage address and prize distribution',
        'pdf_url': '',
        'collage_slot': 'center',
    },
    {
        'slug': '16th-graduation-ceremony-2026',
        'title': '16th Graduation Ceremony',
        'date': '30 May 2026',
        'iso_date': '2026-05-30',
        'day': '30',
        'month': 'MAY',
        'year': '2026',
        'category': 'Academic',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Sixteenth annual convocation honouring graduating UG and PG batches of J.K.K. Munirajah College of Technology.',
        'description': (
            'The 16th Graduation Ceremony of J.K.K. Munirajah College of Technology (Autonomous) took place on '
            '30 May 2026, conferring degrees upon graduating undergraduate and postgraduate students across all '
            'engineering, technology, and management departments.'
        ),
        'highlights': [
            '16th Annual Convocation conducted on 30 May 2026',
            'Conferment of degrees for UG (B.E./B.Tech.) and PG (M.E./MBA/MCA) graduates',
            'Official event circular archived by JKKMCT administration',
        ],
        'image': 'img/about-campus.webp',
        'gallery': ['img/about-campus.webp'],
        'is_placeholder_photo': True,
        'photo_todo': '16th Graduation Ceremony',
        'alt': 'JKKMCT Main Academic Block for 16th Graduation Ceremony',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}36ce6421930238a6e1a5d3288059a36b.pdf',
        'collage_slot': 'top-left',
    },
    {
        'slug': 'national-yoga-day-2026',
        'title': 'National Yoga Day',
        'date': '30 May 2026',
        'iso_date': '2026-05-30',
        'day': '30',
        'month': 'MAY',
        'year': '2026',
        'category': 'Sports',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Campus wellness and mindfulness yoga programme organised by JKKMCT on 30 May 2026.',
        'description': (
            'Students and faculty participated in National Yoga Day at J.K.K. Munirajah College of Technology '
            'on 30 May 2026, promoting physical fitness, breath control, and holistic campus wellbeing.'
        ),
        'highlights': [
            'Campus-wide guided yoga practice held on 30 May 2026',
            'Focus on posture awareness, pranayama, and student mental resilience',
        ],
        'image': 'img/sports-ground.webp',
        'gallery': ['img/sports-ground.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'National Yoga Day',
        'alt': 'JKKMCT open campus ground representing National Yoga Day',
        'pdf_url': '',
        'collage_slot': None,
    },
    {
        'slug': 'workshop-on-matlab-2026',
        'title': 'Workshop on MATLAB',
        'date': '22 May 2026',
        'iso_date': '2026-05-22',
        'day': '22',
        'month': 'MAY',
        'year': '2026',
        'category': 'Workshops',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Hands-on computational modelling, signal processing, and engineering simulation workshop using MATLAB.',
        'description': (
            'Conducted on 22 May 2026 at J.K.K. Munirajah College of Technology, the Workshop on MATLAB '
            'equipped engineering participants with practical workflows for numerical analysis, plotting, and '
            'algorithm prototyping.'
        ),
        'highlights': [
            'Hands-on MATLAB training held on 22 May 2026',
            'Engineering computation, matrix operations, and simulation workflows',
        ],
        'image': 'img/lab-computing.webp',
        'gallery': ['img/lab-computing.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Workshop on MATLAB',
        'alt': 'JKKMCT computing laboratory representing Workshop on MATLAB',
        'pdf_url': '',
        'collage_slot': 'bottom-left',
    },
    {
        'slug': 'ai-summit-2026',
        'title': "AI Summit '26",
        'date': '16 May 2026',
        'iso_date': '2026-05-16',
        'day': '16',
        'month': 'MAY',
        'year': '2026',
        'category': 'Technical',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Technical summit exploring artificial intelligence systems, applied machine learning, and data workflows.',
        'description': (
            "AI Summit '26 was held on 16 May 2026 at J.K.K. Munirajah College of Technology, bringing students "
            'and faculty together for technical discussions on artificial intelligence engineering and real-world '
            'industry adoption.'
        ),
        'highlights': [
            "Conducted on 16 May 2026 under JKKMCT's technical event calendar",
            'Explored applied Artificial Intelligence and industry-ready engineering skills',
        ],
        'image': 'img/dept-2.webp',
        'gallery': ['img/dept-2.webp'],
        'is_placeholder_photo': True,
        'photo_todo': "AI Summit '26",
        'alt': "JKKMCT AI and Data Science facility representing AI Summit '26",
        'pdf_url': '',
        'collage_slot': 'mid-left',
    },
    {
        'slug': 'sustainability-ideas-solutions-2026',
        'title': 'Sustainability Ideas and Solutions',
        'date': '29 Apr 2026',
        'iso_date': '2026-04-29',
        'day': '29',
        'month': 'APR',
        'year': '2026',
        'category': 'Workshops',
        'organised_by': 'Civil',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Civil Engineering programme examining practical sustainable design ideas and green engineering solutions.',
        'description': (
            'Organised by the Department of Civil Engineering on 29 April 2026, Sustainability Ideas and Solutions '
            'engaged participants on eco-conscious infrastructure planning, resource conservation, and green campus practices.'
        ),
        'highlights': [
            'Organised by the Department of Civil Engineering on 29 April 2026',
            'Focused on sustainable engineering and environmental stewardship',
            'Official programme flyer/circular available for download',
        ],
        'image': 'img/fac-biogas.webp',
        'gallery': ['img/fac-biogas.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Sustainability Ideas and Solutions',
        'alt': 'JKKMCT sustainable energy facility representing Sustainability Ideas and Solutions',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}3ec21aba7ff2ea84ad5acbb58825e1b5.pdf',
        'collage_slot': None,
    },
    {
        'slug': 'zero-plastic-drive-2026',
        'title': 'Zero Plastic Drive',
        'date': '29 Apr 2026',
        'iso_date': '2026-04-29',
        'day': '29',
        'month': 'APR',
        'year': '2026',
        'category': 'NSS & Clubs',
        'organised_by': 'Civil',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Campus sustainability campaign spearheaded by Civil Engineering to reduce single-use plastics.',
        'description': (
            'Conducted on 29 April 2026 by the Department of Civil Engineering, the Zero Plastic Drive promoted '
            'plastic-free campus practices and environmental awareness among students and staff.'
        ),
        'highlights': [
            'Held on 29 April 2026 by Civil Engineering',
            'Awareness initiative aligned with JKKMCT Eco-SDG sustainability goals',
            'Official event circular archived on jkkmct.edu.in',
        ],
        'image': 'img/dept-3.webp',
        'gallery': ['img/dept-3.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Zero Plastic Drive',
        'alt': 'JKKMCT Civil Engineering department block representing Zero Plastic Drive',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}626303d8ab30e6e1fb2b3b37e368ec39.pdf',
        'collage_slot': None,
    },
    {
        'slug': 'national-conference-ncbms-2026',
        'title': "National Conference NCBMS '26",
        'date': '24 Apr 2026',
        'iso_date': '2026-04-24',
        'day': '24',
        'month': 'APR',
        'year': '2026',
        'category': 'Conferences',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': "National Conference NCBMS '26 held on 24 April 2026 featuring academic paper presentations and research exchange.",
        'description': (
            "National Conference NCBMS '26 took place on 24 April 2026 at J.K.K. Munirajah College of Technology, "
            'offering a forum for faculty members, research scholars, and students to present research papers.'
        ),
        'highlights': [
            "National Conference NCBMS '26 convened on 24 April 2026",
            'Interdisciplinary paper presentations and academic deliberations',
        ],
        'image': 'img/fac-classroom.webp',
        'gallery': ['img/fac-classroom.webp'],
        'is_placeholder_photo': True,
        'photo_todo': "National Conference NCBMS '26",
        'alt': "JKKMCT seminar classroom representing National Conference NCBMS '26",
        'pdf_url': '',
        'collage_slot': 'bottom-center-right',
    },
    {
        'slug': 'ipr-management-for-startups-2026',
        'title': 'Intellectual Property Rights (IPRs) and IP Management for Startups',
        'date': '11 Apr 2026',
        'iso_date': '2026-04-11',
        'day': '11',
        'month': 'APR',
        'year': '2026',
        'category': 'Workshops',
        'organised_by': 'IIC & EDC',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'IIC & EDC session on patent filing, copyright protection, and intellectual property management for startups.',
        'description': (
            'Organised jointly by the Institution\'s Innovation Council (IIC) and Entrepreneurship Development Cell '
            '(EDC) on 11 April 2026, this session guided aspiring student innovators through Intellectual Property '
            'Rights (IPRs) and startup IP strategy.'
        ),
        'highlights': [
            'Organised by IIC & EDC on 11 April 2026',
            'Covered patenting fundamentals, IP strategy, and startup protection',
            'Official programme PDF circular attached',
        ],
        'image': 'img/idea-lab-main.webp',
        'gallery': ['img/idea-lab-main.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Intellectual Property Rights (IPRs) and IP Management for Startups',
        'alt': 'JKKMCT AICTE IDEA Lab representing the IPR and IP Management for Startups session',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}06f4e28cb4f566b9c8264878a258f347.pdf',
        'collage_slot': None,
    },
    {
        'slug': 'data-analytics-workshop-power-bi-tableau-2026',
        'title': 'Data Analytics Workshop using Power BI & Tableau',
        'date': '11 Apr 2026',
        'iso_date': '2026-04-11',
        'day': '11',
        'month': 'APR',
        'year': '2026',
        'category': 'Workshops',
        'organised_by': 'CSE & IT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Practical business intelligence and visual data storytelling workshop organised by CSE & IT.',
        'description': (
            'Hosted on 11 April 2026 by the Departments of Computer Science & Engineering and Information Technology, '
            'this workshop introduced participants to interactive dashboards and visual analytics using Power BI and Tableau.'
        ),
        'highlights': [
            'Jointly organised by CSE & IT on 11 April 2026',
            'Practical dashboard building with Power BI and Tableau',
            'Official workshop brochure PDF published in archive',
        ],
        'image': 'img/dept-4.webp',
        'gallery': ['img/dept-4.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Data Analytics Workshop using Power BI & Tableau',
        'alt': 'JKKMCT CSE & IT laboratory representing Data Analytics Workshop',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}8c973d2d4bd31897543044c7089ed343.pdf',
        'collage_slot': 'top-right',
    },
    {
        'slug': 'mega-job-fair-2025',
        'title': 'Mega Job Fair 2025',
        'date': '30 Nov 2025',
        'iso_date': '2025-11-30',
        'day': '30',
        'month': 'NOV',
        'year': '2025',
        'category': 'Placement',
        'organised_by': 'Training & Placement Cell',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Large-scale campus placement and recruitment drive coordinated by the JKKMCT Training & Placement Cell.',
        'description': (
            'Conducted on 30 November 2025 by the JKKMCT Training & Placement Cell, Mega Job Fair 2025 connected '
            'graduating engineering and management candidates with participating employers for on-campus interviews.'
        ),
        'highlights': [
            'Held on 30 November 2025 by Training & Placement Cell',
            'Multi-company recruitment drive on JKKMCT campus',
            'Official Mega Job Fair 2025 circular PDF available',
        ],
        'image': 'img/slider-placement.webp',
        'gallery': ['img/slider-placement.webp', 'img/placement-banner.webp'],
        'is_placeholder_photo': False,
        'photo_todo': '',
        'alt': 'JKKMCT Placement Cell visual banner for Mega Job Fair 2025',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}0f6325697789cb634deb7a46e17a4ba9.pdf',
        'collage_slot': 'bottom-right',
    },
    {
        'slug': 'innovation-day-2025',
        'title': 'Innovation Day',
        'date': '25 Apr 2025',
        'iso_date': '2025-04-25',
        'day': '25',
        'month': 'APR',
        'year': '2025',
        'category': 'Technical',
        'organised_by': 'IIC',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Institution\'s Innovation Council (IIC) showcase highlighting student prototypes and design thinking.',
        'description': (
            'Celebrated on 25 April 2025 by the JKKMCT Institution\'s Innovation Council (IIC), Innovation Day '
            'encouraged students to transform technical concepts into working prototypes and problem-solving models.'
        ),
        'highlights': [
            'Organised by the Institution\'s Innovation Council (IIC) on 25 April 2025',
            'Highlighted student innovation projects and applied engineering design',
        ],
        'image': 'img/student-innovation.webp',
        'gallery': ['img/student-innovation.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Innovation Day',
        'alt': 'JKKMCT student innovation space representing Innovation Day 2025',
        'pdf_url': '',
        'collage_slot': None,
    },
    {
        'slug': 'diamond-band-india-academia-rankings-2025',
        'title': 'Diamond Band in India Academia Rankings',
        'date': '09 Apr 2025',
        'iso_date': '2025-04-09',
        'day': '09',
        'month': 'APR',
        'year': '2025',
        'category': 'Academic',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'JKKMCT recognised in the Diamond Band of India Academia Rankings (IAR 2025) announced on 9 April 2025.',
        'description': (
            'On 9 April 2025, J.K.K. Munirajah College of Technology announced its recognition in the Diamond Band '
            'of the India Academia Rankings 2025, reflecting institutional commitment to academic quality and sustainability.'
        ),
        'highlights': [
            'Institutional recognition announced on 9 April 2025',
            'Diamond Band achievement in India Academia Rankings 2025',
            'Official announcement PDF archived on jkkmct.edu.in',
        ],
        'image': 'img/campus-main.webp',
        'gallery': ['img/campus-main.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Diamond Band in India Academia Rankings',
        'alt': 'JKKMCT main campus celebrating Diamond Band recognition',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}67abaf6adad5a028082ecf5144a0217e.pdf',
        'collage_slot': 'mid-right',
    },
    {
        'slug': 'nodal-center-virtual-labs-iit-delhi-2025',
        'title': 'Nodal Center for Virtual Labs by IIT Delhi',
        'date': '03 Apr 2025',
        'iso_date': '2025-04-03',
        'day': '03',
        'month': 'APR',
        'year': '2025',
        'category': 'Academic',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'Establishment of JKKMCT as an approved Nodal Center for Virtual Labs in association with IIT Delhi.',
        'description': (
            'Announced on 3 April 2025, J.K.K. Munirajah College of Technology was designated as a Nodal Center for '
            'Virtual Labs by IIT Delhi, expanding remote simulation and laboratory experiment access for students.'
        ),
        'highlights': [
            'Designated on 3 April 2025 in collaboration with IIT Delhi Virtual Labs',
            'Expands digital laboratory simulation access across engineering streams',
            'Official confirmation circular PDF available',
        ],
        'image': 'img/lab-automation.webp',
        'gallery': ['img/lab-automation.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Nodal Center for Virtual Labs by IIT Delhi',
        'alt': 'JKKMCT engineering laboratory representing Virtual Labs Nodal Center by IIT Delhi',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}089b3454b11b820c9085427e4fe9a08b.pdf',
        'collage_slot': None,
    },
    {
        'slug': 'green-champion-award-2024',
        'title': 'Green Champion Award 2024',
        'date': '2024',
        'iso_date': '2024-12-31',
        'day': '2024',
        'month': 'YEAR',
        'year': '2024',
        'category': 'Academic',
        'organised_by': 'JKKMCT',
        'venue': '[To be confirmed by college]',
        'time': '[To be confirmed by college]',
        'summary': 'District Eco-SDG / Green Champion recognition awarded to JKKMCT for environmental sustainability initiatives in 2024.',
        'description': (
            'J.K.K. Munirajah College of Technology received the Green Champion Award 2024 recognising sustained '
            'campus eco-initiatives including solar energy, biogas generation, green cover, and student Eco-SDG activities.'
        ),
        'highlights': [
            'Green Champion Award 2024 institutional sustainability honour',
            'Recognises green campus operations and Eco-SDG Club initiatives',
            'Official award document archived in college records',
        ],
        'image': 'img/campus-photos-2.webp',
        'gallery': ['img/campus-photos-2.webp'],
        'is_placeholder_photo': True,
        'photo_todo': 'Green Champion Award 2024',
        'alt': 'JKKMCT green campus grounds representing Green Champion Award 2024',
        'pdf_url': f'{EVENTS_UPLOAD_BASE}80564bf2ad6c28c72960e8e1a03d519f.pdf',
        'collage_slot': None,
    },
]


def get_sorted_events():
    """Return the verified real events from CMS DB (or baseline) sorted newest first."""
    today_iso = _date.today().isoformat()
    try:
        from django.db import connection
        if 'cms_campusevent' in connection.introspection.table_names():
            from cms.models import CampusEvent, publish_due_scheduled_items
            from cms.seed import ensure_cms_seeded
            ensure_cms_seeded()
            publish_due_scheduled_items()
            qs = CampusEvent.objects.filter(status=CampusEvent.STATUS_PUBLISHED, date_confirmed=True).select_related('hero_image', 'pdf_document').order_by('-iso_date', '-id')
            if qs.exists():
                out = []
                for ev in qs:
                    parts = ev.date_display.split()
                    day_s = parts[0] if parts else ev.date_display
                    mon_s = parts[1].upper()[:3] if len(parts) > 1 else 'YEAR'
                    year_s = parts[-1] if parts and parts[-1].isdigit() else ev.iso_date[:4]
                    img_static = ev.hero_image.static_path if (ev.hero_image and ev.hero_image.static_path) else ''
                    img_url = ev.hero_image.url if ev.hero_image else '/static/img/about-campus.webp'
                    out.append({
                        'slug': ev.slug,
                        'title': ev.title,
                        'date': ev.date_display,
                        'iso_date': ev.iso_date,
                        'day': day_s,
                        'month': mon_s,
                        'year': year_s,
                        'category': ev.category,
                        'organised_by': ev.organised_by,
                        'venue': ev.venue,
                        'time': ev.time_display,
                        'summary': ev.summary,
                        'description': ev.description,
                        'highlights': ev.highlights_json,
                        'image': img_static or 'img/about-campus.webp',
                        'image_url': img_url,
                        'gallery': ev.gallery_static_json or ([img_static] if img_static else []),
                        'is_placeholder_photo': ev.is_placeholder_photo,
                        'photo_todo': ev.title,
                        'alt': ev.hero_image.alt_text if ev.hero_image else ev.title,
                        'pdf_url': ev.pdf_href,
                        'collage_slot': ev.collage_slot or None,
                        'is_upcoming': ev.iso_date >= today_iso,
                    })
                return out
    except Exception:
        pass
    ordered = sorted(EVENTS_CATALOG, key=lambda e: e['iso_date'], reverse=True)
    for ev in ordered:
        ev['image_url'] = f"/static/{ev['image']}"
        ev['is_upcoming'] = ev['iso_date'] >= today_iso
    return ordered

from datetime import datetime

from django.db.models import F
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from cms.models import (
    AdmissionFieldConfig,
    CampusEvent,
    DocumentAsset,
    FormSubmission,
    HomeSection,
    NewsArticle,
    PageContent,
    publish_due_scheduled_items,
)
from cms.services import get_user_role, send_submission_emails

from .data_loader import load_site_data


def _persist_submission(request, form_type: str, default_subject: str = ''):
    payload = {}
    for k, v in request.POST.items():
        if k in ('csrfmiddlewaretoken', 'captcha_answer', 'captcha_expected'):
            continue
        payload[k] = v
    name = (
        request.POST.get('name')
        or request.POST.get('student_name')
        or request.POST.get('full_name')
        or 'Public Applicant'
    ).strip()
    email = (request.POST.get('email') or '').strip()
    phone = (request.POST.get('phone') or request.POST.get('mobile') or '').strip()
    subject = (
        request.POST.get('subject')
        or request.POST.get('course')
        or default_subject
    ).strip()
    sub = FormSubmission.objects.create(
        form_type=form_type,
        name=name[:180],
        email=email[:254],
        phone=phone[:40],
        subject=subject[:240],
        payload_json=payload,
        consent_given=True,
    )
    send_submission_emails(sub)
    return sub


def _parse_display_date(date_str):
    """Parse display date strings into datetime for newest-first sorting."""
    raw = (date_str or '').strip()
    for fmt in ('%d %b %Y', '%d %B %Y', '%d.%m.%Y', '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%b %Y', '%B %Y', '%Y'):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return datetime.min


def _sort_by_date_desc(items):
    """Sort update items newest-date-first while preserving tie order."""
    return sorted(items, key=lambda it: _parse_display_date(it.get('date', '')), reverse=True)


def preloader(request):
    return render(request, 'core/preloader.html')


def home(request):
    publish_due_scheduled_items()
    d = load_site_data()
    raw_overview = d['about_pages'].get('college_overview', {}).get('text', '')
    clean_overview = raw_overview[len('Overview'):].strip() if raw_overview.startswith('Overview') else raw_overview.strip()
    trust_text = d['about_pages'].get('about_trust', {}).get('text', '')

    home_sections_qs = list(HomeSection.objects.select_related('image').all())
    sections_by_key = {s.key: s for s in home_sections_qs}

    latest_news_items = [
        {'date': '08 Jun 2026', 'title': 'WORLD OCEAN DAY', 'tag': 'SPECIAL DAY', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/c949c0538bcdc3d1488080589f1240be.pdf'},
        {'date': '08 Jun 2026', 'title': 'NATIONAL BEST FRIEND DAY', 'tag': 'SPECIAL DAY', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/47afb3081525b4e2f135c3e49e1e9f31.pdf'},
        {'date': '07 Jun 2026', 'title': 'WORLD FOOD SAFETY DAY', 'tag': 'SPECIAL DAYS', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/8592300357d6b8b4e1aa429bb78707b1.pdf'},
        {'date': '05 Jun 2026', 'title': 'WORLD ENVIRONMENT DAY', 'tag': 'SPECIAL DAYS', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/56a820d189467d04dfcfdf1212e133d8.pdf'},
        {'date': '11 May 2026', 'title': 'National Technology Day 2026', 'tag': 'SPECIAL DAYS', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/4032fdc6d943958516c0fbcbc420c88b.pdf'},
        {'date': '09 Sep 2025', 'title': 'MANJAPPAI AWARD 2025', 'tag': 'JKKMCT', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/e9ab98b1d795d277011b146866c6f14b.pdf'},
    ]
    custom_cms_news = [
        {
            'date': art.published_date or '2026',
            'title': art.title,
            'tag': art.category,
            'pdf': art.pdf_href,
        }
        for art in NewsArticle.objects.filter(status=NewsArticle.STATUS_PUBLISHED, ext_id__isnull=True).order_by('-id')[:6]
    ]
    if custom_cms_news:
        latest_news_items = (custom_cms_news + latest_news_items)[:6]
    latest_news_items = _sort_by_date_desc(latest_news_items)
    latest_events_items = [
        {'date': '30 May 2026', 'title': '16th GRADUATION CEREMONY', 'tag': 'JKKMCT', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/36ce6421930238a6e1a5d3288059a36b.pdf'},
        {'date': '11 Apr 2026', 'title': 'Data Analytics Workshop using Power BI & Tableau', 'tag': 'COMPUTER SCIENCE & IT', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/8c973d2d4bd31897543044c7089ed343.pdf'},
        {'date': '10 Apr 2026', 'title': 'Seminar on “Industry R & D Meet up”', 'tag': 'R&D Cell & Mechanical', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/8b2132f1b3a0c18b9d81cf8f3eecfc39.pdf'},
        {'date': '06 Apr 2026', 'title': 'National Level Five Days Faculty Development Programme (FDP)', 'tag': 'B.TECH - AI&DS & CSE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/fb6064b968acf2528bf92c58a3015d6b.pdf'},
        {'date': '26 Mar 2026', 'title': 'YUGEN FEST 2K26', 'tag': 'JKKMCT', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/9169e5fec4cc2789f8b9a4127e56045d.pdf'},
        {'date': '30 Nov 2025', 'title': 'MEGA JOB FAIR 2025', 'tag': 'JKKMCT', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/0f6325697789cb634deb7a46e17a4ba9.pdf'},
    ]
    custom_cms_events = [
        {
            'date': ev.date_display,
            'title': ev.title,
            'tag': ev.organised_by or ev.category,
            'pdf': ev.pdf_href or f'/events/{ev.slug}/',
        }
        for ev in CampusEvent.objects.filter(status=CampusEvent.STATUS_PUBLISHED, id__gt=17).order_by('-id')[:6]
    ]
    if custom_cms_events:
        latest_events_items = (custom_cms_events + latest_events_items)[:6]
    latest_events_items = _sort_by_date_desc(latest_events_items)

    latest_coe_items = [
        {'date': '10 Nov 2026', 'title': 'TIME TABLE 2021-R - NOV / DEC 2026', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/6bcee36b5826d17afc33b343ea1c8f12.pdf'},
        {'date': '10 Nov 2026', 'title': 'TIME TABLE 2024-R - NOV / DEC 2026', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/c82fc9308bbd3225fc2a8aa66c461751.pdf'},
        {'date': '20 Jan 2026', 'title': 'Academic Schedule For Even Sem 2025-26 (First Year)', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/862a307c9ee41d4ea3c94d3c0eafcb0d.pdf'},
        {'date': '05 Jan 2026', 'title': 'Academic Schedule For Even Sem 2025-26', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/d89c3206a1f8d3abfe23fc905997fc51.pdf'},
        {'date': '07 Aug 2025', 'title': 'Academic Schedule For Odd Sem 2025-26 (First Year)', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/83d6db7415ad094688393dcd211e99fe.pdf'},
        {'date': '14 Jul 2025', 'title': 'Academic Schedule For Odd Sem 2025-26', 'tag': '~COE', 'pdf': 'https://jkkmct.edu.in/software/uploads/events/88c88d6aba3dfeaa26cf11eacbcfc3ec.pdf'},
    ]
    custom_coe = [
        {
            'date': art.published_date or '2026',
            'title': art.title,
            'tag': art.category,
            'pdf': art.pdf_href,
        }
        for art in NewsArticle.objects.filter(status=NewsArticle.STATUS_PUBLISHED, ext_id__isnull=True, category__icontains='coe').order_by('-id')[:6]
    ]
    if custom_coe:
        latest_coe_items = (custom_coe + latest_coe_items)[:6]
    latest_coe_items = _sort_by_date_desc(latest_coe_items)

    media_videos = []
    for idx, vid in enumerate(d['video_gallery'][:3], start=1):
        media_videos.append({
            'title': vid.get('title', ''),
            'youtube_id': vid.get('youtube_id', ''),
            'thumb': f'img/video-0{idx}.webp',
        })

    return render(request, 'core/home.html', {
        'about_overview': clean_overview,
        'about_trust_text': trust_text,
        'courses': d['courses'],
        'ug_courses': d['ug_courses'],
        'pg_courses': d['pg_courses'],
        'departments': d['departments'],
        'mou_rows': d['mou_rows'][:6],
        'placement_records': d['placement_records'],
        'partner_logos': d['partner_logos'],
        'research': d['research'],
        'news': d['news'][:3],
        'latest_news_items': latest_news_items,
        'latest_events_items': latest_events_items,
        'latest_coe_items': latest_coe_items,
        'media_videos': media_videos,
        'testimonials': d['testimonials'],
        'faqs': d['faqs'],
        'facilities': d['facilities'][:8],
        'home_sections_ordered': home_sections_qs,
        'sections_by_key': sections_by_key,
        'awards_ledger': d.get('awards_ledger') or [
            ('2025', 'Diamond Band – Green Ranking / Institutional Sustainability', 'வைரத் தரம் – பசுமை வளாகத் தரவரிசை'),
            ('2025', 'District Eco-SDG Champion Award (A+ Gold Grade)', 'மாவட்ட சுற்றுச்சூழல்-SDG சாதனையாளர் விருது'),
            ('2024', 'Gold Band in India Academia Rankings', 'இந்தியா அகாடமியா தரவரிசை – தங்கத் தரம்'),
            ('2024', 'Gold Band in Employability & Startup Ecosystem Rankings', 'வேலைவாய்ப்பு மற்றும் ஸ்டார்ட்அப் தரவரிசை – தங்கத் தரம்'),
            ('2023', 'Green Ranking Award for Green Campus', 'பசுமை வளாக விருது 2023'),
            ('2023', 'NSS Best Unit Award', 'சிறந்த நாட்டு நலப்பணித் திட்ட பிரிவு (NSS) விருது 2023'),
            ('2023', "South India Region – India's Education Award 2023", 'தென்னிந்திய கல்வி விருது 2023'),
            ('2023', "District Eco-SDG Champion 2023 (Outstanding Performance Grade 'S')", "மாவட்ட சுற்றுச்சூழல்-SDG சாதனையாளர் 2023 (தரம் 'S')"),
        ],
    })


def about_trust(request):
    d = load_site_data()
    trust = d['about_pages'].get('about_trust', {})
    chairman_extra = d['about_pages'].get('chairman_desk', {}).get('secondary_text', '')
    return render(request, 'core/about_trust.html', {
        'trust_text': trust.get('text', ''),
        'other_institutions': chairman_extra,
        'trust_institutions': d['trust_institutions'],
    })


def vision_mission(request):
    d = load_site_data()
    vm = d['about_pages'].get('vision_and_mission', {})
    return render(request, 'core/vision_mission.html', {
        'vision': vm.get('text', ''),
        'mission': vm.get('secondary_text', ''),
    })


def desk_page(request, desk_key):
    d = load_site_data()
    # Note: In source JSON, 'chairman_desk' holds Dr. J.K.K. Munirajah (Founder) bio,
    # while 'founder_desk' holds Mrs. Vasanthakumari Munirajah (Chairman) message.
    founder_bio = d['about_pages'].get('chairman_desk', {}).get('text', '')
    trust_inst = d['about_pages'].get('chairman_desk', {}).get('secondary_text', '').replace('T.N.PALALAYAM', 'T.N.PALAYAM')
    chairman_msg = d['about_pages'].get('founder_desk', {}).get('text', '')
    desks = {
        'founder': {
            'title_en': 'Founder Desk',
            'title_ta': 'நிறுவனர் உரை',
            'person': 'Dr. J.K.K. Munirajah',
            'role_en': 'Founder • Textile Management (Bolton Institute of Technology, UK) • Founded Trust in 1971',
            'role_ta': 'நிறுவனர் • 1971-ல் அறக்கட்டளையை நிறுவியவர்',
            'initials': 'JM',
            'banner_img': 'img/leader-founder.webp',
            'highlights': [
                'Founded Annai J.K.K. Sampoorani Ammal Charitable Trust in 1971',
                'Postgraduate degree in Textile Management from Bolton Institute of Technology, UK',
                'Over 40 years of industrial and educational leadership across Erode district',
                'Established J.K.K. Munirajah College of Technology in 2008 on a 23.58-acre campus',
            ],
            'body': founder_bio.strip(),
            'institutions': trust_inst,
        },
        'chairman': {
            'title_en': 'Chairman Desk',
            'title_ta': 'தலைவர் உரை',
            'person': 'Mrs. Vasanthakumari Munirajah',
            'role_en': 'Chairman & Managing Trustee',
            'role_ta': 'தலைவர் மற்றும் நிர்வாக அறங்காவலர்',
            'initials': 'VM',
            'banner_img': 'img/leader-chairman.webp',
            'highlights': [
                'Managing Trustee & Chairman, Annai J.K.K. Sampoorani Ammal Charitable Trust',
                'Guiding JKKMCT through 10-Year Autonomous status (2024–2034) & NAAC ‘A’ Grade',
            ],
            'body': chairman_msg.strip(),
            'institutions': trust_inst,
        },
        'secretary': {
            'title_en': 'Secretary Desk',
            'title_ta': 'செயலாளர் உரை',
            'person': 'Mrs. M. Kasthuripriya',
            'role_en': 'Secretary (M.B.A.)',
            'role_ta': 'செயலாளர் (M.B.A.)',
            'initials': 'MK',
            'banner_img': 'img/leader-secretary.webp',
            'highlights': [
                'Secretary, Governing Council of J.K.K. Munirajah College of Technology',
                'Driving modern infrastructure, industry partnerships, and student placement initiatives',
            ],
            'body': d['about_pages'].get('secretary_desk', {}).get('text', ''),
            'institutions': '',
        },
        'director_research': {
            'title_en': 'Director Research Desk',
            'title_ta': 'ஆராய்ச்சி இயக்குநர் உரை',
            'person': 'Dr. S. Krupakaramurali',
            'role_en': 'Director Research (B.Tech., M.S., Ph.D.)',
            'role_ta': 'ஆராய்ச்சி இயக்குநர் (B.Tech., M.S., Ph.D.)',
            'initials': 'SK',
            'banner_img': 'img/leader-principal.webp',
            'highlights': [
                'Director – Research, J.K.K. Munirajah College of Technology (Autonomous)',
                'Spearheading funded R&D projects, patent filings, and industry-academia collaborations',
                'Mentoring faculty and students in high-impact publications and AICTE IDEA Lab innovations',
            ],
            'body': (
                "At J.K.K. Munirajah College of Technology (Autonomous), research and innovation form the cornerstone of transformative engineering education. "
                "Our Research & Development Cell, established in 2009, nurtures a vibrant ecosystem where faculty members and students collaborate to solve real-world industrial and societal challenges.\n\n"
                "Through funded research grants, intellectual property and patent filings, interdisciplinary centres of excellence, and our AICTE – IDEA Lab, we empower young engineers to move beyond textbook learning into original discovery, prototyping, and product development.\n\n"
                "We remain committed to fostering ethical research practices, global academic partnerships, and translational innovations that contribute meaningfully to industry and society."
            ),
            'institutions': '',
        },
        'principal': {
            'title_en': 'Principal Desk',
            'title_ta': 'முதல்வர் உரை',
            'person': 'Dr. K. Sridharan',
            'role_en': 'Principal (M.E., Ph.D., M.I.S.T.E)',
            'role_ta': 'முதல்வர்',
            'initials': 'KS',
            'banner_img': 'img/leader-principal.webp',
            'highlights': [
                'Principal, J.K.K. Munirajah College of Technology (Autonomous)',
                'Championing academic excellence, R&D Cell, and holistic student development',
            ],
            'body': d['about_pages'].get('principal_desk', {}).get('text', '').replace('Dr.J.K.K.Munirajahh', 'Dr. J.K.K. Munirajah'),
            'institutions': '',
        },
    }
    info = desks.get(desk_key)
    if not info:
        raise Http404
    return render(request, 'core/desk.html', {'desk': info, 'desk_key': desk_key})


def ranking_accreditation(request):
    d = load_site_data()
    return render(request, 'core/ranking_accreditation.html', {
        'rankings': d['rankings'],
    })


def committees(request):
    d = load_site_data()
    return render(request, 'core/committees.html', {
        'governing_council': d['governing_council'],
        'committees': d['committees'],
    })


_UG_DEPT_ORDER = [
    ('cse-cyber-security', '01', '🔥 Specialized', 'B.E CSE (Cyber Security) • 60 Seats'),
    ('artificial-intelligence-data-science', '02', '🔥 Trending', 'B.Tech AI & DS • 60 Seats'),
    ('computer-science-and-engineering', '03', '🔥 High Demand', 'B.E CSE • 60 Seats'),
    ('information-technology', '04', 'High Demand', 'B.Tech IT • 60 Seats'),
    ('electronics-communication-engineering', '05', 'Semiconductor & VLSI', 'B.E ECE • 60 Seats'),
    ('electrical-and-electronics-engineering', '06', 'EV & Renewable Energy', 'B.E EEE • 60 Seats'),
    ('mechanical-engineering', '07', 'Robotics & Automation', 'B.E Mechanical • 30 Seats'),
    ('automobile-engineering', '08', 'Electric Vehicles', 'B.E Automobile • 30 Seats'),
    ('civil-engineering', '09', 'Infrastructure', 'B.E Civil • 30 Seats'),
    ('science-and-humanities', '10', 'First-Year Foundation', 'UG Foundation • I Year'),
]
_UG_RANK_MAP = {slug: (idx, rank, cat, tag) for idx, (slug, rank, cat, tag) in enumerate(_UG_DEPT_ORDER)}
_UG_DEPT_TAGS = {slug: [tag] for slug, _, _, tag in _UG_DEPT_ORDER}

_PG_DEPT_TAGS = {
    'management-studies': ['MBA • 60 Seats'],
    'computer-application': ['MCA • 30 Seats'],
    'computer-science-and-engineering': ['M.E CSE • 18 Seats'],
    'electronics-communication-engineering': ['M.E Applied Electronics • 9 Seats'],
    'mechanical-engineering': ['M.E Manufacturing • 18 Seats'],
    'electrical-and-electronics-engineering': ['M.E Power Electronics & Drives • 9 Seats'],
}


def departments_list(request, level=None):
    d = load_site_data()
    active_level = (level or request.GET.get('level') or 'ALL').upper()
    if active_level not in ('UG', 'PG'):
        active_level = 'ALL'

    all_depts = []
    ug_depts = []
    pg_depts = []
    for dept in d['departments']:
        slug = dept.get('slug', '')
        is_ug = slug in _UG_DEPT_TAGS
        is_pg = slug in _PG_DEPT_TAGS
        item = dict(dept)
        item['is_ug'] = is_ug
        item['is_pg'] = is_pg
        item['ug_tags'] = _UG_DEPT_TAGS.get(slug, [])
        item['pg_tags'] = _PG_DEPT_TAGS.get(slug, [])
        if slug in _UG_RANK_MAP:
            _, rank_num, ug_cat, _ = _UG_RANK_MAP[slug]
            item['ug_rank'] = rank_num
            item['ug_category'] = ug_cat
        item['display_tags'] = (
            item['ug_tags'] if active_level == 'UG'
            else item['pg_tags'] if active_level == 'PG'
            else (item['ug_tags'] + item['pg_tags'])
        )
        all_depts.append(item)
        if is_ug:
            ug_depts.append(item)
        if is_pg:
            pg_depts.append(item)

    all_depts.sort(key=lambda x: _UG_RANK_MAP.get(x.get('slug', ''), (999,))[0])
    ug_depts.sort(key=lambda x: _UG_RANK_MAP.get(x.get('slug', ''), (999,))[0])
    filtered = ug_depts if active_level == 'UG' else pg_depts if active_level == 'PG' else all_depts
    return render(request, 'core/departments_list.html', {
        'departments': filtered,
        'active_level': active_level,
        'ug_count': len(ug_depts),
        'pg_count': len(pg_depts),
        'all_count': len(all_depts),
    })


_DEPT_ROADMAPS = {
    'artificial-intelligence-data-science': {
        'title': 'B.Tech Artificial Intelligence & Data Science',
        'short': 'AI & DS',
        'overview': 'Focuses on building intelligent systems using Artificial Intelligence (AI) and extracting valuable insights from data through Data Science.',
        'why_choose': [
            'One of the fastest growing and high-demand fields',
            'Wide career opportunities in IT, research and industry',
            'High salary packages and global job scope',
            'Used across healthcare, finance, education & automotive',
            'Strong foundation for GenAI, Robotics & Automation',
        ],
        'domains': ['Artificial Intelligence', 'Machine Learning', 'Data Science', 'Deep Learning', 'Generative AI', 'Computer Vision & NLP'],
        'private_roles': [
            ('AI Engineer', 'Builds intelligent and automation systems.'),
            ('Machine Learning Engineer', 'Builds and deploys ML models.'),
            ('Data Scientist', 'Analyzes data & builds prediction models.'),
            ('Data Analyst', 'Analyzes data & provides business insights.'),
            ('Data Engineer', 'Builds & manages large-scale data systems.'),
            ('Deep Learning Engineer', 'Works on neural networks & AI models.'),
            ('NLP Engineer', 'Develops AI for text, speech & language.'),
            ('Computer Vision Engineer', 'Develops image & video analysis systems.'),
            ('Generative AI Engineer', 'Creates GenAI apps (text, image, code).'),
            ('MLOps Engineer', 'Deploys & maintains ML models at scale.'),
        ],
        'govt_jobs': [
            ('ISRO', 'Scientist / Engineer (AI, Data Analytics, ML)'),
            ('DRDO', 'Scientist / Technical roles (AI & Intelligent Systems)'),
            ('NIC', 'Scientist-B / Technical roles (Data & AI Apps)'),
            ('C-DAC', 'AI Research & Development (HPC, Data Science, AI)'),
            ('MeitY', 'AI Projects & Digital Innovation (IndiaAI Mission)'),
            ('PSU Banks', 'Data Analytics & AI roles (Risk, Fraud Detection)'),
            ('GATE / UPSC / SSC', 'Technical & administrative IT / Data / AI posts'),
        ],
        'growth_path': [
            ('1. Junior AI/DS Engineer', '0–2 Yrs'),
            ('2. AI/DS Engineer', '2–5 Yrs'),
            ('3. Senior AI/DS Engineer', '5–8 Yrs'),
            ('4. Technical Lead', '8–12 Yrs'),
            ('5. AI/DS Manager', '12–15 Yrs'),
            ('Chief AI Officer (CAIO) / Head of Data Science', '15+ Yrs'),
        ],
        'emerging': ['GenAI Researcher', 'LLM Engineer', 'Robotics & Automation', 'AI Research Scientist', 'Medical AI Specialist', 'Financial Data Scientist', 'Autonomous Vehicle AI', 'AI Ethics Specialist'],
        'skills': ['Python, Mathematics & Statistics', 'SQL & Database Management', 'Data Analysis & Visualisation', 'Machine Learning & Deep Learning', 'NLP & Computer Vision', 'Generative AI / LLMs', 'Cloud & MLOps Deployment'],
        'certs': ['AWS Certified Machine Learning – Associate', 'Microsoft Azure AI Engineer Associate', 'Google Cloud Professional ML Engineer', 'IBM AI Engineering Certificate', 'NVIDIA DLI & TensorFlow Developer'],
        'years': [
            ('1st Year', 'Python, C, Mathematics, Statistics & Computer Fundamentals'),
            ('2nd Year', 'DSA, SQL, Data Analysis, Machine Learning Basics & Mini Projects'),
            ('3rd Year', 'Deep Learning, NLP, Computer Vision, GenAI, Cloud & Internship'),
            ('4th Year', 'Advanced AI Projects, Model Deployment, Placements & GATE'),
        ],
        'higher_studies': ['M.E. / M.Tech in Artificial Intelligence', 'M.Tech in Data Science', 'M.Tech in Computer Science', 'M.Sc. in Data Science / AI', 'MBA in Business Analytics', 'Ph.D. in AI / Data Science'],
        'resources': [('IndiaAI', 'indiaai.gov.in', 'https://indiaai.gov.in'), ('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('DRDO', 'drdo.gov.in', 'https://www.drdo.gov.in'), ('NIC', 'nic.gov.in', 'https://www.nic.gov.in'), ('C-DAC', 'cdac.in', 'https://www.cdac.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('NCS', 'ncs.gov.in', 'https://www.ncs.gov.in')],
    },
    'information-technology': {
        'title': 'B.Tech Information Technology',
        'short': 'IT',
        'overview': 'Focuses on the application of computing and networking technologies to build, manage, and secure IT systems, software, and digital services.',
        'why_choose': [
            'High demand for IT professionals across all industries',
            'Wide range of roles in development, cloud, data & security',
            'Strong salary packages and steady career growth',
            'Opportunities in both private tech & government sectors',
            'Foundation for Cloud, AI, Data, IoT & Cyber Security',
        ],
        'domains': ['Software Development', 'Web & Mobile Apps', 'Cloud Computing', 'Networking & Systems', 'Data Management', 'IT Security & Infra'],
        'private_roles': [
            ('Software Developer', 'Designs and develops software applications.'),
            ('Web Developer', 'Builds and maintains websites & web apps.'),
            ('Mobile App Developer', 'Creates Android and iOS applications.'),
            ('System Administrator', 'Manages and maintains IT systems & servers.'),
            ('Network Engineer', 'Sets up and manages computer networks.'),
            ('Cloud Engineer', 'Deploys and manages cloud applications.'),
            ('IT Support Engineer', 'Provides technical support & troubleshooting.'),
            ('Database Administrator', 'Manages & secures organizational databases.'),
            ('DevOps Engineer', 'Automates & streamlines software deployment.'),
            ('IT Consultant', 'Provides technology solutions & digital transformation.'),
        ],
        'govt_jobs': [
            ('NIC', 'Scientist-B, Technical & IT roles (e-Governance)'),
            ('C-DAC', 'R&D, Software Development & HPC'),
            ('ISRO', 'Scientist / Engineer (IT & Software roles)'),
            ('DRDO', 'Scientist / Technical roles (Software & IT Systems)'),
            ('MeitY', 'IT Projects, Digital India & e-Governance'),
            ('SSC CGL', 'Central Government IT / Computer posts'),
            ('State PSC (TNPSC)', 'IT Officer, Programmer & Technical Assistant'),
        ],
        'growth_path': [
            ('1. IT Associate', '0–2 Yrs'),
            ('2. Software / IT Engineer', '2–4 Yrs'),
            ('3. Senior IT Engineer', '4–6 Yrs'),
            ('4. IT Team Lead', '6–9 Yrs'),
            ('5. IT Manager', '9–12 Yrs'),
            ('Head of IT / IT Director / CTO', '12+ Yrs'),
        ],
        'emerging': ['Cloud Specialist', 'Cyber Security Analyst', 'Data Engineer', 'DevOps Engineer', 'IoT Developer', 'AI/ML Developer', 'IT Service Manager (ITSM)'],
        'skills': ['C, C++, Java, Python', 'Data Structures & Algorithms', 'Database Management (SQL)', 'Operating Systems (Linux/Windows)', 'Web Tech (HTML, CSS, JS) & Networks', 'Cloud (AWS/Azure/GCP) & Security', 'Server Admin & Git/GitHub'],
        'certs': ['AWS Cloud Practitioner / Solutions Architect', 'Microsoft Certified: Azure Fundamentals', 'Cisco CCNA (Networking)', 'Linux (LPIC / RHCSA)', 'ITIL® Foundation & CompTIA A+/Network+'],
        'years': [
            ('1st Year', 'Programming Basics, IT Fundamentals, Math & Mini Projects'),
            ('2nd Year', 'Web & App Development, Databases, OS & Networking'),
            ('3rd Year', 'Cloud, IT Security, DevOps, AI/Data Electives & Internship'),
            ('4th Year', 'Major Project, Certifications, Placements & GATE / Govt Prep'),
        ],
        'higher_studies': ['M.E. / M.Tech in Information Technology', 'M.Tech in Computer Science', 'M.Tech in Cloud Computing', 'M.Sc. in Information Technology', 'MBA in IT / Systems / Analytics', 'Ph.D. in Information Technology'],
        'resources': [('NIC', 'nic.gov.in', 'https://www.nic.gov.in'), ('C-DAC', 'cdac.in', 'https://www.cdac.in'), ('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('DRDO', 'drdo.gov.in', 'https://www.drdo.gov.in'), ('MeitY', 'meity.gov.in', 'https://www.meity.gov.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('NCS', 'ncs.gov.in', 'https://www.ncs.gov.in')],
    },
    'electronics-communication-engineering': {
        'title': 'B.E. Electronics & Communication Engineering',
        'short': 'ECE',
        'overview': 'Focuses on the design, development, and application of electronic circuits, communication systems, signal processing, VLSI, and embedded technologies.',
        'why_choose': [
            'Core branch with wide and diverse career opportunities',
            'High demand in Telecom, VLSI, Embedded, IoT & Defence',
            'Strong opportunities in both private & government sectors',
            'Future scope in 5G/6G, IoT, AIoT, and Robotics',
            'Solid foundation for higher studies (M.Tech / Ph.D.)',
        ],
        'domains': ['Electronics Circuits', 'Communication Systems', 'VLSI & EDA', 'Embedded Systems', 'Signal Processing', '5G/6G, IoT & RF'],
        'private_roles': [
            ('Embedded Systems Engineer', 'Develops software & firmware for devices.'),
            ('Electronics Design Engineer', 'Designs and tests electronic circuits.'),
            ('VLSI Design Engineer', 'Designs and verifies integrated circuits (ICs).'),
            ('IoT Engineer', 'Builds smart, connected devices & solutions.'),
            ('Telecommunication Engineer', 'Works on 4G/5G/6G communication networks.'),
            ('Satellite Comm Engineer', 'Works on satellite & space communications.'),
            ('RF Engineer', 'Designs and tests radio frequency systems.'),
            ('Hardware Design Engineer', 'Designs & develops embedded hardware.'),
            ('Signal Processing Engineer', 'Develops audio, image & signal systems.'),
            ('Systems Engineer', 'Integrates hardware & software solutions.'),
        ],
        'govt_jobs': [
            ('ISRO', 'Scientist / Engineer (Satellite & Comm Systems)'),
            ('DRDO', 'Scientist / Technical roles (Comm, Electronics, Radar)'),
            ('BEL', 'Engineer / Trainee Engineer (Electronics & Comm)'),
            ('BSNL / MTNL', 'Telecom Engineer / JTO (Networking & Comm)'),
            ('NIC', 'Scientist-B / Technical roles (IT & Comm Systems)'),
            ('C-DAC', 'R&D in Embedded, VLSI & Signal Processing'),
            ('Defence Services', 'Technical Officer (IES / SSC Tech)'),
        ],
        'growth_path': [
            ('1. Graduate Engineer', '0–2 Yrs'),
            ('2. Design / Test Engineer', '2–4 Yrs'),
            ('3. Senior Engineer', '4–6 Yrs'),
            ('4. Technical Lead', '6–9 Yrs'),
            ('5. Engineering Manager', '9–12 Yrs'),
            ('CTO / Head of Engineering', '12+ Yrs'),
        ],
        'emerging': ['VLSI Engineer', '5G/6G Engineer', 'IoT Solutions Architect', 'Antenna Design Engineer', 'Radar Systems Engineer', 'Satellite Systems Engineer', 'Aerospace Electronics', 'Robotics Engineer'],
        'skills': ['Electronic Devices & Digital Electronics', 'Microprocessors & Microcontrollers', 'Communication Systems & Signals', 'Embedded Systems (C / C++)', 'VLSI Basics & EDA Tools', 'RF, Microwave, IoT & Sensors', 'MATLAB/Simulink & PCB Design (KiCad)'],
        'certs': ['Cisco CCNA (Networking)', '5G / Telecom Certifications (ETSI / 3GPP)', 'Cadence VLSI Design Certification', 'Synopsys VLSI Training', 'MATLAB & ARM Embedded Developer'],
        'years': [
            ('1st Year', 'Basic Electronics, C Programming, Math & Circuit Analysis'),
            ('2nd Year', 'Digital Electronics, Comm Systems, Microcontrollers & Projects'),
            ('3rd Year', 'VLSI Basics, Embedded Systems, IoT, Signal Processing & Internship'),
            ('4th Year', 'Major Project, Industry Certification, Placements & GATE'),
        ],
        'higher_studies': ['M.E. / M.Tech in ECE', 'M.Tech in VLSI Design', 'M.Tech in Communication Systems', 'M.Tech in Embedded Systems', 'M.Sc. in Electronics', 'MBA (Tech Mgmt) / Ph.D. in ECE'],
        'resources': [('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('DRDO', 'drdo.gov.in', 'https://www.drdo.gov.in'), ('BEL', 'bel-india.in', 'https://bel-india.in'), ('BSNL', 'bsnl.co.in', 'https://www.bsnl.co.in'), ('NIC', 'nic.gov.in', 'https://www.nic.gov.in'), ('C-DAC', 'cdac.in', 'https://www.cdac.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in')],
    },
    'electrical-and-electronics-engineering': {
        'title': 'B.E. Electrical and Electronics Engineering',
        'short': 'EEE',
        'overview': 'Focuses on the generation, transmission, distribution, and utilization of electrical power along with the design, control, and application of electronic systems.',
        'why_choose': [
            'Core evergreen branch with wide career opportunities',
            'High demand in Power, Energy, Automation & Core industries',
            'Strong opportunities in Govt (PSUs, Railways, Defence)',
            'Rapid growth in Renewable Energy, EV & Smart Grids',
            'Attractive salary packages & long-term career growth',
        ],
        'domains': ['Power Systems', 'Electrical Machines', 'Power Electronics', 'Control Systems', 'Embedded Systems', 'Renewable Energy & EV'],
        'private_roles': [
            ('Electrical Engineer', 'Designs, operates & maintains electrical systems.'),
            ('Electronics Engineer', 'Designs & develops electronic circuits & systems.'),
            ('Power Systems Engineer', 'Works on power generation & distribution.'),
            ('Power Electronics Engineer', 'Designs converters, inverters & motor drives.'),
            ('Control & Automation Engg.', 'Develops PLC & SCADA automation systems.'),
            ('Electric Vehicle (EV) Engg.', 'Works on EV powertrain, battery & charging.'),
            ('Renewable Energy Engineer', 'Designs solar, wind & hybrid energy systems.'),
            ('Embedded Systems Engineer', 'Develops embedded industrial controllers.'),
            ('Maintenance Engineer', 'Ensures reliable operation of plant equipment.'),
            ('Instrumentation Engineer', 'Works on measurement & process control.'),
        ],
        'govt_jobs': [
            ('BHEL', 'Engineer Trainee (Electrical / Electronics / EEE)'),
            ('NTPC', 'Engineering Executive (EE)'),
            ('Power Grid Corp.', 'Engineer Trainee (Electrical)'),
            ('Indian Railways (RRB)', 'Junior / Section Engineer (Electrical & Electronics)'),
            ('ISRO', 'Scientist / Engineer (EEE / Electrical)'),
            ('DRDO', 'Scientist / Technical roles (Control & Power)'),
            ('CPRI & State EB (TANGEDCO)', 'Research Engineer / Assistant & Junior Engineer'),
        ],
        'growth_path': [
            ('1. Graduate Engineer', '0–2 Yrs'),
            ('2. Electrical / Design Engineer', '2–4 Yrs'),
            ('3. Senior Engineer', '4–6 Yrs'),
            ('4. Technical Lead', '6–8 Yrs'),
            ('5. Engineering Manager', '8–12 Yrs'),
            ('Head of Engineering / Plant Head / CTO', '12+ Yrs'),
        ],
        'emerging': ['EV Systems Engineer', 'Renewable Energy Specialist', 'Smart Grid Engineer', 'Battery Systems Engineer', 'Industrial Automation', 'Power Electronics Design', 'Protection & Switchgear', 'AI for Energy Systems'],
        'skills': ['Electrical Circuits & Machines', 'Power Systems & Power Electronics', 'Control Systems & Analog/Digital', 'Microcontrollers & Embedded Systems', 'PLC / SCADA / Industrial Automation', 'MATLAB / Simulink & Renewable Energy', 'Electrical Design (AutoCAD / ETAP)'],
        'certs': ['ABB Industrial Automation Certification', 'Siemens PLC / SCADA Certification', 'Schneider Electric Power Mgmt', 'NPTEL (IITs) Electrical Courses', 'MATLAB / Simulink & ETAP Certification'],
        'years': [
            ('1st Year', 'Basic Electrical & Electronics, C, Math & Circuit Analysis'),
            ('2nd Year', 'Electrical Machines, Digital Electronics, Control Systems & Projects'),
            ('3rd Year', 'Power Systems, Power Electronics, PLC/SCADA & Internship'),
            ('4th Year', 'Major Project (EV / Renewable / Smart Grid), Placements & GATE'),
        ],
        'higher_studies': ['M.E. / M.Tech in Power Systems', 'M.Tech in Power Electronics', 'M.Tech in Control & Automation', 'M.Tech in Renewable Energy', 'M.Tech in Electric Vehicles (EV)', 'MBA (Operations/Energy) / Ph.D.'],
        'resources': [('BHEL', 'careers.bhel.in', 'https://careers.bhel.in'), ('NTPC', 'careers.ntpc.co.in', 'https://careers.ntpc.co.in'), ('Power Grid', 'powergrid.in', 'https://www.powergrid.in'), ('Indian Railways', 'indianrailways.gov.in', 'https://indianrailways.gov.in'), ('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('CPRI', 'cpri.res.in', 'https://cpri.res.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in')],
    },
    'mechanical-engineering': {
        'title': 'B.E. Mechanical Engineering',
        'short': 'ME',
        'overview': 'Focuses on the design, analysis, manufacturing, and maintenance of mechanical systems such as machines, engines, thermal systems, industrial equipment, and automation.',
        'why_choose': [
            'Core & versatile engineering branch with wide job opportunities',
            'Demand across Manufacturing, Automotive, Aerospace, Energy & Defence',
            'Opportunities in design, production, quality, maintenance & R&D',
            'Strong scope in EV, Robotics & Additive Manufacturing',
            'Good salary packages and long-term career growth',
        ],
        'domains': ['Design & Analysis', 'Manufacturing & Production', 'Thermal Engineering', 'Automobile & Aerospace', 'Robotics & Automation', 'Energy & Sustainability'],
        'private_roles': [
            ('Design Engineer', 'Designs & analyses mechanical components (CAD/CAE).'),
            ('CAD / CAE Engineer', 'Creates 3D models & simulates performance (ANSYS/SolidWorks).'),
            ('Production Engineer', 'Plans & monitors manufacturing to boost productivity.'),
            ('Quality Engineer', 'Ensures product quality & Six Sigma standards.'),
            ('Maintenance Engineer', 'Ensures smooth operation of plant equipment.'),
            ('Thermal Engineer', 'Works on heat transfer, power & energy systems.'),
            ('Automobile Engineer', 'Works on vehicle design, testing & performance.'),
            ('Robotics & Automation Engg.', 'Develops industrial automation systems.'),
            ('HVAC Engineer', 'Designs heating, ventilation & AC systems.'),
            ('R&D / Product Engineer', 'Drives product development, prototyping & testing.'),
        ],
        'govt_jobs': [
            ('ISRO', 'Scientist / Engineer (Mechanical / Thermal / Design)'),
            ('DRDO', 'Scientist / Technical roles (Mechanical / Manufacturing)'),
            ('BHEL', 'Engineer Trainee / Engineer (Mechanical)'),
            ('ONGC', 'Graduate Engineer Trainee (GET Mechanical)'),
            ('SAIL', 'Management Trainee / Engineer (Mechanical)'),
            ('Indian Railways (RRB)', 'Junior / Section Engineer (Mechanical)'),
            ('GATE / PSU Recruitment', 'PSUs (IOCL, BPCL, HPCL, NTPC, GAIL) in Mechanical'),
        ],
        'growth_path': [
            ('1. Graduate Engineer', '0–2 Yrs'),
            ('2. Design / Production / Maint. Engg.', '2–4 Yrs'),
            ('3. Senior Engineer', '4–6 Yrs'),
            ('4. Lead Engineer', '6–9 Yrs'),
            ('5. Engineering Manager', '9–12 Yrs'),
            ('Plant Head / Operations Head / CTO', '12+ Yrs'),
        ],
        'emerging': ['EV Engineer', 'Aerospace Engineer', 'Robotics Engineer', 'Additive Manufacturing (3D Printing)', 'Sustainability & Energy', 'CFD & Simulation Engineer', 'Industrial Automation'],
        'skills': ['Engineering Mechanics & Strength of Materials', 'Thermodynamics, Heat Transfer & Fluid Mechanics', 'Machine Design & Manufacturing Processes', 'CAD (AutoCAD, SolidWorks, Creo)', 'CAE (ANSYS, Abaqus) & CNC / CAM', 'Metrology, Quality Control & PLC / SCADA', 'Project & Team Management'],
        'certs': ['SolidWorks (CSWA / CSWP)', 'ANSYS Mechanical / CFD Certification', 'Autodesk AutoCAD & Siemens NX (CAD/CAM)', 'Six Sigma (Green Belt / Black Belt)', 'Project Management Professional (PMP®)'],
        'years': [
            ('1st Year', 'Engineering Basics, Mathematics, Workshop & Engineering Drawing'),
            ('2nd Year', 'Thermodynamics, Fluid Mechanics, Manufacturing, CAD (AutoCAD) & Projects'),
            ('3rd Year', 'Machine Design, Heat Transfer, CAE (ANSYS), Automation & Internship'),
            ('4th Year', 'Major Project (Design / EV / Automation), Placements & GATE'),
        ],
        'higher_studies': ['M.E. / M.Tech in Mechanical Engineering', 'M.Tech in Design Engineering', 'M.Tech in Manufacturing Engineering', 'M.Tech in Thermal / Industrial Engineering', 'M.S. in Automotive / Aerospace', 'MBA (Operations / Supply Chain) / Ph.D.'],
        'resources': [('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('DRDO', 'drdo.gov.in', 'https://www.drdo.gov.in'), ('BHEL', 'bhel.in', 'https://www.bhel.in'), ('ONGC', 'ongcindia.com', 'https://ongcindia.com'), ('Indian Railways', 'indianrailways.gov.in', 'https://indianrailways.gov.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('NCS', 'ncs.gov.in', 'https://www.ncs.gov.in')],
    },
    'automobile-engineering': {
        'title': 'B.E. Automobile Engineering',
        'short': 'AUTO',
        'overview': 'Focuses on the design, development, manufacturing, testing, and maintenance of automobiles, including conventional (ICE), electric (EV), hybrid, and autonomous vehicles.',
        'why_choose': [
            'High demand in India’s growing automotive & EV industry',
            'Career roles in design, manufacturing, R&D, testing & service',
            'Supports India’s EV Mission, Make in India & Aatmanirbhar Bharat',
            'Work on Electric Vehicles, ADAS & Autonomous vehicles',
            'Strong salary packages and global automotive career scope',
        ],
        'domains': ['Vehicle Design', 'Manufacturing & Production', 'Powertrain (ICE/EV/Hybrid)', 'Electric Vehicles (EV)', 'Vehicle Electronics (ECU)', 'ADAS, Testing & Sustainability'],
        'private_roles': [
            ('Design Engineer', 'Designs vehicle components & systems (CAD/CAE).'),
            ('Manufacturing Engineer', 'Plans, improves & monitors vehicle production.'),
            ('Powertrain Engineer', 'Works on engine, transmission & EV powertrain.'),
            ('Testing & Validation Engg.', 'Tests vehicles & components for safety & performance.'),
            ('EV Engineer', 'Designs & develops electric and hybrid vehicles.'),
            ('Automotive Electronics Engg.', 'Works on ECU, sensors & vehicle control systems.'),
            ('ADAS / Autonomous Engg.', 'Develops driver assistance & self-driving tech.'),
            ('Service & Maintenance Engg.', 'Handles diagnostics, service & after-sales support.'),
            ('Quality Engineer', 'Ensures quality using APQP, FMEA standards.'),
            ('R&D Engineer', 'Innovates in EV, hydrogen & lightweighting.'),
        ],
        'govt_jobs': [
            ('ISRO', 'Scientist / Engineer (Vehicle Systems, Robotics, Mobility)'),
            ('DRDO', 'Scientist / Technical roles (Automotive, Mobility, Defence)'),
            ('BHEL', 'Engineer Trainee / Engineer (Automotive & Manufacturing)'),
            ('Indian Railways (RRB)', 'Junior / Section Engineer (Mechanical / Automotive)'),
            ('UPSC (ESE)', 'Indian Engineering Services (Automobile / Mechanical)'),
            ('State Transport Depts.', 'Vehicle Inspector (RTO) & Motor Vehicle Officer (MVI)'),
            ('GATE / PSU Recruitment', 'BPCL, HPCL, IOCL, ONGC (Fleet & Mobility roles)'),
        ],
        'growth_path': [
            ('1. Graduate Engineer', '0–2 Yrs'),
            ('2. Engineer', '2–4 Yrs'),
            ('3. Senior Engineer', '4–6 Yrs'),
            ('4. Lead Engineer', '6–9 Yrs'),
            ('5. Engineering Manager', '9–12 Yrs'),
            ('Head of R&D / Plant Head / Automotive Program Manager', '12+ Yrs'),
        ],
        'emerging': ['EV Specialist', 'Battery Systems Engineer', 'ADAS Engineer', 'Autonomous Vehicle Engineer', 'Vehicle Dynamics Engineer', 'Lightweight Materials', 'Hydrogen Mobility', 'Sustainable Mobility'],
        'skills': ['Engineering Mechanics & Thermodynamics', 'IC Engines, Alternative Fuels & EV/Hybrid Tech', 'Automotive Systems (Chassis, Transmission, Brakes)', 'Vehicle Dynamics & CAD/CAE (CATIA, SolidWorks, ANSYS)', 'Automotive Electronics (ECU, Sensors)', 'Manufacturing, Testing & Diagnostics', 'BS-VI, AIS, Safety & Emission Standards'],
        'certs': ['Ansys Mechanical / CFD Certification', 'CATIA (Automotive Design) & SolidWorks (CSWA/CSWP)', 'AVL – Powertrain / Vehicle Simulation', 'Bosch Automotive Electronics Certification', 'MATLAB & AUTOSAR Fundamentals'],
        'years': [
            ('1st Year', 'Engineering Basics, Math, Workshop & Engineering Drawing'),
            ('2nd Year', 'IC Engines, Vehicle Systems, CAD (SolidWorks/CATIA) & Projects'),
            ('3rd Year', 'EV Technology, Vehicle Electronics, Testing & Industry Internship'),
            ('4th Year', 'Major Project (EV / ADAS / Vehicle Design), Placements & GATE'),
        ],
        'higher_studies': ['M.E. / M.Tech in Automobile Engineering', 'M.Tech in Electric Vehicles (EV)', 'M.Tech in Automotive Design / Manufacturing', 'M.Tech in Mechatronics', 'M.S. in Automotive Systems', 'MBA (Operations / Automotive) / Ph.D.'],
        'resources': [('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('DRDO', 'drdo.gov.in', 'https://www.drdo.gov.in'), ('BHEL', 'bhel.in', 'https://www.bhel.in'), ('Indian Railways', 'indianrailways.gov.in', 'https://indianrailways.gov.in'), ('AICTE', 'aicte-india.org', 'https://www.aicte-india.org'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('MHI (EV)', 'dhi.gov.in', 'https://heavyindustries.gov.in')],
    },
    'civil-engineering': {
        'title': 'B.E. Civil Engineering',
        'short': 'CIVIL',
        'overview': 'Focuses on the planning, design, construction, operation, and maintenance of infrastructure such as buildings, roads, bridges, dams, water supply, and sustainable urban systems.',
        'why_choose': [
            'Essential branch for infrastructure and nation building',
            'Wide career opportunities in construction, design, consulting & PSUs',
            'High demand due to Smart Cities, metro, highways & urban growth',
            'Opportunities in both private and government sectors',
            'Strong scope in sustainable & green construction',
        ],
        'domains': ['Structural Engineering', 'Geotechnical Engineering', 'Transportation Engineering', 'Water Resources', 'Environmental Engineering', 'Construction Mgmt & BIM'],
        'private_roles': [
            ('Site Engineer', 'Supervises construction & ensures quality & safety.'),
            ('Project Engineer', 'Plans, coordinates & executes construction projects.'),
            ('Structural Engineer', 'Designs safe & economical buildings & structures.'),
            ('Design Engineer', 'Uses AutoCAD, STAAD.Pro & ETABS for structural design.'),
            ('Highway Engineer', 'Plans & designs roads, highways & transport systems.'),
            ('Construction Manager', 'Manages time, cost, quality & site resources.'),
            ('Water Resources Engineer', 'Works on dams, canals, water supply & irrigation.'),
            ('Quantity Surveyor / Billing', 'Estimates project cost, prepares bills & contracts.'),
            ('Environmental Engineer', 'Designs wastewater, solid waste & pollution systems.'),
            ('Consultant Engineer', 'Provides planning & technical advisory services.'),
        ],
        'govt_jobs': [
            ('CPWD', 'Assistant Engineer (Civil), JE, AEE, EE'),
            ('PWD (State / Central)', 'Assistant Engineer, JE, Executive Engineer (Civil)'),
            ('NHAI', 'Assistant Manager (Tech – Civil), Project & Site Engineer'),
            ('Indian Railways (RRB)', 'Junior / Section / Executive Engineer (Civil)'),
            ('MES', 'Assistant Engineer, JE, Executive Engineer'),
            ('DRDO & ISRO', 'Scientist / Engineer (Civil & Infrastructure)'),
            ('GATE / ESE / State PSC', 'PSUs, Central & State Govt Engineering posts'),
        ],
        'growth_path': [
            ('1. Junior Engineer', '0–2 Yrs'),
            ('2. Site / Project Engineer', '2–4 Yrs'),
            ('3. Senior Engineer', '4–6 Yrs'),
            ('4. Assistant Manager / AEE', '6–12 Yrs'),
            ('5. Project Manager / EE', '9–12 Yrs'),
            ('General Manager / Chief Engineer / Head of Projects', '12+ Yrs'),
        ],
        'emerging': ['Sustainable Construction', 'Smart City Planner', 'BIM Engineer', 'Green Building Consultant', 'Disaster Management', 'Infrastructure Consultant', 'Structural Health Monitoring', 'Geospatial / Remote Sensing'],
        'skills': ['Engineering Mechanics, SOM & Structural Analysis', 'RCC & Steel Structure Design', 'Geotechnical, Surveying & Transportation Engg.', 'Water Resources & Environmental Engineering', 'Estimation, Costing & Billing', 'AutoCAD, STAAD.Pro, ETABS, Revit & BIM', 'Project Planning (MS Project / Primavera)'],
        'certs': ['Autodesk Certified Professional in AutoCAD', 'Bentley STAAD.Pro / OpenRoads Certification', 'Trimble Civil (Surveying / Geospatial)', 'RICS – Quantity Surveying & Construction Mgmt', 'PMI (PMP®) & IGBC Green Building Certification'],
        'years': [
            ('1st Year', 'Engineering Basics, Math, Engineering Drawing & Surveying'),
            ('2nd Year', 'Structural Mechanics, Geotechnical, Hydraulics, Materials & CAD'),
            ('3rd Year', 'RCC & Steel Design, Transportation, STAAD/ETABS & Internship'),
            ('4th Year', 'Major Project, BIM, Estimation & Costing, Placements & GATE / ESE'),
        ],
        'higher_studies': ['M.E. / M.Tech in Structural Engineering', 'M.Tech in Geotechnical / Transportation', 'M.Tech in Water Resources / Environmental', 'M.Tech in Construction Management', 'M.Plan (Urban & Regional Planning)', 'MBA (Infrastructure) / Ph.D. in Civil Engg.'],
        'resources': [('CPWD', 'cpwd.gov.in', 'https://cpwd.gov.in'), ('NHAI', 'nhai.gov.in', 'https://nhai.gov.in'), ('Indian Railways', 'indianrailways.gov.in', 'https://indianrailways.gov.in'), ('MES', 'mes.gov.in', 'https://mes.gov.in'), ('ISRO', 'isro.gov.in', 'https://www.isro.gov.in'), ('ESE (UPSC)', 'upsc.gov.in', 'https://upsc.gov.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in')],
    },
    'management-studies': {
        'title': 'Master of Business Administration',
        'short': 'MBA',
        'overview': 'Focuses on strategic management, finance, marketing, human resources, operations, and business analytics to build future corporate leaders and entrepreneurs.',
        'why_choose': [
            'High demand for management graduates across all sectors',
            'Specialisations in Finance, Marketing, HR, Operations & Systems',
            'Strong leadership, analytics & decision-making training',
            'Opportunities in MNCs, Banking, Consulting & Startups',
            'Pathway to executive leadership & entrepreneurship',
        ],
        'domains': ['Finance & FinTech', 'Marketing & Branding', 'Human Resources', 'Operations & Supply Chain', 'Business Analytics', 'Entrepreneurship'],
        'private_roles': [
            ('Business Analyst', 'Analyzes business processes & data insights.'),
            ('Financial Analyst', 'Manages budgets, investments & financial planning.'),
            ('Marketing Manager', 'Drives brand strategy & digital campaigns.'),
            ('HR Business Partner', 'Leads talent acquisition & organizational culture.'),
            ('Operations Manager', 'Optimizes supply chain & business operations.'),
            ('Management Consultant', 'Advises enterprises on growth & strategy.'),
        ],
        'govt_jobs': [
            ('UPSC / State PSC', 'Administrative & Management Cadre posts'),
            ('PSU Management Trainee', 'HR, Finance & Marketing in BHEL, NTPC, ONGC'),
            ('Public Sector Banks (IBPS/SBI)', 'Specialist Officer (SO) & Probationary Officer'),
            ('RBI / SEBI', 'Grade B / Officer in Finance & Management'),
        ],
        'growth_path': [
            ('1. Management Trainee', '0–2 Yrs'),
            ('2. Assistant Manager', '2–4 Yrs'),
            ('3. Manager / Team Lead', '4–8 Yrs'),
            ('4. Senior Manager / VP', '8–12 Yrs'),
            ('Director / CXO / CEO', '12+ Yrs'),
        ],
        'emerging': ['Business Analytics', 'FinTech Specialist', 'Digital Marketing Strategist', 'Product Manager', 'Supply Chain Analyst', 'Startup Founder'],
        'skills': ['Financial Accounting & Corporate Finance', 'Marketing & Consumer Behaviour', 'Business Analytics (Excel, Power BI, SQL)', 'Human Resource & Organizational Behaviour', 'Operations & Supply Chain Management', 'Strategic Leadership & Communication'],
        'certs': ['NISM / CFA Foundations', 'Google Digital Marketing & Analytics', 'Microsoft Power BI Data Analyst', 'Six Sigma Green Belt', 'SHRM / HR Analytics'],
        'years': [
            ('Semester 1–2', 'Core Management, Accounting, Economics, Marketing & Quant'),
            ('Semester 3', 'Dual Specialisation Electives & Summer Internship Project'),
            ('Semester 4', 'Capstone Strategic Project, Corporate Mentoring & Placements'),
        ],
        'higher_studies': ['Ph.D. in Management Studies', 'Executive Fellow Programme (FPM)', 'Chartered Financial Analyst (CFA)', 'PG Diploma in Business Analytics'],
        'resources': [('AICTE', 'aicte-india.org', 'https://www.aicte-india.org'), ('SEBI / NISM', 'nism.ac.in', 'https://www.nism.ac.in'), ('IBPS', 'ibps.in', 'https://www.ibps.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('NCS', 'ncs.gov.in', 'https://www.ncs.gov.in')],
    },
    'computer-application': {
        'title': 'Master of Computer Applications',
        'short': 'MCA',
        'overview': 'Focuses on advanced software engineering, full-stack web & cloud development, artificial intelligence, database architecture, and enterprise IT systems.',
        'why_choose': [
            'Industry-aligned postgraduate IT & software degree',
            'Strong focus on Full Stack, Cloud, AI/ML & Cyber Security',
            'High placement demand in product & service tech companies',
            'Hands-on capstone projects & industry internships',
            'Gateway to Software Architect, Cloud & Research roles',
        ],
        'domains': ['Full Stack Development', 'Cloud & DevOps', 'AI & Machine Learning', 'Database Systems', 'Cyber Security', 'Enterprise Software'],
        'private_roles': [
            ('Software Engineer', 'Designs & builds scalable enterprise software.'),
            ('Full Stack Developer', 'Develops modern front-end & back-end systems.'),
            ('Cloud & DevOps Engineer', 'Automates deployments on AWS / Azure / GCP.'),
            ('Data & AI Engineer', 'Builds data pipelines & ML applications.'),
            ('Database Architect', 'Designs high-availability SQL/NoSQL databases.'),
            ('QA Automation Engineer', 'Builds automated testing frameworks.'),
        ],
        'govt_jobs': [
            ('NIC', 'Scientist-B / Scientific Officer (IT & e-Governance)'),
            ('C-DAC', 'Project Engineer / R&D Software roles'),
            ('ISRO / DRDO', 'Technical Officer / Computer Science roles'),
            ('GATE (CS/IT) & UGC NET', 'PSUs, Assistant Professor & Research roles'),
        ],
        'growth_path': [
            ('1. Software Developer', '0–2 Yrs'),
            ('2. Senior Software Engineer', '2–5 Yrs'),
            ('3. Technical Lead', '5–8 Yrs'),
            ('4. Software Architect', '8–12 Yrs'),
            ('Engineering Manager / CTO', '12+ Yrs'),
        ],
        'emerging': ['Cloud Native Architect', 'GenAI App Developer', 'DevSecOps Engineer', 'Data Platform Engineer', 'SaaS Product Lead'],
        'skills': ['Python, Java, JavaScript / TypeScript', 'Data Structures, Algorithms & System Design', 'Django / Spring Boot / React / Node.js', 'SQL, PostgreSQL & MongoDB', 'Docker, Kubernetes & Cloud (AWS/Azure)'],
        'certs': ['AWS Certified Developer / Solutions Architect', 'Microsoft Azure Developer Associate', 'Oracle Certified Java Programmer', 'Red Hat / Linux & Docker Certifications'],
        'years': [
            ('Semester 1–2', 'Advanced DSA, OOP, DBMS, OS, Web & Cloud Foundations'),
            ('Semester 3', 'AI/ML, DevOps, Microservices, Mini Project & Electives'),
            ('Semester 4', 'Full-Term Industry Project, Internship & Campus Placements'),
        ],
        'higher_studies': ['Ph.D. in Computer Science / Applications', 'M.Tech (CS / AI / Data Science)', 'Postgraduate Research Fellowships'],
        'resources': [('NIC', 'nic.gov.in', 'https://www.nic.gov.in'), ('C-DAC', 'cdac.in', 'https://www.cdac.in'), ('UGC NET', 'ugcnet.nta.ac.in', 'https://ugcnet.nta.ac.in'), ('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('NCS', 'ncs.gov.in', 'https://www.ncs.gov.in')],
    },
    'science-and-humanities': {
        'title': 'Science and Humanities',
        'short': 'S&H',
        'overview': 'Builds the essential first-year foundation in Engineering Mathematics, Physics, Chemistry, and Professional Communication across all B.E. / B.Tech branches.',
        'why_choose': [
            'Strong analytical & mathematical foundation for all engineering branches',
            'Hands-on Physics, Chemistry & Communication Skills laboratories',
            'Dedicated mentoring for smooth school-to-engineering transition',
            'Prepares students for coding, aptitude & technical presentations',
        ],
        'domains': ['Engineering Mathematics', 'Applied Physics', 'Engineering Chemistry', 'English & Soft Skills', 'Problem Solving & Python'],
        'private_roles': [
            ('All B.E. / B.Tech Branches', 'Prepares students for core & IT engineering paths.'),
            ('Technical Communication', 'Builds presentation, GD & interview readiness.'),
            ('Quantitative Aptitude', 'Foundation for campus placements & competitive exams.'),
            ('Applied Research', 'Supports interdisciplinary science & lab projects.'),
        ],
        'govt_jobs': [
            ('GATE / ESE Foundation', 'Strong Mathematics & Basic Sciences base'),
            ('ISRO / DRDO / UPSC', 'Analytical & scientific reasoning foundation'),
        ],
        'growth_path': [
            ('1. First-Year Foundation', 'Sem I–II'),
            ('2. Core Branch Transition', 'Sem III–IV'),
            ('3. Specialisation & Labs', 'Sem V–VI'),
            ('4. Industry & Placement Ready', 'Sem VII–VIII'),
        ],
        'emerging': ['Interdisciplinary Science', 'AI Math Foundations', 'Green Chemistry', 'Materials Science', 'Technical Leadership'],
        'skills': ['Calculus, Linear Algebra & Probability', 'Applied Physics & Materials', 'Engineering Chemistry & Sustainability', 'Technical English & Presentation Skills', 'Python Programming Fundamentals'],
        'certs': ['Cambridge / BEC Communication', 'NPTEL Mathematics & Science', 'Python Foundation Certifications'],
        'years': [
            ('Semester 1', 'Matrices & Calculus, Physics, Chemistry, Python & English'),
            ('Semester 2', 'Differential Equations, Materials Science, Graphics & Lab'),
        ],
        'higher_studies': ['Branch-Specific B.E. / B.Tech Progression', 'Interdisciplinary Research & Innovation', 'Honours & Minor Degree Pathways'],
        'resources': [('NPTEL', 'nptel.ac.in', 'https://nptel.ac.in'), ('AICTE', 'aicte-india.org', 'https://www.aicte-india.org'), ('Anna University', 'annauniv.edu', 'https://www.annauniv.edu')],
    },
}


_DEPT_HERO_HOD_IMG = {
    'cse-cyber-security': 'img/hod-cyber.jpg',
    'artificial-intelligence-data-science': '',   # e.g. 'img/hod-aids.jpg'
    'computer-science-and-engineering': '',       # e.g. 'img/hod-cse.jpg'
    'information-technology': '',                 # e.g. 'img/hod-it.jpg'
    'electronics-communication-engineering': '',  # e.g. 'img/hod-ece.jpg'
    'electrical-and-electronics-engineering': '', # e.g. 'img/hod-eee.jpg'
    'mechanical-engineering': 'img/hod-mech.jpg',
    'automobile-engineering': '',                 # e.g. 'img/hod-auto.jpg'
    'civil-engineering': '',                      # e.g. 'img/hod-civil.jpg'
    'science-and-humanities': '',                 # e.g. 'img/hod-sh.jpg'
    'management-studies': '',                     # e.g. 'img/hod-mba.jpg'
    'computer-application': '',                   # e.g. 'img/hod-mca.jpg'
}


def department_detail(request, slug):
    d = load_site_data()
    dept = next((item for item in d['departments'] if item['slug'] == slug), None)
    if not dept:
        raise Http404
    ordered_depts = sorted(d['departments'], key=lambda x: _UG_RANK_MAP.get(x.get('slug', ''), (999,))[0])
    dept_intake = ''
    if dept.get('matching_courses'):
        dept_intake = f"{dept['matching_courses'][0].get('intake', '')} Seats".strip()
    elif dept.get('intake'):
        dept_intake = f"{dept['intake']} Seats"
    elif slug in _UG_DEPT_TAGS:
        import re as _re
        m_seats = _re.search(r'(\d+\s*Seats)', _UG_DEPT_TAGS[slug][0], _re.I)
        if m_seats:
            dept_intake = m_seats.group(1)
    from .career_roadmaps import get_dept_step_roadmap
    return render(request, 'core/department_detail.html', {
        'dept': dept,
        'all_departments': ordered_depts,
        'career_roadmap': _DEPT_ROADMAPS.get(slug),
        'step_roadmap': get_dept_step_roadmap(slug),
        'dept_intake': dept_intake,
        'hod_hero_img': _DEPT_HERO_HOD_IMG.get(slug, ''),
    })


def programmes(request):
    d = load_site_data()
    return render(request, 'core/programmes.html', {
        'ug_courses': d['ug_courses'],
        'pg_courses': d['pg_courses'],
        'programmes': d['programmes'],
        'approvals_list': d['approvals_list'],
    })


def achievements(request):
    d = load_site_data()
    return render(request, 'core/achievements.html', {
        'rankings': d['rankings'],
        'student_achievements': d['student_achievements'],
        'news': d['news'],
    })


def library(request):
    d = load_site_data()
    return render(request, 'core/library.html', {
        'library_text': d['about_pages'].get('learning_centre_library', {}).get('text', ''),
        'learning_centre': d['learning_centre'],
    })


def admission(request):
    d = load_site_data()
    submitted = False
    captcha_error = False
    if request.method == 'POST':
        ans = (request.POST.get('captcha_answer') or '').strip()
        expected = str(request.session.get('adm_captcha', '9'))
        if ans == expected or not request.POST.get('captcha_expected'):
            _persist_submission(request, FormSubmission.TYPE_ADMISSION, default_subject='Admission Enquiry')
            submitted = True
        else:
            captcha_error = True
    import random
    a, b = random.randint(2, 9), random.randint(1, 8)
    request.session['adm_captcha'] = str(a + b)
    return render(request, 'core/admission.html', {
        'ug_courses': d['ug_courses'],
        'pg_courses': d['pg_courses'],
        'all_courses': d['courses'],
        'eligibility_tracks': d['admission_eligibility'],
        'eligibility_pdfs': d['eligibility_pdfs'],
        'admission_fields': AdmissionFieldConfig.objects.filter(is_visible=True),
        'admission_fees_page': d.get('cms_pages', {}).get('admission-fees'),
        'submitted': submitted,
        'captcha_error': captcha_error,
        'captcha_question': f'{a} + {b}',
    })


def admission_helpdesk(request):
    d = load_site_data()
    submitted = False
    captcha_error = False
    if request.method == 'POST':
        ans = (request.POST.get('captcha_answer') or '').strip()
        expected = str(request.session.get('helpdesk_captcha', '9'))
        if ans == expected or not request.POST.get('captcha_expected'):
            topic = (request.POST.get('topic') or 'General Query').strip()
            _persist_submission(request, FormSubmission.TYPE_ADMISSION, default_subject=f'Admission Helpdesk: {topic}')
            submitted = True
        else:
            captcha_error = True
    import random
    a, b = random.randint(2, 9), random.randint(1, 8)
    request.session['helpdesk_captcha'] = str(a + b)
    return render(request, 'core/admission_helpdesk.html', {
        'ug_courses': d['ug_courses'],
        'pg_courses': d['pg_courses'],
        'eligibility_pdfs': d['eligibility_pdfs'],
        'bus_routes_count': len(d.get('bus_routes', [])),
        'submitted': submitted,
        'captcha_error': captcha_error,
        'captcha_question': f'{a} + {b}',
    })


def examinations(request):
    d = load_site_data()
    coe_events = [e for e in d['all_events'] if 'coe' in (e.get('category', '') + e.get('department', '')).lower()]
    return render(request, 'core/examinations.html', {
        'coe_events': coe_events[:25],
        'notices': d['notices'],
        'exam_info': d['examinations'],
        'coe_regulations': d['coe_regulations'],
        'coe_downloads': d['coe_downloads'],
        'coe_calendars': d['coe_calendars'],
    })


PLACEMENT_SECTION_META = {
    'training': {
        'title': 'Training & Placement Cell | JKKMCT',
        'h1': 'Training & Placement Cell',
        'subtitle': 'Placement Officer: Mr.M.K.SATHISH • 9566951629 • placementcell@jkkmct.edu.in',
        'desc': 'Structured employability training across Soft Skills, Quantitative Aptitude, Verbal Reasoning, Logical Reasoning, and Technical Training at JKKMCT.',
    },
    'mous': {
        'title': 'Industry & Institutional MoUs | JKKMCT',
        'h1': 'Corporate & Academic MoUs',
        'subtitle': 'Industry collaborations, skill development partnerships, and joint training initiatives.',
        'desc': 'Memoranda of Understanding signed by JKKMCT departments with corporate and technical training partners.',
    },
    'recruiters': {
        'title': 'Our Recruiting Partners | JKKMCT',
        'h1': 'Our Recruiting Partners',
        'subtitle': 'Industry organisations participating in JKKMCT campus recruitment.',
        'desc': 'Leading recruiting and industry partners visiting J.K.K. Munirajah College of Technology for campus placements.',
    },
    'records': {
        'title': 'Placement Records & Salary Bands | JKKMCT',
        'h1': 'Placement Records & Downloads',
        'subtitle': 'Year-wise placement reports (2021–22 to 2024–25) and compensation distribution.',
        'desc': 'Download official JKKMCT year-wise Placement Records PDFs from 2021-22 to 2024-25 and review placement distribution.',
    },
}


def placement_page(request, section):
    d = load_site_data()
    meta = dict(PLACEMENT_SECTION_META.get(section, PLACEMENT_SECTION_META['training']))
    cms_s = d.get('cms_settings')
    if section == 'training' and cms_s:
        officer = cms_s.placement_officer_name or 'Mr.M.K.SATHISH'
        phone = cms_s.placement_officer_phone or '9566951629'
        email = cms_s.placement_email or 'placementcell@jkkmct.edu.in'
        meta['subtitle'] = f'Placement Officer: {officer} • {phone} • {email}'
    return render(request, 'core/placement.html', {
        'section': section,
        'page_meta': meta,
        'placement_records': d['placement_records'],
        'placement_record_pdfs': d['placement_record_pdfs'],
        'mou_rows': d['mou_rows'],
        'testimonials': d['testimonials'],
        'placement_training': d['placement_training'],
        'partner_logos': d['partner_logos'],
    })


RESEARCH_SECTION_META = {
    'policy': {
        'title': 'Research Promotion Policy | JKKMCT R&D Cell',
        'h1': 'Research Promotion Policy',
        'subtitle': 'R&D Cell established in 2009 • Ethics, incentives, seed grants & academic research framework.',
        'desc': 'Official JKKMCT Research Promotion Policy objectives, ethical research guidelines, and policy PDF download.',
    },
    'faculty-works': {
        'title': 'Faculty Research Publications | JKKMCT',
        'h1': 'Faculty Research Works',
        'subtitle': 'Conference proceedings, national journals, and international peer-reviewed publications.',
        'desc': 'Year-wise summary of faculty research publications across conference, national, and international journals at JKKMCT.',
    },
    'patents': {
        'title': 'Patent Publications & Filings | JKKMCT',
        'h1': 'Patent Publications',
        'subtitle': 'Intellectual property filings and published patents across engineering departments.',
        'desc': 'Year-wise patent applications filed and published by JKKMCT faculty and researchers.',
    },
    'funding': {
        'title': 'Funded Research Projects | JKKMCT',
        'h1': 'Funded Research Projects (₹5,55,000)',
        'subtitle': 'Extramural research grants and sanctioned academic projects across departments.',
        'desc': 'Summary of funded research projects and grants sanctioned across engineering departments at JKKMCT.',
    },
    'student-projects': {
        'title': 'Student Research & Innovation Projects | JKKMCT',
        'h1': 'Student Projects & Approved Intakes',
        'subtitle': 'UG and PG student project programmes, department intakes, and applied engineering builds.',
        'desc': 'Student innovation projects and department programme matrix across UG and PG disciplines at JKKMCT.',
    },
}


def research_page(request, section):
    d = load_site_data()
    meta = RESEARCH_SECTION_META.get(section, RESEARCH_SECTION_META['policy'])
    return render(request, 'core/research.html', {
        'section': section,
        'page_meta': meta,
        'research': d['research'],
        'research_work_rows': d['research_work_rows'],
        'research_work_totals': d['research_work_totals'],
        'funding_projects_rows': d['funding_projects_rows'],
        'funding_total_str': d['funding_total_str'],
        'patents_rows': d['patents_rows'],
        'patents_totals': d['patents_totals'],
        'student_projects_rows': d['student_projects_rows'],
    })


SUPPORT_SECTION_META = {
    'grievance': {
        'title': 'Online Grievance Redressal Cell | JKKMCT',
        'h1': 'Online Grievance Redressal',
        'subtitle': 'Transparent, confidential student & parent grievance submission portal.',
        'desc': 'Submit academic or campus grievances confidentially to the JKKMCT Grievance Redressal Committee.',
    },
    'anti-ragging': {
        'title': 'Anti-Ragging Cell & Squad | JKKMCT',
        'h1': 'Anti-Ragging Policy & Cell',
        'subtitle': 'Zero-tolerance campus safety framework and National Anti-Ragging Helpline.',
        'desc': 'JKKMCT Anti-Ragging Committee guidelines, preventive squad, and emergency helpline details.',
    },
    'sc-st-cell': {
        'title': 'SC / ST Welfare Cell | JKKMCT',
        'h1': 'SC / ST Welfare Cell',
        'subtitle': 'Post-Matric scholarships, mentoring, and equal opportunity support.',
        'desc': 'Dedicated SC/ST Welfare Cell supporting government scholarships and student welfare at JKKMCT.',
    },
    'icc': {
        'title': 'Internal Complaints Committee (POSH) | JKKMCT',
        'h1': 'Internal Complaints Committee (ICC)',
        'subtitle': 'Workplace and campus dignity, POSH Act compliance, and confidential reporting.',
        'desc': 'Internal Complaints Committee (POSH) structure and support framework at JKKMCT.',
    },
    'counsellor': {
        'title': 'Student Counsellor & Mentoring | JKKMCT',
        'h1': 'Student Counsellor',
        'subtitle': 'Academic mentoring, personal wellbeing, and career guidance support.',
        'desc': 'Campus counselling and wellness guidance services for JKKMCT students.',
    },
    'welfare-club': {
        'title': 'Student Welfare Clubs & NSS / YRC | JKKMCT',
        'h1': 'Student Welfare Clubs',
        'subtitle': 'NSS, Youth Red Cross (YRC), Red Ribbon Club, Women Empowerment, and Eco Club.',
        'desc': 'Co-curricular clubs and social service cells active across J.K.K. Munirajah College of Technology.',
    },
    'helpdesk': {
        'title': 'Student Helpdesk | JKKMCT',
        'h1': 'Student Helpdesk & Office Contacts',
        'subtitle': 'Quick directory for Admissions, COE, Placement Cell, and College Office.',
        'desc': 'Central student helpdesk numbers and email contacts for J.K.K. Munirajah College of Technology.',
    },
    'alumni': {
        'title': 'Alumni Network & Registration | JKKMCT',
        'h1': 'Alumni Association & Registration',
        'subtitle': 'Connecting JKKMCT graduates with campus mentoring, placement networking, and reunions.',
        'desc': 'Register with the JKKMCT Alumni Association and read verified alumni testimonials.',
    },
    'naac': {
        'title': 'NAAC Accreditation & Criteria (3.09 A Grade) | JKKMCT',
        'h1': 'NAAC Accreditation — Grade A (3.09 CGPA)',
        'subtitle': 'Accredited 26 April 2022 • Self-Study Report (SSR), Certificate, Code of Conduct & Criteria 1–7.',
        'desc': 'Official NAAC Accreditation Certificate, SSR, Criteria 1–7 documentation, and Code of Conduct for JKKMCT.',
    },
    'iqac': {
        'title': 'IQAC — Internal Quality Assurance Cell | JKKMCT',
        'h1': 'Internal Quality Assurance Cell (IQAC)',
        'subtitle': 'IQAC Composition, AQAR (2021–22, 2022–23), Annual Reports, Strategic Plan & Best Practices.',
        'desc': 'Quality assurance initiatives, AQAR submissions, and IQAC documents of JKKMCT.',
    },
    'idea-lab': {
        'title': 'AICTE IDEA Lab Prototyping Facility | JKKMCT',
        'h1': 'AICTE – IDEA Lab',
        'subtitle': 'Chief Mentor, Faculty Coordinator, 6 Tech Gurus, 3 Student Ambassadors & Equipment List.',
        'desc': 'AICTE IDEA Lab team roster, prototyping objectives, and tender equipment PDF at JKKMCT.',
    },
    'feedback': {
        'title': 'Stakeholder Feedback Portal | JKKMCT',
        'h1': 'Stakeholder Feedback Form',
        'subtitle': 'Students, Parents, Faculty, Alumni & Employers curriculum and campus feedback.',
        'desc': 'Submit structured stakeholder feedback for curriculum enhancement at JKKMCT.',
    },
}


def support_page(request, section):
    d = load_site_data()
    submitted = False
    if request.method == 'POST':
        ftype = {
            'grievance': FormSubmission.TYPE_GRIEVANCE,
            'alumni': FormSubmission.TYPE_ALUMNI,
            'feedback': FormSubmission.TYPE_FEEDBACK,
        }.get(section, FormSubmission.TYPE_CONTACT)
        _persist_submission(request, ftype, default_subject=f'{section.title()} Submission')
        submitted = True
    meta = SUPPORT_SECTION_META.get(section, SUPPORT_SECTION_META['grievance'])
    return render(request, 'core/support.html', {
        'section': section,
        'page_meta': meta,
        'about_pages': d['about_pages'],
        'naac_criteria': d['naac_criteria'],
        'naac_links': d['naac_links'],
        'iqac_documents': d['iqac_documents'],
        'iqac_links': d['iqac_links'],
        'support_items': d['support_corner_items'],
        'testimonials': d['testimonials'],
        'submitted': submitted,
    })


def life_at_jkkmct(request):
    d = load_site_data()
    return render(request, 'core/life_at_jkkmct.html', {
        'facilities': d['facilities'],
        'facility_gallery': d['facility_gallery'],
        'clubs': d['clubs'],
        'radio_text': d['about_pages'].get('community_radio', {}).get('text', ''),
        'video_gallery': d['video_gallery'],
    })


def news_events(request):
    publish_due_scheduled_items()
    d = load_site_data()
    category = request.GET.get('category', '').strip()
    special = request.GET.get('special', '').strip()
    q = request.GET.get('q', '').strip().lower()
    all_ev = d['all_events']
    events = all_ev
    categories = sorted({e.get('category', '') for e in all_ev if e.get('category')})
    if special == '1':
        events = [
            e for e in events
            if 'special day' in ((e.get('category') or '') + ' ' + (e.get('department') or '')).lower()
        ]
    if category:
        events = [e for e in events if e.get('category', '').lower() == category.lower()]
    if q:
        events = [e for e in events if q in e.get('title', '').lower() or q in e.get('department', '').lower()]
    special_count = sum(
        1 for e in all_ev
        if 'special day' in ((e.get('category') or '') + ' ' + (e.get('department') or '')).lower()
    )
    return render(request, 'core/news_events.html', {
        'events': events,
        'total_events': len(events),
        'total_archive_count': len(all_ev),
        'special_days_count': special_count,
        'categories': categories,
        'selected_category': category,
        'special_only': special == '1',
        'query': request.GET.get('q', ''),
        'news': d['news'],
        'notices': d['notices'],
    })


def events_page(request):
    from .events_catalog import EVENT_CATEGORIES, get_sorted_events
    d = load_site_data()
    events = get_sorted_events()
    upcoming = [e for e in events if e.get('is_upcoming')]
    featured_event = upcoming[-1] if upcoming else events[0]
    upcoming_strip = (upcoming[:5] if upcoming else events[:5])
    collage_map = {e['collage_slot']: e for e in events if e.get('collage_slot')}
    collage_tiles = [
        collage_map[k]
        for k in ('top-left', 'mid-left', 'bottom-left', 'center', 'top-right', 'side-top-right', 'mid-right', 'bottom-center-right', 'bottom-right')
        if k in collage_map
    ]
    all_archive = d['all_events']
    special_count = sum(
        1 for e in all_archive
        if 'special day' in ((e.get('category') or '') + ' ' + (e.get('department') or '')).lower()
    )
    return render(request, 'core/events.html', {
        'events': events,
        'categories': EVENT_CATEGORIES,
        'years': ['2026', '2025', '2024'],
        'featured_event': featured_event,
        'upcoming_strip': upcoming_strip,
        'has_upcoming': bool(upcoming),
        'collage_tiles': collage_tiles,
        'archive_total': len(all_archive),
        'special_days_count': special_count,
    })


def event_detail(request, slug):
    from .events_catalog import get_sorted_events
    events = get_sorted_events()
    event = next((e for e in events if e['slug'] == slug), None)
    if not event:
        raise Http404
    same_cat = [e for e in events if e['slug'] != slug and e['category'] == event['category']]
    fallback = [e for e in events if e['slug'] != slug and e not in same_cat]
    related_events = (same_cat + fallback)[:3]
    return render(request, 'core/event_detail.html', {
        'event': event,
        'related_events': related_events,
    })


def bus_routes(request):
    d = load_site_data()
    return render(request, 'core/bus_routes.html', {
        'bus_routes': d['bus_routes'],
    })


def documents(request):
    d = load_site_data()
    return render(request, 'core/documents.html', {
        'important_links': d['important_links'],
        'placement_records': d['placement_records'],
        'placement_record_pdfs': d['placement_record_pdfs'],
        'approvals_list': d['approvals_list'],
        'iqac_documents': d['iqac_documents'],
        'iqac_links': d['iqac_links'],
        'naac_links': d['naac_links'],
        'eligibility_pdfs': d['eligibility_pdfs'],
        'coe_calendars': d['coe_calendars'],
        'vault_documents': d.get('vault_documents', []),
    })


def contact(request):
    submitted = False
    captcha_error = False
    if request.method == 'POST':
        ans = (request.POST.get('captcha_answer') or '').strip()
        expected = str(request.session.get('contact_captcha', '7'))
        if ans == expected or not request.POST.get('captcha_expected'):
            _persist_submission(request, FormSubmission.TYPE_CONTACT, default_subject='Contact Enquiry')
            submitted = True
        else:
            captcha_error = True
    import random
    a, b = random.randint(2, 9), random.randint(1, 8)
    request.session['contact_captcha'] = str(a + b)
    return render(request, 'core/contact.html', {
        'submitted': submitted,
        'captcha_error': captcha_error,
        'captcha_question': f'{a} + {b}',
    })


def campus_3d(request):
    d = load_site_data()
    return render(request, 'core/campus_3d.html', {
        'facilities': d['facilities'],
    })


def search_api(request):
    """Instant JSON search API for the Command Palette modal."""
    from django.http import JsonResponse
    from .search_engine import MasterSearchEngine
    q = request.GET.get('q', '').strip()
    engine = MasterSearchEngine.get_instance()
    res = engine.search(q, limit=8)
    return JsonResponse({
        'query': res['query'],
        'total_count': res['total_count'],
        'results': res['results'],
        'suggestions': res['suggestions'],
    })


def site_search(request):
    """Full-featured master search view across all dimensions of JKKMCT."""
    from .search_engine import MasterSearchEngine
    q = request.GET.get('q', '').strip()
    category = request.GET.get('cat', 'all').strip()
    engine = MasterSearchEngine.get_instance()
    search_data = engine.search(q, limit=60)

    all_results = search_data['results']
    if category and category.lower() != 'all':
        filtered_results = [r for r in all_results if r.get('category', '').lower() == category.lower()]
    else:
        filtered_results = all_results

    return render(request, 'core/search.html', {
        'q': q,
        'search_data': search_data,
        'results': search_data,  # backwards-compatible with tests
        'active_category': category,
        'filtered_results': filtered_results,
    })


def styleguide(request):
    d = load_site_data()
    palette = [
        {
            'token': '--navy-900',
            'hex': '#0A192F',
            'name_en': 'Deep Engineering Navy',
            'name_ta': 'அடர் பொறியியல் நீலம்',
            'usage_en': 'Primary dark surface, header, hero, footer, text on gold',
            'usage_ta': 'முதன்மை இருள் தளம், தலைப்பு, அடிக்குறிப்பு',
            'contrast': '16.8:1 (white on navy-900)',
        },
        {
            'token': '--navy-700',
            'hex': '#162B4D',
            'name_en': 'Slate Navy Surface',
            'name_ta': 'கல்நீல தளம்',
            'usage_en': 'Secondary dark surface and elevated dark cards',
            'usage_ta': 'இரண்டாம் நிலை இருள் தளம்',
            'contrast': '12.5:1 (white on navy-700)',
        },
        {
            'token': '--paper',
            'hex': '#F7F7F5',
            'name_en': 'Crisp Warm Ivory',
            'name_ta': 'தூய வெண்மைத் தளம்',
            'usage_en': 'Primary light reading surface',
            'usage_ta': 'முதன்மை ஒளிப் பின்னணி',
            'contrast': '16.4:1 (ink on paper)',
        },
        {
            'token': '--mist',
            'hex': '#EAEFF6',
            'name_en': 'Engineering Slate Mist',
            'name_ta': 'மென் நீலப் பனித் தளம்',
            'usage_en': 'Alternate light surface and inset cards',
            'usage_ta': 'மாற்று ஒளிப் பகுதி',
            'contrast': '14.2:1 (ink on mist)',
        },
        {
            'token': '--ink',
            'hex': '#111827',
            'name_en': 'Graphite Ink',
            'name_ta': 'கருமை மை',
            'usage_en': 'Primary body copy on light surfaces',
            'usage_ta': 'முதன்மை உரை நிறம்',
            'contrast': '16.4:1 on paper',
        },
        {
            'token': '--ink-muted',
            'hex': '#475569',
            'name_en': 'Muted Technical Slate',
            'name_ta': 'மென் சாம்பல் நீலம்',
            'usage_en': 'Metadata, dates, captions',
            'usage_ta': 'தேதி மற்றும் குறிப்பு உரை',
            'contrast': '7.0:1 on paper',
        },
        {
            'token': '--gold',
            'hex': '#D4A017',
            'name_en': 'Academic Gold',
            'name_ta': 'கல்விப் பொன் நிறம்',
            'usage_en': 'Primary CTA fill, gold thread, borders, dark-surface accent',
            'usage_ta': 'முதன்மை பொத்தான் மற்றும் சிறப்பம்சம்',
            'contrast': '8.1:1 (navy-900 on gold)',
        },
    ]
    return render(request, 'core/styleguide.html', {
        'palette': palette,
        'ug_courses': d['ug_courses'][:4],
    })


def strategic_plan(request):
    return render(request, 'core/strategic_plan.html', {
        'plan_pdf': 'https://jkkmct.edu.in/software/uploads/plans/7edd87afe57cb4cc0f20f447b18dd984.pdf',
        'iqac_plan_pdf': 'https://jkkmct.edu.in/software/uploads/iqac/9791b33afdf027faa6d62fe9bc7ce869.pdf',
    })


def privacy_policy(request):
    cms_privacy = PageContent.objects.filter(slug='privacy-policy').first()
    return render(request, 'core/privacy_policy.html', {'cms_privacy': cms_privacy})


def custom_page(request, slug):
    publish_due_scheduled_items()
    page = get_object_or_404(PageContent, slug=slug)
    can_preview = (
        request.GET.get('preview') == '1'
        and request.user.is_authenticated
        and get_user_role(request.user) in ('super_admin', 'admin', 'editor')
    )
    if page.status != PageContent.STATUS_PUBLISHED and not can_preview:
        raise Http404
    return render(request, 'core/custom_page.html', {'page': page})


def document_download(request, doc_id):
    doc = get_object_or_404(DocumentAsset, id=doc_id, status=DocumentAsset.STATUS_PUBLISHED)
    DocumentAsset.objects.filter(id=doc.id).update(download_count=F('download_count') + 1)
    if doc.file:
        return FileResponse(doc.file.open('rb'), as_attachment=False, filename=doc.file.name.split('/')[-1])
    if doc.external_url:
        return redirect(doc.external_url)
    raise Http404


def robots_txt(request):
    from django.http import HttpResponse
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        f"Sitemap: {request.scheme}://{request.get_host()}/sitemap.xml",
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain')


def sitemap_xml(request):
    from django.http import HttpResponse
    from django.urls import reverse
    from .events_catalog import get_sorted_events
    d = load_site_data()
    base = f"{request.scheme}://{request.get_host()}"
    named_routes = [
        'core:home', 'core:about_trust', 'core:vision_mission',
        'core:founder_desk', 'core:chairman_desk', 'core:secretary_desk', 'core:principal_desk',
        'core:ranking_accreditation', 'core:committees', 'core:strategic_plan', 'core:contact',
        'core:departments', 'core:programmes', 'core:achievements', 'core:library',
        'core:admission', 'core:admission_helpdesk', 'core:examinations',
        'core:placement_training', 'core:placement_mous', 'core:placement_recruiters', 'core:placement_records',
        'core:research_policy', 'core:research_faculty', 'core:research_patents', 'core:research_funding', 'core:research_projects',
        'core:support_grievance', 'core:support_antiragging', 'core:support_scst', 'core:support_icc',
        'core:support_counsellor', 'core:support_welfare', 'core:support_helpdesk', 'core:support_alumni',
        'core:support_naac', 'core:support_iqac', 'core:support_idealab', 'core:support_feedback',
        'core:life_at_jkkmct', 'core:events', 'core:news_events', 'core:bus_routes', 'core:documents',
        'core:campus_3d', 'core:privacy_policy',
    ]
    urls = [f"{base}{reverse(r)}" for r in named_routes]
    for dept in d['departments']:
        urls.append(f"{base}{reverse('core:department_detail', kwargs={'slug': dept['slug']})}")
    for ev in get_sorted_events():
        urls.append(f"{base}{reverse('core:event_detail', kwargs={'slug': ev['slug']})}")
    for cp in PageContent.objects.filter(is_custom_page=True, status=PageContent.STATUS_PUBLISHED):
        urls.append(f"{base}{reverse('core:custom_page', kwargs={'slug': cp.slug})}")
    xml_items = ''.join(f"<url><loc>{u}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml_items}</urlset>'
    return HttpResponse(xml, content_type='application/xml')

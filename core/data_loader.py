import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote as urllib_quote

from django.conf import settings
from django.utils.text import slugify

DATA_FILE = Path(settings.BASE_DIR) / 'data' / 'jkkmct-content.json'

DEPT_TA_MAP = {
    'automobile-engineering': 'ஆட்டோமொபைல் பொறியியல்',
    'artificial-intelligence-data-science': 'செயற்கை நுண்ணறிவு மற்றும் தரவு அறிவியல்',
    'civil-engineering': 'கட்டடவியல் பொறியியல்',
    'computer-science-and-engineering': 'கணினி அறிவியல் மற்றும் பொறியியல்',
    'electronics-communication-engineering': 'மின்னணு மற்றும் தொடர்பியல் பொறியியல்',
    'information-technology': 'தகவல் தொழில்நுட்பம்',
    'cse-cyber-security': 'கணினி அறிவியல் (இணையப் பாதுகாப்பு)',
    'mechanical-engineering': 'இயந்திரவியல் பொறியியல்',
    'electrical-and-electronics-engineering': 'மின் மற்றும் மின்னணு பொறியியல்',
    'management-studies': 'மேலாண்மை ஆய்வுகள் (MBA)',
    'computer-application': 'கணினி பயன்பாடுகள் (MCA)',
    'science-and-humanities': 'அறிவியல் மற்றும் மானுடவியல்',
}

DEPT_SHORT_MAP = {
    'automobile-engineering': 'AUTO',
    'artificial-intelligence-data-science': 'AI & DS',
    'civil-engineering': 'CIVIL',
    'computer-science-and-engineering': 'CSE',
    'electronics-communication-engineering': 'ECE',
    'information-technology': 'IT',
    'cse-cyber-security': 'CYBER',
    'mechanical-engineering': 'MECH',
    'electrical-and-electronics-engineering': 'EEE',
    'management-studies': 'MBA',
    'computer-application': 'MCA',
    'science-and-humanities': 'S&H',
}

DEPT_IMAGE_MAP = {
    'automobile-engineering': 'img/dept-1.webp',
    'artificial-intelligence-data-science': 'img/dept-2.webp',
    'civil-engineering': 'img/dept-3.webp',
    'computer-science-and-engineering': 'img/dept-4.webp',
    'electronics-communication-engineering': 'img/dept-5.webp',
    'electrical-and-electronics-engineering': 'img/dept-6.webp',
    'cse-cyber-security': 'img/dept-7.webp',
    'mechanical-engineering': 'img/dept-8.webp',
    'information-technology': 'img/dept-9.webp',
    'management-studies': 'img/dept-10.webp',
    'computer-application': 'img/dept-11.webp',
    'science-and-humanities': 'img/dept-12.webp',
}

TESTIMONIAL_IMAGES = {
    'alagar': 'img/alumni-alagar.webp',
    'vadivel': 'img/alumni-vadivel.webp',
    'surya': 'img/alumni-surya.webp',
    'debachand': 'img/alumni-debachand.webp',
}

FACILITY_GALLERY = [
    {'title': 'Academic Block & Campus Building', 'image': 'img/fac-building.webp'},
    {'title': 'Central Library & Digital OPAC', 'image': 'img/fac-library.webp'},
    {'title': 'Smart Classrooms', 'image': 'img/fac-classroom.webp'},
    {'title': 'JKKM Community Radio 89.6 MHz', 'image': 'img/fac-radio.webp'},
    {'title': 'Boys Hostel', 'image': 'img/fac-boys-hostel.webp'},
    {'title': 'Girls Hostel', 'image': 'img/fac-girls-hostel.webp'},
    {'title': 'Biogas & Green Energy System', 'image': 'img/fac-biogas.webp'},
    {'title': 'Campus E-Vehicle & Transport', 'image': 'img/fac-evehicle.webp'},
    {'title': 'Playground & Sports Complex', 'image': 'img/sports-ground.webp'},
    {'title': 'Campus Temple', 'image': 'img/fac-temple.webp'},
    {'title': 'Water & Borewell Systems', 'image': 'img/fac-borewell.webp'},
    {'title': 'Elevator & Accessible Infrastructure', 'image': 'img/fac-lift.webp'},
]

PARTNER_LOGOS = [f'img/partner-{i:02d}.webp' for i in range(1, 21)]

LIVE_SQL_FILE = Path(settings.BASE_DIR) / 'data' / 'live_sql_active.json'

DEPT_PROGRAMME_KEYWORDS = {
    'automobile-engineering': ['Auto Mobile'],
    'artificial-intelligence-data-science': ['Artificial Intelligence'],
    'civil-engineering': ['Civil'],
    'computer-science-and-engineering': ['B.E - Computer Science and Engineering', 'M.E - Computer Science'],
    'electronics-communication-engineering': ['Electronics & Communication', 'Applied Electronics'],
    'information-technology': ['Information Technology'],
    'cse-cyber-security': ['Cyber Security'],
    'mechanical-engineering': ['Mechanical', 'Manufacturing'],
    'electrical-and-electronics-engineering': ['Electrical and Electronics', 'Power Electronics'],
    'management-studies': ['MBA'],
    'computer-application': ['MCA'],
    'science-and-humanities': [],
}


def _initials(name: str) -> str:
    cleaned = re.sub(r'^(Dr\.|Mr\.|Mrs\.|Ms\.|Prof\.|Er\.)\s*', '', name.strip(), flags=re.I)
    parts = [p for p in re.split(r'[\s.]+', cleaned) if p]
    if not parts:
        return 'JK'
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _parse_faculty(faculty_text: str) -> list:
    lines = [ln.strip() for ln in (faculty_text or '').splitlines() if ln.strip()]
    if len(lines) >= 5 and lines[0].lower().startswith('s.no'):
        lines = lines[5:]
    rows = []
    for i in range(0, len(lines) - 4, 5):
        sno, name, qual, desig, exp = lines[i:i + 5]
        rows.append({
            'sno': sno,
            'name': name,
            'initials': _initials(name),
            'qualification': qual,
            'designation': desig.title() if desig.isupper() else desig,
            'experience': exp,
            'is_hod': 'HEAD OF THE DEPARTMENT' in desig.upper(),
        })
    return rows


def _parse_committee_item(cm: dict) -> dict:
    name = cm.get('name', '').strip()
    details = cm.get('details', '').strip()
    lines = [l.strip() for l in details.splitlines() if l.strip()]
    if not lines:
        return {'name': name, 'intro': '', 'objectives': [], 'members': [], 'details': details}

    # Check for Anti-Drug pattern (Name, Designation, Position unnumbered)
    if 'constituted with the following members' in details.lower():
        start = -1
        for i, l in enumerate(lines):
            if 'constituted with the following members' in l.lower():
                start = i
                break
        intro = '\n\n'.join(lines[:start + 1])
        sub = lines[start + 1:]
        if len(sub) > 3 and 'name' in sub[0].lower() and 'designation' in sub[1].lower():
            sub = sub[3:]
        members = []
        for i in range(0, len(sub) - 2, 3):
            m_name, desig, pos = sub[i:i + 3]
            members.append({
                'sno': str(len(members) + 1),
                'name': m_name,
                'designation': desig,
                'position': pos,
            })
        return {'name': name, 'intro': intro, 'objectives': [], 'members': members, 'details': details}

    # General numbered table check (1, 2, 3...)
    start_table = -1
    for i, l in enumerate(lines):
        if l in ('1', '01') and i > 0:
            prev_chunk = ' '.join(lines[max(0, i - 4):i]).lower()
            if any(h in prev_chunk for h in ('s.no', 's no', 'name', 'faculty', 'designation', 'position', 'category', 'address')):
                start_table = i
                break

    if start_table == -1:
        objectives = []
        intro_paras = []
        for l in lines:
            if re.match(r'^\d+\.\s+', l):
                objectives.append(re.sub(r'^\d+\.\s+', '', l))
            else:
                intro_paras.append(l)
        return {
            'name': name,
            'intro': '\n\n'.join(intro_paras),
            'objectives': objectives,
            'members': [],
            'details': details,
        }

    intro_lines = lines[:start_table]
    while intro_lines and any(h in intro_lines[-1].lower() for h in ('s.no', 's no', 'name of', 'designation', 'position', 'category', 'address')):
        intro_lines.pop()

    objectives = []
    intro_paras = []
    for l in intro_lines:
        if re.match(r'^\d+\.\s+', l):
            objectives.append(re.sub(r'^\d+\.\s+', '', l))
        else:
            intro_paras.append(l)

    table_lines = lines[start_table:]
    num_map = []
    expected_num = 1
    for idx, l in enumerate(table_lines):
        if l == str(expected_num) or l == f'{expected_num}.':
            num_map.append((expected_num, idx))
            expected_num += 1

    members = []
    for k in range(len(num_map)):
        num, s_idx = num_map[k]
        e_idx = num_map[k + 1][1] if k + 1 < len(num_map) else len(table_lines)
        chunk = table_lines[s_idx + 1:e_idx]
        if not chunk:
            continue
        if len(chunk) == 1:
            members.append({'sno': str(num), 'name': chunk[0], 'designation': 'Committee Member', 'position': 'Member'})
        elif len(chunk) == 2:
            members.append({'sno': str(num), 'name': chunk[0], 'designation': chunk[1], 'position': 'Member'})
        else:
            m_name = chunk[0]
            pos = chunk[-1]
            desig = ', '.join(chunk[1:-1])
            members.append({'sno': str(num), 'name': m_name, 'designation': desig, 'position': pos})

    return {
        'name': name,
        'intro': '\n\n'.join(intro_paras),
        'objectives': objectives,
        'members': members,
        'details': details,
    }


def _clean_text_fixes(text: str) -> str:
    if not text:
        return ''
    replacements = (
        ('Communicaiton', 'Communication'),
        ('Accrediation', 'Accreditation'),
        ('MANAGING TURSTEE', 'MANAGING TRUSTEE'),
        ('Managing Turstee', 'Managing Trustee'),
        ('TURSTEE', 'TRUSTEE'),
        ('Turstee', 'Trustee'),
        ('Athetics', 'Athletics'),
        ('Overll', 'Overall'),
        ('WORL EARTH', 'WORLD EARTH'),
        ('CIVL', 'CIVIL'),
        ('SUSTAINABILTY', 'SUSTAINABILITY'),
        ('Univeristy', 'University'),
        ('ACDEMIA', 'ACADEMIA'),
        ('achivements', 'achievements'),
        ('BROUCHER', 'BROCHURE'),
        ('Boucher', 'Brochure'),
    )
    for bad, good in replacements:
        text = text.replace(bad, good)
    return text.strip()


def _sentence_case_quote(text: str) -> str:
    """Convert Title-Cased alumnus quotes to clean readable sentence case."""
    text = _clean_text_fixes(text)
    if not text:
        return ''
    words = text.split()
    cap_count = sum(1 for w in words if w and w[0].isupper())
    if len(words) > 6 and cap_count / len(words) > 0.7:
        preserve_upper = {'JKKMCT', 'IT', 'AI', 'CSE', 'ECE', 'EEE', 'MBA', 'MCA', 'CGPA', 'I', 'I.', 'UK', 'USA', 'NAAC', 'UGC', 'AICTE'}
        fixed = []
        sentence_start = True
        for w in words:
            stripped = w.strip('.,!?;:"\'()')
            if stripped.upper() in preserve_upper:
                fixed.append(w.upper() if stripped.upper() == stripped else w)
            elif sentence_start:
                fixed.append(w[0].upper() + w[1:].lower())
            else:
                fixed.append(w.lower())
            sentence_start = w.endswith(('.', '!', '?'))
        return ' '.join(fixed)
    return text


def _clean_deep(val):
    if isinstance(val, str):
        return _clean_text_fixes(val)
    if isinstance(val, dict):
        return {k: _clean_deep(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_clean_deep(v) for v in val]
    return val


def _strip_html_lines(html_text: str) -> list:
    if not html_text:
        return []
    import html as html_lib
    cleaned = re.sub(r'</?(p|li|br|hr|div|h\d)[^>]*>', '\n', html_text, flags=re.I)
    cleaned = re.sub(r'<[^>]+>', '', cleaned)
    cleaned = html_lib.unescape(cleaned)
    return [_clean_text_fixes(ln.strip()) for ln in cleaned.splitlines() if ln.strip()]


@lru_cache(maxsize=1)
def _load_baseline_site_data() -> dict:
    with open(DATA_FILE, encoding='utf-8') as f:
        raw = json.load(f)

    sql_data: dict = {}
    if LIVE_SQL_FILE.exists():
        with open(LIVE_SQL_FILE, encoding='utf-8') as sf:
            sql_data = json.load(sf)

    # Index SQL department assets by cat_id (= dept['id'])
    dept_bos = {}
    for r in sql_data.get('boss_meet', []):
        title = _clean_text_fixes(r.get('name', ''))
        if not title or title.lower() == 'test':
            continue
        cid = str(r.get('cat_id', ''))
        dept_bos.setdefault(cid, []).append({
            'title': title,
            'pdf': f"https://jkkmct.edu.in/software/uploads/department/{r.get('image', '')}" if r.get('image') else '',
            'date': (r.get('entry_date') or '')[:10],
        })

    dept_brochures = {}
    for r in sql_data.get('ebrochure', []):
        title = _clean_text_fixes(r.get('name', ''))
        if not title or title.lower() == 'test':
            continue
        cid = str(r.get('cat_id', ''))
        dept_brochures.setdefault(cid, []).append({
            'title': title,
            'pdf': f"https://jkkmct.edu.in/software/uploads/department/{r.get('image', '')}" if r.get('image') else '',
        })

    dept_stu_achieve = {}
    for r in sql_data.get('stu_achieve', []):
        title = _clean_text_fixes(r.get('name', ''))
        if not title or title.lower() == 'test':
            continue
        cid = str(r.get('cat_id', ''))
        dept_stu_achieve.setdefault(cid, []).append({
            'title': title,
            'pdf': f"https://jkkmct.edu.in/software/uploads/department/{r.get('image', '')}" if r.get('image') else '',
        })

    dept_faculty_achieve = {}
    for r in sql_data.get('faculty_achieve', []):
        lines = _strip_html_lines(r.get('descrip', ''))
        if not lines or any('aswefsfsds' in ln.lower() or ln.lower() == 'test' for ln in lines):
            continue
        cid = str(r.get('cat_id', ''))
        dept_faculty_achieve.setdefault(cid, []).extend(lines)

    dept_labs_photos = {}
    for r in sql_data.get('lab_facility', []):
        cid = str(r.get('cat_id', ''))
        for col in ('image', 'image1', 'image2'):
            fname = (r.get(col) or '').strip()
            if fname:
                dept_labs_photos.setdefault(cid, []).append(
                    f'https://jkkmct.edu.in/software/uploads/department/{fname}'
                )

    dept_syllabus_links = {}
    for r in sql_data.get('syllabus_details', []):
        cid = str(r.get('cat_id', ''))
        fname = (r.get('image') or '').strip()
        if fname:
            dept_syllabus_links.setdefault(cid, []).append({
                'course_id': str(r.get('course_id', '')),
                'pdf': f'https://jkkmct.edu.in/software/uploads/syllabus/{fname}',
                'date': (r.get('entry_date') or '')[:10],
            })

    # Normalize courses first so departments can link matching UG/PG degrees & seats
    courses = []
    for c in raw.get('courses_offered', []):
        courses.append({
            'name': _clean_text_fixes(c.get('name', '')),
            'category': c.get('category', ''),
            'level': c.get('degree_level', ''),
            'started_year': c.get('duration_years', ''),
            'intake': c.get('intake_seats', ''),
            'seat_status': c.get('seat_status', ''),
            'eligibility': _clean_text_fixes(c.get('eligibility', '')),
        })

    departments = []
    for dept in raw.get('departments', []):
        name = _clean_text_fixes(dept.get('name', ''))
        slug = slugify(name)
        faculty = _parse_faculty(dept.get('faculty_text', ''))
        hod = next((f for f in faculty if f['is_hod']), None)
        vm_list = []
        for item in dept.get('vision_mission_peo', []):
            content = _clean_text_fixes(item.get('content', ''))
            if content:
                vm_list.append({'type': item.get('type', ''), 'content': content})

        kws = DEPT_PROGRAMME_KEYWORDS.get(slug, [])
        matching_courses = []
        seen_c = set()
        for c in courses:
            cname_low = c['name'].lower()
            if slug == 'computer-science-and-engineering' and 'cyber' in cname_low:
                continue
            if any(k.lower() in cname_low for k in kws):
                key = (c['level'], cname_low)
                if key not in seen_c:
                    seen_c.add(key)
                    matching_courses.append(c)

        did = str(dept.get('id') or '')
        departments.append({
            'id': dept.get('id'),
            'slug': slug,
            'short': DEPT_SHORT_MAP.get(slug, slug.upper()[:6]),
            'name_en': name,
            'name_ta': DEPT_TA_MAP.get(slug, name),
            'image': DEPT_IMAGE_MAP.get(slug, 'img/campus-main.webp'),
            'overview': _clean_text_fixes(dept.get('overview', '')),
            'vision_mission_peo': vm_list,
            'peo_pso': _clean_text_fixes(dept.get('peo_pso', '')),
            'syllabus_regulations': dept.get('syllabus_regulations', []),
            'publications': _clean_text_fixes(dept.get('publications', '')),
            'matching_courses': matching_courses,
            'faculty': faculty,
            'hod': hod,
            'bos_minutes': dept_bos.get(did, []),
            'brochures': dept_brochures.get(did, []),
            'stu_achievements': dept_stu_achieve.get(did, []),
            'faculty_achievements': dept_faculty_achieve.get(did, []),
            'lab_photos': dept_labs_photos.get(did, []),
            'syllabus_pdfs': dept_syllabus_links.get(did, []),
        })

    # Deduplicate and parse committees with structured members and objectives
    seen_comm = set()
    committees = []
    for cm in raw.get('committees', []):
        cname = _clean_text_fixes(cm.get('name', ''))
        if cname and cname not in seen_comm:
            seen_comm.add(cname)
            pcm = _parse_committee_item(cm)
            pcm['name'] = cname
            committees.append(pcm)

    # Full live archive of manage_events (387 rows) sorted newest first, falling back to JSON recent_events
    all_events = []
    sql_events = sql_data.get('manage_events', [])
    if sql_events:
        for ev in sorted(sql_events, key=lambda r: ((r.get('date') or ''), int(r.get('id') or 0)), reverse=True):
            fname = (ev.get('image') or '').strip()
            all_events.append({
                'id': ev.get('id'),
                'title': _clean_text_fixes(ev.get('name', '')),
                'category': ev.get('category', 'Events'),
                'department': ev.get('department', 'JKKMCT'),
                'date': ev.get('date', ''),
                'pdf': f'https://jkkmct.edu.in/software/uploads/events/{fname}' if fname else '',
            })
    else:
        all_events = raw.get('recent_events', [])
    dated_non_special = [
        ev for ev in all_events
        if 'special day' not in (ev.get('category', '') + ev.get('title', '')).lower()
    ]

    mous = raw.get('placements', {}).get('mous', [])
    mou_rows = []
    for m_txt in mous:
        lines = [ln.strip() for ln in m_txt.splitlines() if ln.strip()]
        if len(lines) > 5 and lines[0].lower().startswith('s.no'):
            lines = lines[5:]
        for i in range(0, len(lines) - 4, 5):
            sno, partner, dept_name, year, activity = lines[i:i + 5]
            mou_rows.append({
                'sno': sno,
                'partner': partner,
                'department': dept_name,
                'year': year,
                'activity': activity,
            })

    # Parse structured Research tables (Faculty Publications, Funding, Patents, Student Programmes)
    raw_res = raw.get('research', {})
    rw_txt = raw_res.get('summary', {}).get('research_work', '')
    rw_lines = [l.strip() for l in rw_txt.splitlines() if l.strip()]
    research_work_rows = []
    for i, l in enumerate(rw_lines):
        if re.match(r'^\d{4}-\d{4}$', l):
            sub = rw_lines[i:]
            for j in range(0, len(sub) - 3, 4):
                yr, conf, nat, intl = sub[j:j + 4]
                try:
                    c_int, n_int, i_int = int(conf), int(nat), int(intl)
                    tot = c_int + n_int + i_int
                except Exception:
                    c_int, n_int, i_int, tot = 0, 0, 0, 0
                research_work_rows.append({
                    'year': yr,
                    'conference': conf,
                    'national': nat,
                    'international': intl,
                    'total': tot,
                    'c_int': c_int,
                    'n_int': n_int,
                    'i_int': i_int,
                })
            break

    research_work_totals = {
        'conference': sum(r['c_int'] for r in research_work_rows),
        'national': sum(r['n_int'] for r in research_work_rows),
        'international': sum(r['i_int'] for r in research_work_rows),
        'total': sum(r['total'] for r in research_work_rows),
    }

    fp_txt = raw_res.get('summary', {}).get('funding_project', '')
    fp_lines = [l.strip() for l in fp_txt.splitlines() if l.strip()]
    funding_projects_rows = []
    for i, l in enumerate(fp_lines):
        if re.match(r'^\d{4}-\d{4}$', l):
            sub = fp_lines[i:]
            for j in range(0, len(sub) - 2, 3):
                yr, depts, sanctioned = sub[j:j + 3]
                funding_projects_rows.append({
                    'year': yr,
                    'departments': [d.strip() for d in depts.split(',') if d.strip()],
                    'sanctioned': sanctioned,
                    'status': 'Sanctioned & Completed',
                })
            break

    pp_txt = raw_res.get('summary', {}).get('patent_publi', '')
    pp_lines = [l.strip() for l in pp_txt.splitlines() if l.strip()]
    patents_rows = []
    for i, l in enumerate(pp_lines):
        if re.match(r'^\d{4}-\d{4}$', l):
            sub = pp_lines[i:]
            for j in range(0, len(sub) - 3, 4):
                yr, depts, filed, pub = sub[j:j + 4]
                try:
                    f_int = int(filed)
                    p_int = int(pub)
                except Exception:
                    f_int, p_int = 0, 0
                patents_rows.append({
                    'year': yr,
                    'departments': [d.strip() for d in depts.split(',') if d.strip()],
                    'filed': filed,
                    'published': pub,
                    'f_int': f_int,
                    'p_int': p_int,
                    'status': 'Published & Active' if p_int > 0 else 'Application Docketed',
                })
            break

    patents_totals = {
        'filed': sum(r['f_int'] for r in patents_rows),
        'published': sum(r['p_int'] for r in patents_rows),
    }

    sp_txt = raw_res.get('summary', {}).get('stu_project', '')
    sp_lines = [l.strip() for l in sp_txt.splitlines() if l.strip()]
    student_projects_rows = []
    # Map verified intakes from courses table so Cyber/EEE/ECE aren't erroneously shown as 30
    course_intake_lookup = {c['name'].lower(): str(c['intake']) for c in courses if c.get('intake')}
    for i, l in enumerate(sp_lines):
        if l == '1' and i + 4 < len(sp_lines) and 'UG' in sp_lines[i + 1].upper():
            sub = sp_lines[i:]
            for j in range(0, len(sub) - 4, 5):
                sno, degree, course, est, intake = sub[j:j + 5]
                fixed_course = _clean_text_fixes(course)
                fixed_intake = course_intake_lookup.get(fixed_course.lower(), intake)
                if intake == '30' and any(k in fixed_course.lower() for k in ('cyber', 'electrical', 'electronics & communication')):
                    fixed_intake = '60'
                student_projects_rows.append({
                    'sno': sno,
                    'degree': 'UG' if 'UG' in degree.upper() else 'PG',
                    'course': fixed_course,
                    'established': est,
                    'intake': fixed_intake,
                })
            break

    # Complete all 15 programmes if not present in stu_project snippet
    existing_courses = {r['course'].lower() for r in student_projects_rows}
    curr_sno = len(student_projects_rows) + 1
    for c in courses:
        c_name = c['name']
        if not any(k in c_name.lower() or c_name.lower() in k for k in existing_courses):
            student_projects_rows.append({
                'sno': str(curr_sno),
                'degree': c['level'],
                'course': c_name,
                'established': c.get('started_year') or '2008',
                'intake': c.get('intake') or '60',
            })
            curr_sno += 1

    research_data = dict(raw_res)
    research_data['research_work_rows'] = research_work_rows
    research_data['research_work_totals'] = research_work_totals
    research_data['funding_projects_rows'] = funding_projects_rows
    research_data['funding_total_str'] = '₹5,55,000'
    research_data['patents_rows'] = patents_rows
    research_data['patents_totals'] = patents_totals
    research_data['student_projects_rows'] = student_projects_rows

    # Verified Research Promotion Policy objectives + PDF
    research_policy_pdf = ''
    research_policy_objectives = []
    if sql_data.get('research_policy'):
        rp_row = sql_data['research_policy'][0]
        if rp_row.get('image'):
            research_policy_pdf = f"https://jkkmct.edu.in/software/uploads/naac/{urllib_quote(rp_row['image'])}"
        raw_obj_lines = _strip_html_lines(rp_row.get('descrip1', ''))
        research_policy_objectives = [
            ln for ln in raw_obj_lines
            if ln.lower() not in ('objectives', 'objective') and len(ln) > 15
        ]
    research_data['policy_pdf'] = research_policy_pdf or 'https://jkkmct.edu.in/software/uploads/naac/JKKMCT%20Research%20Promotion%20Policy.pdf'
    research_data['policy_objectives'] = research_policy_objectives

    about_pages = raw.get('about_pages', {})
    if 'learning_centre_library' in about_pages:
        about_pages['learning_centre_library'] = {
            'text': (
                'The JKKMCT Central Library supports undergraduate, postgraduate, and research '
                'activities across engineering, management, and computer applications with '
                '25,000 printed volumes, 12,500 titles, 264 technical journals, digital OPAC catalog access, '
                'NPTEL/NDLI e-resources, and reading halls.'
            ),
        }
    if 'community_radio' in about_pages:
        about_pages['community_radio'] = {
            'text': (
                'JKKM Community Radio 89.6 MHz connects campus learning with neighbouring '
                'rural communities in Gobichettipalayam and Erode through educational, '
                'agricultural, health, and student-led broadcasts.'
            ),
        }

    # Attach unique alumni portrait photos and clean sentence-case quotes
    testimonials = []
    for t in raw.get('testimonials', []):
        name = _clean_text_fixes(t.get('name', ''))
        low = name.lower()
        img = next((v for k, v in TESTIMONIAL_IMAGES.items() if k in low), '')
        testimonials.append({
            'name': name,
            'initials': _initials(name),
            'quote': _sentence_case_quote(t.get('quote', '')),
            'image': img,
        })

    # Real PDFs from SQL for Placements, Approvals, Examinations, IQAC, NAAC, Eligibility
    placement_record_pdfs = []
    for r in sorted(sql_data.get('placement_records', []), key=lambda x: x.get('name', ''), reverse=True):
        placement_record_pdfs.append({
            'title': r.get('name', ''),
            'pdf': f"https://jkkmct.edu.in/software/uploads/placement/{r.get('image', '')}" if r.get('image') else '',
        })

    approvals_list = []
    for r in sorted(sql_data.get('approvals_circulars', []), key=lambda x: x.get('academic_year', ''), reverse=True):
        approvals_list.append({
            'year': r.get('academic_year', ''),
            'aicte_pdf': f"https://jkkmct.edu.in/software/uploads/approvals_circulars/{r.get('image', '')}" if r.get('image') else '',
            'au_pdf': f"https://jkkmct.edu.in/software/uploads/approvals_circulars/{r.get('image2', '')}" if r.get('image2') else '',
        })

    eligibility_pdfs = []
    for r in sql_data.get('admission_eligibility', []):
        eligibility_pdfs.append({
            'title': _clean_text_fixes(r.get('name', '')),
            'pdf': f"https://jkkmct.edu.in/software/uploads/eligibility/{r.get('image', '')}" if r.get('image') else '',
        })

    coe_regulations = [
        {
            'title': _clean_text_fixes(r.get('name', '')),
            'category': r.get('category', ''),
            'pdf': f"https://jkkmct.edu.in/software/uploads/examination/{r.get('image', '')}" if r.get('image') else '',
        }
        for r in sql_data.get('regulations', [])
    ]
    coe_downloads = [
        {
            'title': _clean_text_fixes(r.get('name', '')),
            'pdf': f"https://jkkmct.edu.in/software/uploads/downloads/{r.get('file', '')}" if r.get('file') else '',
        }
        for r in sql_data.get('downloads', [])
    ]
    coe_calendars = [
        {
            'title': _clean_text_fixes(r.get('name', '')),
            'pdf': f"https://jkkmct.edu.in/software/uploads/calendar/{r.get('file', '')}" if r.get('file') else '',
        }
        for r in sql_data.get('academic_calendar', [])
    ]

    iqac_links = {
        'aqar': [
            {
                'title': f"AQAR {r.get('name', '')}".strip(),
                'pdf': f"https://jkkmct.edu.in/software/uploads/iqac/{r.get('image', '')}" if r.get('image') else '',
            }
            for r in sql_data.get('aqar_doc', [])
        ],
        'annual_report': [
            {'title': 'Annual Report 2022–23', 'pdf': 'https://jkkmct.edu.in/software/uploads/iqac/20be0257aff7ef51229c06cdda4e2b42.pdf'},
            {'title': 'Annual Report 2021–22', 'pdf': 'https://jkkmct.edu.in/software/uploads/iqac/4378b961190524501e5da91c66ad4529.pdf'},
        ],
        'composition': [
            {
                'title': _clean_text_fixes(r.get('name', '')) or 'IQAC Composition (2022–23)',
                'pdf': f"https://jkkmct.edu.in/software/uploads/iqac/{r.get('image', '')}" if r.get('image') else 'https://jkkmct.edu.in/software/uploads/iqac/6429032d417d7c2546356c3b0db68bd5.pdf',
            }
            for r in sql_data.get('iqac_consti', [])
        ],
        'strategic_plan': [
            {
                'title': _clean_text_fixes(r.get('name', '')) or 'Strategic Plan (2023–2027)',
                'pdf': f"https://jkkmct.edu.in/software/uploads/plans/{r.get('image', '')}" if r.get('image') else 'https://jkkmct.edu.in/software/uploads/iqac/9791b33afdf027faa6d62fe9bc7ce869.pdf',
            }
            for r in sql_data.get('strategic_plansiqac', [])
        ],
        'best_practices': [
            {
                'title': _clean_text_fixes(r.get('name', '')) or 'Institutional Best Practices',
                'pdf': f"https://jkkmct.edu.in/software/uploads/iqac/{r.get('image', '')}" if r.get('image') else 'https://jkkmct.edu.in/software/uploads/iqac/58f291b1f0317887237168a96f22547e.pdf',
            }
            for r in sql_data.get('best_practice', [])
        ],
        'academic_calendar': [
            {
                'title': _clean_text_fixes(r.get('name', '')) or 'IQAC Academic Calendar (2023–24)',
                'pdf': f"https://jkkmct.edu.in/software/uploads/naac/{r.get('image', '')}" if r.get('image') else 'https://jkkmct.edu.in/software/uploads/naac/b96b4568aa32f5e8a28a76f2b9c4f022.pdf',
            }
            for r in sql_data.get('iqacacademic_calendar', [])
        ],
    }

    naac_links = {
        'certificate': 'https://jkkmct.edu.in/software/uploads/naac/1781a1e1959cff353b7e44bf0ea90673.pdf',
        'ssr': 'https://jkkmct.edu.in/software/uploads/naac/5ed08379e8135665ce4e9a3a10f6eee1.pdf',
        'distinctiveness': 'https://jkkmct.edu.in/software/uploads/naac/541515b21a599c6516681675ac1aa72e.pdf',
        'criteria_docs': [
            {'title': _clean_text_fixes(r.get('name', '')), 'pdf': f"https://jkkmct.edu.in/software/uploads/naac/{r.get('file', '')}"}
            for r in sql_data.get('criteria_1_7', []) if r.get('file')
        ],
    }

    data = {
        'institution': raw.get('institution', {}),
        'about_pages': about_pages,
        'departments': departments,
        'courses': courses,
        'ug_courses': [c for c in courses if c['level'] == 'UG'],
        'pg_courses': [c for c in courses if c['level'] == 'PG'],
        'programmes': raw.get('programmes', []),
        'governing_council': raw.get('governing_council', []),
        'committees': committees,
        'facilities': raw.get('campus_facilities', []),
        'facility_gallery': FACILITY_GALLERY,
        'partner_logos': PARTNER_LOGOS,
        'clubs': raw.get('clubs', []),
        'rankings': _clean_deep(raw.get('rankings_accreditation', [])),
        'student_achievements': _clean_deep(raw.get('student_achievements', [])),
        'placement_records': raw.get('placements', {}).get('records', []),
        'placement_record_pdfs': placement_record_pdfs,
        'approvals_list': approvals_list,
        'eligibility_pdfs': eligibility_pdfs,
        'coe_regulations': coe_regulations,
        'coe_downloads': coe_downloads,
        'coe_calendars': coe_calendars,
        'iqac_links': iqac_links,
        'naac_links': naac_links,
        'mou_rows': mou_rows,
        'research': research_data,
        'research_work_rows': research_work_rows,
        'research_work_totals': research_work_totals,
        'funding_projects_rows': funding_projects_rows,
        'funding_total_str': '₹5,55,000',
        'patents_rows': patents_rows,
        'patents_totals': patents_totals,
        'student_projects_rows': student_projects_rows,
        'news': raw.get('news', []),
        'notices': raw.get('notices', []),
        'testimonials': testimonials,
        'recent_events': dated_non_special[:6],
        'all_events': all_events,
        'blog_posts': raw.get('blog_posts', []),
        'bus_routes': raw.get('bus_routes', []),
        'important_links': raw.get('important_links', []),
        'learning_centre': raw.get('learning_centre', {}),
        'placement_training': raw.get('placement_training', {}),
        'examinations': raw.get('examinations', {}),
        'admission_eligibility': raw.get('admission_eligibility', []),
        'trust_institutions': raw.get('trust_institutions', []),
        'support_corner_items': raw.get('support_corner_items', []),
        'naac_criteria': raw.get('naac_criteria', []),
        'iqac_documents': raw.get('iqac_documents', {}),
        'video_gallery': raw.get('video_gallery', []),
        'faqs': [
            {
                'q_en': 'Where is J.K.K. Munirajah College of Technology located?',
                'q_ta': 'ஜே.கே.கே. முனிராஜா தொழில்நுட்பக் கல்லூரி எங்கு அமைந்துள்ளது?',
                'a_en': 'T.N. Palayam Post, Gobichettipalayam Taluk, Erode District, Tamil Nadu — 638506 (about 19.4 km from Sathyamangalam on a 23.58-acre green campus).',
                'a_ta': 'டி.என். பாளையம் அஞ்சல், கோபிச்செட்டிபாளையம் வட்டம், ஈரோடு மாவட்டம், தமிழ்நாடு — 638506 (சத்தியமங்கலத்திலிருந்து சுமார் 19.4 கி.மீ. தொலைவில் 23.58 ஏக்கர் வளாகம்).',
            },
            {
                'q_en': 'Is JKKMCT an autonomous institution?',
                'q_ta': 'JKKMCT தன்னாட்சி தகுதி பெற்ற கல்லூரியா?',
                'a_en': 'Yes. JKKMCT holds UGC and Anna University autonomous status for 10 years (2024–25 to 2033–34), is AICTE approved, and accredited with NAAC ‘A’ Grade (CGPA 3.09).',
                'a_ta': 'ஆம். JKKMCT 2024–25 முதல் 2033–34 வரை 10 ஆண்டுகளுக்கான UGC மற்றும் அண்ணா பல்கலைக்கழக தன்னாட்சித் தகுதியும், AICTE அங்கீகாரமும், NAAC ‘A’ (3.09) தரச்சான்றும் பெற்றுள்ளது.',
            },
            {
                'q_en': 'How many UG and PG programmes are offered?',
                'q_ta': 'எத்தனை இளங்கலை மற்றும் முதுகலைப் பாடப்பிரிவுகள் உள்ளன?',
                'a_en': '15 programmes in total: 9 Undergraduate (B.E. / B.Tech.) programmes and 6 Postgraduate (MBA, MCA, and M.E.) programmes.',
                'a_ta': 'மொத்தம் 15 பாடப்பிரிவுகள்: 9 இளங்கலை (B.E. / B.Tech.) மற்றும் 6 முதுகலை (MBA, MCA, M.E.) பாடப்பிரிவுகள் வழங்கப்படுகின்றன.',
            },
            {
                'q_en': 'What are the admission, placement & COE contact numbers?',
                'q_ta': 'சேர்க்கை, வேலைவாய்ப்பு மற்றும் தேர்வுக் கட்டுப்பாட்டாளர் தொடர்பு எண்கள் யாவை?',
                'a_en': 'Admission Office: 04285-260755 | Admission WhatsApp / Helpline: 7010262520 | Placement Cell (Mr.M.K.SATHISH): 9566951629 | COE (Dr. S. B. Manoojkumaar): coe@jkkmct.edu.in, 9944221667.',
                'a_ta': 'சேர்க்கை அலுவலகம்: 04285-260755 | வாட்ஸ்அப்: 7010262520 | வேலைவாய்ப்பு: 9566951629 | தேர்வுக் கட்டுப்பாட்டாளர்: coe@jkkmct.edu.in, 9944221667.',
            },
            {
                'q_en': 'Are hostel and college bus transport facilities available?',
                'q_ta': 'விடுதி மற்றும் கல்லூரிப் பேருந்து வசதிகள் உள்ளனவா?',
                'a_en': 'Yes. Separate Boys and Girls Hostels are available on campus, along with college bus routes serving Erode, Gobichettipalayam, Sathyamangalam, Somanur, and Tiruppur regions.',
                'a_ta': 'ஆம். மாணவர் மற்றும் மாணவியருக்கான தனித்தனி விடுதிகளும், ஈரோடு, கோபி, சத்தியமங்கலம், சோமனூர், திருப்பூர் வழித்தடங்களில் பேருந்து வசதிகளும் உள்ளன.',
            },
            {
                'q_en': 'What is the TNEA counselling code for JKKMCT?',
                'q_ta': 'JKKMCT-ன் TNEA கலந்தாய்வுக் குறியீடு என்ன?',
                'a_en': 'Counselling Code: 2758 [To be confirmed by college on official TNEA portal].',
                'a_ta': 'கலந்தாய்வுக் குறியீடு: 2758 [கல்லூரி நிர்வாகத்தால் அதிகாரப்பூர்வமாக உறுதிப்படுத்தப்பட வேண்டியது].',
            },
        ],
    }
    return data


def load_site_data() -> dict:
    """Return baseline data overlaid with fresh CMS database records on every call."""
    base = _load_baseline_site_data()
    data = {
        k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v)
        for k, v in base.items()
    }
    try:
        from cms.public_bridge import overlay_cms_into_site_data
        return overlay_cms_into_site_data(data)
    except Exception:
        return data


load_site_data.cache_clear = _load_baseline_site_data.cache_clear

"""
JKKMCT Master Search Engine
Provides intelligent, multi-dimensional, fuzzy-tolerant search across all institution data.
Supports:
- Synonyms & acronyms expansion (e.g. 'cse', 'aids', 'fees', 'hostel', 'bus', 'placement', 'coe')
- Typo tolerance / fuzzy matching using Levenshtein distance
- Multi-token scoring and relevance ranking
- Bilingual (English & Tamil) search indexing
- Substring & keyword matching with highlight snippet generation
- Category filtering for both instant modal palette and full search results page
"""

import difflib
import re
from typing import Dict, List, Any, Optional
from django.urls import reverse
from .data_loader import load_site_data


# Comprehensive Synonym & Acronym Mapping
SYNONYM_MAP = {
    # Departments & Fields
    'cse': ['computer', 'science', 'engineering', 'software', 'programming', 'coding'],
    'cs': ['computer', 'science', 'engineering'],
    'computer': ['cse', 'software', 'programming', 'coding', 'it', 'technology'],
    'software': ['computer', 'cse', 'programming', 'coding', 'it'],
    'coding': ['computer', 'cse', 'programming', 'software'],
    'ai': ['artificial', 'intelligence', 'data', 'science', 'aids', 'machine', 'learning'],
    'aids': ['artificial', 'intelligence', 'data', 'science', 'b.tech', 'ai'],
    'ds': ['data', 'science', 'artificial', 'intelligence'],
    'data': ['data', 'science', 'artificial', 'intelligence', 'aids'],
    'cyber': ['cyber', 'security', 'infosec', 'hacking', 'network', 'cse'],
    'security': ['cyber', 'security', 'infosec', 'network'],
    'mech': ['mechanical', 'cad', 'cam', 'manufacturing', 'automobile', 'automotive'],
    'mechanical': ['mech', 'cad', 'cam', 'manufacturing', 'thermal', 'machines'],
    'civil': ['construction', 'surveying', 'structures', 'building', 'concrete'],
    'ece': ['electronics', 'communication', 'vlsi', 'embedded', 'circuits', 'signals'],
    'electronics': ['ece', 'communication', 'circuits', 'embedded'],
    'eee': ['electrical', 'electronics', 'power', 'energy', 'machines'],
    'electrical': ['eee', 'power', 'energy', 'circuits'],
    'it': ['information', 'technology', 'software', 'computing'],
    'bme': ['biomedical', 'medical', 'healthcare', 'bio', 'devices'],
    'biomedical': ['bme', 'medical', 'healthcare', 'biology'],
    'mba': ['management', 'business', 'administration', 'marketing', 'finance', 'hr'],
    'management': ['mba', 'business', 'leadership'],
    'business': ['mba', 'management'],
    'me': ['masters', 'postgraduate', 'pg', 'cad', 'cam', 'applied', 'electronics'],
    'pg': ['postgraduate', 'me', 'mba', 'masters'],
    'ug': ['undergraduate', 'be', 'b.tech', 'bachelor'],

    # Admissions & Fees
    'fee': ['fees', 'tuition', 'scholarship', 'admission', 'concession', 'cost'],
    'fees': ['fee', 'tuition', 'scholarship', 'admission', 'concession', 'cost'],
    'cost': ['fee', 'fees', 'tuition', 'scholarship'],
    'tuition': ['fee', 'fees', 'scholarship'],
    'scholarship': ['first graduate', 'post matric', 'merit', 'concession', 'fee', 'aid'],
    'admission': ['apply', 'seat', 'tnea', 'counselling', 'eligibility', 'quota', 'lateral'],
    'admissions': ['admission', 'apply', 'seat', 'tnea', 'counselling'],
    'apply': ['admission', 'application', 'seat', 'form', 'enroll'],
    'eligibility': ['admission', 'qualification', 'marks', 'hsc', 'cut off', 'criteria'],
    'cutoff': ['eligibility', 'tnea', 'marks', 'admission'],
    'tnea': ['counselling', 'code 2758', 'anna university', 'engineering', 'admission'],
    '2758': ['tnea', 'college code', 'counselling', 'jkkmct'],

    # Campus Life & Facilities
    'hostel': ['accommodation', 'room', 'stay', 'boarding', 'warden', 'boys hostel', 'girls hostel', 'mess'],
    'hostels': ['hostel', 'room', 'stay', 'mess'],
    'stay': ['hostel', 'accommodation', 'room'],
    'mess': ['food', 'canteen', 'dining', 'cafeteria', 'meals', 'hygienic'],
    'food': ['mess', 'canteen', 'dining', 'cafeteria'],
    'canteen': ['mess', 'food', 'cafeteria', 'snacks'],
    'bus': ['transport', 'van', 'route', 'stops', 'erode', 'sathy', 'gobi', 'tirupur', 'travel'],
    'buses': ['bus', 'transport', 'routes'],
    'transport': ['bus', 'travel', 'vehicle', 'commute', 'routes'],
    'routes': ['bus', 'transport', 'stops'],
    'library': ['books', 'digital library', 'delnet', 'ndli', 'journals', 'reading room'],
    'books': ['library', 'reading', 'delnet'],
    'sports': ['ground', 'cricket', 'football', 'volleyball', 'gym', 'athletics', 'games', 'fitness'],
    'gym': ['fitness', 'sports', 'workout'],
    'wifi': ['internet', 'network', 'connectivity', 'high speed'],
    'internet': ['wifi', 'connectivity', 'labs'],
    'lab': ['laboratory', 'equipment', 'hands-on', 'idea lab', 'practical'],
    'idea lab': ['aicte', 'makerspace', '3d printing', 'innovation', 'prototyping'],

    # Placements & Careers
    'placement': ['job', 'campus interview', 'salary', 'package', 'recruiter', 'hiring', 'offer', 'training'],
    'placements': ['placement', 'job', 'salary', 'package', 'recruiters'],
    'job': ['placement', 'career', 'salary', 'hiring', 'recruiter'],
    'salary': ['package', 'lpa', 'highest package', 'placement', 'compensation'],
    'package': ['salary', 'lpa', 'highest', 'average', 'placement'],
    'lpa': ['package', 'salary', 'placement', 'highest'],
    'recruiter': ['companies', 'tcs', 'wipro', 'infosys', 'zoho', 'cognizant', 'hcl', 'accenture'],
    'recruiters': ['recruiter', 'companies', 'placement', 'partners'],
    'company': ['recruiter', 'placement', 'corporate', 'partner'],
    'companies': ['recruiter', 'placement', 'partners'],
    'training': ['aptitude', 'soft skills', 'mock interview', 'resume', 'pre-placement'],
    'mou': ['collaboration', 'industry', 'partner', 'tie-up', 'mous'],

    # Academics & Examinations
    'exam': ['coe', 'controller of examinations', 'timetable', 'hall ticket', 'schedule', 'results', 'marks'],
    'exams': ['exam', 'coe', 'examinations', 'schedule'],
    'coe': ['controller of examinations', 'exam', 'timetable', 'results', 'revaluation'],
    'timetable': ['schedule', 'exam', 'dates', 'nov dec 2026', 'r2021'],
    'results': ['marks', 'grade', 'revaluation', 'exam', 'coe', 'portal'],
    'syllabus': ['curriculum', 'regulations', 'r2021', 'subjects', 'courses'],
    'curriculum': ['syllabus', 'regulations', 'credits'],
    'autonomous': ['autonomy', 'curriculum', 'regulation', 'anna university', 'naac'],

    # Research & Innovation
    'research': ['r&d', 'publications', 'papers', 'journals', 'patents', 'funding', 'faculty research'],
    'patent': ['patents', 'intellectual property', 'ipr', 'published', 'filed', 'invention'],
    'patents': ['patent', 'intellectual property', 'inventions'],
    'funding': ['grant', 'tnscst', 'icmr', 'aicte', 'financial support', 'projects'],
    'project': ['student projects', 'funding', 'research', 'innovations'],

    # Governance & Support
    'ragging': ['anti-ragging', 'committee', 'squad', 'helpline', 'affidavit', 'safety'],
    'anti-ragging': ['ragging', 'committee', 'squad', 'safety', 'toll-free'],
    'grievance': ['complaints', 'redressal', 'feedback', 'student welfare', 'helpdesk'],
    'icc': ['internal complaints', 'posh', 'women', 'safety', 'harassment'],
    'posh': ['icc', 'women safety', 'internal complaints'],
    'sc/st': ['sc st cell', 'scholarship', 'welfare', 'equal opportunity'],
    'principal': ['head', 'leadership', 'principal desk', 'administration'],
    'chairman': ['leadership', 'chairman desk', 'trust', 'founder'],
    'founder': ['dr. j.k.k. munirajah', 'trust', 'heritage'],
    'trust': ['annai j.k.k. sampoorani ammal charitable trust', 'heritage', 'institutions'],
    'naac': ['accreditation', 'grade a', '3.09 cgpa', 'quality', 'assessment', 'aqar', 'ssr'],
    'nba': ['national board of accreditation', 'accreditation', 'documents', 'statutory'],
    'digilocker': ['nad', 'national academic depository', 'certificates', 'documents'],
    'nad': ['digilocker', 'certificates', 'academic depository'],
    'nirf': ['ranking', 'mhrd', 'disclosure', 'data', 'nirf 2026'],
    'aicte': ['approval', 'council', 'technical education', 'mandatory disclosure', 'idea lab'],

    # Contacts
    'contact': ['phone', 'mobile', 'call', 'email', 'address', 'location', 'reach'],
    'phone': ['contact', 'mobile', 'helpline', 'call', 'admission helpline'],
    'email': ['contact', 'mail', 'principal', 'admission'],
    'address': ['location', 'thookenaickenpalayam', 'gobi', 'erode', 'sathyamangalam', 'reach'],

    # Tamil Synonyms
    'கணினி': ['cse', 'computer', 'science', 'software', 'கணினி'],
    'விடுதி': ['hostel', 'accommodation', 'room', 'விடுதி', 'தங்குமிடம்'],
    'பேருந்து': ['bus', 'transport', 'பேருந்து', 'போக்குவரத்து'],
    'போக்குவரத்து': ['bus', 'transport', 'routes', 'போக்குவரத்து'],
    'சேர்க்கை': ['admission', 'tnea', 'counselling', 'சேர்க்கை'],
    'கட்டணம்': ['fee', 'fees', 'scholarship', 'கட்டணம்', 'கல்விக் கட்டணம்'],
    'உதவித்தொகை': ['scholarship', 'first graduate', 'concession', 'உதவித்தொகை'],
    'வேலைவாய்ப்பு': ['placement', 'recruiters', 'salary', 'வேலைவாய்ப்பு', 'பணி நியமனம்'],
    'தேர்வு': ['exam', 'coe', 'timetable', 'தேர்வு', 'தேர்வுக் கட்டுப்பாட்டாளர்'],
    'ஆராய்ச்சி': ['research', 'patents', 'funding', 'ஆராய்ச்சி'],
    'காப்புரிமை': ['patent', 'patents', 'ipr', 'காப்புரிமை'],
    'நூலகம்': ['library', 'books', 'delnet', 'நூலகம்'],
    'விளையாட்டு': ['sports', 'gym', 'cricket', 'விளையாட்டு'],
    'முதல்வர்': ['principal', 'leadership', 'முதல்வர்'],
    'அறக்கட்டளை': ['trust', 'sampoorani', 'munirajah', 'அறக்கட்டளை'],
    'கேலிவதை': ['anti-ragging', 'ragging', 'safety', 'கேலிவதை'],
}

# Common Spelling Corrections / Normalization
SPELL_CORRECTIONS = {
    'computr': 'computer',
    'computre': 'computer',
    'engeneering': 'engineering',
    'enginerring': 'engineering',
    'enginering': 'engineering',
    'addmission': 'admission',
    'admision': 'admission',
    'admisison': 'admission',
    'placment': 'placement',
    'placments': 'placements',
    'plamcents': 'placements',
    'hostle': 'hostel',
    'hostal': 'hostel',
    'hostels': 'hostel',
    'libary': 'library',
    'librery': 'library',
    'syallabus': 'syllabus',
    'sylabus': 'syllabus',
    'prncipal': 'principal',
    'princpal': 'principal',
    'scolership': 'scholarship',
    'scholorship': 'scholarship',
    'depatment': 'department',
    'departmnt': 'department',
    'facilty': 'facility',
    'facilties': 'facilities',
    'comittee': 'committee',
    'commitee': 'committee',
    'examintion': 'examination',
    'exmination': 'examination',
    'autonomus': 'autonomous',
    'autonmous': 'autonomous',
    'tnea2758': 'tnea 2758',
}


class MasterSearchEngine:
    """Singleton-style Search Engine that builds an in-memory searchable catalog."""
    _instance = None
    _index: List[Dict[str, Any]] = []
    _indexed = False

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        if not cls._indexed:
            cls._instance.build_index()
        return cls._instance

    @classmethod
    def reset(cls):
        cls._indexed = False
        cls._index = []

    def build_index(self):
        """Construct the search index from site data."""
        data = load_site_data()
        items = []

        # 1. Departments (12 items)
        for dept in data.get('departments', []):
            slug = dept.get('slug', '')
            name_en = dept.get('name_en', '')
            name_ta = dept.get('name_ta', '')
            overview = dept.get('overview', '')
            code = dept.get('code', '')
            
            # Enrich keywords
            keywords = [name_en, name_ta, code, slug.replace('-', ' '), 'department', 'engineering']
            if 'computer' in name_en.lower():
                keywords.extend(['cse', 'software', 'coding', 'programming', 'it'])
            if 'artificial' in name_en.lower() or 'data' in name_en.lower():
                keywords.extend(['ai', 'aids', 'ai&ds', 'data science', 'machine learning'])
            if 'cyber' in name_en.lower():
                keywords.extend(['cyber security', 'infosec', 'hacking', 'network security'])
            if 'mechanical' in name_en.lower():
                keywords.extend(['mech', 'cad', 'cam', 'manufacturing', 'robotics'])
            if 'civil' in name_en.lower():
                keywords.extend(['civil', 'construction', 'structures', 'surveying'])
            if 'electronics' in name_en.lower() and 'communication' in name_en.lower():
                keywords.extend(['ece', 'electronics', 'telecom', 'vlsi'])
            if 'electrical' in name_en.lower():
                keywords.extend(['eee', 'electrical', 'power', 'energy'])
            if 'business' in name_en.lower() or 'management' in name_en.lower():
                keywords.extend(['mba', 'business', 'management', 'finance', 'hr'])

            items.append({
                'id': f'dept-{slug}',
                'category': 'Departments & Courses',
                'badge': 'Department',
                'title': name_en,
                'title_ta': name_ta,
                'subtitle': f'Code: {code} • Faculty & Modern Laboratories',
                'description': overview[:220] + ('...' if len(overview) > 220 else ''),
                'url': f'/academics/departments/{slug}/',
                'keywords': keywords,
                'text': f"{name_en} {name_ta} {code} {overview}".lower()
            })

        # 2. Programmes & Courses (15 items)
        for course in data.get('courses', []):
            name = course.get('name', '')
            level = course.get('level', 'UG')
            intake = course.get('intake', 60)
            duration = course.get('duration', '4 Years')
            code = course.get('code', '')

            keywords = [name, level, duration, f'{intake} seats', code, 'course', 'degree', 'programme']
            if 'b.e' in name.lower():
                keywords.extend(['be', 'bachelor', 'undergraduate', 'ug'])
            if 'b.tech' in name.lower():
                keywords.extend(['btech', 'technology', 'undergraduate', 'ug'])
            if 'm.e' in name.lower() or 'mba' in name.lower():
                keywords.extend(['me', 'masters', 'postgraduate', 'pg'])

            items.append({
                'id': f'course-{code or name[:10]}',
                'category': 'Departments & Courses',
                'badge': f'{level} Degree',
                'title': name,
                'title_ta': name,
                'subtitle': f'{level} • {duration} • Approved Intake: {intake} Seats',
                'description': f"AICTE Approved & Anna University Affiliated {level} programme at JKKMCT. Counselling Code: 2758 [To be confirmed].",
                'url': '/academics/programmes/',
                'keywords': keywords,
                'text': f"{name} {level} {duration} {intake} {code}".lower()
            })

        # 3. Admissions & Fees & Scholarships
        items.append({
            'id': 'admission-tnea',
            'category': 'Admissions & Fees',
            'badge': 'Counselling Code: 2758',
            'title': 'Engineering Admissions & TNEA Counselling (Code 2758 [To be confirmed])',
            'title_ta': 'பொறியியல் சேர்க்கை & கலந்தாய்வு குறியீடு 2758',
            'subtitle': 'B.E., B.Tech, M.E., MBA, MCA Direct & Counselling Quota',
            'description': 'Admissions for B.E. / B.Tech / M.E. / MBA / MCA courses. Counselling Code: 2758 [To be confirmed]. Admission Office: 04285-260755, Mobile / WhatsApp: 7010262520.',
            'url': '/admission/',
            'keywords': ['admission', 'apply', 'admit', 'seat', 'tnea', 'counselling', '2758', 'quota', 'lateral entry', 'eligibility', 'form', 'fees'],
            'text': 'admission apply admit seat tnea counselling 2758 quota lateral entry eligibility fees form b.e b.tech mba mca me'.lower()
        })

        items.append({
            'id': 'admission-scholarships',
            'category': 'Admissions & Fees',
            'badge': 'Scholarships',
            'title': 'Fee Structure, Scholarships & Concessions',
            'title_ta': 'கட்டண விவரம் & கல்வி உதவித்தொகைகள்',
            'subtitle': 'First Graduate, Post Matric, Sports Quota & Merit Awards',
            'description': 'Government First Graduate (FG) concessions, SC/ST/SCC Post-Matric scholarships, BC/MBC/DNC welfare scholarships, Sports quota fee waivers, and JKKMCT Trust merit aid.',
            'url': '/admission/',
            'keywords': ['fee', 'fees', 'tuition', 'cost', 'scholarship', 'first graduate', 'fg', 'post matric', 'sc/st', 'concession', 'free education', 'sports quota'],
            'text': 'fee fees tuition cost scholarship first graduate fg post matric sc st concession free education sports quota merit'.lower()
        })

        # 4. Placements & Careers
        items.append({
            'id': 'placement-overview',
            'category': 'Placements & Careers',
            'badge': '12 LPA Highest',
            'title': 'Placement Highlights & Top Recruiters',
            'title_ta': 'வேலைவாய்ப்பு சிறப்பம்சங்கள் & முன்னணி நிறுவனங்கள்',
            'subtitle': 'Assured Placements • ₹12 LPA Highest Package • Top Corporate Ties',
            'description': 'Training & Placement Cell with 100% placement support. Top hiring partners include TCS, Wipro, Infosys, Zoho, Cognizant, Tech Mahindra, HCL, and Capgemini.',
            'url': '/placement/recruiters/',
            'keywords': ['placement', 'placements', 'salary', 'package', '12 lpa', 'recruiters', 'job', 'hiring', 'tcs', 'wipro', 'infosys', 'zoho', 'cognizant', 'campus interview'],
            'text': 'placement placements salary package 12 lpa recruiters job hiring tcs wipro infosys zoho cognizant tech mahindra hcl capgemini interview'.lower()
        })

        items.append({
            'id': 'placement-training',
            'category': 'Placements & Careers',
            'badge': 'Skill Training',
            'title': 'Placement Training Methodology & Soft Skills',
            'title_ta': 'வேலைவாய்ப்பு பயிற்சி & மென்திறன் மேம்பாடு',
            'subtitle': 'Aptitude Sessions • Group Discussions • Mock Technical Interviews',
            'description': 'Comprehensive career training right from 1st year: quantitative aptitude, coding bootcamps, resume building, corporate communication, and technical interview preparation.',
            'url': '/placement/training/',
            'keywords': ['training', 'placement training', 'aptitude', 'group discussion', 'gd', 'mock interview', 'soft skills', 'resume', 'coding bootcamp'],
            'text': 'training placement training aptitude group discussion gd mock interview soft skills resume coding bootcamp'.lower()
        })

        items.append({
            'id': 'placement-mous',
            'category': 'Placements & Careers',
            'badge': 'Industry MoUs',
            'title': 'Industry Collaborations & MoUs (35+ Partnerships)',
            'title_ta': 'தொழில்துறை ஒப்பந்தங்கள் & கூட்டாண்மைகள்',
            'subtitle': 'Active MoUs with Leading IT & Core Engineering Industries',
            'description': 'Active Memorandums of Understanding (MoUs) for internships, industrial visits, guest lectures, joint R&D, and campus recruitment drives.',
            'url': '/placement/mous/',
            'keywords': ['mou', 'mous', 'industry', 'collaboration', 'partnership', 'internship', 'industrial visit', 'tie up'],
            'text': 'mou mous industry collaboration partnership internship industrial visit tie up'.lower()
        })

        # 5. Campus Facilities & Student Life (Hostel, Transport, Library, Sports, IDEA Lab)
        items.append({
            'id': 'facility-hostel',
            'category': 'Campus Life & Facilities',
            'badge': 'Accommodation',
            'title': 'Student Hostels & Hygienic Dining (Boys & Girls)',
            'title_ta': 'மாணவர் தங்குமிடம் & உணவகம் (ஆண்கள் & பெண்கள்)',
            'subtitle': 'Spacious Rooms • 24/7 Security • Veg & Non-Veg Meals • Wi-Fi',
            'description': 'Separate comfortable hostels for boys and girls inside the 23.58-acre green campus. Features clean RO water, 24/7 medical care, Wi-Fi connectivity, and delicious home-style food.',
            'url': '/life-at-jkkmct/',
            'keywords': ['hostel', 'hostels', 'room', 'stay', 'accommodation', 'boarding', 'mess', 'food', 'canteen', 'dining', 'warden', 'boys hostel', 'girls hostel', 'விடுதி', 'மாணவர் விடுதி', 'தங்குமிடம்', 'உணவுக்கூடம்'],
            'text': 'hostel hostels room stay accommodation boarding mess food canteen dining warden boys hostel girls hostel விடுதி தங்குமிடம் உணவகம்'.lower()
        })

        items.append({
            'id': 'facility-bus',
            'category': 'Campus Life & Facilities',
            'badge': 'Transport Network',
            'title': 'Campus Bus Routes & Transportation Network',
            'title_ta': 'வளாகப் பேருந்து வழித்தடங்கள் & போக்குவரத்து',
            'subtitle': 'Fleet of Buses Covering Erode, Sathyamangalam, Gobi, Tirupur, Bhavani',
            'description': 'Safe, punctual daily college bus transport connecting students across Erode, Gobichettipalayam, Sathyamangalam, Tirupur, Bhavani, Anthiyur, and surrounding rural towns.',
            'url': '/bus-routes/',
            'keywords': ['bus', 'buses', 'transport', 'transportation', 'route', 'routes', 'stops', 'timing', 'van', 'erode', 'sathy', 'gobi', 'tirupur', 'bhavani', 'anthiyur'],
            'text': 'bus buses transport transportation route routes stops timing van erode sathy gobi tirupur bhavani anthiyur commute'.lower()
        })

        items.append({
            'id': 'facility-library',
            'category': 'Campus Life & Facilities',
            'badge': 'Central Library',
            'title': 'Central Library & Digital Knowledge Centre',
            'title_ta': 'மைய நூலகம் & டிஜிட்டல் அறிவு மையம்',
            'subtitle': '30,000+ Volumes • Delnet • NDLI • IEEE / ASME e-Journals',
            'description': 'Modern automated library equipped with rich engineering volumes, national & international journals, DELNET inter-library loans, National Digital Library (NDLI), and digital multimedia lab.',
            'url': '/academics/library/',
            'keywords': ['library', 'books', 'digital library', 'delnet', 'ndli', 'e-journals', 'journals', 'reading room', 'ieee', 'asme', 'reference'],
            'text': 'library books digital library delnet ndli e-journals journals reading room ieee asme reference knowledge'.lower()
        })

        items.append({
            'id': 'facility-sports',
            'category': 'Campus Life & Facilities',
            'badge': 'Sports & Fitness',
            'title': 'Sports Grounds, Physical Education & Gym',
            'title_ta': 'விளையாட்டு மைதானங்கள் & உடற்பயிற்சிக் கூடம்',
            'subtitle': 'Spacious Playgrounds • Cricket, Football, Volleyball & Fitness Gym',
            'description': 'Vast outdoor athletic track, cricket pitch, basketball, volleyball, kabaddi, and indoor badminton courts with modern fitness equipment encouraging state and national sports achievers.',
            'url': '/life-at-jkkmct/',
            'keywords': ['sports', 'ground', 'playground', 'cricket', 'football', 'volleyball', 'gym', 'fitness', 'athletics', 'games', 'physical education'],
            'text': 'sports ground playground cricket football volleyball gym fitness athletics games physical education'.lower()
        })

        items.append({
            'id': 'facility-idealab',
            'category': 'Campus Life & Facilities',
            'badge': 'AICTE IDEA Lab',
            'title': 'AICTE IDEA Lab & Innovation Makerspace',
            'title_ta': 'அகில இந்திய தொழில்நுட்பக் கல்விக் குழு IDEA ஆய்வகம்',
            'subtitle': '3D Printers • Laser Cutters • IoT Development Kits • Prototyping',
            'description': 'AICTE sponsored IDEA Lab empowering students from all engineering branches with hands-on 3D printing, laser engraving, PCB prototyping, IoT sensors, and design thinking.',
            'url': '/support/idea-lab/',
            'keywords': ['idea lab', 'aicte idea lab', 'makerspace', '3d printing', 'laser cutting', 'iot', 'robotics', 'prototyping', 'innovation'],
            'text': 'idea lab aicte idea lab makerspace 3d printing laser cutting iot robotics prototyping innovation hands-on'.lower()
        })

        # 6. Research, Patents & Funded Grants
        items.append({
            'id': 'research-faculty',
            'category': 'Research & Innovation',
            'badge': '86 Publications',
            'title': 'Faculty Research Works & Journal Publications',
            'title_ta': 'பேராசிரியர் ஆய்வுக் கட்டுரைகள் & வெளியீடுகள்',
            'subtitle': '86 High-Impact Papers in Scopus, SCI, National & International Journals',
            'description': 'Comprehensive 6-year research track record across CSE, ECE, Mechanical, Civil, and Management faculties with 86 peer-reviewed articles and conference proceedings.',
            'url': '/research/faculty-works/',
            'keywords': ['research', 'faculty research', 'publications', 'papers', 'journals', 'scopus', 'sci', 'conference', 'faculty works', 'articles'],
            'text': 'research faculty research publications papers journals scopus sci conference faculty works articles'.lower()
        })

        items.append({
            'id': 'research-patents',
            'category': 'Research & Innovation',
            'badge': '13 Patents',
            'title': 'Patent Publications & Intellectual Property (IPR)',
            'title_ta': 'காப்புரிமை வெளியீடுகள் & அறிவுசார் சொத்துரிமை',
            'subtitle': '13 Inventions Filed & Published in AI, IoT & Sustainable Engineering',
            'description': 'Patents published by JKKMCT faculty and students covering automated surveillance, drone technologies, IoT agricultural monitoring, and renewable energy inventions.',
            'url': '/research/patents/',
            'keywords': ['patent', 'patents', 'ipr', 'intellectual property', 'inventions', 'published', 'filed', 'application', 'patent publications'],
            'text': 'patent patents ipr intellectual property inventions published filed application patent publications'.lower()
        })

        items.append({
            'id': 'research-funding',
            'category': 'Research & Innovation',
            'badge': '₹5.55L Grants',
            'title': 'Funded Research Projects (TNSCST, ICMR, AICTE)',
            'title_ta': 'நிதியுதவி திட்டங்கள் (TNSCST, ICMR, AICTE)',
            'subtitle': '₹5,55,000+ Sponsored Research Grants from Government Agencies',
            'description': 'Government and state funded research initiatives funded by Tamil Nadu State Council for Science and Technology (TNSCST), Indian Council of Medical Research (ICMR), and AICTE.',
            'url': '/research/funding/',
            'keywords': ['funding', 'grant', 'grants', 'tnscst', 'icmr', 'aicte', 'funded projects', 'sponsorship', 'research grant', '5.55'],
            'text': 'funding grant grants tnscst icmr aicte funded projects sponsorship research grant 5.55 lakh'.lower()
        })

        # 7. Committees & Governance (Anti-Ragging, Grievance, ICC, Governing Body)
        for comm in data.get('committees', []):
            name = comm.get('name', '')
            details = comm.get('details', '')
            slug = name.lower().replace(' ', '-').replace('/', '-')

            # Determine appropriate link
            url = '/about/committees/'
            if 'ragging' in name.lower():
                url = '/support/anti-ragging/'
            elif 'grievance' in name.lower():
                url = '/support/grievance/'
            elif 'sc' in name.lower() and 'st' in name.lower():
                url = '/support/sc-st-cell/'
            elif 'internal' in name.lower() or 'harassment' in name.lower() or 'complaint' in name.lower():
                url = '/support/internal-complaints/'

            items.append({
                'id': f'comm-{slug[:20]}',
                'category': 'Committees & Governance',
                'badge': 'Statutory Committee',
                'title': name,
                'title_ta': name,
                'subtitle': 'Autonomous Statutory Committee & Compliance Cell',
                'description': f"Statutory committee at JKKMCT constituted as per AICTE, UGC, and Anna University norms to maintain academic excellence, student discipline, and campus safety.",
                'url': url,
                'keywords': [name, 'committee', 'statutory', 'governance', 'aicte', 'ugc', 'cell', 'safety'],
                'text': f"{name} committee statutory governance aicte ugc cell safety {details[:150]}".lower()
            })

        # 8. Examinations, Controller of Examinations (COE)
        items.append({
            'id': 'exam-coe',
            'category': 'Examinations & Academics',
            'badge': 'COE Office',
            'title': 'Controller of Examinations (COE) & Autonomous System',
            'title_ta': 'தேர்வுக் கட்டுப்பாட்டாளர் அலுவலகம்',
            'subtitle': 'Autonomous Exam Schedule • Regulations 2021 • Degree Certificates',
            'description': 'Autonomous examination administration, semester end examination timetables, evaluation, gradesheets, revaluation, and Anna University degree processing.',
            'url': '/examinations/',
            'keywords': ['exam', 'coe', 'controller of examinations', 'examinations', 'autonomous', 'hall ticket', 'timetable', 'marks', 'results', 'grade', 'revaluation', 'regulation 2021', 'r2021'],
            'text': 'exam coe controller of examinations examinations autonomous hall ticket timetable marks results grade revaluation regulation 2021 r2021'.lower()
        })

        items.append({
            'id': 'exam-timetable',
            'category': 'Examinations & Academics',
            'badge': 'Timetable 2026',
            'title': 'Autonomous Exam Timetable: Nov / Dec 2026 (Regulation 2021)',
            'title_ta': 'தேர்வு கால அட்டவணை: நவம்பர் / டிசம்பர் 2026',
            'subtitle': 'UG & PG Semester End Theory and Practical Exam Schedules',
            'description': 'Official TIME TABLE 2021-R - NOV / DEC 2026 for all engineering departments. Download subject-wise date sheets and session timings.',
            'url': '/examinations/',
            'keywords': ['timetable', 'exam dates', 'schedule', 'nov dec 2026', 'r2021', 'regulation 2021', 'time table', 'practical exam', 'theory exam'],
            'text': 'timetable exam dates schedule nov dec 2026 r2021 regulation 2021 time table practical exam theory exam'.lower()
        })

        # 9. Institutional Accreditations, NIRF & Mandates
        items.append({
            'id': 'ranking-naac',
            'category': 'Accreditations & Documents',
            'badge': "NAAC 'A' Grade",
            'title': "NAAC 'A' Grade Accreditation (3.09 CGPA)",
            'title_ta': "நாக் 'A' தர அங்கீகாரம் (3.09 CGPA)",
            'subtitle': 'National Assessment and Accreditation Council Certified',
            'description': 'JKKMCT is proudly accredited by NAAC with prestigious "A" Grade (3.09 CGPA score), affirming world-class educational infrastructure and academic rigor.',
            'url': '/about/ranking-accreditation/',
            'keywords': ['naac', 'naac a', 'grade a', '3.09', 'cgpa', 'accreditation', 'ranking', 'quality', 'iqac', 'ssr'],
            'text': 'naac naac a grade a 3.09 cgpa accreditation ranking quality iqac ssr national assessment'.lower()
        })

        items.append({
            'id': 'ranking-documents',
            'category': 'Accreditations & Documents',
            'badge': 'Document Centre',
            'title': 'NIRF 2026, Mandatory Disclosure, NBA, DigiLocker NAD & Statutory Documents',
            'title_ta': 'NIRF 2026, கட்டாய வெளிப்படைத்தன்மை, NBA & DigiLocker ஆவணங்கள்',
            'subtitle': 'Official Statutory Disclosures • AU Faculty List • AQAR • SSR • UGC • AICTE • DOTE • NBA • DigiLocker',
            'description': 'Public institutional records in Document Centre: Mandatory Disclosure 2025-26 PDF, NIRF 2026 Report PDF, AU Faculty List PDF, AICTE & Anna University approvals, NAAC SSR & AQAR (2021-22, 2022-23), and links to UGC, AICTE, NBA, NIRF, DOTE & DigiLocker NAD.',
            'url': '/documents/',
            'keywords': ['nirf', 'nirf 2026', 'aicte', 'approval', 'mandatory disclosure', 'documents', 'nba', 'digilocker', 'nad', 'ugc', 'dote', 'au faculty', 'aqar', 'ssr'],
            'text': 'nirf 2026 aicte approval mandatory disclosure documents nba digilocker nad ugc dote anna university faculty list aqar ssr public records'.lower()
        })

        items.append({
            'id': 'strategic-plan-doc',
            'category': 'Governance & Trust',
            'badge': 'Governance',
            'title': 'Institutional Strategic Plan (2023–2027) & Governance',
            'title_ta': 'நிறுவன மூலோபாயத் திட்டம் (2023–2027)',
            'subtitle': 'Vision Roadmap • Academic, Research & Sustainability Milestones',
            'description': 'Institutional Strategic Plan and Deployment Documents outlining 5-year academic, research, autonomy, and sustainability goals at JKKMCT.',
            'url': '/about/strategic-plan/',
            'keywords': ['strategic plan', 'strategy', 'governance', 'roadmap', 'iqac', 'vision', '2023-2027'],
            'text': 'strategic plan strategy governance roadmap iqac vision 2023 2027 deployment'.lower()
        })

        items.append({
            'id': 'coe-office',
            'category': 'Examinations',
            'badge': 'COE Office',
            'title': 'Controller of Examinations — Dr. S. B. Manoojkumaar',
            'title_ta': 'தேர்வுக் கட்டுப்பாட்டாளர் — முனைவர் எஸ். பி. மனோஜ்குமார்',
            'subtitle': 'COE Email: coe@jkkmct.edu.in • Mobile: 9944221667',
            'description': 'Office of the Controller of Examinations (Autonomous): B.E/B.Tech/MBA/MCA/M.E. Regulations 2024, Curriculum & Syllabus, Academic Calendars, Examination Results, Rules & Discipline, and BOS/Academic Council MOM.',
            'url': '/examinations/',
            'keywords': ['coe', 'controller of examinations', 'manoojkumaar', 'regulations', 'syllabus', 'results', 'calendar', 'exam', 'mom'],
            'text': 'coe controller of examinations dr s b manoojkumaar coe@jkkmct.edu.in 9944221667 regulations syllabus results calendar exam mom'.lower()
        })

        items.append({
            'id': 'placement-officer',
            'category': 'Placements & Careers',
            'badge': 'Placement Officer',
            'title': 'Training & Placement Officer — Mr.M.K.SATHISH',
            'title_ta': 'வேலைவாய்ப்பு அதிகாரி — திருமதி டி. எஸ். த்ரிநேத்ரா',
            'subtitle': 'Placement Cell Email: placementcell@jkkmct.edu.in • Phone: 9566951629',
            'description': 'Placement Cell led by Mr.M.K.SATHISH (9566951629, placementcell@jkkmct.edu.in): Soft Skills (11 modules), Quantitative Aptitude (10), Verbal Reasoning (14), Logical Reasoning (6), Technical Training (9), and Placement Records PDFs.',
            'url': '/placement/training/',
            'keywords': ['placement', 'sathish', 'placement officer', 'soft skills', 'aptitude', 'verbal', 'logical', 'technical training', '9566951629'],
            'text': 'placement sathish placementcell@jkkmct.edu.in 9566951629 soft skills quantitative aptitude verbal logical technical training'.lower()
        })

        # 10. Leadership Desks & Trust
        items.append({
            'id': 'trust-about',
            'category': 'Governance & Trust',
            'badge': 'Heritage',
            'title': 'Annai J.K.K. Sampoorani Ammal Charitable Trust',
            'title_ta': 'அன்னை J.K.K. சம்பூர்ணி அம்மாள் அறக்கட்டளை',
            'subtitle': 'Founded by Philanthropist Dr. J.K.K. Munirajah',
            'description': 'Educational trust transforming rural education in western Tamil Nadu across engineering, pharmacy, nursing, dental, arts, and schools.',
            'url': '/about/trust/',
            'keywords': ['trust', 'founder', 'sampoorani', 'ammal', 'munirajah', 'charitable trust', 'history', 'heritage', 'management'],
            'text': 'trust founder sampoorani ammal munirajah charitable trust history heritage management'.lower()
        })

        items.append({
            'id': 'principal-desk',
            'category': 'Governance & Trust',
            'badge': "Principal's Office",
            'title': "Principal's Desk & Leadership Vision",
            'title_ta': 'முதல்வர் உரை & தலைமை நோக்கு',
            'subtitle': 'Academic Leadership & Student Excellence at JKKMCT',
            'description': 'Inspiring message and academic vision from the Principal Dr. K. Sridharan of J.K.K. Munirajah College of Technology emphasizing industry readiness, research, and holistic student development.',
            'url': '/about/principal-desk/',
            'keywords': ['principal', 'principal desk', 'sridharan', 'head', 'leadership', 'message', 'administration'],
            'text': 'principal principal desk dr k sridharan head leadership message administration vision'.lower()
        })

        # 11. Curated Events & Activities + News Archive
        from .events_catalog import get_sorted_events
        items.append({
            'id': 'events-showcase',
            'category': 'Events & News',
            'badge': 'Events Collage',
            'title': 'Events & Activities Showcase Gallery',
            'title_ta': 'நிகழ்வுகள் & செயல்பாடுகள் தொகுப்பு',
            'subtitle': '16th Graduation Ceremony, Sports Day 2026, Annual Day, Mega Job Fair & Workshops',
            'description': 'Interactive photo mosaic and filterable directory of verified academic, cultural, sports, technical, workshop, conference, and placement events at JKKMCT.',
            'url': '/events/',
            'keywords': ['events', 'activities', 'graduation', 'sports day', 'annual day', 'job fair', 'ncbms', 'ai summit', 'matlab', 'workshop'],
            'text': 'events activities showcase collage gallery graduation sports day annual day job fair ncbms ai summit matlab workshop'.lower()
        })

        for ev_item in get_sorted_events():
            items.append({
                'id': f'curated-{ev_item["slug"]}',
                'category': 'Events & News',
                'badge': ev_item['category'],
                'title': ev_item['title'],
                'title_ta': ev_item['title'],
                'subtitle': f'{ev_item["date"]} • Organised by {ev_item["organised_by"]}',
                'description': ev_item['summary'],
                'url': f'/events/{ev_item["slug"]}/',
                'keywords': [ev_item['title'], ev_item['date'], ev_item['category'], ev_item['organised_by'], 'event'],
                'text': f'{ev_item["title"]} {ev_item["date"]} {ev_item["category"]} {ev_item["organised_by"]} {ev_item["summary"]}'.lower()
            })

        for ev in data.get('all_events', []):
            title = ev.get('title', '')
            date = ev.get('date', '')
            dept = ev.get('department', 'JKKMCT')
            pdf = ev.get('pdf') or ev.get('pdf_url', '')

            items.append({
                'id': f'event-{ev.get("id") or title[:25].strip().lower().replace(" ", "-")}',
                'category': 'Events & News',
                'badge': 'Event / News',
                'title': title,
                'title_ta': title,
                'subtitle': f'Date: {date} • Organised by {dept}',
                'description': f"Campus circular and commemorative event organised by {dept} at JKKMCT on {date}.",
                'url': pdf if pdf and pdf.startswith('http') else '/news-events/',
                'is_external': bool(pdf and pdf.startswith('http')),
                'keywords': [title, date, dept, 'event', 'news', 'circular', 'special day', 'celebration'],
                'text': f"{title} {date} {dept} event news circular special day celebration".lower()
            })

        # 12. Admission Helpdesk, Contact & Privacy Policy
        items.append({
            'id': 'admission-helpdesk',
            'category': 'Admissions',
            'badge': 'Helpdesk',
            'title': 'Admission Helpdesk — 24/7 Helpline, Callback & Document Checklist',
            'title_ta': 'சேர்க்கை உதவி மையம் — நேரடி தொடர்பு & ஆவணப் பட்டியல்',
            'subtitle': 'TNEA Code 2758 • Helpline: +91 96778 88088 • Direct Callback Request',
            'description': 'Dedicated Admission Helpdesk for B.E., B.Tech., M.E., MBA & Ph.D. admissions: direct helpline & WhatsApp desk, campus contact desks, required certificate checklist, and instant callback request.',
            'url': '/admission-helpdesk/',
            'keywords': ['admission helpdesk', 'helpdesk', 'helpline', 'callback', 'documents required', 'tnea 2758', 'admission support', 'counselling help'],
            'text': 'admission helpdesk helpline callback documents required checklist tnea 2758 counselling support 96778 88088 7010262520'.lower()
        })

        items.append({
            'id': 'contact-info',
            'category': 'Campus Life & Facilities',
            'badge': 'Helpdesk',
            'title': 'Contact Us, Campus Location & Admission Hotline',
            'title_ta': 'தொடர்பு கொள்ள, வளாக அமைவிடம் & உதவி எண்கள்',
            'subtitle': 'T.N. Palayam, Erode • Phone: 04285-260754/55 • WhatsApp: 7010262520',
            'description': 'J.K.K. Munirajah College of Technology, Thookenaickenpalayam, Gobi Taluk, Erode District - 638506. Office: 04285-260754/55. Admission: 7010262520. Email: principal@jkkmct.edu.in.',
            'url': '/contact/',
            'keywords': ['contact', 'phone', 'mobile', 'call', 'email', 'address', 'location', 'reach', 'enquiry', 'hotline', 'erode', 'gobi', 'sathyamangalam', 'thookenaickenpalayam', 'tn palayam'],
            'text': 'contact phone mobile call email address location reach enquiry hotline erode gobi sathyamangalam thookenaickenpalayam tn palayam map 7010262520'.lower()
        })

        items.append({
            'id': 'privacy-policy',
            'category': 'Governance & Trust',
            'badge': 'Compliance',
            'title': 'Privacy Policy & DPDP Act 2023 Data Compliance',
            'title_ta': 'தனியுரிமைக் கொள்கை & தரவு பாதுகாப்பு',
            'subtitle': 'Student & Applicant Personal Data Notice • Essential Session Cookies',
            'description': 'Privacy Policy governing Admission Enquiry, Contact, Feedback, Grievance, and Alumni form data processing under India Digital Personal Data Protection Act, 2023.',
            'url': '/privacy-policy/',
            'keywords': ['privacy', 'privacy policy', 'dpdp', 'cookies', 'data protection', 'consent'],
            'text': 'privacy policy dpdp 2023 cookies data protection consent'.lower()
        })

        self.__class__._index = items
        self.__class__._indexed = True
        return self.__class__._index

    def search(self, raw_query: str, limit: int = 40) -> Dict[str, Any]:
        """Perform fuzzy, multi-token, categorized search."""
        if not self._indexed:
            self.build_index()

        q = (raw_query or '').strip()
        if not q:
            return {
                'query': '',
                'total_count': 0,
                'results': [],
                'categories': {},
                'departments': [],
                'courses': [],
                'events': [],
                'committees': [],
                'suggestions': ['CSE', 'AI & Data Science', 'Admissions', 'Hostel', 'Bus Routes', 'Placements', 'Patents', 'Exam Timetable']
            }

        ql = q.lower()
        # Clean tokens
        raw_tokens = [re.sub(r'[^a-z0-9\u0b80-\u0bff]', '', t) for t in ql.split()]
        tokens = [t for t in raw_tokens if len(t) >= 2]
        if not tokens and raw_tokens:
            tokens = raw_tokens

        # Correct common spelling mistakes
        corrected_tokens = []
        for t in tokens:
            if t in SPELL_CORRECTIONS:
                corrected_tokens.append(SPELL_CORRECTIONS[t])
            else:
                corrected_tokens.append(t)

        # Expand tokens with synonyms
        expanded_keywords = set(corrected_tokens)
        for t in corrected_tokens:
            if t in SYNONYM_MAP:
                expanded_keywords.update(SYNONYM_MAP[t])

        # Vocabulary of all known search tokens for fuzzy correction
        vocab = set()
        for item in self._index:
            for kw in item.get('keywords', []):
                for w in kw.lower().split():
                    if len(w) >= 3:
                        vocab.add(w)

        # Fuzzy check: if an input word has close match in vocab
        fuzzy_expansions = set()
        for t in corrected_tokens:
            if len(t) >= 4 and t not in expanded_keywords:
                matches = difflib.get_close_matches(t, vocab, n=2, cutoff=0.75)
                for m in matches:
                    fuzzy_expansions.add(m)
                    if m in SYNONYM_MAP:
                        fuzzy_expansions.update(SYNONYM_MAP[m])

        all_search_terms = expanded_keywords.union(fuzzy_expansions)

        scored_items = []
        for item in self._index:
            score = 0
            title_l = item['title'].lower()
            title_ta_l = item.get('title_ta', '').lower()
            desc_l = item['description'].lower()
            text_l = item['text']
            kws = [k.lower() for k in item.get('keywords', [])]

            # 1. Exact full query matches
            if ql == title_l:
                score += 200
            elif title_l.startswith(ql):
                score += 150
            elif ql in title_l or ql in title_ta_l:
                score += 100
            elif any(ql == kw for kw in kws):
                score += 90
            elif any(ql in kw for kw in kws):
                score += 70
            elif ql in desc_l or ql in text_l:
                score += 50

            # 2. Token-level matching
            matched_tokens = 0
            for t in corrected_tokens:
                if t in title_l or t in title_ta_l:
                    score += 40
                    matched_tokens += 1
                elif any(t in kw for kw in kws):
                    score += 30
                    matched_tokens += 1
                elif t in text_l:
                    score += 15
                    matched_tokens += 1

            # 3. Expanded synonyms / fuzzy tokens
            for term in all_search_terms:
                if term in corrected_tokens:
                    continue
                if term in title_l or term in title_ta_l:
                    score += 25
                elif any(term in kw for kw in kws):
                    score += 20
                elif term in text_l:
                    score += 8

            # Bonus if all user tokens matched
            if tokens and matched_tokens == len(tokens):
                score += 30

            if score > 0:
                scored_items.append((score, item))

        # Sort descending by score
        scored_items.sort(key=lambda x: x[0], reverse=True)
        top_results = [item for _, item in scored_items[:limit]]

        # Categorize results
        categorized = {}
        for item in top_results:
            cat = item.get('category', 'General')
            if cat not in categorized:
                categorized[cat] = []
            categorized[cat].append(item)

        # Backwards compatibility structures for legacy templates
        legacy_departments = [it for it in top_results if it['badge'] == 'Department']
        legacy_courses = [it for it in top_results if 'Degree' in it['badge']]
        legacy_events = [it for it in top_results if it['badge'] == 'Event / News']
        legacy_committees = [it for it in top_results if it['badge'] == 'Statutory Committee']

        # Smart suggestions
        suggestions = []
        if len(top_results) < 3:
            # Suggest popular high-interest topics
            all_suggestions = ['CSE', 'AI & Data Science', 'Cyber Security', 'Admissions', 'Hostel', 'Bus Routes', 'Placement Records', 'Faculty Research', 'Patents', 'Exam Timetable', 'Central Library', 'AICTE IDEA Lab']
            suggestions = [s for s in all_suggestions if s.lower() != ql][:5]

        return {
            'query': q,
            'total_count': len(scored_items),
            'results': top_results,
            'categories': categorized,
            'departments': legacy_departments,
            'courses': legacy_courses,
            'events': legacy_events,
            'committees': legacy_committees,
            'suggestions': suggestions
        }

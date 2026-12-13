from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class AdminUserProfile(models.Model):
    """Stores JKKMCT CMS role, security session version, and metadata per user."""

    ROLE_SUPER_ADMIN = 'super_admin'
    ROLE_ADMIN = 'admin'
    ROLE_EDITOR = 'editor'
    ROLE_VIEWER = 'viewer'

    ROLE_CHOICES = [
        (ROLE_SUPER_ADMIN, 'Super Admin'),
        (ROLE_ADMIN, 'Admin'),
        (ROLE_EDITOR, 'Editor'),
        (ROLE_VIEWER, 'Viewer'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cms_profile')
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_VIEWER)
    department = models.CharField(max_length=120, blank=True, default='')
    phone = models.CharField(max_length=30, blank=True, default='')
    session_version = models.PositiveIntegerField(default=1)
    last_login_ip = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['role', 'full_name']

    def __str__(self) -> str:
        return f'{self.full_name} ({self.get_role_display()})'


class AuditLog(models.Model):
    """Immutable audit trail recording WHO changed WHAT and WHEN."""

    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cms_audit_logs')
    actor_email = models.CharField(max_length=254)
    actor_role = models.CharField(max_length=30, blank=True, default='')
    action = models.CharField(max_length=40)
    model_name = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80, blank=True, default='')
    summary = models.CharField(max_length=300)
    diff_json = models.JSONField(default=dict, blank=True)
    ip_address = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self) -> str:
        return f'[{self.action}] {self.model_name}: {self.summary}'


class ContentRevision(models.Model):
    """Stores restorable JSON snapshots on CMS saves."""

    content_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=80)
    title_snapshot = models.CharField(max_length=255, blank=True, default='')
    snapshot_json = models.JSONField(default=dict)
    edited_by = models.CharField(max_length=254, blank=True, default='')
    summary = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['content_type', 'object_id'])]


class MediaAsset(models.Model):
    """Central Media Library storing uploaded WebP/JPG/PNG/MP4 & static references."""

    FOLDER_HERO = 'hero'
    FOLDER_GALLERY = 'gallery'
    FOLDER_FACULTY = 'faculty'
    FOLDER_EVENTS = 'events'
    FOLDER_DOCUMENTS = 'documents'
    FOLDER_LOGO = 'logo'
    FOLDER_RECRUITERS = 'recruiters'
    FOLDER_CAMPUS = 'campus'

    FOLDER_CHOICES = [
        (FOLDER_HERO, 'Hero & Sliders'),
        (FOLDER_GALLERY, 'Campus Gallery'),
        (FOLDER_FACULTY, 'Faculty Portraits'),
        (FOLDER_EVENTS, 'Events & Posters'),
        (FOLDER_DOCUMENTS, 'Documents & Media'),
        (FOLDER_LOGO, 'Logo Manager'),
        (FOLDER_RECRUITERS, 'Recruiters'),
        (FOLDER_CAMPUS, '3D & Drone Media'),
    ]

    title = models.CharField(max_length=200)
    folder = models.CharField(max_length=30, choices=FOLDER_CHOICES, default=FOLDER_GALLERY)
    file = models.FileField(upload_to='cms_media/%Y/%m/', blank=True, null=True)
    static_path = models.CharField(max_length=255, blank=True, default='')
    alt_text = models.CharField(max_length=255)
    caption = models.CharField(max_length=300, blank=True, default='')
    focal_point = models.CharField(max_length=30, default='center')
    media_type = models.CharField(max_length=20, default='image')  # image | video
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    size_bytes = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    uploaded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def clean(self):
        if not (self.alt_text or '').strip():
            raise ValidationError({'alt_text': 'Alt text is required for accessibility.'})

    @property
    def url(self) -> str:
        if self.file:
            return self.file.url
        if self.static_path:
            clean = self.static_path.lstrip('/')
            if not clean.startswith('static/'):
                clean = f'{settings.STATIC_URL}{clean}'
            else:
                clean = f'/{clean}'
            return clean
        return ''

    @property
    def template_static_or_url(self) -> str:
        """Returns URL ready for <img src="...">."""
        return self.url

    def __str__(self) -> str:
        return f'{self.title} ({self.folder})'


class DocumentAsset(models.Model):
    """PDF & Document Vault: mandatory verified file/URL, versioning & download counter."""

    STATUS_PUBLISHED = 'published'
    STATUS_DRAFT = 'draft'
    STATUS_CHOICES = [(STATUS_PUBLISHED, 'Published'), (STATUS_DRAFT, 'Draft')]

    CATEGORY_CHOICES = [
        ('Mandatory Disclosure', 'Mandatory Disclosure'),
        ('NIRF', 'NIRF Reports'),
        ('AU Faculty', 'AU Faculty List'),
        ('AQAR', 'AQAR'),
        ('SSR & Criteria', 'NAAC SSR & Criteria'),
        ('Approvals', 'AICTE & AU Approvals'),
        ('Annual Reports', 'Annual Reports'),
        ('Academic Calendar', 'Academic Calendar'),
        ('Examinations', 'Examinations (Regulations / Results / MOM)'),
        ('Placement Records', 'Placement Records'),
        ('Eligibility', 'Admission Eligibility'),
        ('Research', 'Research Policy & Publications'),
        ('Strategic Plan', 'Strategic Plan'),
        ('BOS Minutes', 'BOS Minutes'),
        ('General', 'General / Circulars'),
    ]

    title = models.CharField(max_length=255)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='General')
    academic_year = models.CharField(max_length=40, blank=True, default='')
    file = models.FileField(upload_to='cms_docs/%Y/%m/', blank=True, null=True)
    external_url = models.URLField(max_length=500, blank=True, default='')
    version = models.CharField(max_length=20, default='1.0')
    download_count = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-academic_year', 'category', 'title']

    def clean(self):
        if self.status == self.STATUS_PUBLISHED and not self.file and not (self.external_url or '').strip():
            raise ValidationError('A document cannot be published without a real file upload or verified URL.')

    @property
    def href(self) -> str:
        if self.file:
            return self.file.url
        return self.external_url

    def __str__(self) -> str:
        return f'{self.title} ({self.category})'


class SiteSetting(models.Model):
    """Single source of truth for college identity, contacts, flags, and locked brand tokens."""

    college_name = models.CharField(max_length=255, default='J.K.K. Munirajah College of Technology')
    college_name_ta = models.CharField(max_length=255, default='ஜே.கே.கே. முனிராஜா தொழில்நுட்பக் கல்லூரி')
    tagline = models.CharField(max_length=255, default='Autonomous • Anna University Affiliated • AICTE Approved • NAAC ‘A’ Grade')
    tagline_ta = models.CharField(max_length=255, default='தன்னாட்சி • அண்ணா பல்கலைக்கழக இணைப்பு • AICTE அங்கீகாரம் • NAAC ‘A’ தரம்')

    # Locked Brand Tokens (read-only except Super Admin view)
    brand_navy_hex = models.CharField(max_length=16, default='#1B2A4A')
    brand_gold_hex = models.CharField(max_length=16, default='#C9A227')

    # Verified + Flagged Unconfirmed Facts
    tnea_code = models.CharField(max_length=20, default='2758')
    tnea_confirmed = models.BooleanField(default=False)
    campus_acres = models.CharField(max_length=40, default='23.58 acres')
    campus_acres_alt = models.CharField(max_length=60, default='~70 acres (live About page claim)')
    campus_confirmed = models.BooleanField(default=False)

    # Verified Contacts
    office_phone = models.CharField(max_length=60, default='04285-260754 / 55')
    admission_landline = models.CharField(max_length=40, default='04285-260755')
    admission_helpline = models.CharField(max_length=40, default='7010262520')
    whatsapp_number = models.CharField(max_length=40, default='9789339900')
    placement_officer_name = models.CharField(max_length=120, default='Mr.M.K.SATHISH')
    placement_officer_phone = models.CharField(max_length=40, default='9566951629')
    placement_email = models.EmailField(default='placementcell@jkkmct.edu.in')
    coe_name = models.CharField(max_length=120, default='Dr. S. B. Manoojkumaar')
    coe_email = models.EmailField(default='coe@jkkmct.edu.in')
    coe_phone = models.CharField(max_length=40, default='9944221667')
    general_email = models.EmailField(default='principal@jkkmct.edu.in')
    notification_emails = models.CharField(max_length=500, default='principal@jkkmct.edu.in')

    address_en = models.TextField(default='T.N. Palayam Post, Gobichettipalayam Taluk, Erode District, Tamil Nadu — 638506')
    address_ta = models.TextField(default='டி.என். பாளையம் அஞ்சல், கோபிச்செட்டிபாளையம் வட்டம், ஈரோடு மாவட்டம், தமிழ்நாடு — 638506')
    working_hours = models.CharField(max_length=120, default='Mon – Sat, 8:45 AM – 4:45 PM')
    radio_station = models.CharField(max_length=120, default='JKKMCT Community Radio 89.6 MHz')

    footer_about_en = models.TextField(default='Established in 2008 by Annai J.K.K. Sampoorani Ammal Charitable Trust on a 23.58-acre campus near Gobichettipalayam, affiliated to Anna University, Chennai (Autonomous 2024–2034).')
    footer_about_ta = models.TextField(default='அன்னை ஜே.கே.கே. சம்பூரணி அம்மாள் அறக்கட்டளையால் 2008-ல் டி.என். பாளையத்தில் நிறுவப்பட்ட தன்னாட்சிப் பொறியியல் கல்லூரி.')
    google_maps_embed = models.URLField(
        max_length=600,
        default='https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3909.450422299973!2d77.39330907482665!3d11.519512245048537!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x3ba93ca0cc8a202f%3A0x69a8d60f35274d20!2sJKK%20Munirajah%20College%20of%20Technology!5e0!3m2!1sen!2sin!4v1720159194522!5m2!1sen!2sin',
    )
    social_links_json = models.JSONField(default=dict, blank=True)

    # Global Homepage Behaviour Toggles
    intro_enabled = models.BooleanField(default=True)
    poster_enabled = models.BooleanField(default=True)
    poster_once_per_session = models.BooleanField(default=False)
    campus_3d_ready = models.BooleanField(default=True)

    logo_light = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    logo_dark = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj


class HomeSection(models.Model):
    """Controls ordering, visibility, EN+TA text and image of all homepage sections."""

    key = models.SlugField(max_length=60, unique=True)
    label = models.CharField(max_length=120)
    order = models.PositiveIntegerField(default=10)
    is_visible = models.BooleanField(default=True)
    eyebrow_en = models.CharField(max_length=150, blank=True, default='')
    eyebrow_ta = models.CharField(max_length=150, blank=True, default='')
    title_en = models.CharField(max_length=255, blank=True, default='')
    title_ta = models.CharField(max_length=255, blank=True, default='')
    subtitle_en = models.TextField(blank=True, default='')
    subtitle_ta = models.TextField(blank=True, default='')
    body_en = models.TextField(blank=True, default='')
    body_ta = models.TextField(blank=True, default='')
    cta_label = models.CharField(max_length=80, blank=True, default='')
    cta_url = models.CharField(max_length=255, blank=True, default='')
    image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    extra_json = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self) -> str:
        return f'{self.order:02d}. {self.label}'


class HomeSlide(models.Model):
    """Hero carousel & Homepage Poster Dialog slides (Media Library enforced)."""

    TYPE_POSTER = 'poster_dialog'
    TYPE_HERO = 'hero_carousel'
    TYPE_TICKER = 'ticker'
    TYPE_CHOICES = [
        (TYPE_POSTER, 'Homepage Poster Dialog'),
        (TYPE_HERO, 'Hero Carousel'),
        (TYPE_TICKER, 'Announcements Ticker'),
    ]

    slide_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default=TYPE_POSTER)
    title_en = models.CharField(max_length=220)
    title_ta = models.CharField(max_length=220, blank=True, default='')
    image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.PROTECT, related_name='home_slides')
    link_url = models.CharField(max_length=255, blank=True, default='/admission/')
    order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['slide_type', 'order', 'id']

    def clean(self):
        if self.slide_type == self.TYPE_POSTER and not self.image:
            raise ValidationError('Poster slides must select an approved image from the JKKMCT Media Library.')
        if self.image and 'agrical' in (self.image.title + self.image.alt_text).lower():
            raise ValidationError('Posters advertising another college (Agricultural Science) cannot be published.')


class Department(models.Model):
    ext_id = models.PositiveIntegerField(default=0)
    slug = models.SlugField(max_length=120, unique=True)
    short_code = models.CharField(max_length=20)
    name_en = models.CharField(max_length=200)
    name_ta = models.CharField(max_length=200, blank=True, default='')
    overview_en = models.TextField(blank=True, default='')
    overview_ta = models.TextField(blank=True, default='')
    vision_mission_json = models.JSONField(default=list, blank=True)
    peo_pso = models.TextField(blank=True, default='')
    syllabus_regulations_json = models.JSONField(default=list, blank=True)
    publications_text = models.TextField(blank=True, default='')
    image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    extra_json = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'name_en']

    def __str__(self) -> str:
        return self.name_en


class Programme(models.Model):
    LEVEL_UG = 'UG'
    LEVEL_PG = 'PG'
    LEVEL_CHOICES = [(LEVEL_UG, 'UG'), (LEVEL_PG, 'PG')]

    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name='programmes')
    name = models.CharField(max_length=220)
    degree_level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default=LEVEL_UG)
    intake_seats = models.PositiveIntegerField(default=60)
    intake_alt_claim = models.CharField(max_length=80, blank=True, default='')
    intake_confirmed = models.BooleanField(default=True)
    started_year = models.CharField(max_length=20, blank=True, default='2008')
    duration = models.CharField(max_length=40, blank=True, default='4 Years')
    regulation = models.CharField(max_length=60, blank=True, default='R-2024 Autonomous')
    eligibility = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['degree_level', 'order', 'name']

    def __str__(self) -> str:
        return f'{self.name} ({self.degree_level} • {self.intake_seats})'


class FacultyMember(models.Model):
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name='faculty_members')
    sno = models.PositiveIntegerField(default=1)
    name = models.CharField(max_length=180)
    designation = models.CharField(max_length=150, blank=True, default='')
    qualification = models.CharField(max_length=150, blank=True, default='')
    experience = models.CharField(max_length=80, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=40, blank=True, default='')
    subjects = models.CharField(max_length=255, blank=True, default='')
    photo = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    is_hod = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['department', 'sno', 'name']

    def __str__(self) -> str:
        return self.name


class NewsArticle(models.Model):
    STATUS_DRAFT = 'draft'
    STATUS_PUBLISHED = 'published'
    STATUS_SCHEDULED = 'scheduled'
    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_SCHEDULED, 'Scheduled'),
    ]

    ext_id = models.PositiveIntegerField(null=True, blank=True)
    slug = models.SlugField(max_length=200, unique=True)
    title = models.CharField(max_length=320)
    title_ta = models.CharField(max_length=320, blank=True, default='')
    category = models.CharField(max_length=80, default='News')
    department = models.CharField(max_length=140, default='JKKMCT')
    published_date = models.CharField(max_length=40, blank=True, default='')
    summary = models.TextField(blank=True, default='')
    body_html = models.TextField(blank=True, default='')
    body_ta = models.TextField(blank=True, default='')
    featured_image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    pdf_document = models.ForeignKey(DocumentAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    external_pdf_url = models.URLField(max_length=500, blank=True, default='')
    is_special_day = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED)
    publish_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-published_date', '-id']

    @property
    def pdf_href(self) -> str:
        if self.pdf_document:
            return self.pdf_document.href
        return self.external_pdf_url

    def __str__(self) -> str:
        return self.title


class CampusEvent(models.Model):
    STATUS_DRAFT = 'draft'
    STATUS_PUBLISHED = 'published'
    STATUS_SCHEDULED = 'scheduled'
    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_SCHEDULED, 'Scheduled'),
    ]

    slug = models.SlugField(max_length=180, unique=True)
    title = models.CharField(max_length=280)
    title_ta = models.CharField(max_length=280, blank=True, default='')
    date_display = models.CharField(max_length=60)
    iso_date = models.CharField(max_length=20, blank=True, default='2026-01-01')
    date_confirmed = models.BooleanField(default=True)
    time_display = models.CharField(max_length=80, default='[To be confirmed by college]')
    venue = models.CharField(max_length=180, default='[To be confirmed by college]')
    category = models.CharField(max_length=80, default='Academic')
    organised_by = models.CharField(max_length=150, default='JKKMCT')
    summary = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    highlights_json = models.JSONField(default=list, blank=True)
    hero_image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    gallery_static_json = models.JSONField(default=list, blank=True)
    is_placeholder_photo = models.BooleanField(default=True)
    pdf_document = models.ForeignKey(DocumentAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    external_pdf_url = models.URLField(max_length=500, blank=True, default='')
    collage_slot = models.CharField(max_length=40, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED)
    publish_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-iso_date', '-id']

    @property
    def pdf_href(self) -> str:
        if self.pdf_document:
            return self.pdf_document.href
        return self.external_pdf_url


class PageContent(models.Model):
    """Manages About pages, Desks, Fees, Policies, Privacy Policy & Custom Page Builder pages."""

    STATUS_PUBLISHED = 'published'
    STATUS_DRAFT = 'draft'
    STATUS_SCHEDULED = 'scheduled'
    STATUS_CHOICES = [
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_DRAFT, 'Draft'),
        (STATUS_SCHEDULED, 'Scheduled'),
    ]

    slug = models.SlugField(max_length=120, unique=True)
    group = models.CharField(max_length=60, default='pages')
    title_en = models.CharField(max_length=240)
    title_ta = models.CharField(max_length=240, blank=True, default='')
    subtitle_en = models.CharField(max_length=320, blank=True, default='')
    subtitle_ta = models.CharField(max_length=320, blank=True, default='')
    body_en = models.TextField(blank=True, default='')
    body_ta = models.TextField(blank=True, default='')
    banner_image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    sections_json = models.JSONField(default=list, blank=True)
    is_custom_page = models.BooleanField(default=False)
    is_confirmed = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED)
    publish_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['group', 'title_en']

    def __str__(self) -> str:
        return self.title_en


class Recruiter(models.Model):
    name = models.CharField(max_length=160)
    sector = models.CharField(max_length=120, blank=True, default='')
    logo = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'name']


class MoURecord(models.Model):
    sno = models.CharField(max_length=12)
    partner = models.CharField(max_length=220)
    department = models.CharField(max_length=160)
    year = models.CharField(max_length=40)
    activity = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['id']


class ResearchItem(models.Model):
    KIND_OBJECTIVE = 'objective'
    KIND_PUBLICATION = 'publication'
    KIND_PATENT = 'patent'
    KIND_FUNDING = 'funding'
    KIND_PHD = 'phd'
    KIND_STUDENT_PROJECT = 'student_project'
    KIND_CHOICES = [
        (KIND_OBJECTIVE, 'R&D Policy Objective'),
        (KIND_PUBLICATION, 'Faculty Publication'),
        (KIND_PATENT, 'Patent Record'),
        (KIND_FUNDING, 'Funded Project'),
        (KIND_PHD, 'Ph.D. Scholar'),
        (KIND_STUDENT_PROJECT, 'Student Project Intake'),
    ]

    kind = models.CharField(max_length=30, choices=KIND_CHOICES)
    year_or_code = models.CharField(max_length=60, blank=True, default='')
    title = models.CharField(max_length=320)
    details = models.TextField(blank=True, default='')
    metrics_json = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['kind', 'order', 'id']


class Committee(models.Model):
    name = models.CharField(max_length=220)
    category = models.CharField(max_length=80, default='Statutory Committee')
    intro = models.TextField(blank=True, default='')
    objectives_json = models.JSONField(default=list, blank=True)
    members_json = models.JSONField(default=list, blank=True)
    is_confirmed = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'name']


class CampusFacility(models.Model):
    name_en = models.CharField(max_length=200)
    name_ta = models.CharField(max_length=200, blank=True, default='')
    category = models.CharField(max_length=80, default='Facility')
    description = models.TextField(blank=True, default='')
    image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'name_en']


class BusRoute(models.Model):
    route_no = models.CharField(max_length=40)
    route_name = models.CharField(max_length=220)
    stops = models.TextField(blank=True, default='')
    timings = models.CharField(max_length=120, blank=True, default='')
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'route_no']


class NavigationMenuItem(models.Model):
    LOC_HEADER = 'header'
    LOC_FOOTER = 'footer'
    LOC_CHOICES = [(LOC_HEADER, 'Header Menu'), (LOC_FOOTER, 'Footer Menu')]

    location = models.CharField(max_length=20, choices=LOC_CHOICES, default=LOC_HEADER)
    parent_label = models.CharField(max_length=100, blank=True, default='')
    label_en = models.CharField(max_length=120)
    label_ta = models.CharField(max_length=120, blank=True, default='')
    url = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=1)
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ['location', 'order', 'id']


class AdmissionFieldConfig(models.Model):
    field_name = models.CharField(max_length=80, unique=True)
    label_en = models.CharField(max_length=140)
    label_ta = models.CharField(max_length=140, blank=True, default='')
    field_type = models.CharField(max_length=30, default='text')
    options_csv = models.TextField(blank=True, default='')
    is_required = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']


class FormSubmission(models.Model):
    """Unified inbox for Admission, Contact, Feedback, Alumni & Grievance submissions."""

    TYPE_ADMISSION = 'admission'
    TYPE_CONTACT = 'contact'
    TYPE_FEEDBACK = 'feedback'
    TYPE_ALUMNI = 'alumni'
    TYPE_GRIEVANCE = 'grievance'
    TYPE_CHOICES = [
        (TYPE_ADMISSION, 'Admission Enquiry'),
        (TYPE_CONTACT, 'Contact Message'),
        (TYPE_FEEDBACK, 'Feedback'),
        (TYPE_ALUMNI, 'Alumni Registration'),
        (TYPE_GRIEVANCE, 'Grievance'),
    ]

    STATUS_NEW = 'new'
    STATUS_CONTACTED = 'contacted'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_ADMITTED = 'admitted'
    STATUS_RESOLVED = 'resolved'
    STATUS_SPAM = 'spam'
    STATUS_CHOICES = [
        (STATUS_NEW, 'New'),
        (STATUS_CONTACTED, 'Contacted'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_ADMITTED, 'Admitted'),
        (STATUS_RESOLVED, 'Resolved'),
        (STATUS_SPAM, 'Spam'),
    ]

    form_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    name = models.CharField(max_length=180)
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=40, blank=True, default='')
    subject = models.CharField(max_length=240, blank=True, default='')
    payload_json = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default=STATUS_NEW)
    internal_notes = models.TextField(blank=True, default='')
    reply_history_json = models.JSONField(default=list, blank=True)
    is_read = models.BooleanField(default=False)
    consent_given = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self) -> str:
        return f'[{self.get_form_type_display()}] {self.name}'


class PageSEO(models.Model):
    path = models.CharField(max_length=200, unique=True)
    meta_title = models.CharField(max_length=220)
    meta_description = models.TextField(blank=True, default='')
    og_image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['path']


class Testimonial(models.Model):
    """Alumni & parent testimonials managed dynamically from CMS."""

    name = models.CharField(max_length=160)
    role_or_batch = models.CharField(max_length=160, blank=True, default='')
    quote = models.TextField()
    quote_ta = models.TextField(blank=True, default='')
    photo = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    initials = models.CharField(max_length=8, blank=True, default='')
    order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self) -> str:
        return self.name


class FAQItem(models.Model):
    """Bilingual Frequently Asked Questions shown dynamically on homepage & admission help."""

    question_en = models.CharField(max_length=320)
    question_ta = models.CharField(max_length=320, blank=True, default='')
    answer_en = models.TextField()
    answer_ta = models.TextField(blank=True, default='')
    order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']


class AwardItem(models.Model):
    """Institutional Awards & Rankings shown in Why Choose Us & Achievements."""

    year = models.CharField(max_length=20)
    title_en = models.CharField(max_length=260)
    title_ta = models.CharField(max_length=260, blank=True, default='')
    category = models.CharField(max_length=80, default='Institutional Award')
    order = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-year', 'order', 'id']


def publish_due_scheduled_items():
    """Auto-publishes any News, Events, or Pages whose publish_at <= now."""
    now = timezone.now()
    NewsArticle.objects.filter(status=NewsArticle.STATUS_SCHEDULED, publish_at__lte=now).update(status=NewsArticle.STATUS_PUBLISHED)
    CampusEvent.objects.filter(status=CampusEvent.STATUS_SCHEDULED, publish_at__lte=now).update(status=CampusEvent.STATUS_PUBLISHED)
    PageContent.objects.filter(status=PageContent.STATUS_SCHEDULED, publish_at__lte=now).update(status=PageContent.STATUS_PUBLISHED)

"""Shared CMS business helpers: audit logging, revisions, media optimization, cache invalidation & backups."""

import csv
import datetime
import io
import json
import os
import struct
from pathlib import Path
from typing import List
try:
    from PIL import Image
except ImportError:
    Image = None
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.mail import send_mail

from cms.models import (
    AdminUserProfile,
    AuditLog,
    CampusEvent,
    CampusFacility,
    ContentRevision,
    Department,
    HomeSection,
    HomeSlide,
    MediaAsset,
    NewsArticle,
    PageContent,
    PageSEO,
    Recruiter,
    SiteSetting,
)

ALLOWED_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_DOC_EXTS = {'.pdf', '.docx', '.xlsx', '.csv'}
ALLOWED_VIDEO_EXTS = {'.mp4'}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_DOC_BYTES = 20 * 1024 * 1024
MAX_VIDEO_BYTES = 50 * 1024 * 1024


def get_client_ip(request) -> str:
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')


def get_user_role(user) -> str:
    if not user or not user.is_authenticated:
        return ''
    if hasattr(user, 'cms_profile'):
        return user.cms_profile.role
    if user.is_superuser:
        return AdminUserProfile.ROLE_SUPER_ADMIN
    return AdminUserProfile.ROLE_VIEWER


def log_audit(request, action: str, model_name: str, object_id='', summary='', diff=None):
    user = getattr(request, 'user', None)
    actor = user if (user and user.is_authenticated) else None
    email = getattr(actor, 'email', '') or getattr(actor, 'username', 'system')
    role = get_user_role(actor) if actor else 'system'
    AuditLog.objects.create(
        actor=actor,
        actor_email=email,
        actor_role=role,
        action=action,
        model_name=model_name,
        object_id=str(object_id),
        summary=summary[:295],
        diff_json=diff or {},
        ip_address=get_client_ip(request) if request else '',
    )


def save_revision(request, content_type: str, obj_id, title: str, snapshot: dict, summary: str = ''):
    user = getattr(request, 'user', None)
    edited_by = getattr(user, 'email', '') or getattr(user, 'username', 'system') if (user and user.is_authenticated) else 'system'
    ContentRevision.objects.create(
        content_type=content_type,
        object_id=str(obj_id),
        title_snapshot=title[:250],
        snapshot_json=snapshot,
        edited_by=edited_by,
        summary=summary[:250],
    )


def invalidate_public_caches():
    """Clear public data caches and force search index rebuild immediately after CMS save."""
    from core.data_loader import load_site_data
    from .public_bridge import bump_cms_cache_version

    load_site_data.cache_clear()
    bump_cms_cache_version()
    cache.clear()


def _read_image_dimensions(raw_bytes: bytes):
    """Pure-Python fallback reading PNG/GIF/WebP/JPEG dimensions without Pillow."""
    if len(raw_bytes) < 24:
        return 0, 0
    if raw_bytes[:8] == b'\x89PNG\r\n\x1a\n':
        w, h = struct.unpack('>II', raw_bytes[16:24])
        return int(w), int(h)
    if raw_bytes[:6] in (b'GIF87a', b'GIF89a'):
        w, h = struct.unpack('<HH', raw_bytes[6:10])
        return int(w), int(h)
    if raw_bytes[:4] == b'RIFF' and raw_bytes[8:12] == b'WEBP':
        chunk = raw_bytes[12:16]
        if chunk == b'VP8X' and len(raw_bytes) >= 30:
            w = 1 + int.from_bytes(raw_bytes[24:27], 'little')
            h = 1 + int.from_bytes(raw_bytes[27:30], 'little')
            return w, h
    if raw_bytes[:2] == b'\xff\xd8':
        idx = 2
        while idx + 9 < len(raw_bytes):
            if raw_bytes[idx] != 0xFF:
                break
            marker = raw_bytes[idx + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                h, w = struct.unpack('>HH', raw_bytes[idx + 5:idx + 9])
                return int(w), int(h)
            seg_len = struct.unpack('>H', raw_bytes[idx + 2:idx + 4])[0]
            if seg_len < 2:
                break
            idx += 2 + seg_len
    return 0, 0


def process_media_upload(uploaded_file, alt_text: str, folder: str, title: str = '', caption: str = '', focal_point: str = 'center', crop_box=None, uploaded_by=None) -> MediaAsset:
    """Validate, auto-compress/resize image to WebP (or store directly), and enforce required alt text."""
    if not (alt_text or '').strip():
        raise ValidationError('Alt text is mandatory before saving any image or media asset.')

    ext = Path(uploaded_file.name).suffix.lower()
    size = getattr(uploaded_file, 'size', 0)

    if ext in ALLOWED_IMAGE_EXTS:
        if size > MAX_IMAGE_BYTES:
            raise ValidationError('Image exceeds 10 MB size limit.')
        uploaded_file.seek(0)
        stem = Path(uploaded_file.name).stem
        if Image is not None:
            with Image.open(uploaded_file) as im:
                im.verify()
            uploaded_file.seek(0)
            with Image.open(uploaded_file) as im:
                im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
                if crop_box and all(isinstance(v, (int, float)) for v in crop_box):
                    x, y, w, h = [int(max(0, v)) for v in crop_box]
                    if w > 10 and h > 10:
                        im = im.crop((x, y, min(im.width, x + w), min(im.height, y + h)))
                if max(im.size) > 1600:
                    resample = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS')
                    im.thumbnail((1600, 1600), resample)
                buf = io.BytesIO()
                im.save(buf, format='WEBP', quality=86, method=6)
                out_bytes = buf.getvalue()
                w_px, h_px = im.size
            out_name = f'{stem}.webp'
        else:
            out_bytes = uploaded_file.read()
            w_px, h_px = _read_image_dimensions(out_bytes)
            out_name = f'{stem}{ext}'
        asset = MediaAsset(
            title=(title or stem.replace('-', ' ').title())[:195],
            folder=folder,
            alt_text=alt_text.strip()[:250],
            caption=caption.strip()[:295],
            focal_point=focal_point or 'center',
            media_type='image',
            width=w_px,
            height=h_px,
            size_bytes=len(out_bytes),
            uploaded_by=uploaded_by,
        )
        asset.file.save(out_name, ContentFile(out_bytes), save=True)
        return asset

    if ext in ALLOWED_VIDEO_EXTS:
        if size > MAX_VIDEO_BYTES:
            raise ValidationError('Video exceeds 50 MB size limit.')
        asset = MediaAsset(
            title=(title or Path(uploaded_file.name).stem)[:195],
            folder=folder,
            alt_text=alt_text.strip()[:250],
            caption=caption.strip()[:295],
            media_type='video',
            size_bytes=size,
            uploaded_by=uploaded_by,
        )
        asset.file.save(uploaded_file.name, uploaded_file, save=True)
        return asset

    raise ValidationError('Unsupported file type. Allowed: jpg, jpeg, png, webp, mp4.')


def validate_document_upload(uploaded_file):
    if not uploaded_file:
        return
    ext = Path(uploaded_file.name).suffix.lower()
    size = getattr(uploaded_file, 'size', 0)
    if ext not in ALLOWED_DOC_EXTS:
        raise ValidationError('Unsupported document file type. Allowed: pdf, docx, xlsx, csv.')
    if size > MAX_DOC_BYTES:
        raise ValidationError('Document exceeds 20 MB limit.')


def find_media_usages(asset: MediaAsset) -> List[str]:
    """Return list of CMS objects referencing this MediaAsset so used files cannot be silently deleted."""
    usages = []
    s = SiteSetting.get_solo()
    if s.logo_light_id == asset.id:
        usages.append('Site Settings: Light Logo')
    if s.logo_dark_id == asset.id:
        usages.append('Site Settings: Header Logo')
    for sl in HomeSlide.objects.filter(image=asset):
        usages.append(f'Home Slide: {sl.title_en}')
    for hs in HomeSection.objects.filter(image=asset):
        usages.append(f'Home Section: {hs.label}')
    for d in Department.objects.filter(image=asset):
        usages.append(f'Department: {d.name_en}')
    for ev in CampusEvent.objects.filter(hero_image=asset):
        usages.append(f'Event: {ev.title}')
    for nw in NewsArticle.objects.filter(featured_image=asset):
        usages.append(f'News: {nw.title}')
    for pg in PageContent.objects.filter(banner_image=asset):
        usages.append(f'Page: {pg.title_en}')
    for rec in Recruiter.objects.filter(logo=asset):
        usages.append(f'Recruiter Logo: {rec.name}')
    for fac in CampusFacility.objects.filter(image=asset):
        usages.append(f'Facility: {fac.name_en}')
    for seo in PageSEO.objects.filter(og_image=asset):
        usages.append(f'SEO OG Image: {seo.path}')
    return usages


def send_submission_emails(sub):
    """Notify configured college office emails and send auto-acknowledgement to submitter."""
    s = SiteSetting.get_solo()
    recipients = [e.strip() for e in (s.notification_emails or '').split(',') if '@' in e]
    if recipients:
        try:
            send_mail(
                subject=f'[JKKMCT {sub.get_form_type_display()}] New submission from {sub.name}',
                message=f'Type: {sub.get_form_type_display()}\nName: {sub.name}\nEmail: {sub.email}\nPhone: {sub.phone}\nSubject: {sub.subject}\nDetails: {json.dumps(sub.payload_json, indent=2)}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=recipients,
                fail_silently=True,
            )
        except Exception:
            pass
    if sub.email and '@' in sub.email:
        try:
            send_mail(
                subject='Acknowledgement — J.K.K. Munirajah College of Technology (Autonomous)',
                message=f'Dear {sub.name},\n\nThank you for contacting J.K.K. Munirajah College of Technology. Your {sub.get_form_type_display().lower()} has been received and will be reviewed shortly.\n\nHelpline: {s.admission_helpline} | Office: {s.office_phone}\nWebsite: https://jkkmct.edu.in/',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[sub.email],
                fail_silently=True,
            )
        except Exception:
            pass


def build_daily_backup_if_needed() -> Path:
    """Create a daily JSON/SQLite snapshot inside backups/ (non-destructive)."""
    backup_dir = Path(settings.BASE_DIR) / 'backups'
    backup_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    out_file = backup_dir / f'jkkmct-db-{today}.sqlite3'
    db_file = Path(settings.DATABASES['default']['NAME'])
    if db_file.exists() and not out_file.exists():
        out_file.write_bytes(db_file.read_bytes())
    return out_file if out_file.exists() else db_file


def export_queryset_csv(headers: List[str], rows: List[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8-sig')

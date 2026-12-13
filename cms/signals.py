"""Automatic public cache invalidation signals whenever CMS content models change."""

from django.db.models.signals import post_delete, post_save

from .models import (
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

CMS_PUBLIC_MODELS = (
    SiteSetting,
    HomeSection,
    HomeSlide,
    NavigationMenuItem,
    AdmissionFieldConfig,
    PageSEO,
    PageContent,
    NewsArticle,
    Department,
    Programme,
    FacultyMember,
    DocumentAsset,
    Recruiter,
    MoURecord,
    Committee,
    BusRoute,
    CampusFacility,
    CampusEvent,
    ResearchItem,
    Testimonial,
    FAQItem,
    AwardItem,
)


def _on_cms_content_change(sender, **kwargs):
    from .public_bridge import bump_cms_cache_version

    bump_cms_cache_version()


def register_cms_signals():
    """Connect post_save and post_delete handlers for all CMS-backed public models."""
    for model in CMS_PUBLIC_MODELS:
        uid = f'jkkmct_cms_sync_{model._meta.model_name}'
        post_save.connect(_on_cms_content_change, sender=model, dispatch_uid=f'{uid}_save')
        post_delete.connect(_on_cms_content_change, sender=model, dispatch_uid=f'{uid}_del')

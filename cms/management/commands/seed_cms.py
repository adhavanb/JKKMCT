from django.core.management.base import BaseCommand
from cms.seed import ensure_cms_seeded


class Command(BaseCommand):
    help = 'Seed verified JKKMCT data into CMS database tables.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Re-check and populate missing records.')

    def handle(self, *args, **options):
        ensure_cms_seeded(force=bool(options.get('force')))
        from cms.models import Department, Programme, FacultyMember, NewsArticle, CampusEvent, DocumentAsset, MediaAsset, Recruiter
        self.stdout.write(self.style.SUCCESS(
            f'CMS seeded: {Department.objects.count()} depts, {Programme.objects.count()} programmes, '
            f'{FacultyMember.objects.count()} faculty, {NewsArticle.objects.count()} news rows, '
            f'{CampusEvent.objects.count()} events, {DocumentAsset.objects.count()} docs, '
            f'{MediaAsset.objects.count()} media assets, {Recruiter.objects.count()} recruiters.'
        ))

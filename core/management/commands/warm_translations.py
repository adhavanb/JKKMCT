import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.test import Client
from core.data_loader import load_site_data


class Command(BaseCommand):
    help = 'Pre-warm Tamil translations for all site pages into data/ta_translations.json'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Starting Tamil translation pre-warm...'))
        c = Client()
        routes = [
            '/', '/preloader/', '/styleguide/', '/campus-3d/', '/search/?q=CSE',
            '/about/trust/', '/about/vision-mission/', '/about/founder-desk/',
            '/about/chairman-desk/', '/about/secretary-desk/', '/about/principal-desk/',
            '/about/ranking-accreditation/', '/about/committees/', '/contact/',
            '/academics/departments/', '/academics/programmes/', '/academics/achievements/',
            '/academics/library/', '/admission/', '/examinations/',
            '/placement/training/', '/placement/mous/', '/placement/recruiters/', '/placement/records/',
            '/research/policy/', '/research/faculty-works/', '/research/patents/',
            '/research/funding/', '/research/student-projects/',
            '/support/grievance/', '/support/anti-ragging/', '/support/sc-st-cell/',
            '/support/internal-complaints/', '/support/counsellor/', '/support/welfare-club/',
            '/support/helpdesk/', '/support/alumni/', '/support/naac/', '/support/iqac/',
            '/support/idea-lab/', '/support/feedback/',
            '/life-at-jkkmct/', '/news-events/', '/bus-routes/', '/documents/',
        ]
        data = load_site_data()
        for dept in data.get('departments', []):
            if 'slug' in dept:
                routes.append(f"/academics/departments/{dept['slug']}/")

        success = 0
        for url in routes:
            sep = '&' if '?' in url else '?'
            try:
                r = c.get(f'{url}{sep}lang=ta', HTTP_HOST='localhost')
                if r.status_code == 200:
                    success += 1
                else:
                    self.stdout.write(self.style.WARNING(f'Non-200 on {url}: {r.status_code}'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error fetching {url}: {e}'))

        cache_path = Path(settings.BASE_DIR) / 'data' / 'ta_translations.json'
        if cache_path.exists():
            with open(cache_path, 'r', encoding='utf-8') as f:
                cache = json.load(f)
            total = len(cache)
        else:
            total = 0

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully pre-warmed {success}/{len(routes)} pages. Total Tamil translations in cache: {total}'
            )
        )

import gzip
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from .data_loader import load_site_data


class MultiPageSiteTests(TestCase):
    def test_all_dedicated_pages_return_200(self):
        routes = [
            '/',
            '/preloader/',
            '/styleguide/',
            '/campus-3d/',
            '/search/?q=CSE',
            '/about/trust/',
            '/about/vision-mission/',
            '/about/founder-desk/',
            '/about/chairman-desk/',
            '/about/secretary-desk/',
            '/about/principal-desk/',
            '/about/ranking-accreditation/',
            '/about/committees/',
            '/contact/',
            '/academics/departments/',
            '/academics/programmes/',
            '/academics/achievements/',
            '/academics/library/',
            '/admission/',
            '/examinations/',
            '/placement/training/',
            '/placement/mous/',
            '/placement/recruiters/',
            '/placement/records/',
            '/research/policy/',
            '/research/faculty-works/',
            '/research/patents/',
            '/research/funding/',
            '/research/student-projects/',
            '/support/grievance/',
            '/support/anti-ragging/',
            '/support/sc-st-cell/',
            '/support/internal-complaints/',
            '/support/counsellor/',
            '/support/welfare-club/',
            '/support/helpdesk/',
            '/support/alumni/',
            '/support/naac/',
            '/support/iqac/',
            '/support/idea-lab/',
            '/support/feedback/',
            '/life-at-jkkmct/',
            '/news-events/',
            '/bus-routes/',
            '/documents/',
        ]
        for url in routes:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Failed route: {url}')
            html_low = resp.content.decode('utf-8').lower()
            self.assertNotIn('bannari amman', html_low, f'Found leftover template text on {url}')
            self.assertNotIn('rajasthan', html_low, f'Found leftover Rajasthan link on {url}')
            self.assertNotIn('rajpms', html_low, f'Found leftover Rajasthan portal on {url}')

    def test_every_department_has_dedicated_page(self):
        data = load_site_data()
        self.assertEqual(len(data['departments']), 12)
        for dept in data['departments']:
            url = reverse('core:department_detail', kwargs={'slug': dept['slug']})
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Failed dept: {url}')
            self.assertGreater(len(dept['faculty']), 0)
            html = resp.content.decode('utf-8')
            self.assertIn(dept['image'], html)
            self.assertTrue(len(dept['peo_pso']) > 0)

    def test_founder_and_achievements_full_details(self):
        founder_html = self.client.get('/about/founder-desk/').content.decode('utf-8')
        self.assertIn('Dr. J.K.K. Munirajah', founder_html)
        self.assertIn('Bolton Institute of Technology', founder_html)
        self.assertIn('leader-founder.webp', founder_html)

        ach_html = self.client.get('/academics/achievements/').content.decode('utf-8')
        self.assertIn('District Eco-SDG Champion 2025', ach_html)
        self.assertIn('sports-ground.webp', ach_html)

        # Verify all 12 departments use 12 unique images
        data = load_site_data()
        dept_imgs = [d['image'] for d in data['departments']]
        self.assertEqual(len(set(dept_imgs)), 12)

    def test_legacy_php_redirects_301(self):
        legacy = [
            ('/abouttrust.php', '/about/trust/'),
            ('/vision-mission.php', '/about/vision-mission/'),
            ('/departments.php', '/academics/departments/'),
            ('/mous.php', '/placement/mous/'),
            ('/patent-publications.php', '/research/patents/'),
            ('/online-grievance.php', '/support/grievance/'),
            ('/contact.php', '/contact/'),
            ('/ejournals.php', '/academics/library/'),
            ('/welfare_club.php', '/support/welfare-club/'),
            ('/women_empower.php', '/support/internal-complaints/'),
        ]
        for old_path, new_path in legacy:
            resp = self.client.get(old_path)
            self.assertEqual(resp.status_code, 301)
            self.assertEqual(resp['Location'], new_path)

    def test_strict_language_switching_and_palette(self):
        en_resp = self.client.get('/?lang=en')
        self.assertIn('data-lang="en"', en_resp.content.decode('utf-8'))

        ta_resp = self.client.get('/?lang=ta')
        self.assertIn('data-lang="ta"', ta_resp.content.decode('utf-8'))

        css_text = (Path(settings.BASE_DIR) / 'static' / 'css' / 'main.css').read_text(encoding='utf-8').lower()
        self.assertIn('#0a192f', css_text)
        self.assertIn('#d4a017', css_text)
        self.assertNotIn('#0b3d2e', css_text)

        js_gz = len(gzip.compress((Path(settings.BASE_DIR) / 'static' / 'js' / 'ui.js').read_bytes()))
        self.assertLessEqual(js_gz, 90 * 1024)

        img_dir = Path(settings.BASE_DIR) / 'static' / 'img'
        self.assertTrue((img_dir / 'jkkmct-crest.png').exists())
        self.assertLessEqual((img_dir / 'hero-aerial.webp').stat().st_size, 120 * 1024)
        self.assertIn('jkkmct-crest.png', en_resp.content.decode('utf-8'))
        self.assertIn('hero-aerial.webp', en_resp.content.decode('utf-8'))
        self.assertIn('alumni-alagar.webp', en_resp.content.decode('utf-8'))
        self.assertIn('jkkmct-preloader.mp4', en_resp.content.decode('utf-8'))
        self.assertIn('muted playsinline', en_resp.content.decode('utf-8'))
        self.assertTrue((Path(settings.BASE_DIR) / 'static' / 'video' / 'jkkmct-preloader.mp4').exists())
        en_html = en_resp.content.decode('utf-8')
        self.assertIn('Thookenaickenpalayam, Erode, covering 23.58 acres', en_html)
        self.assertIn('Join us in building a sustainable future through education.', en_html)
        self.assertIn('Latest News', en_html)
        self.assertIn('TIME TABLE 2021-R - NOV / DEC 2026', en_html)
        self.assertIn('RESEARCH &amp; INNOVATION', en_html)
        self.assertIn('Why Choose Us', en_html)
        self.assertIn('Aptitude Session', en_html)
        self.assertIn('Group Discussion', en_html)
        self.assertIn('Placement Process', en_html)
        self.assertIn('What Media Says', en_html)
        self.assertIn('partner-01.webp', en_html)
        # Verify exact homepage section order
        self.assertLess(en_html.find('About the Campus'), en_html.find('Latest News'))
        self.assertLess(en_html.find('Latest News'), en_html.find('RESEARCH &amp; INNOVATION'))
        self.assertLess(en_html.find('RESEARCH &amp; INNOVATION'), en_html.find('Why Choose Us'))
        self.assertLess(en_html.find('Why Choose Us'), en_html.find('In Focus'))
        self.assertLess(en_html.find('In Focus'), en_html.find('Placement Highlights'))
        self.assertLess(en_html.find('Placement Highlights'), en_html.find('What Media Says'))
        self.assertLess(en_html.find('What Media Says'), en_html.find('Alumni Voices'))

    def test_auto_tamil_translation_and_persistence(self):
        # 1. Request with ?lang=ta
        resp = self.client.get('/?lang=ta', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('data-lang="ta"', html)
        self.assertIn('சேர்க்கை', html)
        # Check cookie was set
        self.assertIn('jkkmct_lang', resp.cookies)
        self.assertEqual(resp.cookies['jkkmct_lang'].value, 'ta')

        # 2. Follow-up request to another page WITHOUT ?lang=ta (relying on cookie)
        resp_follow = self.client.get('/about/trust/', HTTP_HOST='localhost')
        self.assertEqual(resp_follow.status_code, 200)
        follow_html = resp_follow.content.decode('utf-8')
        self.assertIn('data-lang="ta"', follow_html)
        self.assertIn('அறக்கட்டளை', follow_html)

        # 3. Switch back to EN
        resp_en = self.client.get('/?lang=en', HTTP_HOST='localhost')
        self.assertEqual(resp_en.status_code, 200)
        en_html = resp_en.content.decode('utf-8')
        self.assertIn('data-lang="en"', en_html)
        self.assertEqual(resp_en.cookies['jkkmct_lang'].value, 'en')

    def test_dynamic_new_section_auto_translation(self):
        from core.translator import translate_html_to_tamil
        new_snippet = (
            '<div class="new-feature">'
            '  <h3>Advanced Computing and Robotics Center</h3>'
            '  <p>Our students build cutting-edge artificial intelligence models.</p>'
            '</div>'
        )
        translated = translate_html_to_tamil(new_snippet)
        # Verify it translated to Tamil characters
        import re
        ta_matches = re.findall(r'[\u0B80-\u0BFF]+', translated)
        self.assertTrue(len(ta_matches) > 0, 'Dynamic section was not auto-translated to Tamil!')


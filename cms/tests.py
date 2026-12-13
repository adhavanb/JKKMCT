import io
import json
from pathlib import Path
from PIL import Image

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from cms.models import (
    AdminUserProfile,
    AuditLog,
    ContentRevision,
    Department,
    DocumentAsset,
    FacultyMember,
    FormSubmission,
    HomeSection,
    HomeSlide,
    MediaAsset,
    NewsArticle,
    PageContent,
    SiteSetting,
)
from cms.seed import ensure_cms_seeded


def _make_png_upload(name='test_banner.png', size=(120, 80), color=(27, 42, 74)):
    buf = io.BytesIO()
    img = Image.new('RGB', size, color=color)
    img.save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class JkkmctCmsMasterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_cms_seeded()
        cls.super_user = User.objects.get(username='admin@jkkmct.edu.in')

        cls.admin_user = User.objects.create_user('cms_admin@jkkmct.edu.in', 'cms_admin@jkkmct.edu.in', 'AdminPass#2026', is_staff=True)
        AdminUserProfile.objects.create(user=cls.admin_user, full_name='Office Admin', role=AdminUserProfile.ROLE_ADMIN)

        cls.editor_user = User.objects.create_user('editor@jkkmct.edu.in', 'editor@jkkmct.edu.in', 'EditorPass#2026')
        AdminUserProfile.objects.create(user=cls.editor_user, full_name='Dept Editor', role=AdminUserProfile.ROLE_EDITOR)

        cls.viewer_user = User.objects.create_user('viewer@jkkmct.edu.in', 'viewer@jkkmct.edu.in', 'ViewerPass#2026')
        AdminUserProfile.objects.create(user=cls.viewer_user, full_name='Audit Viewer', role=AdminUserProfile.ROLE_VIEWER)

    def _login(self, identifier: str, password: str) -> Client:
        c = Client()
        resp = c.post('/admin/login/', {'email': identifier, 'password': password})
        self.assertEqual(resp.status_code, 302)
        return c

    def test_1_unauthenticated_blocked_and_noindex(self):
        c = Client()
        for url in ('/admin/', '/admin/home/sections/', '/admin/inquiries/contact/', '/admin/users/', '/admin/audit-logs/'):
            resp = c.get(url)
            self.assertEqual(resp.status_code, 302, f'{url} should redirect unauthenticated users')
            self.assertIn('/admin/login/', resp['Location'])

        login_resp = c.get('/admin/login/')
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn('noindex', login_resp.headers.get('X-Robots-Tag', ''))

    def test_2_role_based_access_enforcement_all_4_roles(self):
        viewer = self._login('viewer@jkkmct.edu.in', 'ViewerPass#2026')
        self.assertEqual(viewer.get('/admin/').status_code, 200)
        self.assertEqual(viewer.get('/admin/home/sections/').status_code, 200)
        self.assertEqual(viewer.post('/admin/home/sections/', {'action': 'reorder_all'}).status_code, 403)
        self.assertEqual(viewer.get('/admin/inquiries/contact/').status_code, 403)
        self.assertEqual(viewer.get('/admin/users/').status_code, 403)
        self.assertEqual(viewer.get('/admin/audit-logs/').status_code, 403)
        self.assertEqual(viewer.get('/admin/theme/').status_code, 403)

        editor = self._login('editor@jkkmct.edu.in', 'EditorPass#2026')
        self.assertEqual(editor.get('/admin/news-events/').status_code, 200)
        self.assertEqual(editor.get('/admin/inquiries/contact/').status_code, 403)
        self.assertEqual(editor.post('/admin/settings/', {'action': 'save_settings'}).status_code, 403)
        self.assertEqual(editor.get('/admin/users/').status_code, 403)
        self.assertEqual(editor.get('/admin/audit-logs/').status_code, 403)
        self.assertEqual(editor.get('/admin/theme/').status_code, 403)

        admin = self._login('cms_admin@jkkmct.edu.in', 'AdminPass#2026')
        self.assertEqual(admin.get('/admin/inquiries/contact/').status_code, 200)
        self.assertEqual(admin.get('/admin/settings/').status_code, 200)
        self.assertEqual(admin.get('/admin/seo/').status_code, 200)
        self.assertEqual(admin.get('/admin/users/').status_code, 403)
        self.assertEqual(admin.get('/admin/audit-logs/').status_code, 403)
        self.assertEqual(admin.get('/admin/theme/').status_code, 403)

        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        all_sidebar_routes = [
            '/admin/', '/admin/search/?q=CSE', '/admin/home/slider/', '/admin/home/sections/',
            '/admin/about/', '/admin/academics/', '/admin/academics/faculty/',
            '/admin/admissions/', '/admin/research/', '/admin/placement/', '/admin/quality/',
            '/admin/campus-life/', '/admin/news-events/', '/admin/documents/', '/admin/media/',
            '/admin/inquiries/contact/', '/admin/inquiries/admission/', '/admin/inquiries/feedback/',
            '/admin/menus/', '/admin/pages/', '/admin/settings/', '/admin/theme/',
            '/admin/seo/', '/admin/users/', '/admin/audit-logs/',
        ]
        for route in all_sidebar_routes:
            r = sa.get(route)
            self.assertEqual(r.status_code, 200, f'Super Admin failed on {route}')

        backup_resp = sa.get('/admin/backup/download/')
        self.assertEqual(backup_resp.status_code, 200)
        self.assertEqual(backup_resp['Content-Type'], 'application/zip')

    def test_3_dashboard_counts_real_jkkmct_data(self):
        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        resp = sa.get('/admin/')
        html = resp.content.decode('utf-8')
        self.assertContains(resp, str(FacultyMember.objects.count()))
        self.assertContains(resp, str(NewsArticle.objects.count()))
        self.assertContains(resp, str(Department.objects.count()))
        self.assertNotIn('JKKM Pharmacy', html)

    def test_4_home_section_edit_and_revision_restore_reflects_live(self):
        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        about_sec = HomeSection.objects.get(key='about')
        original_title = about_sec.title_en

        sa.post('/admin/home/sections/', {
            'action': 'save_section',
            'section_id': about_sec.id,
            'order': about_sec.order,
            'is_visible': 'on',
            'eyebrow_en': 'About the Campus',
            'title_en': 'JKKMCT Live CMS Updated Title',
            'title_ta': about_sec.title_ta,
        })
        home_html = Client().get('/').content.decode('utf-8')
        self.assertIn('JKKMCT Live CMS Updated Title', home_html)

        rev = ContentRevision.objects.filter(content_type='HomeSection', object_id=str(about_sec.id)).first()
        self.assertIsNotNone(rev)
        sa.post(f'/admin/revisions/restore/{rev.id}/')
        home_html_restored = Client().get('/').content.decode('utf-8')
        self.assertIn(original_title, home_html_restored)

        # Verify Theme Settings custom color immediately reflects on public /
        sa.post('/admin/theme/', {'brand_navy_hex': '#EE82EE', 'brand_gold_hex': '#C9A227'})
        themed_home = Client().get('/').content.decode('utf-8')
        self.assertIn('--navy-900: #EE82EE;', themed_home)
        sa.post('/admin/theme/', {'reset_default': '1'})

        # Verify Testimonials, FAQs & Awards managed in CMS reflect live on homepage
        sa.post('/admin/home/sections/?tab=testimonials', {
            'action': 'save_testimonial',
            'name': 'Ms. Divya S (2023 CSE)',
            'quote': 'Dynamic CMS testimonial visible immediately.',
        })
        sa.post('/admin/home/sections/?tab=faqs', {
            'action': 'save_faq',
            'question_en': 'Is live CMS FAQ dynamic?',
            'answer_en': 'Yes, saved cleanly to database.',
        })
        sa.post('/admin/home/sections/?tab=awards', {
            'action': 'save_award',
            'year': '2026',
            'title_en': 'JKKMCT Dynamic Excellence 2026',
        })
        live_home = Client().get('/').content.decode('utf-8')
        self.assertIn('Ms. Divya S (2023 CSE)', live_home)
        self.assertIn('Is live CMS FAQ dynamic?', live_home)
        self.assertIn('JKKMCT Dynamic Excellence 2026', live_home)

        # Verify About Trust edit in CMS reflects immediately on /about/trust/
        trust_pg = PageContent.objects.get(slug='about-trust')
        sa.post('/admin/about/', {
            'action': 'save_page',
            'page_id': trust_pg.id,
            'title_en': trust_pg.title_en,
            'body_en': 'Annai JKK Sampoorani Ammal Charitable Trust live CMS verification text.',
            'status': 'published',
            'is_confirmed': 'on',
        })
        self.assertContains(Client().get('/about/trust/'), 'Annai JKK Sampoorani Ammal Charitable Trust live CMS verification text.')

        # Verify Admission Helpdesk dedicated page returns 200 and saves callback to Admission inbox
        hd_get = pub.get('/admission-helpdesk/')
        self.assertEqual(hd_get.status_code, 200)
        hd_sum = pub.session['helpdesk_captcha']
        pub.post('/admission-helpdesk/', {
            'name': 'Priya K',
            'phone': '9876501234',
            'topic': 'Scholarship & First Graduate Fee Waiver',
            'message': 'Please confirm First Graduate fee concession rules.',
            'captcha_expected': '1',
            'captcha_answer': hd_sum,
        })
        self.assertTrue(FormSubmission.objects.filter(name='Priya K', form_type='admission').exists())

    def test_5_media_upload_alt_text_in_use_guard_and_agri_poster_block(self):
        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')

        # Missing alt text rejected cleanly
        sa.post('/admin/media/', {
            'action': 'upload',
            'file': _make_png_upload('no_alt.png'),
            'alt_text': '',
            'folder': 'gallery',
        })
        self.assertFalse(MediaAsset.objects.filter(title='No Alt').exists())

        # Valid upload auto-converts to WebP with dimensions
        sa.post('/admin/media/', {
            'action': 'upload',
            'file': _make_png_upload('convocation_stage.png'),
            'title': 'Convocation Stage 2026',
            'alt_text': 'Convocation stage at JKKMCT main auditorium',
            'folder': 'events',
        })
        asset = MediaAsset.objects.get(title='Convocation Stage 2026')
        self.assertTrue(asset.file.name.endswith('.webp'))
        self.assertEqual((asset.width, asset.height), (120, 80))

        # Attach to HomeSlide poster -> verify delete is blocked while referenced
        sa.post('/admin/home/slider/', {
            'action': 'save_slide',
            'slide_type': HomeSlide.TYPE_POSTER,
            'title_en': 'Convocation Day Highlight',
            'image_id': asset.id,
            'link_url': '/events/',
            'order': 2,
            'is_active': 'on',
        })
        self.assertTrue(HomeSlide.objects.filter(image=asset).exists())

        sa.post('/admin/media/', {'action': 'delete_asset', 'asset_id': asset.id})
        self.assertTrue(MediaAsset.objects.filter(id=asset.id).exists())

        # Agricultural College poster guard
        sa.post('/admin/media/', {
            'action': 'upload',
            'file': _make_png_upload('agri_college_flyer.png'),
            'title': 'JKKM College of Agricultural Science Poster',
            'alt_text': 'Agrical B.Sc Agriculture flyer',
            'folder': 'events',
        })
        agri_asset = MediaAsset.objects.get(title='JKKM College of Agricultural Science Poster')
        sa.post('/admin/home/slider/', {
            'action': 'save_slide',
            'slide_type': HomeSlide.TYPE_POSTER,
            'title_en': 'Agri Poster Test',
            'image_id': agri_asset.id,
            'link_url': '/',
            'order': 9,
            'is_active': 'on',
        })
        self.assertFalse(HomeSlide.objects.filter(image=agri_asset).exists())

    def test_6_news_draft_preview_publish_and_search(self):
        editor = self._login('editor@jkkmct.edu.in', 'EditorPass#2026')
        editor.post('/admin/news-events/news/', {
            'action': 'save_news',
            'title': 'National Robotics Hackathon 2026 Draft',
            'category': 'Hackathon',
            'department': 'CSE',
            'published_date': '02 Dec 2026',
            'status': 'draft',
            'summary': 'Inter-collegiate robotics showcase.',
        })
        art = NewsArticle.objects.get(title='National Robotics Hackathon 2026 Draft')
        self.assertNotContains(Client().get('/news-events/'), 'National Robotics Hackathon 2026 Draft')

        prev_resp = editor.get(f'/admin/news-events/news/?preview_news={art.id}')
        self.assertContains(prev_resp, 'Pre-Publish Preview')
        self.assertContains(prev_resp, 'National Robotics Hackathon 2026 Draft')

        editor.post('/admin/news-events/news/', {
            'action': 'save_news',
            'news_id': art.id,
            'title': 'National Robotics Hackathon 2026 Live',
            'category': 'Hackathon',
            'department': 'CSE',
            'published_date': '02 Dec 2026',
            'status': 'published',
            'summary': 'Inter-collegiate robotics showcase.',
        })
        self.assertContains(Client().get('/news-events/'), 'National Robotics Hackathon 2026 Live')

    def test_7_document_vault_and_download_counter(self):
        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        # Cannot publish empty document
        sa.post('/admin/documents/', {
            'action': 'save_doc',
            'title': 'Missing File Test Doc',
            'category': 'General',
            'status': 'published',
            'is_public': 'on',
        })
        self.assertFalse(DocumentAsset.objects.filter(title='Missing File Test Doc').exists())

        pdf_file = SimpleUploadedFile('naac_sample.pdf', b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF', content_type='application/pdf')
        sa.post('/admin/documents/', {
            'action': 'save_doc',
            'title': 'Sample Verified PDF 2026',
            'category': 'General',
            'academic_year': '2025-26',
            'file': pdf_file,
            'status': 'published',
            'is_public': 'on',
        })
        doc = DocumentAsset.objects.get(title='Sample Verified PDF 2026')
        dl = Client().get(f'/documents/{doc.id}/download/')
        self.assertEqual(dl.status_code, 200)
        doc.refresh_from_db()
        self.assertEqual(doc.download_count, 1)

    def test_8_public_forms_persist_to_admin_inbox_custom_page_and_logout_all(self):
        pub = Client()
        c_get = pub.get('/contact/')
        self.assertEqual(c_get.status_code, 200)
        expected_sum = pub.session['contact_captcha']
        pub.post('/contact/', {
            'name': 'Karthik R',
            'email': 'karthik@example.com',
            'phone': '9876543210',
            'subject': 'Autonomous Syllabus Copy',
            'message': 'Please share B.E. CSE 2024 regulation syllabus link.',
            'captcha_expected': '1',
            'captcha_answer': expected_sum,
        })
        sub = FormSubmission.objects.get(name='Karthik R', form_type='contact')

        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        inbox_resp = sa.get(f'/admin/inquiries/contact/?open={sub.id}')
        self.assertContains(inbox_resp, 'Karthik R')
        self.assertContains(inbox_resp, 'Autonomous Syllabus Copy')

        sa.post(f'/admin/inquiries/contact/', {
            'action': 'send_reply',
            'sub_id': sub.id,
            'reply_message': 'Sent the syllabus PDF link cleanly.',
        })
        sub.refresh_from_db()
        self.assertEqual(sub.status, FormSubmission.STATUS_CONTACTED)
        self.assertEqual(len(sub.reply_history_json), 1)

        # Custom Page Builder check
        sa.post('/admin/pages/', {
            'action': 'save_page',
            'title_en': 'Merit Scholarship 2026',
            'slug': 'merit-scholarship-2026',
            'status': 'published',
            'body_en': 'Details verified by JKKMCT Admissions Office.',
        })
        self.assertContains(Client().get('/p/merit-scholarship-2026/'), 'Merit Scholarship 2026')

        # Audit Logs verify WHO/WHAT/WHEN and Session Logout All invalidates current session
        self.assertTrue(AuditLog.objects.exists())
        sa.post('/admin/logout-all/')
        self.assertEqual(sa.get('/admin/').status_code, 302)

    def test_9_cms_edits_immediately_invalidate_and_reflect_publicly(self):
        pub = Client()
        # Prime cache before edits
        self.assertEqual(pub.get('/').status_code, 200)
        self.assertEqual(pub.get('/placement/training/').status_code, 200)

        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')
        # 1. Placement Officer update reflects across Placement, Helpdesk, Support & Mobile Drawer
        sa.post('/admin/placement/officer/', {
            'action': 'save_officer',
            'placement_officer_name': 'Adhavan Bala',
            'placement_officer_phone': '9000012345',
            'placement_email': 'tpo@jkkmct.edu.in',
        })
        for url in ('/placement/training/', '/placement/recruiters/', '/placement/records/', '/support/helpdesk/', '/admission-helpdesk/', '/contact/', '/'):
            resp = pub.get(url)
            self.assertEqual(resp.status_code, 200)
            if url != '/':
                self.assertContains(resp, 'Adhavan Bala')
            self.assertContains(resp, '9000012345')

        # 2. Direct model edit (without row count change) on HomeSection & PageContent invalidates immediately
        hero = HomeSection.objects.get(key='hero')
        hero.title_en = 'Updated Autonomous Engineering Excellence'
        hero.save()
        self.assertContains(pub.get('/'), 'Updated Autonomous Engineering Excellence')

        training_page = PageContent.objects.get(slug='placement-training')
        training_page.body_en = 'Updated industry coding and aptitude bootcamp schedule.'
        training_page.save()
        self.assertContains(pub.get('/placement/training/'), 'Updated industry coding and aptitude bootcamp schedule.')

        fees_page = PageContent.objects.get(slug='admission-fees')
        fees_page.body_en = 'Updated 2026-27 First Graduate and Scholarship fee waiver details.'
        fees_page.save()
        self.assertContains(pub.get('/admission/'), 'Updated 2026-27 First Graduate and Scholarship fee waiver details.')

        # 3. COE details in SiteSetting reflect on Examinations page
        sa.post('/admin/settings/', {
            'college_name': 'J.K.K. Munirajah College of Technology',
            'college_name_ta': 'ஜே.கே.கே. முனிராஜா தொழில்நுட்பக் கல்லூரி',
            'tagline': 'Autonomous',
            'tagline_ta': 'தன்னாட்சி',
            'tnea_code': '2758',
            'campus_acres': '23.58 acres',
            'campus_acres_alt': '',
            'office_phone': '04285-260754 / 55',
            'admission_landline': '04285-260755',
            'admission_helpline': '7010262520',
            'whatsapp_number': '9789339900',
            'placement_officer_name': 'Adhavan Bala',
            'placement_officer_phone': '9000012345',
            'placement_email': 'tpo@jkkmct.edu.in',
            'coe_name': 'Dr. R. COE Test',
            'coe_email': 'coe_new@jkkmct.edu.in',
            'coe_phone': '9888877777',
            'general_email': 'principal@jkkmct.edu.in',
            'notification_emails': 'principal@jkkmct.edu.in',
            'address_en': 'T.N. Palayam, Erode',
            'address_ta': 'டி.என். பாளையம்',
            'working_hours': 'Mon-Sat',
            'radio_station': 'JKKM FM 89.6',
            'footer_about_en': 'Established 2008',
            'footer_about_ta': '2008',
            'google_maps_embed': 'https://www.google.com/maps/embed?pb=test',
            'intro_enabled': 'on',
            'poster_enabled': 'on',
            'campus_3d_ready': 'on',
        })
        exam_resp = pub.get('/examinations/')
        self.assertContains(exam_resp, 'Dr. R. COE Test')
        self.assertContains(exam_resp, 'coe_new@jkkmct.edu.in')
        self.assertContains(exam_resp, '9888877777')

    def test_10_full_crud_across_collections_and_rich_html_rendering(self):
        from cms.models import AdmissionFieldConfig, BusRoute, CampusEvent, CampusFacility, Committee, MoURecord, PageSEO, Programme
        from core.templatetags.rich_text import rich_html

        sa = self._login('admin@jkkmct.edu.in', 'JKKMCT@Admin2026')

        # Toolbar script & styles present in CMS admin edit views
        self.assertContains(sa.get('/admin/about/'), 'cms-rte-toolbar')

        # Safe rich_html filter renders formatting & strips scripts
        rendered = str(rich_html('<b>Approved</b><script>alert(1)</script><a href="https://jkkmct.edu.in">Portal</a>'))
        self.assertIn('<b>Approved</b>', rendered)
        self.assertNotIn('<script>', rendered)
        self.assertIn('https://jkkmct.edu.in', rendered)

        # HomeSection create + delete
        sa.post('/admin/home/sections/', {'action': 'create_section', 'label': 'Temp Highlight', 'key': 'temp_highlight'})
        hs = HomeSection.objects.get(key='temp_highlight')
        sa.post('/admin/home/sections/', {'action': 'delete_section', 'section_id': hs.id})
        self.assertFalse(HomeSection.objects.filter(id=hs.id).exists())

        # About PageContent create + delete
        sa.post('/admin/about/', {'action': 'create_page', 'title_en': 'Temp Governance', 'slug': 'temp-governance'})
        pg = PageContent.objects.get(slug='temp-governance')
        sa.post('/admin/about/', {'action': 'delete_page', 'page_id': pg.id})
        self.assertFalse(PageContent.objects.filter(id=pg.id).exists())

        # Department & Programme create + delete
        sa.post('/admin/academics/departments/', {'action': 'save_department', 'name_en': 'Robotics Engineering', 'short_code': 'ROBO'})
        dept = Department.objects.get(short_code='ROBO')
        sa.post('/admin/academics/programmes/', {'action': 'save_programme', 'name': 'B.E - Robotics', 'degree_level': 'UG', 'intake_seats': '60', 'is_active': 'on'})
        prog = Programme.objects.get(name='B.E - Robotics')
        sa.post('/admin/academics/programmes/', {'action': 'delete_programme', 'prog_id': prog.id})
        self.assertFalse(Programme.objects.filter(id=prog.id).exists())
        sa.post('/admin/academics/departments/', {'action': 'delete_department', 'dept_id': dept.id})
        self.assertFalse(Department.objects.filter(id=dept.id).exists())

        # Admission field create + delete
        sa.post('/admin/admissions/form_fields/', {'action': 'save_field', 'field_name': 'temp_code', 'label_en': 'Temp Code', 'field_type': 'text', 'order': '99', 'is_visible': 'on'})
        cfg = AdmissionFieldConfig.objects.get(field_name='temp_code')
        sa.post('/admin/admissions/form_fields/', {'action': 'delete_field', 'field_id': cfg.id})
        self.assertFalse(AdmissionFieldConfig.objects.filter(id=cfg.id).exists())

        # MoU create + delete
        sa.post('/admin/placement/mous/', {'action': 'save_mou', 'partner': 'Temp Tech Corp', 'department': 'CSE', 'year': '2026'})
        mou = MoURecord.objects.get(partner='Temp Tech Corp')
        sa.post('/admin/placement/mous/', {'action': 'delete_mou', 'mou_id': mou.id})
        self.assertFalse(MoURecord.objects.filter(id=mou.id).exists())

        # Committee create + delete
        sa.post('/admin/quality/committees/', {'action': 'save_committee', 'name': 'Temp Quality Cell', 'category': 'Cell'})
        comm = Committee.objects.get(name='Temp Quality Cell')
        sa.post('/admin/quality/committees/', {'action': 'delete_committee', 'committee_id': comm.id})
        self.assertFalse(Committee.objects.filter(id=comm.id).exists())

        # Facility & BusRoute create + delete
        sa.post('/admin/campus-life/facilities/', {'action': 'save_facility', 'name_en': 'Temp Lab', 'category': 'Lab'})
        fac = CampusFacility.objects.get(name_en='Temp Lab')
        sa.post('/admin/campus-life/facilities/', {'action': 'delete_facility', 'facility_id': fac.id})
        self.assertFalse(CampusFacility.objects.filter(id=fac.id).exists())

        sa.post('/admin/campus-life/bus_routes/', {'action': 'save_bus_route', 'route_no': 'R-99', 'route_name': 'Temp Route'})
        br = BusRoute.objects.get(route_no='R-99')
        sa.post('/admin/campus-life/bus_routes/', {'action': 'delete_bus_route', 'route_id': br.id})
        self.assertFalse(BusRoute.objects.filter(id=br.id).exists())

        # Event create + delete, SEO create + delete
        sa.post('/admin/news-events/events/', {'action': 'save_event', 'title': 'Temp Symposium 2026'})
        ev = CampusEvent.objects.get(title='Temp Symposium 2026')
        sa.post('/admin/news-events/events/', {'action': 'delete_event', 'event_id': ev.id})
        self.assertFalse(CampusEvent.objects.filter(id=ev.id).exists())

        sa.post('/admin/seo/', {'action': 'save_seo', 'path': '/temp-seo/', 'meta_title': 'Temp SEO'})
        seo = PageSEO.objects.get(path='/temp-seo/')
        sa.post('/admin/seo/', {'action': 'delete_seo', 'seo_id': seo.id})
        self.assertFalse(PageSEO.objects.filter(id=seo.id).exists())

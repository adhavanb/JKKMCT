from django.urls import path
from cms import views_auth, views_cms, views_ops

app_name = 'cms'

urlpatterns = [
    # Authentication & Security
    path('login/', views_auth.login_view, name='login'),
    path('logout/', views_auth.logout_view, name='logout'),
    path('logout-all/', views_auth.logout_all_devices, name='logout_all'),
    path('forgot-password/', views_auth.forgot_password_view, name='forgot_password'),
    path('reset-password/<uidb64>/<token>/', views_auth.reset_password_view, name='reset_password'),

    # Dashboard, Search & Database Backup
    path('', views_cms.dashboard, name='dashboard'),
    path('search/', views_cms.global_search, name='global_search'),
    path('backup/download/', views_ops.backup_download, name='backup_download'),

    # Home & Home Management
    path('home/slider/', views_cms.home_slides, name='home_slides'),
    path('home/sections/', views_cms.home_sections, name='home_sections'),

    # About Us & Institutional Pages
    path('about/', views_cms.about_section, name='about'),

    # Academics (departments, programmes, syllabus, faculty, calendar, timetable)
    path('academics/', views_cms.academics_section, {'tab': 'departments'}, name='academics'),
    path('academics/<str:tab>/', views_cms.academics_section, name='academics_tab'),

    # Admissions & Fees
    path('admissions/', views_cms.admissions_section, {'tab': 'enquiries'}, name='admissions'),
    path('admissions/<str:tab>/', views_cms.admissions_section, name='admissions_tab'),

    # Research
    path('research/', views_cms.research_section, {'tab': 'policy'}, name='research'),
    path('research/<str:tab>/', views_cms.research_section, name='research_tab'),

    # Placement
    path('placement/', views_cms.placement_section, {'tab': 'officer'}, name='placement'),
    path('placement/<str:tab>/', views_cms.placement_section, name='placement_tab'),

    # Quality & Committees
    path('quality/', views_cms.quality_section, {'tab': 'iqac'}, name='quality'),
    path('quality/<str:tab>/', views_cms.quality_section, name='quality_tab'),

    # Campus Life
    path('campus-life/', views_cms.campus_life_section, {'tab': 'facilities'}, name='campus_life'),
    path('campus-life/<str:tab>/', views_cms.campus_life_section, name='campus_life_tab'),

    # News & Events (News archive + Events Showcase + Special Days + CSV Import/Export)
    path('news-events/', views_cms.news_events_section, {'tab': 'news'}, name='news_events'),
    path('news-events/<str:tab>/', views_cms.news_events_section, name='news_events_tab'),

    # PDF & Document Vault
    path('documents/', views_cms.documents_vault, name='documents'),

    # Gallery & Media Library (+ JSON Picker API)
    path('media/', views_cms.media_library, name='media'),
    path('media/json/', views_cms.media_picker_json, name='media_json'),

    # Forms & Enquiries Inboxes (Admission, Contact, Feedback, Alumni, Grievance)
    path('inquiries/', views_ops.inquiries_inbox, {'form_type': 'contact'}, name='inquiries'),
    path('inquiries/<str:form_type>/', views_ops.inquiries_inbox, name='inquiries_type'),

    # Builders, Revisions, Settings, SEO, Users & Audit Log
    path('menus/', views_ops.menu_builder, name='menus'),
    path('pages/', views_ops.page_builder, name='pages'),
    path('revisions/restore/<int:rev_id>/', views_ops.restore_revision, name='restore_revision'),
    path('settings/', views_ops.site_settings, name='settings'),
    path('theme/', views_ops.theme_settings, name='theme'),
    path('seo/', views_ops.seo_technical, name='seo'),
    path('users/', views_ops.users_roles, name='users'),
    path('audit-logs/', views_ops.audit_logs, name='audit_logs'),
]

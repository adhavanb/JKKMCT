from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = 'core'

urlpatterns = [
    # Main homepage & design system
    path('', views.home, name='home'),
    path('preloader/', views.preloader, name='preloader'),
    path('styleguide/', views.styleguide, name='styleguide'),
    path('campus-3d/', views.campus_3d, name='campus_3d'),
    path('search/', views.site_search, name='search'),
    path('search/api/', views.search_api, name='search_api'),

    # About Us (separate pages matching old PHP sections)
    path('about/trust/', views.about_trust, name='about_trust'),
    path('about/vision-mission/', views.vision_mission, name='vision_mission'),
    path('about/founder-desk/', views.desk_page, {'desk_key': 'founder'}, name='founder_desk'),
    path('about/chairman-desk/', views.desk_page, {'desk_key': 'chairman'}, name='chairman_desk'),
    path('about/secretary-desk/', views.desk_page, {'desk_key': 'secretary'}, name='secretary_desk'),
    path('about/director-research-desk/', views.desk_page, {'desk_key': 'director_research'}, name='director_research_desk'),
    path('about/principal-desk/', views.desk_page, {'desk_key': 'principal'}, name='principal_desk'),
    path('about/ranking-accreditation/', views.ranking_accreditation, name='ranking_accreditation'),
    path('about/committees/', views.committees, name='committees'),
    path('about/strategic-plan/', views.strategic_plan, name='strategic_plan'),
    path('contact/', views.contact, name='contact'),
    path('privacy-policy/', views.privacy_policy, name='privacy_policy'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
    path('sitemap.xml', views.sitemap_xml, name='sitemap_xml'),

    # Academics (separate pages + individual department pages)
    path('academics/departments/', views.departments_list, name='departments'),
    path('academics/departments/ug/', views.departments_list, {'level': 'UG'}, name='departments_ug'),
    path('academics/departments/pg/', views.departments_list, {'level': 'PG'}, name='departments_pg'),
    path('academics/departments/<slug:slug>/', views.department_detail, name='department_detail'),
    path('academics/programmes/', views.programmes, name='programmes'),
    path('academics/achievements/', views.achievements, name='achievements'),
    path('academics/library/', views.library, name='library'),

    # Admission & Examinations
    path('admission/', views.admission, name='admission'),
    path('admission-helpdesk/', views.admission_helpdesk, name='admission_helpdesk'),
    path('examinations/', views.examinations, name='examinations'),

    # Placement (separate pages)
    path('placement/training/', views.placement_page, {'section': 'training'}, name='placement_training'),
    path('placement/mous/', views.placement_page, {'section': 'mous'}, name='placement_mous'),
    path('placement/recruiters/', views.placement_page, {'section': 'recruiters'}, name='placement_recruiters'),
    path('placement/records/', views.placement_page, {'section': 'records'}, name='placement_records'),

    # Research (separate pages)
    path('research/policy/', views.research_page, {'section': 'policy'}, name='research_policy'),
    path('research/faculty-works/', views.research_page, {'section': 'faculty-works'}, name='research_faculty'),
    path('research/patents/', views.research_page, {'section': 'patents'}, name='research_patents'),
    path('research/funding/', views.research_page, {'section': 'funding'}, name='research_funding'),
    path('research/student-projects/', views.research_page, {'section': 'student-projects'}, name='research_projects'),

    # Support Corner & Campus Life (separate pages)
    path('support/grievance/', views.support_page, {'section': 'grievance'}, name='support_grievance'),
    path('support/anti-ragging/', views.support_page, {'section': 'anti-ragging'}, name='support_antiragging'),
    path('support/sc-st-cell/', views.support_page, {'section': 'sc-st-cell'}, name='support_scst'),
    path('support/internal-complaints/', views.support_page, {'section': 'icc'}, name='support_icc'),
    path('support/counsellor/', views.support_page, {'section': 'counsellor'}, name='support_counsellor'),
    path('support/welfare-club/', views.support_page, {'section': 'welfare-club'}, name='support_welfare'),
    path('support/helpdesk/', views.support_page, {'section': 'helpdesk'}, name='support_helpdesk'),
    path('support/alumni/', views.support_page, {'section': 'alumni'}, name='support_alumni'),
    path('support/naac/', views.support_page, {'section': 'naac'}, name='support_naac'),
    path('support/iqac/', views.support_page, {'section': 'iqac'}, name='support_iqac'),
    path('support/idea-lab/', views.support_page, {'section': 'idea-lab'}, name='support_idealab'),
    path('support/feedback/', views.support_page, {'section': 'feedback'}, name='support_feedback'),
    path('life-at-jkkmct/', views.life_at_jkkmct, name='life_at_jkkmct'),
    path('events/', views.events_page, name='events'),
    path('events/<slug:slug>/', views.event_detail, name='event_detail'),
    path('news-events/', views.news_events, name='news_events'),
    path('bus-routes/', views.bus_routes, name='bus_routes'),
    path('documents/', views.documents, name='documents'),
    path('documents/<int:doc_id>/download/', views.document_download, name='document_download'),
    path('p/<slug:slug>/', views.custom_page, name='custom_page'),

    # 301 Redirects from legacy PHP paths
    path('abouttrust.php', RedirectView.as_view(pattern_name='core:about_trust', permanent=True)),
    path('about_trust.php', RedirectView.as_view(pattern_name='core:about_trust', permanent=True)),
    path('vision-mission.php', RedirectView.as_view(pattern_name='core:vision_mission', permanent=True)),
    path('founder-desk.php', RedirectView.as_view(pattern_name='core:founder_desk', permanent=True)),
    path('chairman-desk.php', RedirectView.as_view(pattern_name='core:chairman_desk', permanent=True)),
    path('secretary-desk.php', RedirectView.as_view(pattern_name='core:secretary_desk', permanent=True)),
    path('secretary_desk.php', RedirectView.as_view(pattern_name='core:secretary_desk', permanent=True)),
    path('principal-desk.php', RedirectView.as_view(pattern_name='core:principal_desk', permanent=True)),
    path('accrediation.php', RedirectView.as_view(pattern_name='core:ranking_accreditation', permanent=True)),
    path('committees.php', RedirectView.as_view(pattern_name='core:committees', permanent=True)),
    path('contact.php', RedirectView.as_view(pattern_name='core:contact', permanent=True)),
    path('departments.php', RedirectView.as_view(pattern_name='core:departments', permanent=True)),
    path('programmes.php', RedirectView.as_view(pattern_name='core:programmes', permanent=True)),
    path('list-courses.php', RedirectView.as_view(pattern_name='core:programmes', permanent=True)),
    path('achievements.php', RedirectView.as_view(pattern_name='core:achievements', permanent=True)),
    path('learning-center.php', RedirectView.as_view(pattern_name='core:library', permanent=True)),
    path('admission.php', RedirectView.as_view(pattern_name='core:admission', permanent=True)),
    path('admission_details.php', RedirectView.as_view(pattern_name='core:admission', permanent=True)),
    path('eligibilty.php', RedirectView.as_view(pattern_name='core:admission', permanent=True)),
    path('controller-examination.php', RedirectView.as_view(pattern_name='core:examinations', permanent=True)),
    path('training-methodology.php', RedirectView.as_view(pattern_name='core:placement_training', permanent=True)),
    path('mous.php', RedirectView.as_view(pattern_name='core:placement_mous', permanent=True)),
    path('our-recruiters.php', RedirectView.as_view(pattern_name='core:placement_recruiters', permanent=True)),
    path('placement-records.php', RedirectView.as_view(pattern_name='core:placement_records', permanent=True)),
    path('research-policy.php', RedirectView.as_view(pattern_name='core:research_policy', permanent=True)),
    path('research_works.php', RedirectView.as_view(pattern_name='core:research_faculty', permanent=True)),
    path('patent-publications.php', RedirectView.as_view(pattern_name='core:research_patents', permanent=True)),
    path('funding-projects.php', RedirectView.as_view(pattern_name='core:research_funding', permanent=True)),
    path('student-projects.php', RedirectView.as_view(pattern_name='core:research_projects', permanent=True)),
    path('online-grievance.php', RedirectView.as_view(pattern_name='core:support_grievance', permanent=True)),
    path('alumni-registration.php', RedirectView.as_view(pattern_name='core:support_alumni', permanent=True)),
    path('naac.php', RedirectView.as_view(pattern_name='core:support_naac', permanent=True)),
    path('iqac.php', RedirectView.as_view(pattern_name='core:support_iqac', permanent=True)),
    path('aicte_idea-lab.php', RedirectView.as_view(pattern_name='core:support_idealab', permanent=True)),
    path('feedbackforms-actiontakenreports.php', RedirectView.as_view(pattern_name='core:support_feedback', permanent=True)),
    path('life-at-jkkmct.php', RedirectView.as_view(pattern_name='core:life_at_jkkmct', permanent=True)),
    path('event-details.php', RedirectView.as_view(pattern_name='core:news_events', permanent=True)),
    path('ejournals.php', RedirectView.as_view(pattern_name='core:library', permanent=True)),
    path('welfare_club.php', RedirectView.as_view(pattern_name='core:support_welfare', permanent=True)),
    path('women_empower.php', RedirectView.as_view(pattern_name='core:support_icc', permanent=True)),
]

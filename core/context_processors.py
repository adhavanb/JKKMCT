from .data_loader import load_site_data


def site_context(request):
    path = getattr(request, 'path', '/')
    if path.startswith('/admin/'):
        return {'active_lang': 'en'}

    lang = request.GET.get('lang') or request.COOKIES.get('jkkmct_lang') or 'en'
    if lang not in ('en', 'ta'):
        lang = 'en'
    data = load_site_data()
    seo_map = data.get('page_seo_map', {})
    return {
        'active_lang': lang,
        'institution': data['institution'],
        'nav_departments': data['departments'],
        'cms_settings': data.get('cms_settings'),
        'cms_poster_slides': data.get('poster_slides', []),
        'cms_hero_slides': data.get('hero_slides', []),
        'cms_ticker_slides': data.get('ticker_slides', []),
        'cms_header_menu': data.get('header_menu', []),
        'cms_footer_menu': data.get('footer_menu', []),
        'cms_pages': data.get('cms_pages', {}),
        'cms_seo': seo_map.get(path),
    }

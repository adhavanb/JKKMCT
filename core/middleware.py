from .translator import translate_html_to_tamil


class AutoTamilMiddleware:
    """Automatically translates HTML pages into Tamil whenever lang=ta is active."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        lang = request.GET.get('lang') or request.COOKIES.get('jkkmct_lang') or 'en'
        content_type = response.get('Content-Type', '')
        if (
            lang == 'ta'
            and response.status_code == 200
            and 'text/html' in content_type
            and not request.path.startswith('/admin/')
            and not getattr(response, 'streaming', False)
        ):
            html_text = response.content.decode('utf-8', errors='replace')
            translated = translate_html_to_tamil(html_text)
            response.content = translated.encode('utf-8')
            response['Content-Length'] = str(len(response.content))

        if request.GET.get('lang') in ('en', 'ta'):
            response.set_cookie('jkkmct_lang', request.GET['lang'], max_age=31536000, samesite='Lax')

        return response


class StaticAndMediaCacheMiddleware:
    """Adds browser Cache-Control headers on static/media assets for instant repeat loads."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code == 200 and (
            request.path.startswith('/static/') or request.path.startswith('/media/')
        ):
            response.setdefault('Cache-Control', 'public, max-age=604800')
        return response

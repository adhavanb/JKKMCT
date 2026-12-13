"""Safe HTML paragraph formatter for CMS rich-text fields without external dependencies."""

import html
from html.parser import HTMLParser

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_ALLOWED_TAGS = {
    'b', 'strong', 'i', 'em', 'u', 'br', 'p',
    'h2', 'h3', 'h4', 'ul', 'ol', 'li', 'blockquote', 'a',
}
_VOID_TAGS = {'br'}
_SAFE_SCHEMES = ('http://', 'https://', '/', 'mailto:', 'tel:')


class _SafeRichTextSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t not in _ALLOWED_TAGS:
            return
        if t == 'a':
            href = ''
            for k, v in attrs:
                if k.lower() == 'href' and v:
                    cand = v.strip()
                    low = cand.lower()
                    if low.startswith(_SAFE_SCHEMES):
                        href = cand
                        break
            if href:
                safe_href = html.escape(href, quote=True)
                self.parts.append(
                    f'<a href="{safe_href}" target="_blank" rel="noopener" class="underline text-navy-900 font-semibold">'
                )
            return
        if t == 'h2':
            self.parts.append('<h2 class="font-display font-bold text-xl text-navy-900 mt-3 mb-1">')
        elif t == 'h3':
            self.parts.append('<h3 class="font-display font-bold text-lg text-navy-900 mt-2 mb-1">')
        elif t == 'ul':
            self.parts.append('<ul class="list-disc pl-5 space-y-1 my-2">')
        elif t == 'ol':
            self.parts.append('<ol class="list-decimal pl-5 space-y-1 my-2">')
        elif t == 'blockquote':
            self.parts.append('<blockquote class="border-l-4 border-gold pl-3 italic text-ink-muted my-2">')
        else:
            self.parts.append(f'<{t}>')

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in _ALLOWED_TAGS and t not in _VOID_TAGS:
            self.parts.append(f'</{t}>')

    def handle_data(self, data):
        self.parts.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        self.parts.append(f'&{name};')

    def handle_charref(self, name):
        self.parts.append(f'&#{name};')


@register.filter(name='rich_html')
def rich_html(value):
    """Render safe formatted HTML tags from CMS paragraph toolbars while preserving plain text."""
    if not value:
        return ''
    text = str(value)
    if '<' not in text and '>' not in text:
        return html.escape(text, quote=False)
    parser = _SafeRichTextSanitizer()
    parser.feed(text)
    parser.close()
    return mark_safe(''.join(parser.parts))

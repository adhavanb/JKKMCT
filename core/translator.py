import html as html_lib
import json
import re
import threading
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from django.conf import settings

CACHE_FILE = Path(settings.BASE_DIR) / 'data' / 'ta_translations.json'
_LOCK = threading.Lock()
_CACHE: Optional[Dict[str, str]] = None

KEEP_EXACT = {
    'JKKMCT', 'NAAC', 'AICTE', 'UGC', 'NBA', 'NIRF', 'IQAC', 'COE', 'OPAC', 'PDF',
    'TNEA', 'TANCET', 'EN', 'Esc', 'Ctrl+K', 'WhatsApp', 'FM 89.6 MHz', 'SWAYAM',
    'Moodle', 'Coursera', 'edX', 'e-GyanKosh', 'K Hub', 'DELNET', 'NDLI', 'DigiLocker',
    'B.E.', 'B.Tech.', 'M.E.', 'MBA', 'MCA', 'CSE', 'ECE', 'EEE', 'IT', 'AUTO',
    'CIVIL', 'MECH', 'CYBER', 'S&H', 'Ph.D.', 'M.E.,', 'B.E.,', 'R&D', 'NSS',
    '~COE', 'UG', 'PG', 'JKK', 'J.K.K.', 'OK', 'II', 'III', 'IV',
}

SKIP_TAGS = {'script', 'style', 'code', 'kbd', 'pre', 'svg', 'textarea'}
SKIP_CLASSES = {'lang-only-en', 'lang-only-ta', 'no-translate'}


DOMAIN_OVERRIDES_TA = {
    'Mess': 'உணவுக்கூடம்',
    'Dining Mess': 'உணவுக்கூடம்',
}


def _load_cache() -> Dict[str, str]:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    with _LOCK:
        if _CACHE is not None:
            return _CACHE
        if CACHE_FILE.exists():
            try:
                _CACHE = json.loads(CACHE_FILE.read_text(encoding='utf-8'))
            except Exception:
                _CACHE = {}
        else:
            _CACHE = {}
        _CACHE.update(DOMAIN_OVERRIDES_TA)
        return _CACHE


def save_cache() -> None:
    cache = _load_cache()
    with _LOCK:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(
            json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True),
            encoding='utf-8',
        )


def _needs_translation(text: str) -> bool:
    s = text.strip()
    if not s or len(s) < 2:
        return False
    if s in KEEP_EXACT:
        return False
    # Must contain at least two consecutive ASCII letters
    if not re.search(r'[A-Za-z]{2,}', s):
        return False
    # Skip emails, URLs, pure file sizes or dates like "10 Nov 2026"
    if '@' in s and '.' in s and ' ' not in s:
        return False
    if s.startswith(('http://', 'https://', '/static/', 'mailto:', 'tel:')):
        return False
    # Skip if mostly Tamil already
    ta_chars = len(re.findall(r'[\u0B80-\u0BFF]', s))
    en_chars = len(re.findall(r'[A-Za-z]', s))
    if ta_chars > en_chars:
        return False
    return True


def _remote_translate_single(text: str) -> str | None:
    try:
        q = urllib.parse.urlencode({
            'client': 'gtx',
            'sl': 'en',
            'tl': 'ta',
            'dt': 't',
            'q': text,
        })
        url = f'https://translate.googleapis.com/translate_a/single?{q}'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        translated = ''.join(seg[0] for seg in data[0] if seg and seg[0])
        return translated.strip() if translated else None
    except Exception:
        return None


def translate_batch(strings: List[str]) -> Dict[str, str]:
    """Translate any unseen English strings in bulk and persist them to ta_translations.json."""
    cache = _load_cache()
    missing = []
    seen = set()
    for s in strings:
        clean = s.strip()
        if clean and clean not in cache and clean not in seen and _needs_translation(clean):
            seen.add(clean)
            missing.append(clean)

    if not missing:
        return cache

    # Batch translate using a distinctive separator that survives translation cleanly
    sep = '\n|||JKK_SEP|||\n'
    chunk: List[str] = []
    chunk_len = 0
    chunks: List[List[str]] = []
    for item in missing:
        if chunk and (chunk_len + len(item) + len(sep) > 3200 or len(chunk) >= 25):
            chunks.append(chunk)
            chunk = [item]
            chunk_len = len(item)
        else:
            chunk.append(item)
            chunk_len += len(item) + len(sep)
    if chunk:
        chunks.append(chunk)

    updated = False
    for grp in chunks:
        if len(grp) == 1:
            res = _remote_translate_single(grp[0])
            if res:
                cache[grp[0]] = res
                updated = True
            continue

        joined = sep.join(grp)
        joined_tx = _remote_translate_single(joined)
        if joined_tx:
            parts = re.split(r'\s*\|\|\|\s*JKK_SEP\s*\|\|\|\s*', joined_tx)
            if len(parts) == len(grp):
                for orig, tx in zip(grp, parts):
                    if tx.strip():
                        cache[orig] = tx.strip()
                        updated = True
                continue

        # Fallback per-item if separator split mismatched
        for item in grp:
            res = _remote_translate_single(item)
            if res:
                cache[item] = res
                updated = True

    if updated:
        save_cache()
    return cache


class _CollectParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.skip_depth = 0
        self.stack: List[bool] = []
        self.texts: List[str] = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        cls_tokens = set((attr_map.get('class') or '').split())
        should_skip = (
            tag.lower() in SKIP_TAGS
            or bool(cls_tokens & SKIP_CLASSES)
            or attr_map.get('aria-label') == 'Language switcher'
        )
        self.stack.append(should_skip)
        if should_skip:
            self.skip_depth += 1

        if self.skip_depth == 0:
            for attr_name in ('placeholder', 'aria-label'):
                val = attr_map.get(attr_name)
                if val and _needs_translation(html_lib.unescape(val)):
                    self.texts.append(html_lib.unescape(val).strip())

    def handle_endtag(self, tag):
        if self.stack:
            was_skip = self.stack.pop()
            if was_skip:
                self.skip_depth = max(0, self.skip_depth - 1)

    def handle_data(self, data):
        if self.skip_depth == 0:
            unesc = html_lib.unescape(data)
            if '\n' in unesc:
                for line in unesc.splitlines():
                    if _needs_translation(line):
                        self.texts.append(line.strip())
            elif _needs_translation(unesc):
                self.texts.append(unesc.strip())


class _RewriteParser(HTMLParser):
    def __init__(self, cache: Dict[str, str]):
        super().__init__(convert_charrefs=False)
        self.cache = cache
        self.skip_depth = 0
        self.stack: List[bool] = []
        self.out: List[str] = []

    def _tx_piece(self, piece: str) -> str:
        lead = len(piece) - len(piece.lstrip())
        trail = len(piece) - len(piece.rstrip())
        core = piece.strip()
        if not core or not _needs_translation(core):
            return piece
        tx = self.cache.get(core)
        if not tx:
            return piece
        return piece[:lead] + html_lib.escape(tx, quote=False) + (piece[len(piece) - trail:] if trail else '')

    def _rebuild_tag(self, tag: str, attrs: List[Tuple[str, Optional[str]]], self_closing: bool = False) -> str:
        attr_parts = []
        for k, v in attrs:
            if v is None:
                attr_parts.append(k)
            else:
                val = v
                if self.skip_depth == 0 and k in ('placeholder', 'aria-label'):
                    unesc = html_lib.unescape(v).strip()
                    if unesc in self.cache:
                        val = html_lib.escape(self.cache[unesc], quote=True)
                else:
                    val = html_lib.escape(v, quote=True) if '"' not in v else v
                    attr_parts.append(f'{k}="{v}"')
                    continue
                attr_parts.append(f'{k}="{val}"')
        attr_str = (' ' + ' '.join(attr_parts)) if attr_parts else ''
        return f'<{tag}{attr_str}{" /" if self_closing else ""}>'

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        cls_tokens = set((attr_map.get('class') or '').split())
        should_skip = (
            tag.lower() in SKIP_TAGS
            or bool(cls_tokens & SKIP_CLASSES)
            or attr_map.get('aria-label') == 'Language switcher'
        )
        self.stack.append(should_skip)
        if should_skip:
            self.skip_depth += 1
        self.out.append(self._rebuild_tag(tag, attrs, self_closing=False))

    def handle_startendtag(self, tag, attrs):
        self.out.append(self._rebuild_tag(tag, attrs, self_closing=True))

    def handle_endtag(self, tag):
        self.out.append(f'</{tag}>')
        if self.stack:
            was_skip = self.stack.pop()
            if was_skip:
                self.skip_depth = max(0, self.skip_depth - 1)

    def handle_data(self, data):
        if self.skip_depth > 0:
            self.out.append(data)
            return
        unesc = html_lib.unescape(data)
        if '\n' in unesc:
            lines = unesc.splitlines(keepends=True)
            self.out.append(''.join(self._tx_piece(ln) for ln in lines))
        else:
            self.out.append(self._tx_piece(unesc))

    def handle_entityref(self, name):
        self.out.append(f'&{name};')

    def handle_charref(self, name):
        self.out.append(f'&#{name};')

    def handle_comment(self, data):
        self.out.append(f'<!--{data}-->')

    def handle_decl(self, decl):
        self.out.append(f'<!{decl}>')


def translate_html_to_tamil(html_text: str) -> str:
    """Automatically translate all visible English HTML text nodes into Tamil (cached + live fallback)."""
    collector = _CollectParser()
    collector.feed(html_text)
    collector.close()

    cache = translate_batch(collector.texts)

    rewriter = _RewriteParser(cache)
    rewriter.feed(html_text)
    rewriter.close()
    return ''.join(rewriter.out)

"""Position-preserving extraction; URL candidates own all nested entity spans."""
import re
from . import normalize

# Noncapturing scheme alternation, + character repetition, negative left boundary.
# ASCII URL syntax only; IDN/unescaped Korean paths are intentionally unsupported.
URL = re.compile(r'(?<![A-Za-z0-9_])(?:https?://|www\.)[A-Za-z0-9._~:/?#\[\]@!$&\x27()*+,;=%-]+', re.I)
# Account class supports dot and plus; noncapturing subdomains; ASCII suffix >=2.
# Left/right ASCII boundaries avoid fragments; quoted local parts and Unicode unsupported.
EMAIL = re.compile(r'(?<![A-Za-z0-9._%+\-])([A-Za-z0-9._%+\-]+)@((?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,})(?![A-Za-z0-9_\-])')
# Full contiguous digit/hyphen candidate; normalization determines prefix and layout.
# Digit/hyphen lookarounds prevent a valid substring of a longer number. +82 unsupported.
PHONE = re.compile(r'(?<![0-9+\-])0[0-9\-]{7,14}[0-9](?![0-9\-])')
# Captured separator backreference enforces consistent slash or hyphen. Korean units alternate.
# Four-digit year boundary; calendar validity is independent. Relative dates unsupported.
DATE = re.compile(r'(?<![0-9])(?:[0-9]{4}([/-])[0-9]{1,2}\1[0-9]{1,2}|[0-9]{4}년\s*[0-9]{1,2}월\s*[0-9]{1,2}일)(?![0-9])')
# Entire comma/unit sequence is consumed before validation to reject malformed separators.
# Dollars are a separate noncapturing alternative; decimal <=2 checked after matching.
# Hangul 일/이 etc. and unsupported currency symbols are excluded by left boundary.
AMOUNT = re.compile(r'(?<![0-9A-Za-z가-힣,.$])(?:\$[0-9][0-9,.]*|[0-9][0-9,억만천백십. ]*원)(?![0-9])')


def _trim_url(raw):
    """Remove sentence punctuation and unmatched closing brackets; preserve balanced paths."""
    raw = raw.rstrip('.,;:!?')
    while raw and raw[-1] in ')]':
        closing = raw[-1]
        opening = '(' if closing == ')' else '['
        if raw.count(closing) <= raw.count(opening):
            break
        raw = raw[:-1]
    return raw


def extract(text):
    """Return type/start/end/raw/normalized/currency records in original [start,end) order."""
    if not isinstance(text,str):
        raise TypeError('text must be a string')
    accepted, owned = [], []
    for kind, pattern, validator in (('url',URL,normalize.url),('email',EMAIL,normalize.email),
                                     ('date',DATE,normalize.calendar_date),('phone',PHONE,normalize.phone),
                                     ('amount',AMOUNT,normalize.amount)):
        for match in pattern.finditer(text):
            raw = _trim_url(match.group()) if kind=='url' else match.group()
            if kind=='amount' and raw.startswith('$') and raw.endswith(('.', ',')):
                raw=raw[:-1]  # Strip one sentence separator, preserving thousands and cents.
            start, end = match.start(), match.start()+len(raw)
            if any(start < other_end and end > other_start for other_start,other_end in owned):
                continue
            try:
                normalized, currency = validator(raw)
            except (ValueError,IndexError,OverflowError):
                continue
            accepted.append({'type':kind,'start':start,'end':end,'raw':raw,
                             'normalized':normalized,'currency':currency})
            owned.append((start,end))
    return sorted(accepted,key=lambda item:(item['start'],item['end']))


def redact(text):
    """Mask contact/URL candidates before any third-party review text is written to logs."""
    text = EMAIL.sub('[EMAIL]',text)
    text = URL.sub('[URL]',text)
    return PHONE.sub('[PHONE]',text)

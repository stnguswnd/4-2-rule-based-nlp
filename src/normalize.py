"""Validate regex candidates and normalize without losing the original span."""
from datetime import date
from decimal import Decimal, InvalidOperation
import re
from urllib.parse import urlsplit, urlunsplit


def email(raw):
    """Preserve account case, lowercase only the ASCII domain."""
    account, host = raw.rsplit('@', 1)
    if '..' in account or account.startswith('.') or account.endswith('.'):
        raise ValueError('invalid email account dots')
    if any(not part or part.startswith('-') or part.endswith('-') for part in host.split('.')):
        raise ValueError('invalid domain label')
    return account + '@' + host.lower(), None


def phone(raw):
    """Reconstruct Seoul 02 or supported three-digit area/mobile prefixes."""
    digits = raw.replace('-', '')
    if not digits.isascii() or not digits.isdigit():
        raise ValueError('ASCII digits required')
    prefix = '02' if digits.startswith('02') else digits[:3]
    allowed = {'010','011','016','017','018','019','031','032','033','041','042','043','044','051','052','053','054','055','061','062','063','064','070'}
    if prefix != '02' and prefix not in allowed:
        raise ValueError('unsupported phone prefix')
    middle = len(digits) - len(prefix) - 4
    if middle not in (3,4) or (prefix == '010' and middle != 4):
        raise ValueError('invalid regional number length')
    if '-' in raw and raw != f'{prefix}-{digits[len(prefix):-4]}-{digits[-4:]}':
        raise ValueError('invalid hyphen layout')
    return f'{prefix}-{digits[len(prefix):-4]}-{digits[-4:]}', None


def calendar_date(raw):
    """Validate actual calendar dates (including leap years) with datetime.date."""
    # The date candidate already enforces separators. Read year, month, day in order.
    numbers = list(map(int, re.findall(r'[0-9]+', raw)))
    if len(numbers) != 3:
        raise ValueError('expected year month day')
    return date(*numbers).isoformat(), None


def _small_korean_number(text):
    """Parse Arabic coefficients with descending 천/백/십; pure Hangul numerals unsupported."""
    text = text.strip()
    if not text:
        return 1
    # A unit-free subtotal consists entirely of ASCII digits.
    if re.fullmatch(r'[0-9]+', text):
        return int(text)
    position, total, previous = 0, 0, 10000
    # Optional coefficient plus a small unit, or trailing digits without a unit.
    for match in re.finditer(r'([0-9]*)([천백십])|([0-9]+)$', text):
        if match.start() != position:
            raise ValueError('invalid small Korean numeral')
        if match.group(3):
            total += int(match.group(3))
        else:
            unit = {'천':1000,'백':100,'십':10}[match.group(2)]
            if unit >= previous:
                raise ValueError('small units must descend')
            total += int(match.group(1) or 1) * unit
            previous = unit
        position = match.end()
    if position != len(text):
        raise ValueError('unsupported numeral')
    return total


def amount(raw):
    """Return decimal string and ISO currency; sum 억 and 만 subtotals separately."""
    if raw.startswith('$'):
        text, currency = raw[1:], 'USD'
    else:
        text, currency = raw[:-1].strip(), 'KRW'
    if any(unit in text for unit in '억만천백십'):
        if currency != 'KRW' or ',' in text or '.' in text:
            raise ValueError('unsupported mixed-unit amount')
        remaining, total = text.replace(' ', ''), 0
        for unit, scale in (('억',100000000),('만',10000)):
            if unit in remaining:
                if remaining.count(unit) != 1:
                    raise ValueError('repeated large unit')
                before, remaining = remaining.split(unit)
                total += _small_korean_number(before) * scale
        if remaining:
            total += _small_korean_number(remaining)
        return str(total), currency
    # Whole number or correctly grouped thousands, optionally one or two decimal places.
    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?', text):
        raise ValueError('invalid decimal or thousands separators')
    try:
        value = Decimal(text.replace(',', ''))
    except InvalidOperation as error:
        raise ValueError('invalid amount') from error
    # Decimal.normalize() rounds long amounts to the active context precision.
    digits = format(value, 'f')
    return (digits.rstrip('0').rstrip('.') if '.' in digits else digits), currency


def url(raw):
    """Normalize scheme/host, preserving path case, query and fragment."""
    # Explicit HTTP(S) prefixes are preserved. Bare www hosts receive HTTPS.
    value = raw if re.match(r'https?://',raw,re.I) else 'https://' + raw
    parts = urlsplit(value)
    if not parts.hostname or parts.username or parts.password:
        raise ValueError('URL host required; credential URLs unsupported')
    if '.' not in parts.hostname or any(not p for p in parts.hostname.split('.')):
        raise ValueError('fully qualified host required')
    port = parts.port  # Also validates invalid port syntax/range.
    netloc = parts.hostname.lower() + (f':{port}' if port is not None else '')
    return urlunsplit((parts.scheme.lower(), netloc, parts.path, parts.query, parts.fragment)), None

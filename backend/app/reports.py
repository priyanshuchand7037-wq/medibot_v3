import re
from decimal import Decimal, InvalidOperation
from pydantic import BaseModel, Field


class LabRow(BaseModel):
    name: str = Field(default='', max_length=100)
    value: str = Field(default='', max_length=40)
    unit: str = Field(default='', max_length=40)
    reference: str = Field(default='', max_length=80)


NUMBER = r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)'


def compare(row: LabRow):
    """Compare only a numeric value to an explicitly printed interval or inequality.

    No population norms, inferred units, conversion, diagnosis, or sex/age selection.
    """
    result = {**row.model_dump(), 'status': 'unclear'}
    unit = row.unit.strip()
    if (not unit or unit.lower() in {'unknown', 'unclear', 'n/a', 'na', '-', '—'}
            or not re.fullmatch(r'[A-Za-z0-9%µμ/^*×.\s-]+', unit)
            or not re.fullmatch(NUMBER, row.value.strip())):
        return result
    try:
        value = Decimal(row.value)
        interval = re.fullmatch(rf'\s*({NUMBER})\s*[-–—]\s*({NUMBER})\s*', row.reference)
        bound = re.fullmatch(rf'\s*(<=|>=|<|>|≤|≥)\s*({NUMBER})\s*', row.reference)
        if interval:
            low, high = map(Decimal, interval.groups())
            if low > high:
                return result
            result['status'] = 'low' if value < low else 'high' if value > high else 'within'
            if result['status']!='within':result['difference_from_limit']=str(low-value if value<low else value-high)
        elif bound:
            op, raw = bound.groups()
            n = Decimal(raw)
            ok = {'<': value < n, '<=': value <= n, '≤': value <= n,
                  '>': value > n, '>=': value >= n, '≥': value >= n}[op]
            result['status'] = 'within' if ok else ('high' if '<' in op or op == '≤' else 'low')
    except InvalidOperation:
        pass
    return result


def parse_text(text):
    """Conservative line-based extraction. Unreadable rows are left for manual entry."""
    rows = []
    pattern = rf'^\s*([A-Za-z][A-Za-z0-9 ()/\-]{{1,75}}?)\s+({NUMBER})\s+(\S+)\s+((?:{NUMBER}\s*[-–]\s*{NUMBER})|(?:[<>]=?\s*{NUMBER}))\s*$'
    lines=[]
    pending=''
    for raw in text.splitlines():
        line=raw.strip()
        if not line or len(line)>180:
            pending=''; continue
        if re.match(r'^[A-Za-z(]',line) and not re.search(r'\d',line) and len(line)<100:
            pending=(pending+' '+line).strip()[-100:]
            continue
        if re.match(rf'^{NUMBER}\s',line) and pending:
            line=pending+' '+line
        pending=''
        lines.append(line)
    for line in lines:
        match = re.match(pattern, line)
        if match:
            name, value, unit, reference = match.groups()
            rows.append(LabRow(name=name.strip(), value=value, unit=unit, reference=reference).model_dump())
        else:
            # A method-labelled test can still be reviewed when its unit/range
            # is absent or descriptive. Preserve ambiguity instead of dropping it.
            partial=re.fullmatch(rf'\s*([A-Za-z][A-Za-z0-9 ()/\-]{{1,100}}\))\s+({NUMBER})(?:\s+(.*))?',line)
            if partial:
                name,value,tail=partial.groups();tail=tail or ''
                unit_match=re.match(r'^(%|mg/dL|g/dL|ng/mL|mIU/L|mmol/L|U/L|IU/L|fL|pg|thou/mm3|mill/mm3)(?:\s+|$)(.*)$',tail,re.I) if tail else None
                rows.append(LabRow(name=name[:100],value=value,unit=unit_match[1] if unit_match else '',reference=(unit_match[2] if unit_match else tail)[:80]).model_dump())
    return rows[:80]

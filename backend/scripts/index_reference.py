"""One-time indexing of the user's private Gale V1 PDF. No admin upload endpoint.

The PDF and its derived index live ONLY under git-ignored private-data/.
Do not include them in a public deployment without suitable permission.
"""
import argparse
import hashlib
import json
import math
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = {'Definition', 'Description', 'Purpose', 'Demographics', 'Causes and symptoms',
            'Causes', 'Symptoms', 'Diagnosis', 'Treatment', 'Alternative treatment',
            'Prognosis', 'Prevention', 'Preparation', 'Aftercare', 'Risks', 'Normal results',
            'Abnormal results', 'Key terms', 'Resources', 'Organizations'}


def clean(text):
    text = re.sub(r'(?<=\w)-\s*\n\s*(?=\w)', '', text)
    text = re.sub(r'GALE ENCYCLOPEDIA OF MEDICINE 2\s*\d*', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def chunks_for_page(page, pdf_page, current_title, current_section):
    segments = []
    def visit(text, cm, tm, font, size):
        if not text.strip():
            return
        actual_size = size * math.hypot(tm[0], tm[1]) * math.hypot(cm[0], cm[1])
        segments.append((text, str((font or {}).get('/BaseFont', '')), actual_size))
    raw = page.extract_text(visitor_text=visit) or ''
    page_match = re.search(r'GALE ENCYCLOPEDIA OF MEDICINE 2\s+(\d+)', raw)
    printed = page_match.group(1) if page_match else None
    records, buffer = [], []
    def flush():
        nonlocal buffer
        text = clean(''.join(buffer))
        if current_title and current_section not in {'Resources', 'Organizations'} and len(text) >= 100:
            # Sentence windows retain order within each page and section.
            sentences = re.split(r'(?<=[.!?])\s+', text)
            window = ''
            for sentence in sentences:
                if window and len(window) + len(sentence) > 1500:
                    records.append({'entry': current_title, 'section': current_section,
                                    'pdf_page': pdf_page, 'printed_page': printed, 'text': window})
                    window = ''
                window += (' ' if window else '') + sentence
            if window:
                records.append({'entry': current_title, 'section': current_section,
                                'pdf_page': pdf_page, 'printed_page': printed, 'text': window})
        buffer = []
    heading = []
    for text, font, size in segments:
        value = text.strip()
        is_heading = 'Bold' in font and 14 <= size <= 18 and len(value) < 140
        if is_heading:
            if not heading:
                flush()
            heading.append(value)
            continue
        if heading:
            current_title = ' '.join(heading)
            current_section = 'Overview'
            heading = []
        if value in SECTIONS and 'Bold' in font:
            flush()
            current_section = value
        else:
            buffer.append(text)
    if heading:
        current_title = ' '.join(heading)
        current_section = 'Overview'
    flush()
    return records, current_title, current_section


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    args = parser.parse_args()
    original = args.pdf.resolve(strict=True)
    dest = ROOT / 'private-data'
    dest.mkdir(exist_ok=True)
    reader = PdfReader(original)
    # This importer is deliberately specific to the inspected edition/layout.
    front = '\n'.join(reader.pages[i].extract_text() or '' for i in range(min(6, len(reader.pages))))
    if 'SECOND EDITION' not in front or '2002' not in front or 'A-B' not in front:
        raise SystemExit('This importer supports the inspected 2002 Gale Volume 1 A-B layout only.')
    title, section, records = '', 'Overview', []
    for i in range(14, len(reader.pages)):
        found, title, section = chunks_for_page(reader.pages[i], i + 1, title, section)
        records.extend(found)
        if (i + 1) % 100 == 0:
            print(f'Indexed {i + 1}/{len(reader.pages)} PDF pages', flush=True)
    for i, record in enumerate(records):
        record['id'] = f'gale-v1-{i+1}'
    if len(records) < 500:
        raise SystemExit('Too little extracted text; refusing an incomplete index.')
    result = {'title': 'The Gale Encyclopedia of Medicine, Second Edition, Volume 1 (A-B)',
              'publisher': 'Gale Group', 'published_year': 2002, 'edition': 'Second edition',
              'pdf_pages': len(reader.pages), 'indexed_at': datetime.now(timezone.utc).isoformat(),
              'sha256': hashlib.sha256(original.read_bytes()).hexdigest(),
              'rights': 'Copyright 2002 Gale Group. Private local reference only; not cleared for public redistribution.',
              'chunks': records}
    target = dest / 'gale-v1.pdf'
    if original != target.resolve():
        shutil.copyfile(original, target)
    output = dest / 'gale-v1.json'
    output.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'Private index ready: {len(records)} passages; {len({r["entry"] for r in records})} entry titles; {output.stat().st_size} bytes. No public corpus was changed.')


if __name__ == '__main__':
    main()

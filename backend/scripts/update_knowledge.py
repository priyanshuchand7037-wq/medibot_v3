"""Fetch ONLY NLM health-topic summaries; never follow linked articles/images."""
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
import zipfile

import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET

OUTPUT = Path(__file__).resolve().parents[1] / 'data' / 'topics.json'


def prepare(xml: bytes, source: str) -> dict:
    root = ET.fromstring(xml, forbid_dtd=False)
    topics = []
    for node in root.findall('health-topic'):
        if node.get('language') != 'English':
            continue
        summary = node.find('full-summary')
        if summary is None:
            continue
        content = ''.join(summary.itertext())
        text = BeautifulSoup(content, 'html.parser').get_text(' ', strip=True)
        title, url = node.get('title', ''), node.get('url', '')
        if text and title and url.startswith('https://medlineplus.gov/'):
            topics.append(dict(id=node.get('id'), title=title, url=url,
                               created=node.get('date-created'), summary=text,
                               aliases=[x.text for x in node.findall('also-called') if x.text]))
    if len(topics) < 500:
        raise ValueError(f'Refusing incomplete corpus: {len(topics)} topics')
    return dict(attribution='Source: MedlinePlus, National Library of Medicine.',
                fetched_at=datetime.now(timezone.utc).isoformat(),
                source_xml=source, source_sha256=hashlib.sha256(xml).hexdigest(),
                dataset_date=root.get('date-generated'), topics=topics)


def main():
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        page = client.get('https://medlineplus.gov/xml.html')
        page.raise_for_status()
        links = BeautifulSoup(page.text, 'html.parser').find_all('a', href=True)
        href = next(a['href'] for a in links if 'Compressed Health Topic XML' in a.get_text())
        url = urljoin(str(page.url), href)
        if not url.startswith('https://medlineplus.gov/'):
            raise ValueError('Unexpected XML host')
        response = client.get(url)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            name = next(n for n in archive.namelist() if n.endswith('.xml'))
            if archive.getinfo(name).file_size > 60_000_000:
                raise ValueError('XML too large')
            result = prepare(archive.read(name), url)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temp.replace(OUTPUT)
    print(f"Prepared {len(result['topics'])} approved English summaries; fetched {result['fetched_at']}")


if __name__ == '__main__':
    main()

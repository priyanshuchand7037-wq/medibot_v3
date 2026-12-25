import json
import math
import os
from collections import Counter
from pathlib import Path
from .config import settings
from .knowledge import tokens, GENERIC

ROOT = Path(__file__).resolve().parents[1]


def private_enabled():
    return (settings.enable_private_reference and settings.deployment_mode == 'private-local'
            and not os.environ.get('RENDER'))


class PrivateReference:
    def __init__(self, path=None):
        self.path = Path(path) if path else ROOT / settings.private_reference_index
        data = json.loads(self.path.read_text(encoding='utf-8'))
        self.meta = {k:v for k,v in data.items() if k != 'chunks'}
        self.chunks = data['chunks']
        self.docs = [Counter(tokens(c['entry'] + ' ' + c['section'] + ' ' + c['text'])) for c in self.chunks]
        self.anchors = [set(tokens(c['entry'])) - GENERIC for c in self.chunks]
        self.df = Counter(w for d in self.docs for w in d)
        self.by_id = {c['id']: c for c in self.chunks}

    def search(self, query, limit=2):
        words = set(tokens(query)) - GENERIC
        import re
        if re.search(r'cause|symptom|लक्षण|कारण',query,re.I):
            preferred='Causes and symptoms'
        elif len(words)<=2 or re.search(r'what is|what are|explain|define|क्या है|समझ',query,re.I):
            preferred='Definition'
        else:
            preferred=None
        scores = []
        for c, doc, anchors in zip(self.chunks, self.docs, self.anchors):
            matched = words.intersection(anchors)
            if not matched or len(matched) / max(len(anchors),1) < .6:
                continue
            # The title gate prevents a passing mention from substituting for an entry.
            score = sum(math.log(1+(len(self.docs)+1)/(self.df[w]+1))*min(doc[w],4) for w in words if doc[w])
            if anchors and anchors.issubset(words):
                score += 20
            if c['section'] in {'Definition', 'Description', 'Overview'}:
                score += 1
            if c['section']==preferred:
                score += 40
            scores.append((score,c))
        selected=[]
        for _, c in sorted(scores,key=lambda x:x[0],reverse=True):
            if any(s['pdf_page']==c['pdf_page'] and s['entry_title']==c['entry'] for s in selected):
                continue
            selected.append(self.source(c))
            if len(selected)>=limit:
                break
        return selected

    def source(self, c):
        return {'id': c['id'], 'title': f"{c['entry']} · Gale 2002 · PDF p. {c['pdf_page']}",
                'url': f"/references/gale/pages/{c['pdf_page']}", 'summary': c['text'], 'aliases': [],
                'created': '', 'fetched_at': self.meta['indexed_at'], 'dataset_date': None,
                'source_type': 'book', 'reference_title': self.meta['title'], 'publisher': self.meta['publisher'],
                'published_year': self.meta['published_year'], 'pdf_page': c['pdf_page'],
                'printed_page': c.get('printed_page'), 'entry_title': c['entry'], 'section': c['section'],
                'rights': self.meta['rights']}

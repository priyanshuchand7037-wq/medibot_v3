import json
import math
import re
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data' / 'topics.json'
STOP = set('a an the is are what how why can i my me do does of for to and in it with about please tell have has on this that'.split())
GENERIC = set('syndrome disease diseases disorder disorders health test tests symptoms treatment cure care'.split())
ALIASES = {'बुखार': 'fever', 'मधुमेह': 'diabetes', 'जलन': 'burns', 'एनीमिया': 'anemia',
           'खून': 'blood', 'रक्त': 'blood', 'त्वचा': 'skin', 'सिरदर्द': 'headache',
           'hemoglobin': 'anemia', 'haemoglobin': 'anemia', 'hba1c': 'diabetes',
           'platelets': 'platelet disorders', 'wbc': 'white blood cells', 'rbc': 'red blood cells',
           'sugar': 'blood glucose', 'शुगर': 'blood glucose', 'चीनी': 'carbohydrates',
           'diabetic': 'diabetes', 'डायबिटीज': 'diabetes'}


def tokens(text):
    for key, value in ALIASES.items():
        text = text.lower().replace(key, value + ' ' + key)
    return [t for t in re.findall(r'[^\W_]+', text.lower()) if t not in STOP and len(t) > 1]


class Knowledge:
    def __init__(self):
        self.meta = json.loads(DATA.read_text(encoding='utf-8'))
        self.topics = self.meta.pop('topics')
        self.docs = [Counter(tokens(' '.join([t['title']] * 4) + ' ' + ' '.join(t['aliases']) + ' ' + t['summary'])) for t in self.topics]
        self.df = Counter(word for doc in self.docs for word in doc)
        self.avg = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        self.title_words = [set(tokens(t['title'] + ' ' + ' '.join(t['aliases']))) for t in self.topics]
        self.exact_titles = [set(tokens(t['title'])) for t in self.topics]
        self.lengths = [sum(d.values()) for d in self.docs]

    def search(self, query, limit=3):
        words = set(tokens(query))
        results = []
        for topic, doc, title_words, exact_title, length in zip(self.topics, self.docs, self.title_words, self.exact_titles, self.lengths):
            # Conservative evidence gate: a title/alias must match. No broad body-only guesses.
            if not (words - GENERIC).intersection(title_words - GENERIC):
                continue
            score = 0
            for w in words:
                tf = doc[w]
                if tf:
                    idf = math.log(1 + (len(self.docs) - self.df[w] + .5) / (self.df[w] + .5))
                    score += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * length / self.avg))
            # Prefer the general topic over a rare subtype for short general questions.
            if exact_title and exact_title.issubset(words):
                score += 20
            results.append((score, topic))
        return [self.source(t) for _, t in sorted(results, key=lambda x: x[0], reverse=True)[:limit]]

    def for_chat(self, query):
        found = self.search(query)
        if re.fullmatch(r'\s*(?:sugar|blood sugar|शुगर|ब्लड शुगर|चीनी)\s*[?।.!]*', query, re.I):
            return [self.source(t) for title in ['Blood Glucose', 'Carbohydrates', 'Diabetes'] for t in self.topics if t['title'] == title]
        # Common wording should start with the general topic, not assume high/low sugar.
        if re.search(r'\bsugar\b|blood glucose|शुगर', query, re.I):
            titles = ['Blood Glucose', 'Diabetes']
            if re.search(r'high|hyperglyc|ऊँच|ज़्यादा|ज्यादा', query, re.I):
                titles = ['Hyperglycemia', 'Blood Glucose', 'Diabetes']
            elif re.search(r'low|hypoglyc|कम शुगर', query, re.I):
                titles = ['Hypoglycemia', 'Blood Glucose']
            if re.search(r'food|diet|eat|meal|manage|control|lower|reduce|खान|खा|कंट्रोल|नियंत्र', query, re.I):
                titles.insert(1, 'Diabetic Diet')
            ordered = [self.source(t) for title in titles for t in self.topics if t['title'] == title]
            return (ordered + [s for s in found if s['id'] not in {x['id'] for x in ordered}])[:4]
        if re.search(r'\bdiabetes\b|मधुमेह|डायबिटीज', query, re.I) and re.search(r'food|diet|eat|meal|manage|control|खान|खा|कंट्रोल', query, re.I):
            diet = next((self.source(t) for t in self.topics if t['title'] == 'Diabetic Diet'), None)
            if diet and diet['id'] not in {s['id'] for s in found}:
                return found[:2] + [diet]
        return found

    def context(self, sources, query, detail='standard'):
        """Choose relevant sentence windows, retaining complete original sources for citations.

        Bound provider input for the free tier. No embeddings or extra model calls.
        """
        budget = 12000 if detail == 'detailed' else 8500
        per_source = budget // max(len(sources), 1)
        query_words = set(tokens(query))
        broad = bool(re.fullmatch(r'\s*(?:sugar|blood sugar|शुगर|ब्लड शुगर|चीनी)\s*[?।.!]*', query, re.I))
        food_question = bool(re.search(r'foods?|diet|eat|meals?|खान|क्या खा', query, re.I))
        if food_question:
            query_words.update(['foods', 'food', 'eat', 'limit', 'whole', 'vegetables', 'drinks'])
        if re.search(r'manage|control|reduce|lower|कंट्रोल|नियंत्र|कम कर', query, re.I):
            query_words.update(['manage', 'treatment', 'meal', 'activity', 'medicines'])
        prepared = []
        for source in sources:
            provenance = {key: source[key] for key in ['source_type','reference_title','published_year','pdf_page','section'] if key in source}
            sentences = re.split(r'(?<=[.!?])\s+', source['summary'])
            if broad:
                # The opening explains the subject without supplying clinical targets
                # that a vague question has not asked us to interpret.
                prepared.append({**provenance, 'id': source['id'], 'title': source['title'], 'url': source['url'],
                                 'summary': ' '.join(sentences[:5])})
                continue
            windows, current = [], []
            for sentence in sentences:
                if current and len(' '.join(current)) + len(sentence) > 950:
                    windows.append(' '.join(current))
                    current = current[-1:]
                current.append(sentence)
            if current:
                windows.append(' '.join(current))
            scored = [(len(query_words.intersection(tokens(p))) +
                       (15 if food_question and re.search(r'What foods should I (?:eat|limit)', p, re.I) else 0), i, p)
                      for i, p in enumerate(windows)]
            # Opening context explains terminology; other windows target the actual question.
            chosen = {0: windows[0]} if windows else {}
            used = len(chosen.get(0, ''))
            for _, i, passage in sorted(scored, key=lambda x: (-x[0], x[1])):
                if i not in chosen and used + len(passage) <= per_source:
                    chosen[i] = passage
                    used += len(passage)
            text = '\n\n'.join(chosen[i] for i in sorted(chosen))
            prepared.append({**provenance, 'id': source['id'], 'title': source['title'], 'url': source['url'],
                             'summary': text, 'note': 'Selected passages; gaps do not imply the original summary is complete.'})
        return prepared

    def source(self, topic):
        return {**topic, 'fetched_at': self.meta['fetched_at'], 'dataset_date': self.meta.get('dataset_date')}

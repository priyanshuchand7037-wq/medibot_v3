"""Small-talk routing and conservative conversational retrieval context.

Social replies contain no medical claims and need no external provider call.
"""
import re


def small_talk(question, language):
    text = re.sub(r'[!?.।,]+', ' ', question.lower()).strip()
    text = re.sub(r'\s+', ' ', text)
    greetings = r'(?:h+i+|hello|hey|hey there|hello medibot|hi medibot|good morning|good afternoon|good evening|namaste|नमस्ते|नमस्कार|हाय|हेलो)'
    if re.fullmatch(greetings, text):
        return ('नमस्ते! मैं मेडिबॉट, आपका AI स्वास्थ्य सहायक हूँ। आप क्या समझना चाहते हैं—कोई स्वास्थ्य सवाल, जाँच का नाम या रिपोर्ट?' if language == 'hi' else
                'Hello! I’m Medibot, your AI health-information assistant. What would you like to understand—a health question, a test name, or something in a report?')
    if text in {'thanks', 'thank you', 'thankyou', 'thanks medibot', 'धन्यवाद', 'शुक्रिया'}:
        return ('आपका स्वागत है! किसी शब्द या जवाब को और आसान भाषा में समझाना हो तो बताइए।' if language == 'hi' else
                'You’re welcome! If a word or answer is still unclear, I can explain it more simply or in more detail.')
    if text in {'how are you', 'how are you doing', 'कैसे हो', 'आप कैसे हैं'}:
        return ('मैं आपकी मदद के लिए तैयार हूँ। आज आप किस बारे में बात करना चाहते हैं?' if language == 'hi' else
                'I’m here and ready to help. What would you like to talk about today?')
    if text in {'who are you', 'what can you do', 'help', 'आप कौन हैं', 'क्या कर सकते हो'}:
        return ('मैं मेडिबॉट, एक AI स्वास्थ्य-जानकारी सहायक हूँ। मैं स्रोतों के साथ स्वास्थ्य विषय समझा सकता हूँ, रिपोर्ट के जाँचे हुए मान समझा सकता हूँ और पास में चिकित्सा सहायता ढूँढने में मदद कर सकता हूँ। मैं डॉक्टर नहीं हूँ।' if language == 'hi' else
                'I’m Medibot, an AI health-information assistant. I can explain health topics with sources, help you review blood-report values, and help you find nearby care. I’m not a doctor. What would you like help with?')
    return None


def retrieval_query(question, history, knowledge):
    """Carry the latest medical topic only across explicit/recognizable follow-ups."""
    follow_up = bool(re.search(
        r'\b(it|its|that|this|those|they|more)\b|'
        r'^(?:what|which) (?:foods?|symptoms?|tests?|complications?|causes?)\b|'
        r'^(?:how (?:can|do|should) i (?:manage|control|lower|reduce)|what should i eat)\b|'
        r'इसके|उसके|इसे|और बताइ|क्या खा|कैसे (?:कम|कंट्रोल|नियंत्रित)', question, re.I))
    if follow_up:
        for message in reversed(history):
            if message.role == 'user' and small_talk(message.content, 'en') is None:
                previous = knowledge.search(message.content, 1)
                if previous:
                    return question + ' ' + previous[0]['title']
    return question


def is_broad_sugar(question):
    return bool(re.fullmatch(r'\s*(?:sugar|blood sugar|शुगर|ब्लड शुगर|चीनी)\s*[?।.!]*', question, re.I))


def symptom_topics(question):
    """Route ordinary symptom words to educational topics, never infer a disease."""
    patterns=[(r'\btired\b|\bfatigue\b|थकान','Fatigue'),
              (r'\bdizzy\b|\bdizziness\b|चक्कर','Dizziness and Vertigo'),
              (r'\bheadache\b|सिरदर्द','Headache'),(r'\bfever\b|बुखार','Fever'),
              (r'\bcough\b|खाँसी|खांसी','Cough'),(r'\bnausea\b|\bvomit\w*\b|उल्टी','Nausea and Vomiting'),
              (r'\brash\w*\b|चकत्ते','Rashes')]
    return [title for pattern,title in patterns if re.search(pattern,question,re.I)]

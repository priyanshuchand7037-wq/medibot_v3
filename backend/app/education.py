"""Small reviewed bilingual explanations, grounded in named approved summaries.

These explain what a test measures, never what an individual's result diagnoses.
"""
import re

TESTS = [
    (r'hemoglobin|haemoglobin|\bhb\b', 'Blood Count Tests',
     'Hemoglobin is a protein in red blood cells that carries oxygen.',
     'हीमोग्लोबिन लाल रक्त कोशिकाओं का एक प्रोटीन है जो ऑक्सीजन ले जाता है।'),
    (r'platelet|thrombocyte', 'Platelet Disorders',
     'Platelets are blood cells that help form clots to stop bleeding.',
     'प्लेटलेट्स रक्त कोशिकाएँ हैं जो खून बहना रोकने के लिए थक्का बनाने में मदद करती हैं।'),
    (r'\bwbc\b|white blood', 'Blood Count Tests',
     'A white blood cell count measures the number of white blood cells in your blood.',
     'WBC जाँच खून में सफेद रक्त कोशिकाओं की संख्या मापती है।'),
    (r'\brbc\b|red blood', 'Blood Count Tests',
     'A red blood cell count measures the number of red blood cells in your blood.',
     'RBC जाँच खून में लाल रक्त कोशिकाओं की संख्या मापती है।'),
    (r'hematocrit|haematocrit|\bhct\b', 'Blood Count Tests',
     'Hematocrit measures how much space red blood cells take up in your blood.',
     'हीमैटोक्रिट बताता है कि खून में लाल रक्त कोशिकाएँ कितनी जगह घेरती हैं।'),
    (r'\bmcv\b|mean corpuscular volume', 'Blood Count Tests',
     'MCV measures the average size of your red blood cells.',
     'MCV लाल रक्त कोशिकाओं का औसत आकार मापता है।'),
    (r'a1c', 'A1C',
     'A1C measures average blood sugar over the past 3 months.',
     'A1C पिछले 3 महीनों की औसत रक्त शर्करा मापता है।'),
    (r'glucose|blood sugar', 'Blood Glucose',
     'Glucose is the main sugar found in your blood and a source of energy for your body.',
     'ग्लूकोज़ खून में पाई जाने वाली मुख्य शर्करा है। यह शरीर को ऊर्जा देती है।'),
    (r'creatinine', 'Kidney Tests',
     'This test measures creatinine, a waste product that your kidneys remove from your blood.',
     'यह जाँच क्रिएटिनिन मापती है। यह एक अपशिष्ट पदार्थ है जिसे गुर्दे खून से निकालते हैं।'),
]


def education(name, language, knowledge):
    for pattern, title, english, hindi in TESTS:
        if re.search(pattern, name, re.I):
            topic = next((t for t in knowledge.topics if t['title'] == title), None)
            if topic:
                return (hindi if language == 'hi' else english), [knowledge.source(topic)]
    return ('इस जाँच के लिए स्वीकृत सामग्री में स्पष्ट व्याख्या नहीं मिली।' if language == 'hi' else
            'I do not have a verified test-specific explanation in the approved material for this name.'), []

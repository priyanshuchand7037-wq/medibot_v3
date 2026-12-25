from app.reports import parse_text,compare,LabRow
from app.care import distance

def test_wrapped_method_and_watermark():
    text='Red Cell Distribution Width- CV (RDW-CV)\n(Electrical Impedence)\n14.30 % 11.60 - 14.00\n'+'SYNTHETICWATERMARK'*30+'\nGlucose Fasting (Method) 140 mg/dL 70 - 100'
    rows=parse_text(text)
    assert len(rows)==2 and 'RDW' in rows[0]['name']
    assert compare(LabRow(**rows[1]))['status']=='high'

def test_distance_is_geographic_not_driving_claim():
    assert distance(12,77,12,77)==0
    assert 1<distance(12,77,12.01,77)<1.2

def test_missing_unit_is_extracted_for_review_not_invented():
    rows=parse_text('Mentzer Index (Calculated) 15.9')
    assert len(rows)==1 and rows[0]['unit']=='' and rows[0]['reference']==''
    assert compare(LabRow(**rows[0]))['status']=='unclear'

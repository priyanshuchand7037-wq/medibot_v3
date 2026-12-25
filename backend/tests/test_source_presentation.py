import pytest
from app.provider import clean_source_labels


@pytest.mark.parametrize('footer',['*Sources: 139, 5955, 4239*','**Sources: 139, 5955**','Sources: 139','_Source: 139_'])
def test_numeric_footers_removed_without_changing_health_values(footer):
    text='### Test\n\nGlucose: 139 mg/dL.\n\n'+footer
    assert clean_source_labels(text)=='### Test\n\nGlucose: 139 mg/dL.'


def test_source_prose_and_measurements_are_not_citation_footers():
    text='Sources of iron: beans.\nSources: 139 mg/dL\n139, 5955, 4239'
    assert clean_source_labels(text)==text

"""Worksheet choices transcribed from the supplied workbook validations.

Existing source values/references are never renamed. Prefixes without a populated
example in the source workbook use the document type's abbreviation for new
records only; those defaults can be revised without rewriting imported records.
"""
INTERNAL_STATUSES = ['SIGNATURE / INITIAL', 'FILE', '✅ Completed',
    'FOR COMMENT/RECOMMENDATION', 'COMPLETED', 'PENDING', 'CANCELLED',
    'DISAPPROVED', 'FOR TRANSMITTAL TO CO']
EXTERNAL_STATUSES = ['Completed', 'Ongoing']
REFERENCE_PREFIXES = {
    'external-1':'MEMO', 'external-3':'MEMO', 'external-4':'OO',
    'external-5':'IN', 'external-6':'OC', 'external-7':'CO',
    'external-8':'AO', 'external-9':'RSO', 'external-10':'SO',
    'external-11':'SO', 'external-12':'NM', 'external-13':'RONM',
    'external-14':'MEMO-AO', 'external-15':'ADV', 'external-16':'MEMO',
    'external-17':'CL', 'external-18':'CF', 'external-19':'MC',
    'external-20':'OUT', 'external-21':'JA',
}

def worksheet_rules(key):
    statuses = INTERNAL_STATUSES if str(key).startswith('internal-') else (
        ['Completed','Ongoing','Pending'] if key=='external-1' else
        ['completed','ongoing'] if key=='external-4' else EXTERNAL_STATUSES)
    return {'status_options':list(statuses),'reference_prefix':REFERENCE_PREFIXES.get(key)}

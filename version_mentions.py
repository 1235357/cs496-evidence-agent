"""Surface explicit DataWedge-version tokens, never infer device/release roles.

Each mention is a candidate for review, not a runtime classification, evidence
of an installed build or applicability of a documentation edition.
"""
import hashlib,re
PATTERN=re.compile(r'(?<![\w])DataWedge[ \t]+(?:(?:version|release|build)[ \t]+)?(?P<version>[0-9]+(?:\.[0-9]+){0,3}\+?)(?![\w+-]|\.[\w.])',re.I)

def mentions(question):
    if not isinstance(question,str) or not 1<=len(question)<=16000:
        raise ValueError('bounded nonempty question required')
    rows=[]
    for m in PATTERN.finditer(question):
        start,end=m.span('version');value=m.group('version')
        rows.append({'product':'datawedge','literal':value,'start':start,'end':end,'role':'UNREVIEWED_MENTION'})
        if len(rows)>32:raise ValueError('too many version mentions')
    return {'schema':'version-mentions/v1','question_sha256':hashlib.sha256(question.encode()).hexdigest(),'mentions':rows,'installed_release':None,'document_edition':None,'target_release':None,'device_verified':False,'answer_approved':False}

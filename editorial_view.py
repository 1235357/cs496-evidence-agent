"""Render candidate-only editorial dispositions as a semantic offline document."""
from html import escape
from urllib.parse import urlsplit

def label(v):return escape(str(v))
def dl(fields):return '<dl>'+''.join('<dt>'+label(k)+'</dt><dd>'+v+'</dd>' for k,v in fields)+'</dl>'
def source_link(b):
    url=b['url'];anchor=b['anchor'];target=label(url+'#'+anchor)
    try:
        p=urlsplit(url)
        if p.scheme=='https' and p.netloc=='techdocs.zebra.com' and not p.fragment and not p.query and not any(c.isspace() or ord(c)<32 or ord(c)==127 for c in url):
            return '<a rel="noreferrer" href="'+target+'">'+target+'</a>'
    except ValueError:
        pass
    return target
def render(report):
    records=report['records'];no_edit=report['no_edit'];groups=report['groups'];parts=[]
    parts.append('<header><p class="badge">Candidate review only</p><h1>Editorial candidate review</h1><p>Review decisions and source bindings. No customer acceptance, independently verified source authenticity or group independence, confirmed device applicability, or publication approval. Selecting an official source link opens that website; this report makes no automatic network requests.</p></header>')
    parts.append('<nav aria-label="Report sections"><ul><li><a href="#candidates">Candidates ('+str(len(records))+')</a></li><li><a href="#no-edit">No edit proposed ('+str(len(no_edit))+')</a></li><li><a href="#groups">Groups ('+str(len(groups))+')</a></li></ul></nav>')
    parts.append('<section aria-labelledby="candidates"><h2 id="candidates">Proposed changes</h2>')
    if not records: parts.append('<p>No candidate changes.</p>')
    for r in records:
        b=r['binding']
        parts.append('<article><h3>'+label(r['case_id'])+' · '+label(r['category'])+'</h3>'+dl([('Product / edition',label(r['product']+' / '+r['edition'])),('Document target',source_link(b)),('Why review',label(r['rationale'])),('Candidate change',label(r['proposed_text']))])+'<details><summary>Evidence and review identity</summary>'+dl([('Caller-asserted family',label(r['family_caller_asserted'])),('Question SHA-256',label(r['question_sha256'])),('Passage SHA-256',label(b['text_sha256'])),('Capture SHA-256',label(b['raw_sha256'])),('Review trace',label(r['review_trace_sha256']))])+'</details></article>')
    parts.append('</section><section aria-labelledby="no-edit"><h2 id="no-edit">No edit proposed at this review</h2>')
    if not no_edit:parts.append('<p>No explicit no-edit decisions.</p>')
    for r in no_edit:parts.append('<article><h3>'+label(r['case_id'])+'</h3>'+dl([('Reason',label(r['rationale'])),('Review trace',label(r['review_trace_sha256']))])+'</article>')
    parts.append('</section><section aria-labelledby="groups"><h2 id="groups">Candidate groups</h2><p>Family counts are caller asserted, not independently verified.</p>')
    if not groups:parts.append('<p>No candidate groups.</p>')
    for g in groups:
        parts.append('<article><h3>'+label(g['category'])+'</h3>'+dl([('Product / edition',label(g['product']+' / '+g['edition'])),('Target',source_link(g)),('Caller-asserted families',str(g['caller_asserted_family_count'])),('Cases',label(', '.join(g['cases'])))])+'</article>')
    parts.append('</section>')
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>Editorial candidate review</title><style>
:root{color-scheme:light;--ink:#162b3b;--accent:#005865;--surface:#fff;--line:#bac9d0;--page:#f3f6f8}
*{box-sizing:border-box}body{background:var(--page);color:var(--ink);font:1rem/1.6 system-ui,sans-serif;margin:0}main{max-width:70rem;padding:clamp(1rem,3vw,2rem);margin:auto}h1,h2,h3{line-height:1.25;overflow-wrap:anywhere}h1{font-size:clamp(1.65rem,4vw,2.5rem);text-wrap:balance}a{color:var(--accent);text-decoration-thickness:.12em;text-underline-offset:.2em}a:focus-visible,summary:focus-visible{outline:3px solid #8a3d00;outline-offset:4px}nav ul{display:flex;flex-wrap:wrap;gap:.75rem;list-style:none;padding:0}nav a{display:block;padding:.5rem;border:1px solid var(--line);border-radius:.35rem;background:var(--surface)}article{padding:clamp(1rem,2vw,1.5rem);background:var(--surface);border:1px solid var(--line);border-radius:.5rem;margin-block:1rem}dd{margin-inline-start:0;overflow-wrap:anywhere;white-space:pre-wrap}dt{font-weight:650;margin-block-start:.75rem}summary{cursor:pointer;font-weight:650}.badge{display:inline-block;color:var(--accent);font-weight:700;border:1px solid var(--line);padding:.25rem .65rem;border-radius:.4rem}section{scroll-margin-block-start:1rem}@media print{nav{display:none}article{break-inside:avoid}body{background:white}}
</style></head><body><main>"""+''.join(parts)+"</main></body></html>\n"

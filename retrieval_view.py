"""Render a local retrieval workflow as inert, human-readable HTML.

Recomputes from the original manifest and optional explicit judgment. Does not
read an exported receipt as authority. No network, script, device or mutation.
"""
import argparse, html, json, sys
from pathlib import Path
from retrieval_cli import load_manifest, candidates, read_json
from retrieval_review import run as review_run, digest
from support_session import run_session
from version_role_review import inspect as inspect_versions,bind as bind_versions

STYLE='''*{box-sizing:border-box}body{margin:0;background:#f5f8fa;color:#192a37;font:1rem/1.55 system-ui,sans-serif}main{max-width:100rem;margin:auto;padding:clamp(1rem,3vw,2.5rem)}h1{line-height:1.2;font-size:clamp(1.6rem,4vw,2.4rem)}h2{margin-top:2rem}.notice{background:#fff8e8;border-left:.35rem solid #a34a20;padding:1rem}.scroll{overflow:auto;background:#fff;border:1px solid #c8d4dc;border-radius:.4rem}table{border-collapse:collapse;width:100%;min-width:65rem}caption{text-align:left;background:#eef4f5;padding:.8rem;font-weight:700}th,td{padding:.75rem;border-bottom:1px solid #c8d4dc;vertical-align:top;text-align:left;overflow-wrap:anywhere}thead th{background:#dcecef;position:sticky;top:0}td:nth-child(2){min-width:17rem}td:nth-child(3){min-width:25rem}td:nth-child(4){min-width:18rem}small{display:block;color:#405363}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f5;padding:.8rem;font:inherit}code{overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600;color:#00666c}summary:focus-visible,.scroll:focus-visible{outline:3px solid #b64b14;outline-offset:3px}dt{font-weight:bold}dd{margin:0 0 .5rem;color:#405363;overflow-wrap:anywhere}footer{color:#405363;font-size:.9rem;margin-top:1rem}@media print{body{background:#fff}.scroll{overflow:visible}table{min-width:0;table-layout:fixed;font-size:9pt}td:nth-child(n){min-width:0}thead th{position:static}}'''
def esc(v):return html.escape(str(v),quote=True)
def block(obj):return '<pre>'+esc(json.dumps(obj,ensure_ascii=False,indent=2))+'</pre>'
def dl(obj):return '<dl>'+''.join('<dt>'+esc(k.replace('_',' '))+'</dt><dd>'+esc(v)+'</dd>' for k,v in obj.items())+'</dl>'
NEXT_ACTION={
 'SCOPE_REVIEW_REQUIRED':'Review the model candidate and supply a caller scope record before selecting evidence.',
 'SCOPE_CLARIFICATION_REQUIRED':'Clarify the operation and relevant version; the supplied intent is uncertain.',
 'CLARIFY_DOCUMENT_EDITION':'Identify the document edition before selecting evidence.',
 'NO_MATCHING_LOCAL_SECTIONS':'Retrieve matching versioned local sections or clarify the scope.',
 'EVIDENCE_REVIEW_REQUIRED':'Inspect candidate passages and record explicit relevance judgments.',
 'ESCALATE':'Resolve the asserted conflict with the responsible reviewer.',
 'PRECONDITION_REVIEW_REQUIRED':'Record whether documented prerequisites apply.',
 'RETRIEVE_REVIEWED_RULE':'Locate and review a documented prerequisite rule.',
 'ESCALATE_RULE_CONFLICT':'Resolve conflicting asserted prerequisite rules.',
 'DOCUMENTED_PRECONDITION_NOT_MET':'Do not treat the stated condition as satisfied. Verify the relevant state before proceeding.',
 'CLARIFY_PRECONDITION_STATE':'Clarify the missing state before proceeding.',
 'DRAFT_REVIEW_REQUIRED':'Review the draft against the selected source evidence.',
 'RETRIEVE_MORE':'Retrieve and review further supporting evidence or applicability mapping. Do not repeat questions already answered by the author.',
 'CLARIFY':'Clarify missing or disputed task context. Keep already reported information separate from independent verification.',
 'RETRIEVE_OR_CLARIFY':'Retrieve further supporting evidence or clarify the unsupported claim.',
}
def action_text(status,manual=False):
    if manual and status=='SCOPE_REVIEW_REQUIRED':return 'Review the question and supply explicit caller scope before selecting evidence. Model inference was not run.'
    return NEXT_ACTION.get(status,'Inspect the exact decision receipt with the responsible reviewer. No approval is implied.')
def next_action(status,label="Next review action",manual=False):
    return '<p><strong>'+esc(label)+':</strong> '+esc(action_text(status,manual))+'</p>'
def decision_summary(review):
    result=review['support_result']; out=next_action(review['status'])
    pre=result.get('precondition_result')
    if pre and pre.get('schema')=='typed-document-precondition/v1':
        out+='<h4>Caller-asserted typed prerequisite comparison (not device telemetry)</h4>'
        for b in pre['typed_comparisons']:
            out+=dl({'state key':b['state_key'],'comparison rule':b['kind'],'expected by reviewed rule':b['expected'],'caller-reported state':b['reported'] if b['reported'] is not None else 'Unknown / not supplied','condition':('Unknown' if b['comparison'] is None else 'Satisfied' if b['comparison'] else 'Not met'),'source':b['url'],'excerpt SHA-256':b['excerpt_sha256']})
    elif pre and pre.get('bindings'):
        out+='<h4>Caller-asserted prerequisite comparison (not device telemetry)</h4>'
        for b in pre['bindings']:
            out+=dl({'state key':b['state_key'],'expected by reviewed rule':b['expected'],'caller-stated state':b['observed'] if b['observed'] is not None else 'Unknown / not supplied','condition':b['condition'],'source':b['url'],'excerpt SHA-256':b['excerpt_sha256']})
    draft=result.get('draft_result')
    if draft and draft.get('claim_bindings'):
        out+='<h4>Caller-asserted claim judgments (not independently verified)</h4>'
        for b in draft['claim_bindings']:
            out+=dl({'verdict':b['verdict'],'source and anchor':b['url']+'#'+b['anchor'],'relation':b['relation'],'excerpt SHA-256':b['text_sha256']})
    return out
def version_panel(session,judgment=None):
    q=session['question'];cid=session['case_id'];c=inspect_versions(q,cid)
    r=bind_versions(q,judgment,cid) if judgment is not None else None
    roles={(m['start'],m['end']):m['role'] for m in r['reviewed_mentions']} if r else {}
    items=[]
    for ordinal,m in enumerate(c['mentions'],1):
        a,b=m['start'],m['end'];role=roles.get((a,b),'UNREVIEWED_MENTION')
        items.append('<li><strong>Mention '+esc(ordinal)+': '+esc(m['literal'])+'</strong> — '+esc(role)+'; character span '+esc(a)+':'+esc(b)+'<p>'+esc(q[max(0,a-70):a])+'<mark>'+esc(q[a:b])+'</mark>'+esc(q[b:b+70])+'</p></li>')
    out='<h2>Version mentions (not verified)</h2><p>Only adjacent numeric DataWedge mentions are detected. A mention may refer to a prior or comparison device, a document, a target, or even a number that is not a version. No automatic scope change or source applicability is implied.</p>'+('<ul>'+''.join(items)+'</ul>' if items else '<p>No matching explicit version mentions; this does not prove the version is unknown.</p>')
    out+=dl({'question SHA-256 (--question-trace)':c['question_sha256'],'version mention SHA-256 (--mentions-trace)':c['mentions_sha256']})
    if r:
        candidate=r['affected_reported_release_candidate'];out+=dl({'role review status':r['status'],'affected reported DataWedge release candidate':candidate if candidate else 'None / unresolved','role review trace':r['trace_sha256']})
        t=(session.get('review') or {}).get('task',{})
        if candidate is not None and (t.get('product')!='datawedge' or candidate!=t.get('installed_release')):
            out+='<p class="notice">The author-reported candidate and caller scope product or installed release differ, or scope is missing. Review scope manually; it has not been changed.</p>'
        out+='<details><summary>Exact caller role review (not verified telemetry)</summary>'+block(r)+'</details>'
    else:
        template={'case_id':cid,'question_sha256':c['question_sha256'],'mentions_sha256':c['mentions_sha256'],'review':None,'assignments':[]}
        out+='<details><summary>Empty role judgment template (not a review)</summary>'+block(template)+'</details>'
    return out
def render(session,si,judgment=None,version_judgment=None):
    search=candidates(session,si)
    review=None
    if judgment is not None:
        if not isinstance(judgment,dict) or set(judgment)!={'selection','preconditions','draft_review'}:raise ValueError('explicit judgment fields required')
        review=review_run(session=session,search_input=si,**judgment)
        if not search['receipt'] or search['receipt']['trace_sha256']!=review['retrieval_trace_sha256']:raise ValueError('retrieval trace mismatch')
    scope='<p>No caller scope review supplied. The model prediction is a suggestion, not reviewed scope.</p>'
    if session.get('review') is not None:
        task=session['review']['task']
        scope='<p>Scope is caller asserted, not independently verified. Unknown releases remain unknown.</p>'+dl({k:task.get(k) if task.get(k) is not None else 'Unknown / not supplied' for k in ('intent','product','operation','document_edition','installed_release','target_release','scope_review')})+dl({'scope review SHA-256 (--scope-trace)':digest(session['review'])})+'<details><summary>Exact caller scope record (including any release mapping)</summary>'+block(session['review'])+'</details>'
    initial=run_session(dict(session,evidence=[]))
    advisory=dl({'model candidate intent':initial['predicted_intent'],'model revision':initial['model_revision'],'caller reviewed intent':initial['reviewed_intent'] or 'Not reviewed','agreement with caller':('Not reviewed' if initial['model_agrees_with_review'] is None else 'Agrees' if initial['model_agrees_with_review'] else 'Differs')})
    manual=initial.get('model_inference_status')=='NOT_RUN'
    advisory_heading='<h2>Advisory model candidate</h2><p>This is a prediction recorded in the input, not new inference or approval.</p>'
    if manual:
        advisory_heading='<h2>Manual intake</h2><p>No model prediction supplied. Model inference was not run.</p>'
        advisory=dl({'model inference':'NOT_RUN','caller reviewed intent':initial['reviewed_intent'] or 'Not reviewed','agreement with caller':'Not applicable'})
        if session.get('review') is None:scope='<p>No caller scope review supplied. Model inference was not run.</p>'
    if initial['reviewed_intent']=='UNCERTAIN':
        scope='<p>Intent remains uncertain. Other supplied fields are caller metadata, not a validated complete task.</p>'+scope
    chosen=set()
    if review:
        chosen={(x['lane'],x['url'],x['anchor'],x['text_sha256'],x['capture_blob']) for x in review['section_bindings']}
    sections=[]
    receipt=search['receipt']; lanes=({'original':receipt} if receipt and receipt.get('schema')=='section-search/v1' else {k:receipt[k] for k in ('original','expanded')} if receipt else {})
    for lane in ('original','expanded'):
        if lane not in lanes:continue
        lr=lanes[lane]; info=dl({k:lr[k] for k in ('product','version','status','candidate_count','omitted_count','top_score_tied','trace_sha256') if k in lr}); raw_by_url={x['url']:x['sha256'] for x in lr.get('input_captures',[])}
        if lr.get('release_context_mode'):
            info+='<p>Current-release structural search requested. History and mixed sections are contextual only, not selectable or proof of obsolescence.</p>'+dl({'release context mode':lr['release_context_mode'],'contextual matches':lr['contextual_candidate_count'],'contextual omitted':lr['contextual_omitted_count']})+'<details><summary>Context-only section identities (not selectable)</summary>'+block(lr['contextual_candidates'])+'</details>'
        rows=[]
        for c in search['candidate_excerpts']:
            item=c['selection_item']
            if item['lane']!=lane:continue
            key=tuple(item[k] for k in ('lane','url','anchor','text_sha256','capture_blob'))
            selected='Caller asserted relevance' if key in chosen else 'Candidate only'
            release_label='<small>Release context: '+esc(c['release_context_lane'])+' (not verified applicability)</small>' if 'release_context_lane' in c else ''
            rows.append('<tr><th scope="row">'+esc(c['rank'])+'<small>Selection: '+esc(lane+':'+str(c['rank']))+'</small><small>'+esc(selected)+'</small>'+release_label+'</th><td><strong>'+esc(c['title'])+'</strong><small>'+esc(item['url'])+' #'+esc(item['anchor'])+'</small><small>Source metadata: '+esc(c['source_kind_caller_metadata'] or 'unspecified')+'</small></td><td><p>'+esc(c['excerpt'])+'</p></td><td><details><summary>Identity and unreviewed selection item</summary>'+block(item)+'<p>Raw capture SHA-256: <code>'+esc(raw_by_url[item['url']])+'</code></p></details></td></tr>')
        sections.append('<h3>'+lane.title()+' search status</h3>'+info)
        if rows:sections.append('<div class="scroll" role="region" tabindex="0" aria-label="'+lane+' candidate ranking"><table><caption>'+lane.title()+' candidate ranking</caption><thead><tr><th scope="col">Rank / status</th><th scope="col">Source and anchor</th><th scope="col">Normalized excerpt</th><th scope="col">Selection identity</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>')
    operation=''
    if receipt and receipt.get('schema')=='operation-search/v1':operation='<p><strong>Caller operation description:</strong> '+esc(receipt['operation'])+' (caller asserted; not independently verified).</p>'
    decision=('<p>No judgment was supplied. A reviewer must examine the candidates and prepare the separate judgment file.</p>' if search['selection_template'] else '<p>No judgment was supplied and no selection template is available. Resolve the search-stage limitation first.</p>')
    if review:
        decision='<h3>Decision: '+esc(review['status'])+'</h3><p>Selected passage relevance and any claim or prerequisite judgment are caller assertions. Source authenticity, semantic entailment, independent review and answer approval remain unverified.</p>'+decision_summary(review)+dl({k:review[k] for k in ('retrieval_trace_sha256','selection_sha256','archive_trace_sha256','trace_sha256')})+'<details><summary>Exact selected passages</summary>'+block(review['section_bindings'])+'</details><details><summary>Full deterministic decision receipt</summary>'+block(review['support_result'])+'</details>'
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>Evidence retrieval review</title><style>'+STYLE+'</style></head><body><main><h1>Evidence retrieval review</h1><p class="notice"><strong>Not an approved answer or published revision.</strong> Local output only. No network, model inference, device validation, approval or publication is performed by this view.</p><h2>Case and question</h2>'+dl({'case ID':search['case_id'],'question':session['question'],'question SHA-256':search['question_sha256'],'search status':search['status'],'retrieval trace (--trace)':receipt['trace_sha256'] if receipt else 'none'})+advisory_heading+advisory+''+version_panel(session,version_judgment)+'<h2>Caller reviewed scope</h2>'+scope+next_action(search['status'],'Search-stage action (before judgment)' if review else 'Next review action',manual)+operation+'<h2>Candidate evidence</h2>'+''.join(sections)+('' if search['candidate_excerpts'] else '<p>No candidate sections were produced. Follow the search status; do not infer evidence.</p>')+('<details><summary>Empty selection template (not a relevance judgment; copy for manual review)</summary>'+block(search['selection_template'])+'</details>' if search['selection_template'] else '')+'<h2>Reviewed support decision</h2>'+decision+'<footer>Sources are displayed as text only; no active remote links. Keep the HTML private if its input contains non-public material. Candidate and review data are recomputed, not authenticated by this view.</footer></main></body></html>\n'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest',type=Path);p.add_argument('--judgment',type=Path);p.add_argument('--version-role-judgment',type=Path);args=p.parse_args()
    try:
        session,si=load_manifest(args.manifest);j=read_json(args.judgment) if args.judgment else None
        if args.judgment and j is None:raise ValueError('explicit judgment object required')
        vj=read_json(args.version_role_judgment) if args.version_role_judgment else None
        if args.version_role_judgment and not isinstance(vj,dict):raise ValueError('explicit version role judgment object required')
        page=render(session,si,j,vj);sys.stdout.buffer.write(page.encode('utf-8'))
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError) as e:raise SystemExit('invalid retrieval view input: '+str(e)) from None
if __name__=='__main__':main()

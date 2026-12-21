from pathlib import Path
import json,csv,re,statistics,math
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph,Table,TableStyle
from xml.sax.saxutils import escape

root=Path('output/week2-trademark-evaluation')
rows=sorted(json.loads((root/'live-results.json').read_text(encoding='utf-8')),key=lambda r:r['id'])
review=json.loads((root/'reviewer-assessment.json').read_text(encoding='utf-8-sig'))
assert len(rows)==15 and all(r['status']=='answered' and r['valid_citations'] for r in rows)
assert set(review)=={r['id'] for r in rows}
groups=sum(len(x['groups']) for x in review.values()); supported=sum(g[2] for x in review.values() for g in x['groups'])
latency=sorted(r['elapsed_seconds'] for r in rows)
metrics={'completed':len(rows),'citation_valid':sum(r['valid_citations'] for r in rows), 'hit_at_5':sum(r['hit_at_5'] is True for r in rows),'answerable_questions':sum(r['hit_at_5'] is not None for r in rows), 'multi_source_full_coverage':sum(r['all_expected_sources_retrieved'] is True for r in rows if r['type']=='multi-source'), 'multi_source_questions':sum(r['type']=='multi-source' for r in rows),'claim_groups_supported':supported,'claim_groups_total':groups,'faithfulness_percent':round(100*supported/groups,1),'quality_pass':sum(v['quality']=='pass' for v in review.values()),'quality_partial':sum(v['quality']=='partial' for v in review.values()),'unsupported_abstentions':sum(r['type']=='unsupported' and review[r['id']]['quality']=='pass' for r in rows),'p50_seconds':round(statistics.median(latency),3),'p95_seconds':round(latency[math.ceil(.95*len(rows))-1],3),'under_10_seconds':sum(t<10 for t in latency),'input_tokens_final':sum(r['usage_metadata']['input_tokens'] for r in rows),'output_tokens_final':sum(r['usage_metadata']['output_tokens'] for r in rows),'initial_model_attempts_without_visible_answer':2,'additional_desktop_live_example':1,'model':'gemini-4-hydrogen','settings':'Q01-Q04 provider-default thinking; Q05-Q15 low thinking; all successful responses 4096 max output tokens'}
(root/'metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
with (root/'evaluation-summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['id','type','question','expected_sources','hit_at_5','all_expected_sources_retrieved','valid_citations','top_5_scores','seconds','claim_groups_supported','claim_groups_total','quality','review_note'])
    writer.writeheader()
    for r in rows:
        v=review[r['id']];writer.writerow({'id':r['id'],'type':r['type'],'question':r['question'],'expected_sources':'; '.join(r['expected_sources']),'hit_at_5':r['hit_at_5'],'all_expected_sources_retrieved':r['all_expected_sources_retrieved'],'valid_citations':r['valid_citations'],'top_5_scores':'; '.join(f"{h['_score']:.4f}" for h in r['hits']),'seconds':r['elapsed_seconds'],'claim_groups_supported':sum(g[2] for g in v['groups']),'claim_groups_total':len(v['groups']),'quality':v['quality'],'review_note':v['note']})
md=['# IconEvolver Week 2 Trademark Advisor: full evaluation evidence','',f'Google Gemini model: `{metrics["model"]}`. Live Pinecone semantic retrieval, 46 indexed chunks from eight official USPTO pages. 15 final responses and exact retrieval records are in `live-results.json`.','', 'The model answers below are actual generated responses; legal accuracy beyond the supplied passages is outside this evaluation. Assessment is a Codex-assisted manual grouped-claim check, not independent legal validation. Q01 and Q05 required recovery; both original failed attempts are preserved.','']
for r in rows:
    v=review[r['id']]
    md.extend([f"## {r['id']} · {r['type']}",f"**Question:** {r['question']}",f"**Expected:** {r['rubric']}",f"**Quality:** {v['quality']} | **Faithfulness:** {sum(g[2] for g in v['groups'])}/{len(v['groups'])} grouped claims | **Latency:** {r['elapsed_seconds']:.3f}s | **Hit@5:** {r['hit_at_5'] if r['hit_at_5'] is not None else 'N/A'}",'',r['answer'],'','**Retrieved passages (rank and cosine score):**',''])
    for i,h in enumerate(r['hits'],1):md.append(f"- [{i}] {h['_score']:.4f} | {h['source_url']} | `{h['_id']}`")
    md.extend(['',f"**Reviewer note:** {v['note']}",'','**Claim checks:**',''])
    for claim,cites,ok in v['groups']:md.append(f"- {'Supported' if ok else 'Scope issue'} — {claim} (citations: {cites}).")
    md.append('')
(root/'full-answers-and-review.md').write_text('\n'.join(md),encoding='utf-8')

out=Path('output/pdf/IconEvolver-Week2-RAG-Evaluation.pdf'); W,H=792,612
c=canvas.Canvas(str(out),pagesize=(W,H)); c.setTitle('IconEvolver Week 2 | Live RAG evaluation'); c.setAuthor('Jonathan Silber')
navy='#153246'; ink='#1A3546'; teal='#116F77'; gray='#526675'; pale='#E9F3F2'; line='#D6E0E5'; warning='#9B431F'; amber='#FEF2E8'
def t(text,x,y,size=12,bold=False,color=ink):
    c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawString(x,y,text)
def p(text,x,top,w,size=12,bold=False,color=ink,leading=None):
    style=ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=leading or size*1.35,textColor=HexColor(color));obj=Paragraph(text,style);_,h=obj.wrap(w,H);obj.drawOn(c,x,top-h);return top-h
def card(x,y,w,h,fill=pale):
    c.setStrokeColor(HexColor(line));c.setFillColor(HexColor(fill));c.roundRect(x,y,w,h,8,fill=1,stroke=1)
def header(num,title,subtitle):
    c.setFillColor(HexColor(navy));c.rect(0,H-84,W,84,fill=1,stroke=0);t('ICONEVOLVER   /   WEEK 2 PROJECT',28,H-22,10,True,'#B7E1DE');t(title,28,H-53,22,True,'#FFFFFF');p(subtitle,28,H-98,W-56,12,color=gray);c.setStrokeColor(HexColor(line));c.line(28,36,W-28,36);t('Jonathan Silber  |  Live evaluation  |  December 2026',28,20,9,color=gray);t(f'{num} / 5',730,20,9,True,gray)
def end():c.showPage()
header(1,'Trademark Advisor evaluation','15 live questions using Pinecone retrieval and Google gemini-4-hydrogen via LangChain. Final responses include two recovered attempts.')
for i,(value,label,detail) in enumerate([('100%','Hit@5','11/11 answerable questions'),('98.5%','Claim-group faithfulness','64 of 65 supported'),('15/15','Valid citations','All final responses'),('12.4 s','p95 total latency','Target < 10 s (missed)')]):
    x=28+(i%2)*374; y=370-(i//2)*100;card(x,y,360,90,amber if i==3 else pale);t(value,x+14,y+52,26,True,warning if i==3 else teal);t(label,x+136,y+55,13,True);p(detail,x+136,y+44,210,11,color=gray)
card(28,145,736,105,'#F5F8FA');t('Evaluation design',42,229,15,True);p('Eight public USPTO pages, 46 chunks, five semantic matches per question; 8 direct, 3 multi-source, 2 ambiguous and 2 unsupported cases. The question set and expected sources were written before running Google. The coding agent manually compared grouped material claims to the retrieved passages and scored answer handling separately.',42,215,708,12)
p('<b>Outcome:</b> 13 of 15 cases met their answer rubric completely; two ambiguous cases need clearer follow-up questions. Both unsupported questions safely abstained. Median successful latency 7.2 s; 13 of 15 completed in under 10 s. Performance excludes the two recorded failed attempts.',28,129,736,12)
end()

for page, subset in [(2,rows[:8]),(3,rows[8:])]:
    header(page,'Question-by-question results',f'Cases {subset[0]["id"]}–{subset[-1]["id"]} • Hit@5 uses expected source-page match; fractions count manually checked factual groups.')
    cols=[38,68,308,55,66,68,133]; heads=['ID','Type','Question','Hit@5','Faithful','Time (s)','Rubric / note']
    style=ParagraphStyle('cell',fontName='Helvetica',fontSize=9,leading=11.6,textColor=HexColor(ink))
    bold=ParagraphStyle('head',fontName='Helvetica-Bold',fontSize=9,leading=12,textColor=HexColor('#FFFFFF'))
    data=[[Paragraph(h,bold) for h in heads]]
    for r in subset:
        v=review[r['id']]; cell=[r['id'],r['type'],r['question'],'Yes' if r['hit_at_5'] else 'N/A' if r['hit_at_5'] is None else 'No',f"{sum(g[2] for g in v['groups'])}/{len(v['groups'])}",f"{r['elapsed_seconds']:.2f}",v['quality'].capitalize()+ (' — see review' if v['quality']=='partial' else '')]
        data.append([Paragraph(escape(x),style) for x in cell])
    table=Table(data,colWidths=cols,repeatRows=1,hAlign='LEFT');table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor(teal)),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#F5F8FA'),HexColor('#FFFFFF')]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9),('LINEBELOW',(0,0),(-1,0),1,HexColor(line))]));_,h=table.wrap(736,H);table.drawOn(c,28,475-h)
    y=475-h-16
    p('All final citations resolve to an actual returned passage. Q04 and Q05 found one of the designated alternative sources; all three multi-source questions returned both expected source pages. Full answers, retrieval scores, chunk IDs, and source URLs are retained in the evidence files.',28,y,736,11,color=gray)
    end()

header(4,'Live Google answer in IconEvolver','Actual additional desktop smoke test after the parser and output-budget fixes. This is separate from the 15-case score.')
img=ImageReader(str(root/'live-desktop-google-answer.jpg'));iw,ih=img.getSize();w=522;h=w*ih/iw;c.drawImage(img,28,84,width=w,height=h);card(565,306,199,169);t('What we verified',578,453,13,True,teal);p('The demo question asks what to know before registering a software name and logo. The Google model generated a substantive answer, numbered citations, and the app displayed five original source passages.',578,442,174,11)
card(565,167,199,125,'#F5F8FA');t('RAG in action',578,270,13,True);p('Pinecone retrieves evidence. LangChain passes it to Google. IconEvolver validates citation references and shows the original sources.',578,258,174,11)
p('Actual UI screenshot; the output is live model text. Citation markers are visible and reviewable.',565,145,199,10,color=gray);end()

header(5,'Failure analysis and next iteration','Evidence-based improvements identified during the run, with successful results and limitations retained.')
items=[('Google output budget','Q01 initially exhausted 1,024 output tokens before producing visible text. Raised the RAG-specific maximum to 4,096 tokens, requested concise answers, and decoded Google text blocks and grouped citations. Successful response reprocessed offline.',pale),('Provider connection and latency','Q05 returned a RemoteProtocolError after 342 s. Recovered on a controlled retry; subsequent cases used fresh clients, low thinking and explicit HTTP timeout. The completed sample spans two configurations; median 7.2 s, p95 12.4 s.',amber),('Ambiguity and precision','Q12 safely declined a logo clearance claim but should request source/rights and intended goods. Q13 offered conditional filing options but overgeneralized a specimen attachment instruction; ask for filing stage before procedural detail.',pale),('Evidence and reproducibility','questions.json, live-results.json (full answers and ranked retrieved passages), reviewer-assessment.json (claim labels), evaluation-summary.csv, metrics.json, original failed attempts, and the live desktop screenshot. No keys or opaque Google response signatures included.', '#F5F8FA')]
y=476
for title,body,fill in items:
    card(28,y-98,736,90,fill);t(title,42,y-29,13,True,teal if fill!=amber else warning);p(body,42,y-40,708,11);y-=100
p('Quality scores are a coding-agent manual review, not independent legal review or a statistically representative benchmark. Larger corpus, hybrid retrieval, clearer ambiguity handling and a consistent held-out rerun are the next experiments.',28,70,736,10,color=gray);end();c.save()
print(out)

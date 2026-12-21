from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from xml.sax.saxutils import escape

base=Path('output/pinecone-explainer')
out=Path('output/pdf/IconEvolver-Pinecone-RAG-Explained.pdf')
W,H=792,612
c=canvas.Canvas(str(out), pagesize=(W,H))
c.setTitle('IconEvolver | What Pinecone contributes to RAG')
c.setAuthor('Jonathan Silber | IconEvolver')
navy='#153246'; ink='#1A3546'; teal='#116F77'; pale='#E9F3F2'; gray='#526675'; line='#D6E0E5'; orange='#AD5D25'

def txt(text,x,y,size=12,bold=False,color=ink):
    c.setFillColor(HexColor(color)); c.setFont('Helvetica-Bold' if bold else 'Helvetica',size); c.drawString(x,y,text)

def p(text,x,top,width,size=12,leading=None,color=ink,bold=False):
    style=ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=leading or size*1.38,textColor=HexColor(color))
    obj=Paragraph(text,style); _,h=obj.wrap(width, H); obj.drawOn(c,x,top-h); return top-h

def card(x,y,w,h,fill=pale,stroke=line):
    c.setFillColor(HexColor(fill)); c.setStrokeColor(HexColor(stroke)); c.roundRect(x,y,w,h,9,fill=1,stroke=1)

def header(n,title,sub):
    c.setFillColor(HexColor(navy)); c.rect(0,H-84,W,84,stroke=0,fill=1)
    txt('ICONEVOLVER  /  WEEK 2 RAG',28,H-23,10,True,'#B7E1DE')
    txt(title,28,H-53,22,True,'#FFFFFF')
    p(sub,28,H-98,W-56,12,color=gray)
    c.setStrokeColor(HexColor(line)); c.line(28,36,W-28,36)
    txt('Live prototype evidence | December 2026 | Jonathan Silber',28,20,9,color=gray)
    txt(f'{n} / 7',730,20,9,True,gray)

def image_box(name,x,y,w,h):
    img=ImageReader(str(base/name)); iw,ih=img.getSize(); s=min(w/iw,h/ih)
    dw,dh=iw*s,ih*s; xx=x+(w-dw)/2; yy=y+(h-dh)/2
    c.setStrokeColor(HexColor(line)); c.rect(xx-1,yy-1,dw+2,dh+2,stroke=1,fill=0)
    c.drawImage(img,xx,yy,width=dw,height=dh)

def arrow(x1,y,x2):
    c.setStrokeColor(HexColor(teal)); c.setLineWidth(2); c.line(x1,y,x2,y); c.line(x2-6,y+4,x2,y); c.line(x2-6,y-4,x2,y)

def block(x,y,w,h,title,body,fill=pale):
    card(x,y,w,h,fill); txt(title,x+12,y+h-21,13,True,teal); p(body,x+12,y+h-33,w-24,11)

header(1,'Why Pinecone belongs in RAG','The database provides searchable, reusable evidence for our Trademark Advisor.')
for x,num,label in [(28,'8','Official USPTO pages'),(279,'46','Text chunks indexed'),(530,'5','Passages per app search')]:
    card(x,420,234,54); txt(num,x+12,439,24,True,teal); txt(label,x+62,441,11,True)
txt('INGEST ONCE',28,392,10,True,gray)
block(28,303,168,74,'1  Collect','Python downloads selected official pages.')
block(216,303,168,74,'2  Split','Clean HTML and divide into overlapping chunks.')
block(404,303,168,74,'3  Embed','Pinecone encodes each chunk as a vector.')
block(592,303,172,74,'4  Store','Index vectors, text, URLs and timestamps.')
for a,b in [(196,216),(384,404),(572,592)]: arrow(a+2,340,b-2)
txt('SEARCH MANY TIMES',28,275,10,True,gray)
block(28,176,168,83,'User question','Everyday wording in the desktop app.')
block(216,176,168,83,'Pinecone search','Embed the question; rank similar passages.')
block(404,176,168,83,'LangChain','Send the question and retrieved passages to the chosen LLM.')
block(592,176,172,83,'Cited response','AI summarizes evidence; the app displays source links.')
for a,b in [(196,216),(384,404),(572,592)]: arrow(a+2,217,b-2)
card(28,65,736,92,'#F5F8FA'); txt('What is an embedding?',42,135,14,True)
p('An embedding is a numerical representation of meaning. Similar ideas tend to have similar vectors, even when they use different words. Our index uses 1,024 dimensions and cosine similarity. The AI can then work with a small set of relevant passages instead of processing the entire corpus for each question.',42,122,707,12)
c.showPage()

header(2,'What is actually stored?','The Pinecone console confirms our real index, record count and configured search methods.')
image_box('02-pinecone-schema.jpg',28,90,480,385)
card(521,305,243,170); txt('Index schema',535,453,14,True,teal)
p('Field <b>chunk_text</b> is searchable in two ways. Pinecone has integrated NVIDIA llama-text-embed-v2 embeddings (1,024 dimensions, cosine) and English full-text search.',535,440,215,12)
card(521,156,243,136,'#F5F8FA'); txt('Each record contains',535,271,14,True)
p('Unique chunk ID<br/>Original cleaned passage<br/>Official source URL<br/>Retrieval timestamp<br/>Searchable vector',535,256,215,11)
p('Console screenshot captured from our live 46-record index. The source URL and retrieval timestamp provide information for later citation and refresh.',521,142,243,11,color=gray)
c.showPage()

header(3,'A real question, searched by meaning','“Could another business complain that my app name sounds like theirs?”')
image_box('03-semantic-search.jpg',28,80,480,396)
card(521,319,243,157); txt('Top 3 semantic matches',535,454,13,True,teal)
for y,rank,label,score in [(429,'1','Trademark process','0.3931'),(394,'2','Likelihood of confusion','0.3868'),(359,'3','Why search similar marks?','0.3659')]:
    txt(rank,535,y,10,True,teal); txt(label,553,y,11,True); txt(score,553,y-13,10,color=gray)
card(521,134,243,170,'#F5F8FA'); txt('What this shows',535,282,14,True)
p('The question never uses the formal phrase <b>likelihood of confusion</b>. Pinecone retrieves that guidance at rank 2 and a related trademark search article at rank 3. Its score ranks semantic similarity within this search. It is not legal confidence or a probability of correctness.',535,267,215,11)
p('Live console used Top K = 3 for demonstration. IconEvolver requests 5 passages.',521,118,243,10,color=gray)
c.showPage()

header(4,'Same question, now inside IconEvolver','The app calls the same Pinecone index and exposes the actual source passages for inspection.')
image_box('04-iconevolver-retrieval.jpg',28,84,520,393)
card(560,307,204,169); txt('Find official guidance',573,455,12,True,teal)
p('The app retrieved five passages for the same plain-language question. The visible source URLs connect the results to the selected USPTO corpus.',573,440,179,11)
card(560,166,204,126,'#F5F8FA'); txt('Ask AI',573,271,13,True)
p('With user confirmation, LangChain can send the five passages and question to the chosen AI provider. The answer should cite numbered sources.',573,256,179,11)
p('The screenshot shows live retrieval only. Live generated answers and faithfulness evaluation remain pending.',560,143,204,11,color=gray)
c.showPage()

header(5,'Why semantic retrieval is useful','We tested keyword and semantic methods on the same live index and plain-language question.')
q='Could another business complain that my app name sounds like theirs?'
card(28,432,736,45,'#F5F8FA'); p(escape(q),42,461,705,13,bold=True)
uspto = 'https://www.uspto.gov/trademarks/'
process = ('Trademark process', uspto + 'basics/trademark-process')
specimen = ('Specimen refusal', uspto + 'laws/specimen-refusal-and-how-overcome-refusal')
confusion = ('Likelihood of confusion', uspto + 'search/likelihood-confusion')
similar = ('Why search similar trademarks?', uspto + 'basics/why-search-similar-trademarks')
for x,title,subtitle,rows in [
    (28,'Keyword search','BM25 term matching',[process,process,specimen]),
    (404,'Semantic search','Vector similarity',[process,confusion,similar]),
]:
    card(x,254,360,165,'#FFFFFF'); txt(title,x+14,397,15,True,teal); txt(subtitle,x+14,380,10,color=gray)
    for i,(label,url) in enumerate(rows):
        y=350-37*i
        c.setFillColor(HexColor('#E9F3F2' if x==404 and i>0 else '#F5F8FA'))
        c.roundRect(x+12,y-15,336,34,4,fill=1,stroke=0)
        txt(str(i+1),x+20,y,12,True,teal); txt(label,x+45,y,12)
        url_size = min(8.5, 296 / c.stringWidth(url,'Helvetica',1))
        txt(url,x+45,y-11,url_size,color=teal)
        c.linkURL(url,(x+45,y-14,x+45+c.stringWidth(url,'Helvetica',url_size),y-2),relative=0,thickness=0)
txt('The practical benefit',28,229,15,True)
p('Semantic search surfaced two relevant, distinct guidance pages in the top three that keyword search missed. For a different question about evidence of software availability, both methods found specimen guidance. This is why a later hybrid search may combine strengths of lexical and vector retrieval.',28,216,736,12)
p('At 46 chunks, we could also search in memory. Pinecone becomes more valuable as guidance collections grow: managed persistent indexing, integrated embeddings, metadata filters and repeatable searches. Retrieval helps ground the model in selected sources; it does not guarantee an answer or trademark clearance.',28,150,736,12)
p('Sources: Live Pinecone console and API, IconEvolver desktop, USPTO trademark guidance. Technical reference: docs.pinecone.io/guides/get-started/quickstart. See the separate Week 2 RAG evaluation report for the completed 15-question results.',28,79,736,9,color=gray)
c.showPage()

header(6,'Two failed attempts and what we changed','Both questions were answered successfully after controlled recovery.')
for x, title, failure, consequence, change in [
    (28, 'Q01 | Output budget', 'MAX_TOKENS after 6.688 seconds', 'Google exhausted the initial 1,024-token output budget before producing a visible answer.', 'Raised the output budget to 4,096. Handled text content blocks and grouped citation numbers.'),
    (404, 'Q05 | Connection failure', 'RemoteProtocolError after 342.078 seconds', 'The connection failed before a usable model response returned.', 'Retried with a fresh client, bounded HTTP timeout and low thinking setting.'),
]:
    card(x,233,360,244,'#FFFFFF')
    txt(title,x+14,451,15,True,teal)
    p(failure,x+14,430,332,12,bold=True,color=orange)
    txt('Impact',x+14,384,12,True)
    p(consequence,x+14,369,332,12)
    txt('Recovery',x+14,310,12,True)
    p(change,x+14,295,332,12)
card(28,88,736,123,'#F5F8FA')
txt('How to interpret the metrics',42,190,15,True)
p('The initial failures are preserved in the evaluation evidence. All 15 final responses contained valid citations. The final-success latency calculation excludes the two failed attempts, and its p95 still exceeded our ten-second target. Model settings varied across the run. Future evaluation should use one consistent configuration and count all attempts.',42,174,708,12)
p('Evidence: first-attempt-max-tokens.json and transport-failure-q05.json in output/week2-trademark-evaluation.',28,73,736,9,color=gray)
c.showPage()

header(7,'Appendix | All 15 evaluation questions','The exact question set used in the live evaluation, grouped by test type.')
questions = json.loads(Path('output/week2-trademark-evaluation/questions.json').read_text(encoding='utf-8'))
for x, group in [(28, questions[:8]), (404, questions[8:])]:
    y = 474
    prior = None
    for question in group:
        category = question['type']
        if category != prior:
            if prior is not None:
                y -= 7
            txt(category.upper(),x,y,10,True,teal)
            y -= 15
            prior = category
        txt(question['id'],x,y-10,10,True,teal)
        y = p(escape(question['question']),x+35,y,325,11,14) - 9
p('Full answers, retrieval scores, and claim-level reviewer notes are retained in the Week 2 evaluation evidence.',28,54,736,9,color=gray)
c.showPage(); c.save()
print(out)

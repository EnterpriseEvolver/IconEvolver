from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
root = Path(__file__).resolve().parents[2]
out = Path(__file__).resolve().parent
doc = Document()
section = doc.sections[0]
section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
style = doc.styles['Normal']
style.font.name = 'Times New Roman'
style.font.size = Pt(12)
for line in (root/'docs/WEEK2_SUBMISSION.md').read_text(encoding='utf-8-sig').splitlines():
    if line.startswith('# '):
        doc.add_heading(line[2:], 0)
    elif line.startswith('## '):
        doc.add_heading(line[3:], 1)
    elif line.startswith('- '):
        doc.add_paragraph(line[2:], 'List Bullet')
    elif line.strip():
        doc.add_paragraph(line)
    if line.startswith('A more useful multi-source example'):
        doc.add_picture(str(out/'q11-multi-source-answer.jpg'), width=Inches(6.1))
        p = doc.add_paragraph('Recorded live Google response to Q11, replayed in the current desktop UI.')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].italic = True
        p.runs[0].font.size = Pt(10)
doc.save(out/'IconEvolver-Week2-Project.docx')

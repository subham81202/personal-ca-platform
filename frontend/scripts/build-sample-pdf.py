"""Rebuild the downloadable synthetic sample using the existing TXT fixture.

Run with Python + reportlab. This is a review fixture, not an official Form 16.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4

root = Path(__file__).resolve().parents[1]
source = root / 'public/media/sample-form-16.txt'
target = root / 'public/media/sample-form-16.pdf'
pages = source.read_text(encoding='utf-8').split('\f')
pdf = canvas.Canvas(str(target), pagesize=A4, invariant=1)
pdf.setTitle('Personal CA - Synthetic sample Form 16')
pdf.setAuthor('Personal CA')
width, height = A4
for number, content in enumerate(pages, 1):
    pdf.setFillColor(HexColor('#102f28'))
    pdf.rect(0, height - 120, width, 120, fill=1, stroke=0)
    pdf.setFillColor(HexColor('#dce8b9'))
    pdf.setFont('Times-Roman', 25)
    pdf.drawString(42, height - 50, 'Personal CA')
    pdf.setFillColor(HexColor('#ffffff'))
    pdf.setFont('Helvetica', 11)
    pdf.drawString(42, height - 78, 'Sample Form 16 / Synthetic test fixture')
    pdf.setFillColor(HexColor('#193b30'))
    pdf.setFont('Helvetica-Bold', 12)
    pdf.drawString(42, height - 158, 'Salary and tax deducted' if number == 1 else 'Deductions and other income')
    y = height - 195
    for line in content.strip().splitlines():
        line = line.replace('\u2014', '-').replace('\u2013', '-')
        pdf.setFont('Helvetica', 9 if len(line) > 65 else 11)
        pdf.drawString(42, y, line)
        y -= 29
        pdf.setStrokeColor(HexColor('#d4dbce'))
        pdf.line(42, y + 13, width - 42, y + 13)
    pdf.setFillColor(HexColor('#eef1e6'))
    pdf.roundRect(42, 112, width - 84, 62, 5, fill=1, stroke=0)
    pdf.setFillColor(HexColor('#526559'))
    pdf.setFont('Helvetica', 10)
    pdf.drawString(55, 151, 'For exploring the Personal CA demo only.')
    pdf.drawString(55, 133, 'Not an official tax certificate. Do not use for filing.')
    pdf.setFont('Helvetica', 9)
    pdf.drawString(42, 60, 'Synthetic data only / TY 2026-27')
    pdf.drawRightString(width - 42, 60, f'{number} / {len(pages)}')
    pdf.showPage()
pdf.save()
print(target)

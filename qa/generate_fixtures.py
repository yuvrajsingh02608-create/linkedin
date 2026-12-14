from pathlib import Path
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)

JD_TEXT = """Job Title: Senior Python Developer
Location: India (Hybrid)

About the Role:
We are looking for a Senior Python Developer to design and build scalable backend services and APIs.

Required Skills:
- Python, Django, Django REST Framework (DRF)
- PostgreSQL, Redis, Celery
- Docker, Kubernetes, AWS, CI/CD
- Git, Pytest, REST API design
"""

# 1. jd_valid.txt
(FIXTURES_DIR / "jd_valid.txt").write_text(JD_TEXT, encoding="utf-8")

# 2. jd_valid.docx
doc = Document()
for line in JD_TEXT.splitlines():
    doc.add_paragraph(line)
doc.save(FIXTURES_DIR / "jd_valid.docx")

# 3. jd_valid.pdf
c = canvas.Canvas(str(FIXTURES_DIR / "jd_valid.pdf"), pagesize=letter)
y = 750
for line in JD_TEXT.splitlines():
    c.drawString(50, y, line)
    y -= 18
c.save()

# 4. jd_empty.txt (0 bytes)
(FIXTURES_DIR / "jd_empty.txt").write_bytes(b"")

# 5. jd_bad.exe
(FIXTURES_DIR / "jd_bad.exe").write_bytes(b"MZ_DUMMY_EXECUTABLE_CONTENT")

# 6. jd_large.txt (just over 5 MB)
(FIXTURES_DIR / "jd_large.txt").write_bytes(b"A" * (5 * 1024 * 1024 + 1024))

# 7. jd_fake_ext.pdf (corrupt PDF)
(FIXTURES_DIR / "jd_fake_ext.pdf").write_text("This is not a real PDF file.", encoding="utf-8")

print("Generated fixtures:")
for p in sorted(FIXTURES_DIR.iterdir()):
    print(f"  {p.name}: {p.stat().st_size} bytes")

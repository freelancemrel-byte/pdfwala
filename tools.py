"""PDF processing functions. Each takes file paths / options, returns output path."""
import io, os, re, secrets, zipfile
import pymupdf
from pypdf import PdfReader, PdfWriter
from PIL import Image
Image.MAX_IMAGE_PIXELS = 50_000_000  # image bomb guard
MAX_PAGES = 500

def parse_ranges(spec, total):
    pages = []
    for part in (spec or "").split(","):
        part = part.strip()
        if not part: continue
        if "-" in part:
            a, b = part.split("-", 1)
            a = int(a) if a.strip() else 1
            b = int(b) if b.strip() else total
            step = 1 if b >= a else -1
            pages += list(range(a, b + step, step))
        else:
            pages.append(int(part))
    out = [p - 1 for p in pages if 1 <= p <= total]
    if not out: raise ValueError("Valid page numbers dein, jaise 1-3,5")
    return out

def _check_pages(doc):
    if len(doc) > MAX_PAGES:
        raise ValueError(f"PDF mein {MAX_PAGES} se zyada pages hain — chhoti file try karein.")

def merge_pdfs(paths, out):
    doc = pymupdf.open()
    for p in paths:
        with pymupdf.open(p) as src: doc.insert_pdf(src)
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def split_pdf(path, out, mode="ranges", spec=""):
    doc = pymupdf.open(path)
    _check_pages(doc)
    if mode == "each":
        zpath = out.replace(".pdf", ".zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for i in range(len(doc)):
                single = pymupdf.open(); single.insert_pdf(doc, from_page=i, to_page=i)
                z.writestr(f"page-{i+1}.pdf", single.tobytes()); single.close()
        doc.close(); return zpath
    pages = parse_ranges(spec, len(doc))
    new = pymupdf.open()
    for i in pages: new.insert_pdf(doc, from_page=i, to_page=i)
    new.save(out, garbage=4, deflate=True); new.close(); doc.close(); return out

def compress_pdf(path, out, level="recommended"):
    doc = pymupdf.open(path)
    _check_pages(doc)
    quality = {"extreme": 45, "recommended": 72, "less": 90}.get(level, 72)
    max_dim = {"extreme": 1100, "recommended": 1600, "less": 2200}.get(level, 1600)
    for page in doc:
        for img in page.get_images(full=True):
            xref = img[0]
            try:
                pix = pymupdf.Pixmap(doc, xref)
                if pix.width <= max_dim and level == "less": continue
                if pix.n > 4: pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                pil = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                if pil.width > max_dim:
                    pil = pil.resize((max_dim, int(pil.height * max_dim / pil.width)), Image.LANCZOS)
                buf = io.BytesIO(); pil.save(buf, "JPEG", quality=quality, optimize=True)
                doc.replace_image(xref, stream=buf.getvalue())
            except Exception:
                continue
    doc.save(out, garbage=4, deflate=True, deflate_images=True, clean=True)
    doc.close(); return out

def rotate_pdf(path, out, angle=90, spec=""):
    doc = pymupdf.open(path)
    pages = parse_ranges(spec, len(doc)) if spec.strip() else range(len(doc))
    for i in pages:
        page = doc[i]; page.set_rotation((page.rotation + int(angle)) % 360)
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def delete_pages(path, out, spec):
    doc = pymupdf.open(path)
    for i in sorted(parse_ranges(spec, len(doc)), reverse=True): doc.delete_page(i)
    if len(doc) == 0: raise ValueError("Saare pages delete nahi kar sakte.")
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def organize_pdf(path, out, order):
    doc = pymupdf.open(path)
    pages = parse_ranges(order, len(doc))
    new = pymupdf.open()
    for i in pages: new.insert_pdf(doc, from_page=i, to_page=i)
    new.save(out, garbage=4, deflate=True); new.close(); doc.close(); return out

def pdf_to_images(path, out, fmt="jpg", dpi=150):
    doc = pymupdf.open(path)
    _check_pages(doc)
    zpath = out.replace(".pdf", ".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=min(max(int(dpi), 72), 300))
            if fmt == "jpg":
                pil = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                buf = io.BytesIO(); pil.save(buf, "JPEG", quality=90)
                z.writestr(f"page-{i+1}.jpg", buf.getvalue())
            else:
                z.writestr(f"page-{i+1}.png", pix.tobytes("png"))
    doc.close(); return zpath

def images_to_pdf(paths, out):
    doc = pymupdf.open()
    for p in paths:
        img = Image.open(p).convert("RGB")
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=92)
        page = doc.new_page(width=img.width * 72 / 150, height=img.height * 72 / 150)
        page.insert_image(page.rect, stream=buf.getvalue())
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def watermark_pdf(path, out, text="CONFIDENTIAL", opacity=0.25, size=48):
    doc = pymupdf.open(path)
    for page in doc:
        r = page.rect
        tw = pymupdf.TextWriter(page.rect, opacity=float(opacity))
        tw.append((r.width / 2 - len(text) * int(size) * 0.3, r.height / 2), text,
                  font=pymupdf.Font("hebo"), fontsize=int(size))
        tw.write_text(page, color=(0.85, 0.1, 0.1),
                      morph=(pymupdf.Point(r.width / 2, r.height / 2),
                             pymupdf.Matrix(45)))
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def page_numbers(path, out, position="bottom-center", start=1):
    doc = pymupdf.open(path)
    for i, page in enumerate(doc):
        r = page.rect
        y = r.height - 28 if position.startswith("bottom") else 28
        x = {"bottom-left": 36, "top-left": 36}.get(position,
            r.width - 60 if position.endswith("right") else r.width / 2 - 10)
        page.insert_text((x, y), str(int(start) + i), fontsize=11, color=(0.2, 0.2, 0.2))
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def protect_pdf(path, out, password):
    if not password: raise ValueError("Password dein.")
    doc = pymupdf.open(path)
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_AES_256,
             user_pw=password, owner_pw=secrets.token_hex(16))
    doc.close(); return out

def unlock_pdf(path, out, password):
    doc = pymupdf.open(path)
    if doc.needs_pass and not doc.authenticate(password):
        raise ValueError("Galat password hai.")
    doc.save(out, encryption=pymupdf.PDF_ENCRYPT_KEEP if False else 0)
    doc.close(); return out

def add_text_pdf(path, out, text, page_no=1, x=72, y=72, size=16, color="#e5322d"):
    doc = pymupdf.open(path)
    idx = min(max(int(page_no) - 1, 0), len(doc) - 1)
    c = tuple(int(color.lstrip("#")[i:i+2], 16) / 255 for i in (0, 2, 4))
    doc[idx].insert_text((float(x), float(y)), text, fontsize=int(size), color=c)
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def sign_pdf(path, out, name, page_no=1):
    doc = pymupdf.open(path)
    idx = min(max(int(page_no) - 1, 0), len(doc) - 1)
    page = doc[idx]; r = page.rect
    page.insert_text((r.width - 220, r.height - 90), name, fontsize=22,
                     fontname="tiit", color=(0.05, 0.1, 0.5))
    page.draw_line((r.width - 230, r.height - 80), (r.width - 40, r.height - 80),
                   color=(0.05, 0.1, 0.5), width=1)
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def crop_pdf(path, out, margin=36):
    doc = pymupdf.open(path); m = float(margin)
    for page in doc:
        r = page.rect
        page.set_cropbox(pymupdf.Rect(r.x0 + m, r.y0 + m, r.x1 - m, r.y1 - m))
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def redact_pdf(path, out, words):
    doc = pymupdf.open(path); count = 0
    for page in doc:
        for w in [x.strip() for x in words.split(",") if x.strip()]:
            for rect in page.search_for(w):
                page.add_redact_annot(rect, fill=(0, 0, 0)); count += 1
        page.apply_redactions()
    if count == 0: raise ValueError("Ye text PDF mein nahi mila.")
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def repair_pdf(path, out):
    doc = pymupdf.open(path)
    doc.save(out, garbage=4, deflate=True, clean=True); doc.close(); return out

def metadata_pdf(path, out, title="", author="", subject="", keywords=""):
    doc = pymupdf.open(path)
    md = doc.metadata
    for k, v in [("title", title), ("author", author), ("subject", subject), ("keywords", keywords)]:
        if v: md[k] = v
    doc.set_metadata(md)
    doc.save(out, garbage=4, deflate=True); doc.close(); return out

def pdf_to_text(path, out):
    doc = pymupdf.open(path)
    text = "\n\n".join(f"--- Page {i+1} ---\n{p.get_text()}" for i, p in enumerate(doc))
    doc.close()
    txt = out.replace(".pdf", ".txt")
    open(txt, "w", encoding="utf-8").write(text); return txt

def pdf_to_word(path, out):
    from docx import Document
    doc = pymupdf.open(path); word = Document()
    for i, page in enumerate(doc):
        for block in page.get_text("blocks"):
            t = block[4].strip()
            if t: word.add_paragraph(t)
        if i < len(doc) - 1: word.add_page_break()
    doc.close()
    docx_path = out.replace(".pdf", ".docx"); word.save(docx_path); return docx_path

def pdf_to_excel(path, out):
    from openpyxl import Workbook
    doc = pymupdf.open(path); wb = Workbook(); ws = wb.active; ws.title = "PDF Data"
    row = 1
    for page in doc:
        for line in page.get_text().splitlines():
            cells = re.split(r"\s{2,}|\t", line.strip())
            if any(cells):
                for c, val in enumerate(cells, 1): ws.cell(row=row, column=c, value=val)
                row += 1
    doc.close()
    xlsx = out.replace(".pdf", ".xlsx"); wb.save(xlsx); return xlsx

def word_to_pdf(path, out):
    from docx import Document
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    import html as htmlmod
    word = Document(path); styles = getSampleStyleSheet(); story = []
    for para in word.paragraphs:
        if para.text.strip():
            style = styles["Heading1"] if para.style.name.startswith("Heading") else styles["Normal"]
            story.append(Paragraph(htmlmod.escape(para.text), style)); story.append(Spacer(1, 4))
    for table in word.tables:
        for row in table.rows:
            story.append(Paragraph(" | ".join(htmlmod.escape(c.text) for c in row.cells), styles["Normal"]))
    SimpleDocTemplate(out, pagesize=A4, topMargin=15*mm, bottomMargin=15*mm).build(story)
    return out

def excel_to_pdf(path, out):
    from openpyxl import load_workbook
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
    from reportlab.lib import colors
    wb = load_workbook(path, data_only=True); ws = wb.active
    data = [[("" if c is None else str(c)) for c in row] for row in ws.iter_rows(values_only=True)]
    data = [r for r in data if any(r)] or [["(empty)"]]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e5322d")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTSIZE", (0,0), (-1,-1), 9)]))
    SimpleDocTemplate(out, pagesize=landscape(A4)).build([table]); return out

def html_to_pdf(html_text, out):
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    import html as htmlmod
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html_text, flags=re.S | re.I)
    text = re.sub(r"</(p|div|h1|h2|h3|li|tr)>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    styles = getSampleStyleSheet(); story = []
    for line in htmlmod.unescape(text).splitlines():
        if line.strip():
            story.append(Paragraph(htmlmod.escape(line.strip()), styles["Normal"])); story.append(Spacer(1, 4))
    if not story: raise ValueError("HTML mein text nahi mila.")
    SimpleDocTemplate(out, pagesize=A4).build(story); return out

def compare_pdfs(path1, path2, out):
    import difflib
    def text(p):
        doc = pymupdf.open(p); t = "\n".join(pg.get_text() for pg in doc); doc.close()
        return t.splitlines()
    diff = "\n".join(difflib.unified_diff(text(path1), text(path2),
                     fromfile="PDF 1", tofile="PDF 2", lineterm="")) or "Dono PDF ka text ek jaisa hai."
    txt = out.replace(".pdf", ".txt")
    open(txt, "w", encoding="utf-8").write(diff); return txt


def page_thumbnails(path, dpi=60, max_pages=60):
    """Return list of base64 JPEG thumbnails, one per page (for visual page picker)."""
    import base64
    doc = pymupdf.open(path); thumbs = []
    for i, page in enumerate(doc):
        if i >= max_pages: break
        pix = page.get_pixmap(dpi=dpi)
        pil = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        buf = io.BytesIO(); pil.save(buf, "JPEG", quality=70)
        thumbs.append(base64.b64encode(buf.getvalue()).decode())
    total = len(doc); doc.close()
    return thumbs, total

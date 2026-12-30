"""PDFWala - Free Online PDF Tools. Flask app with SEO tool pages + AdSense slots."""
import os, secrets, tempfile, threading, time
from collections import defaultdict, deque
from flask import Flask, render_template, request, send_file, abort, redirect, url_for, Response, jsonify
import tools as T

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB
SITE_URL = os.environ.get("SITE_URL", "https://pdfwala.example.com").rstrip("/")
ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT", "")  # ca-pub-XXXXXXXXXXXXXXXX
UPLOAD_DIR = tempfile.mkdtemp(prefix="pdfwala-")

# slug, name, icon, category, short desc, accept, multiple, fields[(name,label,type,options/default)]
TOOLS = [
 ("merge-pdf","Merge PDF","🔗","Organize","Combine multiple PDFs into one file in any order.",".pdf",True,[]),
 ("split-pdf","Split PDF","✂️","Organize","Extract page ranges or split every page into separate PDFs.",".pdf",False,
  [("mode","Mode","select",["ranges","each"]),("spec","Pages (e.g. 1-3,5)","text","")]),
 ("organize-pdf","Organize PDF","🗂️","Organize","Reorder PDF pages in any sequence you want.",".pdf",False,
  [("order","New page order (e.g. 3,1,2)","text","")]),
 ("delete-pdf-pages","Delete PDF Pages","🗑️","Organize","Remove unwanted pages from your PDF.",".pdf",False,
  [("spec","Pages to delete (e.g. 2,4-6)","text","")]),
 ("extract-pdf-pages","Extract PDF Pages","📑","Organize","Pick pages visually and save them as a new PDF.",".pdf",False,
  [("spec","Pages to extract (e.g. 1,3-5)","text","")]),
 ("rotate-pdf","Rotate PDF","🔄","Organize","Rotate all or selected pages 90, 180 or 270 degrees.",".pdf",False,
  [("angle","Angle","select",["90","180","270"]),("spec","Pages (blank = all)","text","")]),
 ("compress-pdf","Compress PDF","🗜️","Optimize","Reduce PDF file size while keeping good quality.",".pdf",False,
  [("level","Compression level","select",["recommended","extreme","less"])]),
 ("repair-pdf","Repair PDF","🛠️","Optimize","Fix a damaged or corrupt PDF file.",".pdf",False,[]),
 ("pdf-to-jpg","PDF to JPG","🖼️","Convert","Convert every PDF page into a JPG or PNG image.",".pdf",False,
  [("fmt","Image format","select",["jpg","png"]),("dpi","Quality (DPI)","select",["150","200","300"])]),
 ("jpg-to-pdf","JPG to PDF","📷","Convert","Convert JPG/PNG images into a single PDF.","image/*",True,[]),
 ("pdf-to-word","PDF to Word","📝","Convert","Convert PDF text into an editable Word (DOCX) document.",".pdf",False,[]),
 ("word-to-pdf","Word to PDF","📄","Convert","Convert a Word DOCX file into PDF.",".docx",False,[]),
 ("pdf-to-excel","PDF to Excel","📊","Convert","Extract PDF text and tables into an Excel sheet.",".pdf",False,[]),
 ("excel-to-pdf","Excel to PDF","📈","Convert","Convert an Excel XLSX sheet into PDF.",".xlsx",False,[]),
 ("pdf-to-text","PDF to Text","🔤","Convert","Extract all text from a PDF into a TXT file.",".pdf",False,[]),
 ("html-to-pdf","HTML to PDF","🌐","Convert","Paste HTML code and convert it into a PDF.","",False,
  [("html","Paste HTML here","textarea","<h1>Hello</h1><p>My document</p>")]),
 ("edit-pdf","Edit PDF","✏️","Edit","Add text anywhere on a PDF page.",".pdf",False,
  [("text","Text to add","text",""),("page_no","Page number","number","1"),
   ("x","X position","number","72"),("y","Y position","number","72"),("size","Font size","number","16")]),
 ("watermark-pdf","Watermark PDF","💧","Edit","Stamp a text watermark over every page.",".pdf",False,
  [("text","Watermark text","text","CONFIDENTIAL"),("opacity","Opacity (0.1-1)","text","0.25"),
   ("size","Font size","number","48")]),
 ("page-numbers","Page Numbers","🔢","Edit","Add page numbers to your PDF.",".pdf",False,
  [("position","Position","select",["bottom-center","bottom-right","bottom-left","top-center","top-right","top-left"]),
   ("start","Start from","number","1")]),
 ("sign-pdf","Sign PDF","🖊️","Edit","Add your signature name to a PDF page.",".pdf",False,
  [("name","Your name / signature","text",""),("page_no","Page number","number","1")]),
 ("crop-pdf","Crop PDF","📐","Edit","Crop margins from every page of a PDF.",".pdf",False,
  [("margin","Margin to crop (points)","number","36")]),
 ("redact-pdf","Redact PDF","⬛","Security","Permanently black out sensitive words in a PDF.",".pdf",False,
  [("words","Words to redact (comma separated)","text","")]),
 ("protect-pdf","Protect PDF","🔒","Security","Encrypt a PDF with a password.",".pdf",False,
  [("password","Set password","password","")]),
 ("unlock-pdf","Unlock PDF","🔓","Security","Remove password from a PDF you own.",".pdf",False,
  [("password","Current password","password","")]),
 ("pdf-metadata","Edit PDF Metadata","🏷️","Edit","Change PDF title, author, subject and keywords.",".pdf",False,
  [("title","Title","text",""),("author","Author","text",""),
   ("subject","Subject","text",""),("keywords","Keywords","text","")]),
 ("compare-pdf","Compare PDF","⚖️","Optimize","Compare text of two PDFs and see the differences.",".pdf",True,[]),
]
TOOL_MAP = {t[0]: t for t in TOOLS}
CATEGORIES = ["Organize", "Optimize", "Convert", "Edit", "Security"]

def save_uploads(files):
    paths = []
    for f in files:
        if not f or not f.filename: continue
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in (".pdf", ".jpg", ".jpeg", ".png", ".docx", ".xlsx"):
            raise ValueError(f"File type allowed nahi hai: {f.filename}")
        head = f.stream.read(8); f.stream.seek(0)
        magic = {".pdf": b"%PDF", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8",
                 ".png": b"\x89PNG", ".docx": b"PK", ".xlsx": b"PK"}
        if not head.startswith(magic[ext]):
            raise ValueError(f"{f.filename} asli {ext[1:].upper()} file nahi lagti.")
        if ext in (".docx", ".xlsx"):
            import zipfile
            try:
                with zipfile.ZipFile(f.stream) as z:
                    total = sum(i.file_size for i in z.infolist())
                    if len(z.infolist()) > 500 or total > 200 * 1024 * 1024:
                        raise ValueError("File bahut badi/complex hai.")
            except zipfile.BadZipFile:
                raise ValueError(f"{f.filename} corrupt hai.")
            f.stream.seek(0)
        path = os.path.join(UPLOAD_DIR, secrets.token_hex(8) + ext)
        f.save(path); paths.append(path)
    return paths

def cleanup_later(paths, delay=600):
    def run():
        time.sleep(delay)
        for p in paths:
            try: os.remove(p)
            except OSError: pass
    threading.Thread(target=run, daemon=True).start()

def process(slug, paths, form):
    out = os.path.join(UPLOAD_DIR, secrets.token_hex(8) + ".pdf")
    f = lambda k, d="": (form.get(k) or d)
    if slug == "merge-pdf":
        if len(paths) < 2: raise ValueError("Merge ke liye kam se kam 2 PDF chahiye.")
        return T.merge_pdfs(paths, out)
    if slug == "compare-pdf":
        if len(paths) < 2: raise ValueError("Compare ke liye 2 PDF chahiye.")
        return T.compare_pdfs(paths[0], paths[1], out)
    if slug == "jpg-to-pdf": return T.images_to_pdf(paths, out)
    if slug == "html-to-pdf": return T.html_to_pdf(f("html"), out)
    if not paths: raise ValueError("Pehle file select karein.")
    p = paths[0]
    return {
        "split-pdf": lambda: T.split_pdf(p, out, f("mode", "ranges"), f("spec")),
        "organize-pdf": lambda: T.organize_pdf(p, out, f("order")),
        "delete-pdf-pages": lambda: T.delete_pages(p, out, f("spec")),
        "extract-pdf-pages": lambda: T.split_pdf(p, out, "ranges", f("spec")),
        "rotate-pdf": lambda: T.rotate_pdf(p, out, f("angle", "90"), f("spec")),
        "compress-pdf": lambda: T.compress_pdf(p, out, f("level", "recommended")),
        "repair-pdf": lambda: T.repair_pdf(p, out),
        "pdf-to-jpg": lambda: T.pdf_to_images(p, out, f("fmt", "jpg"), f("dpi", "150")),
        "pdf-to-word": lambda: T.pdf_to_word(p, out),
        "word-to-pdf": lambda: T.word_to_pdf(p, out),
        "pdf-to-excel": lambda: T.pdf_to_excel(p, out),
        "excel-to-pdf": lambda: T.excel_to_pdf(p, out),
        "pdf-to-text": lambda: T.pdf_to_text(p, out),
        "edit-pdf": lambda: T.add_text_pdf(p, out, f("text"), f("page_no", "1"), f("x", "72"), f("y", "72"), f("size", "16")),
        "watermark-pdf": lambda: T.watermark_pdf(p, out, f("text", "CONFIDENTIAL"), f("opacity", "0.25"), f("size", "48")),
        "page-numbers": lambda: T.page_numbers(p, out, f("position", "bottom-center"), f("start", "1")),
        "sign-pdf": lambda: T.sign_pdf(p, out, f("name"), f("page_no", "1")),
        "crop-pdf": lambda: T.crop_pdf(p, out, f("margin", "36")),
        "redact-pdf": lambda: T.redact_pdf(p, out, f("words")),
        "protect-pdf": lambda: T.protect_pdf(p, out, f("password")),
        "unlock-pdf": lambda: T.unlock_pdf(p, out, f("password")),
        "pdf-metadata": lambda: T.metadata_pdf(p, out, f("title"), f("author"), f("subject"), f("keywords")),
    }[slug]()

@app.context_processor
def inject():
    return {"site_url": SITE_URL, "adsense": ADSENSE_CLIENT,
            "tools": TOOLS, "categories": CATEGORIES}

_hits = defaultdict(deque)
@app.before_request
def guard():
    # CSRF / cross-site abuse: POST sirf apni site se
    if request.method == "POST":
        origin = request.headers.get("Origin", "")
        if origin:
            from urllib.parse import urlparse
            if urlparse(origin).netloc != request.host:
                abort(403)
        # Rate limit: 30 processing requests / minute / IP
        now = time.time(); q = _hits[request.remote_addr or "?"]
        while q and q[0] < now - 60: q.popleft()
        if len(q) >= 30: abort(429)
        q.append(now)

@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://pagead2.googlesyndication.com; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; frame-src https://googleads.g.doubleclick.net; "
        "connect-src 'self' https://pagead2.googlesyndication.com; frame-ancestors 'self'; base-uri 'self'")
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/<slug>", methods=["GET", "POST"])
def tool_page(slug):
    tool = TOOL_MAP.get(slug)
    if not tool: abort(404)
    error = None
    if request.method == "POST":
        paths = []
        try:
            paths = save_uploads(request.files.getlist("files"))
            token = request.form.get("file_token", "")
            if not paths and token and all(ch.isalnum() for ch in token):
                stored = os.path.join(UPLOAD_DIR, token + ".pdf")
                if os.path.exists(stored): paths = [stored]
            result = process(slug, paths, request.form)
            cleanup_later(paths + [result])
            download_name = slug + os.path.splitext(result)[1]
            return send_file(result, as_attachment=True, download_name=download_name)
        except ValueError as e:
            error = str(e)
            cleanup_later(paths, 60)
        except Exception:
            app.logger.exception("tool failed: %s", slug)
            error = "Kuch galat ho gaya. File check karke dobara try karein."
            cleanup_later(paths, 60)
    return render_template("tool.html", tool=tool, error=error, preview=slug in PREVIEW_TOOLS)

PREVIEW_TOOLS = {"split-pdf", "delete-pdf-pages", "extract-pdf-pages", "organize-pdf", "rotate-pdf"}

@app.route("/api/preview", methods=["POST"])
def api_preview():
    """Upload once, get page thumbnails + token so user can pick pages visually."""
    try:
        paths = save_uploads(request.files.getlist("files"))
        if not paths: return jsonify(error="Pehle PDF select karein."), 400
        thumbs, total = T.page_thumbnails(paths[0])
        token = os.path.splitext(os.path.basename(paths[0]))[0]
        cleanup_later(paths, 1800)
        return jsonify(token=token, total=total, thumbs=thumbs)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except Exception:
        app.logger.exception("preview failed")
        return jsonify(error="Preview nahi ban paya. File check karein."), 400

@app.route("/about")
def about(): return render_template("page.html", title="About Us", body=ABOUT)
@app.route("/privacy-policy")
def privacy(): return render_template("page.html", title="Privacy Policy", body=PRIVACY)
@app.route("/terms")
def terms(): return render_template("page.html", title="Terms of Service", body=TERMS)
@app.route("/contact")
def contact(): return render_template("page.html", title="Contact Us", body=CONTACT)

@app.route("/sitemap.xml")
def sitemap():
    urls = ["/", "/about", "/privacy-policy", "/terms", "/contact"] + ["/" + t[0] for t in TOOLS]
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += "\n".join(f"<url><loc>{SITE_URL}{u}</loc><changefreq>weekly</changefreq></url>" for u in urls)
    return Response(xml + "\n</urlset>", mimetype="application/xml")

@app.route("/robots.txt")
def robots():
    return Response(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", mimetype="text/plain")

@app.route("/ads.txt")
def ads_txt():
    pub = ADSENSE_CLIENT.replace("ca-", "") if ADSENSE_CLIENT else "pub-XXXXXXXXXXXXXXXX"
    return Response(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n", mimetype="text/plain")

@app.errorhandler(413)
def too_big(_):
    return render_template("page.html", title="File bahut badi hai",
        body="<p>Maximum file size 50 MB hai. Chhoti file try karein ya pehle Compress PDF tool use karein.</p>"), 413

ABOUT = """<p>PDFWala ek free online PDF tools website hai. Merge, split, compress, convert,
edit, sign aur protect — PDF ke saare kaam bina software install kiye, seedha browser se.</p>
<p>Hamara maksad simple hai: students, office workers aur chhote business ke liye PDF kaam
asli mein free aur asaan banana.</p>"""
PRIVACY = """<p><b>Files:</b> Aapki upload ki gayi files sirf processing ke liye use hoti hain aur
server se automatic delete ho jati hain. Hum files ko store, share ya bechte nahi hain.</p>
<p><b>Cookies & Ads:</b> Ye website Google AdSense ads dikha sakti hai. Google aur uske partners
cookies ka use karke aapki visits ke basis par ads dikha sakte hain. Aap Google Ads Settings
mein jaakar personalized ads band kar sakte hain.</p>
<p><b>Analytics:</b> Hum anonymous usage statistics dekh sakte hain taaki tools behtar banayein.</p>
<p>Privacy se juda sawaal ho toh Contact page se likhein.</p>"""
TERMS = """<p>PDFWala tools free mein "as is" diye jate hain. Sirf wahi files upload karein jinpar
aapka haq hai. Password-protected PDF unlock karna sirf apni files ke liye hai.</p>
<p>Service ka galat istemal (spam, illegal content, server par hamla) mana hai. Hum bina notice
ke service badal ya band kar sakte hain.</p>"""
CONTACT = """<p>Sawaal, sujhaav ya business enquiry ke liye email karein:
<b>hello@example.com</b> (apna asli email yahan daalein).</p>
<p>Hum aam taur par 2-3 working days mein reply karte hain.</p>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

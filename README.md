# PDFWala – Free Online PDF Tools (Python / Flask)

iLovePDF-style PDF tools website, AdSense-ready with full SEO setup.

## Tools (26)
Organize: Merge (reorder list), Split, Organize, Delete Pages, Extract Pages, Rotate — split/delete/extract/organize/rotate mein visual page-thumbnail picker hai
Optimize: Compress, Repair, Compare
Convert: PDF→JPG/PNG, JPG→PDF, PDF→Word, Word→PDF, PDF→Excel, Excel→PDF, PDF→Text, HTML→PDF
Edit: Add Text, Watermark, Page Numbers, Sign, Crop, Metadata
Security: Protect (password), Unlock, Redact

## Run locally
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python app.py          # http://localhost:5000
```

## Deploy (any VPS / Render / Railway)
Docker:
```bash
docker build -t pdfwala .
docker run -d -p 8000:8000 -e SITE_URL=https://yourdomain.com -e ADSENSE_CLIENT=ca-pub-XXXX pdfwala
```
Or gunicorn: `gunicorn app:app --workers 2 --timeout 120` (Procfile included).
Put HTTPS (Caddy/Nginx + Let's Encrypt) in front — AdSense needs HTTPS.

## Environment variables
- `SITE_URL` – your real domain, e.g. https://pdfwala.in (used in canonical, sitemap, OG tags)
- `ADSENSE_CLIENT` – your AdSense publisher ID, e.g. ca-pub-1234567890123456
- `PORT` – port for `python app.py` (default 5000)

## AdSense se paise kamane ke steps
1. Domain kharido (jaise pdfwala.in) aur site HTTPS par live karo.
2. `SITE_URL` apne domain par set karo; Contact page par asli email daalo (app.py CONTACT).
3. Google Search Console mein site add karo, `sitemap.xml` submit karo.
4. Kuch hafte traffic aane do — har tool ka apna SEO page hai (/merge-pdf, /compress-pdf...),
   log Google par "merge pdf online" search karke aayenge.
5. adsense.google.com par apply karo. Approval ke liye Privacy Policy, About, Contact,
   Terms pages pehle se bane hain.
6. Approval ke baad `ADSENSE_CLIENT` env set karo — ads automatic dikhne lagenge,
   `ads.txt` bhi automatic sahi ban jayega.
7. AdSense dashboard mein ad units bana kar slot IDs templates mein daal sakte ho
   (abhi auto-format slot laga hai).

## SEO jo pehle se hai
- Har tool ka alag URL, title, meta description, canonical, Open Graph tags
- JSON-LD structured data (WebApplication + FAQ) har tool page par
- sitemap.xml + robots.txt automatic
- Fast pages: ek hi chhoti CSS file, koi heavy JS framework nahi
- Internal linking: har tool page par related tools

## Security / privacy
- Max upload 50 MB, file type + PDF magic-byte check
- Files temp folder mein process hokar automatic delete
- Security headers (nosniff, frame options, referrer policy)

## Notes / honest limits
- PDF→Word/Excel text-based conversion hai; complex layout wale PDF mein formatting
  100% same nahi aayegi (iLovePDF bhi premium mein better deta hai).
- OCR, PDF/A, AI summarizer/translate abhi nahi hain — baad mein add ho sakte hain.

## Screenshots

_Screenshots / demo video coming soon._

## Author

**Abhishek Kumar** — Web Developer (Next.js, React, TypeScript; ASP.NET Core & AWS developing)
[LinkedIn](https://www.linkedin.com/in/abhishek-kumar-web-developer/) · [GitHub](https://github.com/freelancemrel-byte)

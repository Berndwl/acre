# Haillo website

Static marketing site for Haillo (the public brand for ACRE's adapters and GenUI).

- `content.py`: all product copy, stats and FAQs (one entry per product)
- `assets/`: shared CSS (`site.css`, `demos.css`) and the interactive demos (`demos.js`)
- `build.py`: renders everything into `public/`

## Build and preview

```bash
python site/build.py
python -m http.server 8090 -d site/public
```

## Deploy

`public/` is plain static HTML with clean URLs (`/products/sight/`). Point any static host at it:
Cloudflare Pages, Netlify or Vercel with build command `python site/build.py` and output directory `site/public`,
or upload the folder as-is. `404.html`, `sitemap.xml` and `robots.txt` are generated too.

Before going live, replace the `hello@haillo.com` contact address in `content.py` if needed and check the
lab-result figures with the latest research reviews (`research/track1_v2/REVIEW_*.md`).

"""Project-owned vector icons for the curated application and tool catalog."""

ICONS = {
    "website": ("#2563eb", '<rect x="15" y="17" width="34" height="30" rx="4"/><path d="M15 25h34M21 21h1m4 0h1M26 32l-5 4 5 4m12-8 5 4-5 4m-4-10-4 12"/>'),
    "python-fixer": ("#d97706", '<rect x="22" y="23" width="20" height="25" rx="10"/><path d="M27 23v-4h10v4M16 29h6m20 0h6M16 39h6m20 0h6M21 50l5-5m17 5-5-5M32 26v19"/>'),
    "code-explainer": ("#7c3aed", '<path d="m24 23-10 9 10 9m16-18 10 9-10 9m-5-23-6 28"/>'),
    "article-review": ("#059669", '<path d="M37 14H19v36h26V25l-8-11v11h8M25 31h13m-13 7h9m-9 7h5"/><path d="m40 42 4 4 8-10"/>'),
    "sql": ("#0284c7", '<ellipse cx="32" cy="19" rx="16" ry="6"/><path d="M16 19v26c0 8 32 8 32 0V19M16 32c0 8 32 8 32 0"/>'),
    "code-converter": ("#9333ea", '<path d="M15 24h32l-7-7m9 23H17l7 7M15 24l7 7m27 9-7-7"/>'),
    "frontend-interview": ("#db2777", '<rect x="14" y="16" width="36" height="27" rx="5"/><path d="m23 43-2 7 12-7M23 25h18m-18 9h10"/>'),
    "maths": ("#4f46e5", '<rect x="17" y="13" width="30" height="38" rx="5"/><path d="M23 20h18v8H23zM24 36h3m10 0h3m-16 8h3m10 0h3"/>'),
    "json_process": ("#0891b2", '<path d="M25 15h-4v12l-5 5 5 5v12h4m14-34h4v12l5 5-5 5v12h-4M29 27h6m-6 10h6"/>'),
    "regex": ("#7c3aed", '<path d="M18 17v30m28-30v30M14 17h8m-8 30h8m20-30h8m-8 30h8M32 24v14m-6-10 12 6m-12 0 12-6"/><circle cx="32" cy="44" r="1"/>'),
    "arxiv": ("#b91c1c", '<path d="M31 19c-7-5-14-4-18-2v30c6-3 12-2 18 2m2-30c7-5 14-4 18-2v30c-6-3-12-2-18 2V19M20 25h4m-4 8h4m16-8h4m-4 8h4"/>'),
    "crossref": ("#ea580c", '<path d="M27 22h-4a10 10 0 0 0 0 20h5m8-20h5a10 10 0 0 1 0 20h-5M24 32h16"/>'),
    "hackernews": ("#ea580c", '<rect x="14" y="16" width="36" height="32" rx="4"/><path d="M22 24h20M22 32h9m-9 8h9M38 31h4v9h-4z"/>'),
}


def render_icon(key):
    color, content = ICONS[key]
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="{color}" fill-opacity=".09"/><g fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">{content}</g></svg>'

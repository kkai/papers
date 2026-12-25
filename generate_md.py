from pybtex.database.input import bibtex
import os.path
import pybtex
from pybtex.database.output.bibtex import Writer;

# from wand.image import Image

cite_file ='citations.bib'

parser = bibtex.Parser()
bib_data = parser.parse_file(cite_file)

bib_sorted = bib_data.entries.items()

f = open('./publications.md','w+')
w = Writer()

import html as H, json, re, unicodedata

# dates.json: publication dates from Crossref/DataCite (YYYY, YYYY-MM or YYYY-MM-DD), only used for the order
# links.json: {"episodes": {key: page}, "videos": {key: YouTube address}}; episodes is written by deep-hci/pipeline/package.py
dates = json.load(open('./dates.json'))
links = json.load(open('./links.json'))

LATEX = {'"': '\u0308', "'": '\u0301', '`': '\u0300', '^': '\u0302', '~': '\u0303', 'c': '\u0327', 'v': '\u030c'}
def clean(s):
    """BibTeX text to plain text."""
    s = re.sub(r"""\\(["'`^~]|[cv](?=[{ ]))\s*\{?\\?([A-Za-z])\}?""", lambda m: unicodedata.normalize('NFC', m[2] + LATEX[m[1]]), s)
    s = re.sub(r'\\([&%$#_])', r'\1', s).replace('\\textregistered', '®').replace('\\ss', 'ß').replace('\\o', 'ø')
    return re.sub(r'\s+', ' ', s.replace('{', '').replace('}', '').replace('---', '–').replace('--', '–')).strip()
def name(p):
    n = clean(' '.join(p.first_names + p.middle_names + p.prelast_names + p.last_names + p.lineage_names))
    return 'Kai Kunze' if n in ('K Kunze', 'K. Kunze', 'Kai S Kunze', 'Kai S. Kunze', 'Kai Steven Kunze') else n
def md(s): return re.sub(r'([\\*_\[\]<>`])', r'\\\1', s)

papers = []
for i, (key, e) in enumerate(bib_sorted):
    if e.type in ('inproceedings', 'phdthesis', 'book', 'misc', 'article'):
        x = e.fields
        papers.append(dict(key=key, title=clean(x['title']), authors=[name(p) for p in e.persons['Author']], year=int(x['year']),
            venue=clean(next(x[f] for f in ('booktitle', 'journal', 'school', 'note', 'publisher') if f in x)), date=dates.get(key, x['year']),
            pages=clean(x.get('pages', '')), doi=x.get('doi', ''), pdf=os.path.isfile('./pdf/' + key + '.pdf'),
            audio=os.path.isfile('../kaikunze.de-audio/mp3s/' + key + '.mp3'), episode=links['episodes'].get(key), video=links['videos'].get(key), type=e.type))
    data = pybtex.database.BibliographyData()
    data.add_entry(key, e)
    w.write_file(data, './bib/' + key + '.bib')
# newest first; inside a year, papers without a month come last
papers.sort(key=lambda p: (p['year'], p['date'] if len(p['date']) > 4 else ''), reverse=True)
years = sorted({p['year'] for p in papers}, reverse=True)
SITE = 'https://kaikunze.de'

f.write(f"""---
title: "Publications"
description: "All {len(papers)} publications by Kai Kunze on wearable computing, eyewear, augmented humans and human-computer interaction, with DOI, PDF, BibTeX and audio summaries."
date: 2020-04-16T12:07:18+09:00
---

{len(papers)} papers, newest first, with DOI, PDF and BibTeX. The whole list is also available as [BibTeX](/papers/citations.bib) and [JSON](/papers/publications.json).

**I use AI to make the audio summaries of my papers.** The newer ones are read by an AI copy of my voice, from scripts written with AI and checked against the paper. They are also a podcast, [Read Me a Paper](/podcast/). The older ones were made with Google NotebookLM. A summary can contain mistakes, so please rely on the paper itself.

Go to year: {' '.join(f'[{y}](#{y})' for y in years)}

""")
year = None
for p in papers:
    k = p['key']
    if p['year'] != year:
        year = p['year']; f.write(f'## {year} {{#{year}}}\n\n')
    title = md(p['title'])
    f.write(f'<a id="{k}"></a>**' + (f'[{title}](/papers/pdf/{k}.pdf)' if p['pdf'] else title) + '**\\\n')
    f.write(md(', '.join(p['authors'])) + '\\\n')
    f.write(md(p['venue']) + (f", pp. {p['pages']}" if '–' in p['pages'] else '') + f'. {year}.\\\n')
    l = []
    if p['doi']: l.append(f"[doi.org/{md(p['doi'])}](https://doi.org/{p['doi']})")
    if p['pdf']: l.append(f'[PDF](/papers/pdf/{k}.pdf)')
    l.append(f'[BibTeX](/papers/bib/{k}.bib)')
    if p['episode']: l.append(f"[Podcast episode and transcript]({p['episode']})")
    elif p['audio']: l.append(f'[Audio summary (MP3)](/audio/mp3s/{k}.mp3)')
    if p['video']: l.append(f"[Video]({p['video']})")
    f.write(' | '.join(l) + '\n\n')

def schema(p):
    k = p['key']; u = f'{SITE}/publications/#{k}'
    s = {'@type': {'phdthesis': 'Thesis', 'book': 'Book'}.get(p['type'], 'ScholarlyArticle'), '@id': u, 'name': p['title'],
         'author': [{'@type': 'Person', 'name': a, **({'@id': SITE + '/#person'} if a == 'Kai Kunze' else {})} for a in p['authors']],
         'datePublished': p['date'], 'isPartOf': p['venue']}
    s['isPartOf'] = {'@type': 'CreativeWork', 'name': p['venue']}
    if p['doi']: s['sameAs'] = 'https://doi.org/' + p['doi']
    if p['pdf']: s['encoding'] = {'@type': 'MediaObject', 'encodingFormat': 'application/pdf', 'contentUrl': f'{SITE}/papers/pdf/{k}.pdf'}
    return s
ld = {'@context': 'https://schema.org', '@type': 'CollectionPage', '@id': SITE + '/publications/', 'name': 'Publications by Kai Kunze',
      'about': {'@id': SITE + '/#person'}, 'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(papers),
      'itemListElement': [{'@type': 'ListItem', 'position': i, 'item': schema(p)} for i, p in enumerate(papers, 1)]}}
f.write('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + '</script>\n')
f.close()

out = []
for p in papers:
    k = p['key']
    q = dict(id=k, title=p['title'], authors=p['authors'], venue=p['venue'], year=p['year'], published=p['date'], pages=p['pages'] or None, doi=p['doi'] or None,
             url=f'https://doi.org/{p["doi"]}' if p['doi'] else None, pdf=f'{SITE}/papers/pdf/{k}.pdf' if p['pdf'] else None, bibtex=f'{SITE}/papers/bib/{k}.bib',
             audio_summary=f'{SITE}/audio/mp3s/{k}.mp3' if p['audio'] else None, episode=SITE + p['episode'] if p['episode'] else None, video=p['video'])
    out.append({a: b for a, b in q.items() if b})
json.dump(dict(title='Publications by Kai Kunze', page=SITE + '/publications/', count=len(out), papers=out), open('./publications.json', 'w'), ensure_ascii=False, indent=1)
print(len(papers), 'papers,', sum(bool(p['doi']) for p in papers), 'with DOI,', sum(p['pdf'] for p in papers), 'with PDF')
import markdown
m = markdown.Markdown(extensions=['attr_list'])
m.convertFile('./publications.md','./publications.html')

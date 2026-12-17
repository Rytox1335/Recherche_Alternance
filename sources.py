import re,html,time
def plain(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>',' ',s)).split())
def part(s,regex):
    match=re.search(regex,s,re.S)
    return plain(match[1]) if match else ''
def hellowork(fetch,job):
    page=fetch('https://www.hellowork.com/fr-fr/alternance/mot-cle_cybersecurite.html')
    blocks=re.split(r'href="(/fr-fr/emplois/\d+\.html)"',page)
    if len(blocks)==1:raise ValueError('HelloWork')
    for path,b in zip(blocks[1::2],blocks[2::2]):
        spans=re.findall(r'<span[^>]*>(.*?)</span>',b.split('</a>')[0],re.S)
        city=part(b,r'data-cy="localisationCard"[^>]*>(.*?)</div>')
        if len(spans)<2 or part(b,r'data-cy="contractCard"[^>]*>(.*?)</div>')!='Alternance':continue
        info=part(b,r'aria-label="([^"]*)"')
        tags=re.findall(r'télétravail (?:partiel|complet|occasionnel)|\b\d+ (?:ans?|mois)\b',info,re.I)
        yield dict(job(plain(spans[0]),plain(spans[1]),city,'https://www.hellowork.com'+path,note=' · '.join(['Alternance']+tags),source='HelloWork'),proof='Alternance')
def jobijoba(fetch,job):
    page=fetch('https://www.jobijoba.com/fr/alternance/Cybersecurite')
    blocks=re.split(r'data-id="ad_([a-f0-9]{32})"',page)
    if len(blocks)==1:raise ValueError('Jobijoba')
    for ref,b in zip(blocks[1::2],blocks[2::2]):
        key=part(b,r'data-atc="[^"]*?/(\d+)/')
        title=part(b,r'<h3 class="offer-header-title">(.*?)</h3>')
        def tag(name):return part(b,'class="icon-'+name+r'"[^>]*></span>\s*</span>\s*<span[^>]*>(.*?)</span>')
        if not key or not title or tag('register')!='Alternance':continue
        tags=['Alternance',part(b,r'publication_date">(.*?)</span>'),part(b,r'<span>\s*([^<>]*[Tt]élétravail[^<>]*)</span>')]
        yield dict(job(title,tag('apartment') or 'Employeur non précisé',tag('map-marker'),f'https://www.jobijoba.com/fr/annonce/{key}/{ref}',note=' · '.join(filter(None,tags)),source='Jobijoba'),proof='Alternance')
def enrich(j,fetch):
    s=plain(re.sub(r'<(style|script)\b.*?</\1>',' ',fetch(j['url']),flags=re.S|re.I))
    levels=set(re.findall(r'\bbac\s*\+\s*([1-8])\b',s,re.I))
    for lo,hi in re.findall(r'\bbac\s*\+\s*([1-8])\s*(?:à|au)\s*(?:bac\s*)?\+\s*([1-8])',s,re.I):
        levels.update(map(str,range(int(lo),int(hi)+1)))
    start=part(s.lower(),r"(?:début (?:du contrat|de l.alternance)|démarrage|à partir de|à compter de|rentrée|prise de poste)\s*[:\-]?\s*(?:le |du |en )?(?:\d{1,2}(?:er)? )?((?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre) 20\d\d)")
    ok=False
    if j['source']=='Jobijoba':
        header,_,mission=s.partition('Mission du poste')
        ok=bool(mission.strip() and ' Alternance ' in header.split('Rechercher ')[-1] and not re.search(r'\bAlternance (?:Stage|CDI|CDD|Intérim)\b',header) and not re.search(r'formation initiale|basculer en alternance|pas d.alternance',mission[:1400],re.I))
    elif j['source']=='HelloWork':
        mission=s.partition('Les missions du poste')[2][:1400]
        ok=bool(re.search(r'\ben alternance\b|\bcontrat (?:d.apprentissage|de professionnalisation)|\bun[e]? alternant',mission,re.I))
    return dict(levels=sorted(levels),start=start,checked=True,mission_alt=ok)

def contract_for(j):
    title=j['title'].casefold()
    if re.search(r"\b(?:stages?|stagiaires?|cdi|cdd|int[ée]rim|freelance|job étudiant|vie international|formation initiale)\b|\b(?:hors|sans|pas d[’']|fin d[’'])\s*alternance|\b(?:formateur|tuteur|responsable des alternants)\b",title):
        return ''
    if re.match(r"^(?:(?:alternance|apprentissage)\s*[-:–]?\s*)?(?:bac\s*\+?\s*\d|bachelor|mast[eè]re?|bts|mba|formation|licence|cursus|programme)\b",title):
        return ''
    explicit=re.search(r"\b(?:alternance|alternant(?:e)?s?|apprenti(?:e)?s?|apprentissage|contrat de professionnalisation)\b",title)
    src=j['source']
    if src=='PASS' and j.get('proof')=='PASS-apprentissage':return 'Apprentissage'
    if src=='France Travail' and j.get('proof')=='E2' and explicit:return 'Apprentissage'
    if src=='HelloWork' and j.get('proof')=='Alternance' and (explicit or j.get('mission_alt')):return 'Alternance'
    if src=='Jobijoba' and j.get('proof')=='Alternance' and explicit and j.get('mission_alt'):return 'Alternance'
    if src=='SmartRecruiters' and explicit and re.search(r'\b(?:alternance|alternant(?:e)?|apprenti(?:e)?|contrat (?:d.apprentissage|de professionnalisation))\b',title):
        return 'Alternance'
    if src=='Ajout manuel' and j.get('proof') in ('Apprentissage','Professionnalisation'):return j['proof']
    return ''

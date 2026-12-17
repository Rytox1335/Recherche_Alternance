import base64, datetime, html, json, os, re, secrets, smtplib, ssl, threading, time, unicodedata, webbrowser
from pathlib import Path
from sources import hellowork,jobijoba,enrich,contract_for
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import urlopen,Request
from urllib.parse import urljoin,urlparse,urlencode
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'prive'
BASE='https://www.pass.fonction-publique.gouv.fr'
HOST='127.0.0.1:8765'
TOKEN=secrets.token_urlsafe()
lock=threading.RLock()
secret=''
automatic=False
busy=False
notice='Démarrage de la veille'
next_scan=0
rescan=False
def now():return datetime.datetime.now().isoformat(timespec='minutes')
def clean(s):return ' '.join(s.split())
def norm(s):return re.sub('[^a-z0-9]+','',unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode())
def email(s):return bool(re.fullmatch(r"[a-zA-Z0-9._%+'-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",s))
def check(v,msg):
    if not v:raise ValueError(msg)
def job(title,org,city,url,mail='',ref='',note='',source='Ajout manuel'):
    return dict(id=secrets.token_hex(8),title=clean(title),org=clean(org),city=clean(city),url=url,mail=mail,ref=ref,note=note,source=source,status='new',date='',added=now())
seed=job("Apprenti(e) – Sécurité des systèmes d’information","Direction du renseignement militaire","Creil · Oise · Hauts-de-France",BASE+'/offre/apprentie-securite-des-systemes-dinformation-1','siem-g-appr.recrutement.fct@intradef.gouv.fr','A-2026-240578','Septembre 2027 · 12 à 36 mois · Bac+5 et plus. Licence informatique requise. Enquête de sécurité. Offre repérée le 16/12/2026, disponibilité à vérifier.','PASS')
profile=dict(terms='cyber, sécurité des systèmes d’information, sécurité informatique, SOC, DevSecOps, SSI, sécurité réseau, GRC',zone='',name='',sender='',bio='',server='smtp.gmail.com',port='465',limit='3',cv='')
db=dict(p=profile,jobs=[seed],last='')
def save():
    DATA.mkdir(exist_ok=True)
    f=DATA/'etat.tmp'
    f.write_text(json.dumps(db,ensure_ascii=False),encoding='utf8')
    f.replace(DATA/'etat.json')
def load():
    global db
    if (DATA/'etat.json').exists():db=json.loads((DATA/'etat.json').read_text(encoding='utf8'))
    for j in db['jobs']:
        if j['status']=='sending':j['status']='check'
    save()
def matches(j,p):
    title=j['title'].lower()
    def hit(k):
        return bool(re.search(r'(?<!\w)'+re.escape(k.lower())+r'(?!\w)',title)) if len(k)<=3 else norm(k) in norm(title)
    return any(hit(k.strip()) for k in p['terms'].split(',') if norm(k)) and (not p['zone'] or any(norm(k) in norm(j['city']) for k in p['zone'].split(',') if norm(k)))
def eligible(j):
    return bool(j.get('contract') and j['contract']==contract_for(j) and (j['source']=='Ajout manuel' or time.time()-j.get('validated',0)<86400))
def add(j):
    for old in db['jobs']:
        if eligible(old) and {old['source'],j['source']} <= {'France Travail','HelloWork','Jobijoba'} and j['city'] and j['org']!='Employeur non précisé':
            city=lambda x:norm(re.sub(r'^\d+ - | - \d+$','',x['city']))
            if norm(j['title'])==norm(old['title']) and city(j)==city(old) and norm(j['org'])==norm(old['org']):
                if j['source']!=old['source']:
                    old.setdefault('links',{})[j['source']]=j['url']
                return old
        if (j['url'] and old['url']==j['url']) or (j['ref'] and old['ref']==j['ref']) or (j['mail'] and old['mail'].lower()==j['mail'].lower() and norm(old['title'])==norm(j['title'])):
            return old
    db['jobs'].insert(0,j)
    return j
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'AlternanceLocale/1.0'}),timeout=10) as r:
        return r.read(5000000).decode('utf8','replace')
class Page(HTMLParser):
    def __init__(self,s):
        super().__init__()
        self.links={};self.link=None;self.parts=[];self.inputs=[];self.feed(s)
    def handle_starttag(self,t,a):
        d=dict(a)
        if t=='a' and d.get('href'):
            self.link=urljoin(BASE,d['href']);self.links.setdefault(self.link,'')
        if t=='input':self.inputs.append(d)
        if t in ['br','div','li','p','h1','h2','h3','section']:self.parts.append('\n')
    def handle_endtag(self,t):
        if t=='a':self.link=None
        if t in ['div','li','p','h1','h2','h3','section']:self.parts.append('\n')
    def handle_data(self,s):
        if self.link:self.links[self.link]+=s+' '
        self.parts.append(s)
def detail(url):
    raw=fetch(url)
    page=Page(raw)
    lines=[clean(s) for s in ''.join(page.parts).splitlines() if clean(s)]
    def field(key,n=1):
        for i,s in enumerate(lines):
            if norm(s)==norm(key):return ' · '.join(lines[i+1:i+1+n])
        return ''
    if norm(field('Type de contrat'))!='apprentissage':return
    title=clean(html.unescape(re.sub('<[^>]+>','',re.search(r'<h1\b[^>]*>(.*?)</h1>',raw,re.I|re.S)[1])))
    contact=field('Contact',1)
    mail=contact if email(contact) else ''
    return job(title,field('Entité') or field('Administration de rattachement'),field('Localisation du poste',3),url,mail,field("Numéro d'offre"),' · '.join(filter(None,[field('Début du contrat'),field('Niveau de diplôme préparé')])),'PASS')
def public(p):
    route=BASE+'/recherche-offre'
    first=Page(fetch(route))
    opts=[d for d in first.inputs if d.get('type') in ('checkbox','radio') and d.get('name') and 'apprent' in str(d).lower()]
    args={opts[0]['name']:opts[0].get('value','1')} if opts else {}
    seen=set()
    for i in range(5):
        page=first if not i and not args else Page(fetch(route+'?'+urlencode(dict(args,page=i))))
        links={u:v for u,v in page.links.items() if u.startswith(BASE+'/offre/') and u not in seen}
        if not links:
            if not i:raise ValueError('Liste PASS indisponible')
            break
        seen.update(links)
        for u,v in links.items():
            if matches({'title':v+' '+u,'city':''},dict(p,zone='')):
                time.sleep(.35)
                j=detail(u)
                if j:yield dict(j,proof='PASS-apprentissage')
        time.sleep(.4)
def smart(org):
    info=json.loads(fetch('https://api.smartrecruiters.com/v1/companies/'+org+'/postings?country=fr&limit=100&q=alternance'))
    for x in info['content']:
        if re.search('alternan|apprenti',x['name'],re.I):
            loc=x.get('location') or {}
            yield job(x['name'],x.get('company',{}).get('name') or org,' · '.join(filter(None,[loc.get('city'),loc.get('region')])),f"https://jobs.smartrecruiters.com/{org}/{x['id']}",source='SmartRecruiters')
def france(p):
    root='https://candidat.francetravail.fr'
    terms=[k.strip() for k in p['terms'].split(',') if norm(k)]
    queries=list(dict.fromkeys('cybersecurite' if norm(t)=='cyber' else t for t in terms))[:4]
    for query in queries:
        url=root+'/offres/recherche?'+urlencode(dict(motsCles=query,natureOffre='E2',offresPartenaires='true',rayon=10,tri=0))
        page=fetch(url)
        if 'result-list' not in page and 'aucun' not in page.lower() and '0 offre' not in page.lower():
            raise ValueError('Recherche France Travail indisponible')
        if 'Supprimer le filtre Contrats Contrat apprentissage' not in page:continue
        for ref,block in re.findall(r'<li data-id-offre="([A-Za-z0-9]+)"(.*?)</li>',page,re.S):
            def part(pattern):
                m=re.search(pattern,block,re.S)
                return clean(html.unescape(re.sub('<[^>]+>','',m[1]))) if m else ''
            title=part(r'class="media-heading-title">(.*?)</span>')
            org=part(r'class="subtext">(.*?)<span').rstrip(' -')
            city=part(r'class="subtext">.*?<span>(.*?)</span>')
            if title and not re.search('formation initiale|programme de formation',part(r'class="description">(.*?)</p>'),re.I):
                yield dict(job(title,org or 'Employeur non précisé',city,root+'/offres/recherche/detail/'+ref,ref=ref,note='Apprentissage · '+part(r'class="date">(.*?)</p>'),source='France Travail'),proof='E2')
        time.sleep(.6)
def letter(j):
    p=db['p']
    subject='Candidature en alternance – '+j['title']+(' – '+j['ref'] if j['ref'] else '')
    body=f"""Madame, Monsieur,

Je vous adresse ma candidature pour le poste « {j['title']} » au sein de votre organisation ({j['org']}).

{p['bio'] or '[Votre formation, votre rythme et un projet en cybersécurité]'}

Vous trouverez mon CV en pièce jointe. Je serais heureux de pouvoir échanger avec vous sur les missions proposées et les besoins de votre équipe.

Cordialement,
{p['name'] or '[Votre nom]'}
{p['sender']}"""
    return subject,body
def ready():
    p=db['p']
    check(all(p[k] for k in ('sender','name','bio','cv','server')) and secret,'Complète ton profil, le CV et la connexion SMTP.')
def send(j):
    global automatic
    with lock:
        ready();p=db['p'].copy();password=secret
        check(eligible(j) and j['status']=='new' and email(j['mail']),'Envoi indisponible.')
        check(sum(x['date'][:10]==now()[:10] and x['status'] in ['sent','sending','check'] for x in db['jobs'])<int(p['limit']),'Plafond quotidien atteint.')
        msg=EmailMessage()
        msg['From']=p['sender'];msg['To']=j['mail'];msg['Subject'],body=letter(j)
        msg.set_content(body)
        msg.add_attachment(base64.b64decode(p['cv']),maintype='application',subtype='pdf',filename='CV.pdf')
        j.update(status='sending',date=now());save()
    submitted=False
    try:
        ctx=ssl.create_default_context()
        if p['port']=='465':client=smtplib.SMTP_SSL(p['server'],465,timeout=18,context=ctx)
        else:
            client=smtplib.SMTP(p['server'],587,timeout=18);client.starttls(context=ctx)
        try:
            client.login(p['sender'],password)
            submitted=True
            client.send_message(msg)
        finally:client.close()
    except Exception:
        with lock:
            automatic=False
            j.update(status='check' if submitted else 'new',date=now() if submitted else '');save()
        raise ValueError('Envoi incertain. Vérifie ta boîte avant toute relance.' if submitted else 'Connexion SMTP impossible. Vérifie le serveur et le mot de passe d’application.')
    with lock:j.update(status='sent');save()
def scan():
    global busy,notice,automatic,next_scan,rescan
    p=db['p'].copy();errors=[];count=0;verified={}
    try:
        for name,source in [('HelloWork',hellowork(fetch,job)),('Jobijoba',jobijoba(fetch,job)),('France Travail',france(p)),('PASS',public(p)),('Sopra Steria',smart('SopraSteria1')),('Devoteam',smart('Devoteam')),('Eviden',smart('Eviden')),('ALTEN',smart('ALTEN'))]:
            try:
                for j in source:
                    if not matches(j,p):continue
                    if j['url'] in verified:continue
                    if j['source'] in ('HelloWork','Jobijoba'):
                        try:
                            time.sleep(.6)
                            j.update(enrich(j,fetch))
                        except Exception:continue
                    j['contract']=contract_for(j)
                    if not j['contract']:continue
                    j['validated']=time.time()
                    verified[j['url']]=j
                    with lock:
                        old=add(j)
                        if old is j:count+=1
                        elif old['url']==j['url'] and old['source']==j['source']:
                            old.update({k:v for k,v in j.items() if k not in ('status','id','date','added','mail')})
                            if old['source']=='France Travail':old.update(levels=[],start='')
                        if not eligible(old):continue
                        save()
                        go=automatic and db['p']==p and old['status']=='new' and old['source']=='PASS' and j['source']=='PASS' and j['mail'].lower().endswith('.gouv.fr') and old['mail']==j['mail'] and old['url']==j['url'] and old['title'].lower()==j['title'].lower() and old['org']==j['org']
                    if go:
                        try:send(old)
                        except ValueError as e:errors.append(str(e));automatic=False
            except Exception:errors.append(name+' indisponible')
    finally:
        with lock:
            for item in db['jobs']:
                if item['source']=='Ajout manuel':continue
                if item['url'] not in verified and matches(item,p) and not errors:item.pop('contract',None)
                if 'links' in item:item['links']={k:v for k,v in item['links'].items() if v in verified}
            db['last']=now();busy=False
            notice=f'{count} nouvelle(s) offre(s)'+(' · '+' · '.join(errors) if errors else '')
            next_scan=time.time()+(900 if len(errors)>=8 else 21600)
            save()
            if rescan:
                rescan=False
                start()
def start():
    global busy
    with lock:
        if not busy:
            busy=True
            threading.Thread(target=scan,daemon=True).start()
def schedule():
    while True:
        with lock:
            if not busy and time.time()>=next_scan:start()
        time.sleep(10)
def action(d):
    global secret,automatic,rescan
    a=d['action']
    with lock:
        p=db['p']
        if a=='state':
            return dict(p=dict(p,cv=bool(p['cv'])),jobs=[dict(j,match=matches(j,p),letter=letter(j)) for j in db['jobs'] if eligible(j)],connected=bool(secret),auto=automatic,busy=busy,notice=notice,last=db['last'],upcoming=time.strftime('%d/%m à %H:%M',time.localtime(next_scan)) if next_scan else '')
        if a=='profile':
            q={k:d.get(k,'').strip() for k in profile if k!='cv'}
            check(norm(q['terms']) and q['port'] in ('465','587') and 1<=int(q['limit'])<=20,'Vérifie les mots-clés, le port et la limite.')
            check(not q['sender'] or email(q['sender']),'Adresse e-mail invalide.')
            check(re.fullmatch('[a-zA-Z0-9.-]+',q['server']),'Serveur invalide.')
            q['cv']=d.get('cv') or p['cv']
            if q['cv']:check(base64.b64decode(q['cv'],validate=True).startswith(b'%PDF-'),'PDF invalide.')
            secret=d.get('password') or (secret if all(p[k]==q[k] for k in ('sender','server','port')) else '')
            db['p']=q;automatic=False;save()
            if any(q[k]!=p[k] for k in ('zone','terms')):
                if busy:rescan=True
                else:start()
        elif a=='auto':
            if d['on']:ready()
            automatic=d['on']
            if automatic:start()
        elif a=='scan':start()
        elif a=='logout':secret='';automatic=False
        elif a=='add':
            j=job(*[d[k].strip() for k in ('title','org','city','url','mail')])
            j['proof']=d.get('contract','')
            j['contract']=contract_for(j)
            check(j['contract'],'Indique un contrat d’alternance et un intitulé de poste compatible.')
            check(j['title'] and j['org'] and (j['mail'] or j['url']),'Renseigne le poste, l’employeur et un lien ou e-mail.')
            check(not j['url'] or (j['url'].startswith('https://') and urlparse(j['url']).hostname),'Lien HTTPS requis.')
            check(not j['mail'] or email(j['mail']),'E-mail invalide.')
            check(add(j) is j,'Cette offre existe déjà.');save()
        elif a in ('send','status'):
            j=next(x for x in db['jobs'] if x['id']==d['id'])
            if a=='status':
                check(j['status'] not in ['sent','sending'] and d['status'] in ['new','hidden','manual'],'Modification impossible.')
                j.update(status=d['status'],date=now() if d['status']=='manual' else '');save()
            else:check(d.get('preview')==list(letter(j)),'Actualise le message avant envoi.')
    if a=='send':send(j)
    return {}
class Handler(BaseHTTPRequestHandler):
    def reply(self,b,typ,code=200):
        self.send_response(code);self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Cache-Control','no-store');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'")
        self.end_headers();self.wfile.write(b.encode())
    def do_GET(self):
        if self.headers.get('Host')!=HOST or self.path!='/':return self.send_error(404)
        self.reply((ROOT/'index.html').read_text(encoding='utf8').replace('__TOKEN__',TOKEN),'text/html')
    def do_POST(self):
        if self.headers.get('Host')!=HOST or self.headers.get('X-Local')!=TOKEN or self.headers.get('Origin')!='http://'+HOST:return self.send_error(403)
        try:
            n=int(self.headers['Content-Length']);check(0<n<8000000,'CV trop lourd (5 Mo maximum).')
            result=action(json.loads(self.rfile.read(n)))
        except ValueError as e:return self.reply(json.dumps(dict(error=str(e))),'application/json',400)
        except Exception:return self.reply('{"error":"Opération impossible. Vérifie les données."}','application/json',400)
        self.reply(json.dumps(result),'application/json')
if __name__=='__main__':
    try:server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    except OSError:
        webbrowser.open('http://'+HOST);raise SystemExit
    load();threading.Thread(target=schedule,daemon=True).start()
    if '--silent' not in __import__('sys').argv:webbrowser.open('http://'+HOST)
    server.serve_forever()

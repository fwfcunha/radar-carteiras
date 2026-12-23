import re,json,sys;sys.path.insert(0,'scripts')
from atualizar import get,texto,I10
h=get(I10+'tesouro-direto/').decode('utf-8','replace')
L=sorted(set(re.findall(r'href="([^"]*(?:renda-fixa|cdb|lci|lca|debenture|termos|cra)[^"]*)"',h)));print(L[:60])
for k in ('cdb','lci','lca','cra','debenture'):
    u=next((x for x in L if re.search(r'/'+k+r's?/?$',x)),None);print('=====',k,u)
    if not u:continue
    try:
        s=get(u if u.startswith('http') else I10+u.lstrip('/')).decode('utf-8','replace');t=texto(s)
        i=t.find('% do CDI');i=i if i>0 else t.find('% CDI');print(len(s),t[max(0,i-900):i+1500])
        m=s.find('<tbody');print('TB',texto(s[m:m+9000])[:1200])
    except Exception as e:print(repr(e))
for u in L:
    if 'termos' in u:
        t=texto(get(u));print('TERMOS',u,len(t))
        for m in re.finditer(r'(?i)rob[ôo]|automatiz|extra[çc]|scrap|crawl|reprodu|republic|comercial',t):print('  ..',t[max(0,m.start()-150):m.end()+200].replace('|',' '))
        break
C={v['ticker']:v['cik_str'] for v in json.loads(get('https://www.sec.gov/files/company_tickers.json')).values()}
for t in ('FIS','SYF','KEY'):
    j=json.loads(get(f'https://data.sec.gov/api/xbrl/companyconcept/CIK{C[t]:010d}/us-gaap/NetIncomeLoss.json'))
    print(t,[(x['start'],x['end'],x['val'],x.get('form')) for x in j['units']['USD'] if x.get('form')=='10-K' and x['end']>'2021'][-9:])

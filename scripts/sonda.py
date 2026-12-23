import urllib.request,urllib.error,concurrent.futures as c
U=['https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D22122026.ZIP','https://bvmf.bmfbovespa.com.br/robots.txt',
'https://arquivos.b3.com.br/api/download/requestname?fileName=InstrumentsConsolidated&date=2026-12-22&recaptchaToken=',
'https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv',
'https://www.tesourotransparente.gov.br/robots.txt',
'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv',
'https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json','https://api.bcb.gov.br/dados/serie/bcdata.sgs.4389/dados/ultimos/1?formato=json',
'https://www.meelion.com/robots.txt','https://www.meelion.com/renda-fixa/melhores-investimentos/lca/','https://www.meelion.com/renda-fixa/melhores-investimentos/lci/',
'https://api.nasdaq.com/robots.txt','https://www.nasdaq.com/robots.txt','https://stooq.com/robots.txt','https://investidor10.com.br/robots.txt','https://data.sec.gov/api/xbrl/companyconcept/CIK0001136893/us-gaap/Assets.json']
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'radar-carteiras/1.0'}),timeout=60) as r:
            b=r.read();return u,r.status,len(b),r.headers.get('Last-Modified'),b
    except urllib.error.HTTPError as e:return u,e.code,0,None,e.read()[:300]
    except Exception as e:return u,'ERRO',0,None,repr(e).encode()
with c.ThreadPoolExecutor(8) as x:
    for u,s,n,m,b in x.map(g,U):
        print('=====',s,n,m,u)
        if 'robots' in u or n<3000: print(b[:1800].decode('utf-8','replace'))
        elif b[:2]==b'PK': print('zip')
        else: print(b[:500].decode('latin1')); 
        if 'PrecoTaxa' in u: print('\n'.join(l for l in b.decode('latin1').splitlines() if '/12/2026;' in l and l.split(';')[2][:2] in('21','22'))[:3500])

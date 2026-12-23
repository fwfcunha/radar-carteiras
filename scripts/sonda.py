import urllib.request,urllib.error,concurrent.futures as c,re,html
U=['https://investidor10.com.br/tesouro-direto/','https://investidor10.com.br/stocks/FIS/','https://investidor10.com.br/stocks/rankings/maiores-dividend-yield/',
'https://investidor10.com.br/acoes/rankings/acoes-mais-baratas-benjamin-graham/','https://investidor10.com.br/acoes/rankings/maiores-dividend-yield/','https://investidor10.com.br/acoes/CXSE3/',
'https://www.meelion.com/renda-fixa/melhores-investimentos/lca/','https://stockanalysis.com/robots.txt','https://stockanalysis.com/stocks/FIS/statistics/','https://finviz.com/robots.txt']
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'radar-carteiras/1.0'}),timeout=20) as r: return u,r.status,r.read().decode('utf-8','replace')
    except urllib.error.HTTPError as e:return u,e.code,''
    except Exception as e:return u,repr(e),''
def tx(b):
    b=re.sub(r'(?s)<(script|style|svg).*?</\1>','',b);b=re.sub(r'(?s)<!--.*?-->','',b)
    return re.sub(r'\s*\n\s*','|',html.unescape(re.sub(r'<[^>]+>','\n',b)))
with c.ThreadPoolExecutor(3) as x:
    for u,s,b in x.map(g,U):
        print('=====',s,len(b),u)
        if 'robots' in u: print(b[:1500]);continue
        t=tx(b);i=t.find('Prefixado') if 'tesouro' in u else t.find('LIGT3') if 'graham' in u else t.find('Dividend Yield') if 'rankings' in u else t.find('% CDI') if 'meelion' in u else t.find('P/L')
        print('TXT',t[max(0,i-400):i+3200])
        m=re.search(r'(?s)<table.*?</tr>.*?</tr>.*?</tr>',b)
        if m: print('TAB',re.sub(r'\s+',' ',m.group(0))[:3500])

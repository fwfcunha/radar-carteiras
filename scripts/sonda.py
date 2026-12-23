import urllib.request,concurrent.futures as c,re,html,io,zipfile,json
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'radar-carteiras/1.0'}),timeout=25) as r: return r.read()
    except Exception as e:print('FALHA',u,e);return b''
def tx(b):
    b=re.sub(r'(?s)<(script|style|svg).*?</\1>','',b);b=re.sub(r'(?s)<!--.*?-->','',b)
    return re.sub(r'\s*\n\s*','|',html.unescape(re.sub(r'<[^>]+>','\n',b)))
S='https://stockanalysis.com/'
U=[S+'stocks/FIS/statistics/',S+'stocks/SMCI/statistics/',S+'stocks/FIS/financials/',S+'list/sp-500-stocks/','https://investidor10.com.br/tesouro-direto/','https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D22122026.ZIP',S+'stocks/BRK.B/statistics/']
with c.ThreadPoolExecutor(4) as x: R=dict(zip(U,x.map(get,U)))
for u in U:
    b=R[u];print('=====',len(b),u)
    if u.endswith('ZIP'):
        z=zipfile.ZipFile(io.BytesIO(b));L=z.read(z.namelist()[0]).decode('latin1').splitlines()
        for l in L:
            if l[12:24].strip() in('PETR4','VALE3','BOVA11','PETR3','BMEB4','CXSE3','PAGS34'):print(l)
        o=[l for l in L if l[24:27] in('070','080') and l[12:16] in('PETR','VALE','BOVA')]
        print(len(L),len(o));print('\n'.join(o[:12]+o[len(o)//2:len(o)//2+12]+o[-8:]))
        velho=json.load(open('opcoes.json'))['ativos'];est={r[0]:(t,r[2],r[3],v) for t,a in velho.items() for v,rs in a['venc'].items() for r in rs}
        import collections;C=collections.Counter();n=0
        for l in o:
            k=l[12:24].strip()
            if k in est:C[(est[k][0],est[k][1],l[27:39],l[39:49],est[k][2]==int(l[188:201])/100,est[k][3]==l[202:210][:4]+'-'+l[206:208]+'-'+l[208:210])]+=1
            else:n+=1
        print(C.most_common(30),'novos',n);continue
    t=b.decode('utf-8','replace')
    if 'tesouro' in u:
        m=t.find('treasure-list-table');T=t[m:];T=T[T.find('<tbody'):];T=T[:T.find('</tbody')]
        print(tx(T)[:4500]);i=tx(t).find('tualizad');print(tx(t)[i-200:i+200]);continue
    a=tx(t);i=a.find('At close');print(a[max(0,i-150):i+(3800 if 'list' not in u else 2500)])
    if 'list' in u:print(re.sub(r'\s+',' ',t[t.find('<tbody'):][:2500]))

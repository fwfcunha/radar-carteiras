import sys,json,datetime as dt,time;sys.path.insert(0,'scripts')
from atualizar import get
C=dict(FIS=1136893,SMCI=1375365,SYF=1601712,EIX=827052,HIG=874766,UHS=352915,MKC=63754,ACGL=947484,EG=1095073,CMCSA=1166691,FSLR=1274494,GL=320335,RF=1281761,MTB=36270,KEY=91576,USB=36104,CINF=20286,PFG=1126328,C=831001,VICI=1705696,TFC=92230,HBAN=49196,CTSH=1058290,WFC=72971,CFG=759944,BAC=70858,PHM=822416,CB=896159,STT=93751,TXT=217346,UPS=1090727,MO=764180,O=726728,MAA=912595,CCI=1051470,UDR=74208,OKE=1039684,ES=72741,PAYX=723531,INVH=1687229,BX=1393818,PGR=80661)
for t,c in C.items():
    A={};nome=''
    for tag in ('NetIncomeLoss','ProfitLoss','NetIncomeLossAvailableToCommonStockholdersBasic'):
        try:j=json.loads(get(f'https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/us-gaap/{tag}.json'))
        except Exception as e:continue
        nome=j['entityName']
        for x in sorted(j['units'].get('USD',[]),key=lambda x:x['filed']):
            if x['form'].startswith('10-K') and 'start' in x and 350<(dt.date.fromisoformat(x['end'])-dt.date.fromisoformat(x['start'])).days<380 and x['end']>'2021-01':A.setdefault(x['end'],{})[tag[:12]]=x['val']//10**6
        time.sleep(.15)
    u=sorted(A)[-5:];print('SEC',t,nome,'|',[(a[:7],next(iter(A[a].values()))) for a in u],'<<< PREJUIZO' if any(next(iter(A[a].values()))<=0 for a in u) else '')

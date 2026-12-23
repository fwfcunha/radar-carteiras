"""Atualiza data.json e opcoes.json a partir da nuvem do GitHub, sem depender de nenhum computador.

Uso: python3 scripts/atualizar.py [--forcar] [--varredura]
  --forcar     roda mesmo que o pregão mais recente já esteja gravado
  --varredura  também procura ações novas no S&P 500 inteiro (cerca de 500 páginas)

Cada bloco é independente: se a fonte falhar, o bloco anterior fica como estava, com a data antiga.
"""
import concurrent.futures as cf
import csv, datetime as dt, gzip, html, io, json, re, sys, time, traceback, urllib.request, zipfile

BRT = dt.timezone(dt.timedelta(hours=-3))
I10 = 'https://investidor10.com.br/'
SA = 'https://stockanalysis.com/'
MEELION = 'https://www.meelion.com/renda-fixa/melhores-investimentos/'
B3 = 'https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_%s.ZIP'
APELIDO = {'CPLE6': 'CPLE3', 'TAEE4': 'TAEE11', 'SANB4': 'SANB11', 'BBDC4': 'BBDC3'}
SETOR = {'Technology': 'Tecnologia', 'Financials': 'Financeiro', 'Healthcare': 'Saúde', 'Industrials': 'Industrial',
         'Consumer Discretionary': 'Consumo cíclico', 'Consumer Staples': 'Consumo', 'Energy': 'Energia',
         'Utilities': 'Utilities', 'Real Estate': 'Imobiliário', 'Materials': 'Materiais',
         'Communication Services': 'Comunicação'}
EMISSOR = [('BRASILIA', 'Banco de Brasília'), ('BRASÍLIA', 'Banco de Brasília'), ('SICREDI', 'Sicredi'),
           ('DM FINANCEIRA', 'DM Financeira'), ('ARBI', 'Banco Arbi'), ('DIGIMAIS', 'Digimais'),
           ('ORIGINAL', 'PicPay (Original)'), ('PICPAY', 'PicPay'), ('MERCADO', 'Mercado Livre'),
           ('MINERVA', 'Minerva'), ('DAYCOVAL', 'Banco Daycoval'), ('BTG', 'BTG Pactual'), ('ALLU', 'Allu Invest'),
           ('EQUIPAV', 'Equipav Saneamento'), ('AGUAS DO RIO 4', 'Águas do Rio 4 SPE'),
           ('AGUAS DO RIO 1', 'Águas do Rio 1 SPE')]
falhas = []


def get(url, tentativas=3):
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'radar-carteiras/1.0', 'Accept-Encoding': 'gzip'})
            with urllib.request.urlopen(req, timeout=40) as r:
                b = r.read()
                return gzip.decompress(b) if r.headers.get('Content-Encoding') == 'gzip' else b
        except Exception as e:
            if getattr(e, 'code', 0) in (403, 404, 429) or i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def texto(b):
    """Página como lista de textos separados por |."""
    s = b if isinstance(b, str) else b.decode('utf-8', 'replace')
    s = re.sub(r'(?s)<(script|style|svg).*?</\1>|<!--.*?-->', '', s)
    s = html.unescape(re.sub(r'<[^>]+>', '\n', s))
    return re.sub(r'\s*\n\s*', '|', s)


def br(s):
    """'1.234,56%' -> 1234.56; '-' -> None"""
    m = re.search(r'-?[\d.]+(?:,\d+)?', s or '')
    return float(m.group(0).replace('.', '').replace(',', '.')) if m and re.search(r'\d', m.group(0)) else None


def us(s):
    m = re.search(r'-?[\d,]*\.?\d+', s or '')
    return float(m.group(0).replace(',', '')) if m else None


def bloco(nome):
    def deco(f):
        def g(*a, **k):
            try:
                r = f(*a, **k)
                print('ok   ', nome)
                return r
            except Exception as e:
                falhas.append(nome)
                print('FALHA', nome, repr(e))
                traceback.print_exc()
        return g
    return deco


# ---------- B3 ----------
def cotahist(nome):
    z = zipfile.ZipFile(io.BytesIO(get(B3 % nome)))
    with z.open(z.namelist()[0]) as f:
        for l in io.TextIOWrapper(f, encoding='latin1'):
            if l[:2] == '01':
                yield l


def pregoes(n=2):
    """Os n pregões mais recentes publicados: [(data, linhas)], do mais novo para o mais antigo."""
    out, d = [], dt.datetime.now(BRT).date()
    for _ in range(12):
        if d.weekday() < 5:
            try:
                out.append((d, list(cotahist(d.strftime('D%d%m%Y')))))
            except Exception as e:
                print('sem arquivo da B3 em', d, e)
            if len(out) == n:
                break
        d -= dt.timedelta(days=1)
    if len(out) < n:
        raise RuntimeError('B3 não publicou pregões suficientes')
    return out


def avista(linhas):
    """Fechamento à vista, lote padrão: {ticker: preço}"""
    return {l[12:24].strip(): int(l[108:121]) / 100 for l in linhas if l[24:27] == '010' and l[10:12] in ('02', '12', '14', '34', '08')}


@bloco('opções (B3)')
def opcoes(op, dia, linhas, fech):
    hoje = dia.isoformat()
    novos = {}
    for l in linhas:
        if l[24:27] not in ('070', '080'):
            continue
        for t in op['ativos']:
            isin_ok = {'PETR4': 'PETRACNPR', 'VALE3': 'VALEACNOR', 'BOVA11': 'BOVACTF'}.get(t)
            if l[12:16] == t[:4] and isin_ok and isin_ok in l[230:242]:
                v = l[202:210]
                novos.setdefault(t, []).append((f'{v[:4]}-{v[4:6]}-{v[6:]}', [
                    l[12:24].strip(), 'C' if l[24:27] == '070' else 'P', 'E' if l[31:32] == 'E' else 'A',
                    int(l[188:201]) / 100, int(l[108:121]) / 100, int(l[147:152]), round(int(l[170:188]) / 100), hoje]))
    for t, a in op['ativos'].items():
        if len(novos.get(t, [])) < 50 or t not in fech:
            raise RuntimeError(f'poucas opções de {t}: {len(novos.get(t, []))}')
    for t, a in op['ativos'].items():
        cod = {r[0]: (v, r) for v, rs in a['venc'].items() for r in rs}
        cod.update({r[0]: (v, r) for v, r in novos[t]})
        venc = {}
        for v, r in cod.values():
            if v > hoje:
                venc.setdefault(v, []).append(r)
        a['spot'] = fech[t]
        a['venc'] = {v: sorted(venc[v], key=lambda r: (r[3], r[1])) for v in sorted(venc)}
    op['atualizado'] = hoje
    op['fonte'] = 'B3, arquivo oficial de cotações históricas'


# ---------- Investidor10 ----------
def ranking(nome):
    """Tabela de ranking: [{coluna: texto}] usando os data-name do cabeçalho."""
    s = get(f'{I10}acoes/rankings/{nome}/').decode('utf-8', 'replace')
    t = s[s.index('id="rankigns"'):]
    cols = re.findall(r'<th[^>]*data-name="([^"]+)"', t[:t.index('</thead>')])
    corpo = t[t.index('<tbody'):t.index('</tbody>')]
    out = []
    for tr in re.findall(r'(?s)<tr.*?</tr>', corpo):
        td = [[x for x in texto(c).split('|') if x.strip()] for c in re.findall(r'(?s)<td[^>]*>(.*?)</td>', tr)]
        if len(td) != len(cols):
            continue
        r = {c: (v[0] if v else '') for c, v in zip(cols, td)}
        nomes = [x.strip() for x in td[0] if not re.fullmatch(r'#?\d+', x.strip())]
        if len(nomes) >= 2 and re.fullmatch(r'[A-Z0-9]{4,7}', nomes[0]):
            r['t'], r['n'] = nomes[0], nomes[1]
            out.append(r)
    if len(out) < 40:
        raise RuntimeError(f'{nome}: só {len(out)} linhas; colunas {cols}')
    return out


def coluna(r, *padroes):
    for p in padroes:
        for k in r:
            if re.fullmatch(p, k):
                return br(r[k])
    raise KeyError(f'{padroes} em {list(r)}')


@bloco('lucro 5 anos Brasil')
def lucro_br(d):
    d['lucro5_br'] = [{'t': r['t'], 'g5': coluna(r, 'growth_net_profit_last_5_years')}
                      for r in ranking('acoes-nunca-tiveram-prejuizo')]


@bloco('ações do Brasil')
def acoes_br(d, dia, fech):
    l5 = {x['t']: x['g5'] for x in d['lucro5_br']}
    velho = {x['t']: x['p'] for k in ('acoes_br', 'div_br') for x in d[k]}

    def linha(r, ordem):
        t = r['t']
        u = APELIDO.get(t, t)
        x = {'t': t, 'n': r['n'], 'p': fech.get(t) or (br(r['current_price']) if 'current_price' in r else None) or velho.get(t),
             'pl': coluna(r, 'p_l'), 'pvp': coluna(r, 'p_vp'), 'dy': coluna(r, 'dividend_yield_last_12_months', 'dividend_yield') or 0,
             'roe': coluna(r, 'roe'), 'ok5': True if u in l5 else None, 'g5': l5.get(u)}
        return {k: x[k] for k in ordem}
    a = [linha(r, ['t', 'n', 'p', 'pl', 'pvp', 'dy', 'roe', 'ok5', 'g5']) for r in ranking('acoes-mais-baratas-benjamin-graham')]
    v = [linha(r, ['t', 'n', 'p', 'dy', 'pl', 'pvp', 'roe', 'ok5', 'g5']) for r in ranking('maiores-dividend-yield')[:40]]
    d['acoes_br'], d['div_br'] = [x for x in a if x['p']], [x for x in v if x['p']]
    mes = 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()[dia.month - 1]
    d['acoes_br_data'] = f'{mes}/{dia.year} (fechamento da B3 de {dia:%d/%m})'
    d['div_br_data'] = d['acoes_br_data'] + ', DY dos últimos 12 meses'


def dy_br(t):
    m = re.search(r'\|DY\|\s*(-|[\d.,]+%)', texto(get(f'{I10}acoes/{t}/')))
    if not m:
        raise RuntimeError('sem card DY em ' + t)
    return br(m.group(1)) or 0


@bloco('Tesouro Direto')
def tesouro(d, dia):
    s = get(I10 + 'tesouro-direto/').decode('utf-8', 'replace')
    t = s[s.index('treasure-list-table'):]
    out = []
    for tr in re.findall(r'(?s)<tr.*?</tr>', t[t.index('<tbody'):t.index('</tbody>')]):
        c = [x for x in texto(tr).split('|') if x.strip()]
        n = c[0].strip()
        if not re.match(r'Tesouro (Selic|Prefixado|IPCA\+) \d{4}$', n):
            continue
        js = 'Juros Semestrais' in c[1]
        taxa, venc = c[2 if js else 1], next(x for x in c if re.fullmatch(r'\d\d/\d\d/\d{4}', x))
        idx = 'Selic' if 'Selic' in n else 'Pré' if 'Prefixado' in n else 'IPCA+'
        nome = re.sub(r' (\d{4})$', r' c/ Juros Semestrais \1', n) if js else n
        out.append({'n': nome, 'idx': idx, 'taxa': br(taxa), 'venc': '-'.join(reversed(venc.split('/')))})
    if len(out) < 8 or any(x['taxa'] is None for x in out) or not {'Selic', 'Pré', 'IPCA+'} <= {x['idx'] for x in out}:
        raise RuntimeError(f'Tesouro incompleto: {out}')
    ordem = {'Selic': 0, 'Pré': 1, 'IPCA+': 2}
    d['tesouro'] = sorted(out, key=lambda x: (ordem[x['idx']], x['venc']))
    d['tesouro_data'] = f'{dia:%d/%m/%Y} (Investidor10)'


# ---------- juros ----------
@bloco('Treasuries')
def treasury(d):
    ano = dt.datetime.now(BRT).year
    for a in (ano, ano - 1):
        u = f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{a}/all?type=daily_treasury_yield_curve&field_tdr_date_value={a}&page&_format=csv'
        ls = list(csv.DictReader(io.StringIO(get(u).decode())))
        if ls:
            break
    r = ls[0]
    nomes = {'1 mês': '1 Mo', '1 ano': '1 Yr', '2 anos': '2 Yr', '3 anos': '3 Yr', '5 anos': '5 Yr', '7 anos': '7 Yr',
             '10 anos': '10 Yr', '20 anos': '20 Yr', '30 anos': '30 Yr'}
    d['treasury'] = [{'m': m, 'y': float(r[c])} for m, c in nomes.items()]
    d['macro']['fed_10y'] = float(r['10 Yr'])
    m, dd, a = r['Date'].split('/')
    d['treasury_data'] = f'{dd}/{m}/{a} (Tesouro dos EUA)'


@bloco('Selic e CDI')
def macro(d):
    def sgs(n):
        for i in range(4):  # a API do Banco Central às vezes responde uma página de erro com código 200
            try:
                return json.loads(get(f'https://api.bcb.gov.br/dados/serie/bcdata.sgs.{n}/dados/ultimos/1?formato=json'))[0]
            except ValueError:
                time.sleep(5 * (i + 1))
        raise RuntimeError('Banco Central sem resposta válida')
    selic, cdi = float(sgs(432)['valor']), float(sgs(4389)['valor'])
    if selic != d['macro']['selic']:
        d['macro']['nota'] = f'A Selic está em {selic:.2f}% ao ano, segundo o Banco Central.'.replace('.', ',', 1)
    d['macro']['selic'], d['macro']['cdi'] = selic, cdi


# ---------- renda fixa ----------
def ofertas(tipo, pag):
    t = texto(get(f'{MEELION}{pag}/'))
    out = {}
    for p in re.split(r'\|#\d+\|', t)[1:]:
        c = p.split('|')
        campo = lambda n: c[c.index(n) + 1].strip()
        try:
            tit, liq, venc = c[0].strip(), br(campo('Rentabilidade líquida')), campo('Vencimento')
            m = re.search(r'(IPCA ?\+ ?[\d,.]+%|CDI ?\+ ?[\d,.]+%|[\d,.]+% ?(?:do )?CDI|[\d,.]+%)$', tit)
            taxa = re.sub(r',00(?=% CDI)|(?<=,\d)0(?=% CDI)', '', re.sub(r' ?\+ ?', ' + ', m.group(1)))
            if re.fullmatch(r'[\d,.]+%', taxa):
                taxa += ' pré'
            bruto = tit.upper() + ' ' + campo('Oferecido por').upper()
            em = next((b for a, b in EMISSOR if a in bruto), campo('Oferecido por').title())
            dist = campo('Distribuidor')
            dist = {'Genial Investimentos': 'Genial', 'BANCO GENIAL': 'Genial', 'Banco BTG Pactual': 'BTG', 'necton': 'Necton',
                    'EQI Investimentos': 'EQI', 'XP Investimentos': 'XP', 'Rico Investimentos': 'Rico', 'Ágora Investimentos': 'Ágora'}.get(dist, dist)
            iso = '-'.join(reversed(venc.split('/')))
        except (ValueError, AttributeError, IndexError):
            continue
        if liq is None or iso <= dt.datetime.now(BRT).date().isoformat():
            continue
        k = (em, taxa, iso, liq)
        if k in out:
            if dist not in out[k]['dist'].split(' / '):
                out[k]['dist'] += ' / ' + dist
        else:
            out[k] = {'tipo': tipo, 'em': em, 'dist': dist, 'taxa': taxa, 'liq': liq, 'venc': iso, 'fgc': tipo in ('CDB', 'LCI', 'LCA')}
    return sorted(out.values(), key=lambda x: -x['liq'])[:6]


def renda_fixa(d):
    novo, velhos = [], []
    for tipo, pag in (('CDB', 'cdb'), ('LCA', 'lca'), ('LCI', 'lci'), ('Debênture', 'debenture'), ('CRA', 'cra')):
        time.sleep(2)
        try:
            o = ofertas(tipo, pag)
        except Exception as e:
            print(tipo, repr(e))
            o = []
        if not o:
            falhas.append(tipo)
            velhos.append(tipo)
            o = [x for x in d['rf'] if x['tipo'] == tipo]
        novo += o
    if len(velhos) == 5:
        return
    d['rf'] = novo
    d['rf_data'] = f'{dt.datetime.now(BRT):%d/%m/%Y}' + (f' ({", ".join(velhos)} de dia anterior)' if velhos else '')


# ---------- EUA ----------
def stats(t):
    x = texto(get(f'{SA}stocks/{t.lower()}/statistics/'))
    m = re.search(r'\|([\d,.]+)\|([+-]?[\d,.]+) \(([+-]?[\d,.]+)%\)\|(?:At close:\|)?([A-Z][a-z]{2} \d+, \d{4}), 4:00 PM', x)
    v = lambda n: (lambda r: None if not r or r.group(1).startswith('n/a') else us(r.group(1)))(re.search(r'\|' + re.escape(n) + r'\|([^|]+)', x))
    if not m:
        raise RuntimeError(f'sem fechamento de {t}: ' + x[x.find('|Compare|'):][:160])
    p = us(m.group(1))
    return {'p': p, 'ant': round(p - us(m.group(2)), 2), 'dia': dt.datetime.strptime(m.group(4), '%b %d, %Y').date(),
            'pl': v('PE Ratio'), 'pvp': v('PB Ratio'), 'roe': v('Return on Equity (ROE)'), 'de': v('Debt / Equity'),
            'dy': v('Dividend Yield') or 0, 'var12': v('52-Week Price Change')}


def lucro_us(t):
    """Lucro líquido dos exercícios completos mais recentes: houve prejuízo? e crescimento anual do lucro por ação."""
    x = texto(get(f'{SA}stocks/{t.lower()}/financials/')).split('|')
    n = len([c for c in x[x.index('Fiscal Year') + 1:x.index('Period Ending')] if c.startswith('FY ')])

    def linha(nome, sub):
        i = x.index(sub, x.index('Period Ending')) + 1
        ls = x[i:i + n + 1]
        return [None if c in ('-', 'n/a') else us(c) for c in ls][1:]
    ni, eps = linha('Net Income', 'Net Income Growth'), linha('Earnings Per Share', 'EPS Growth')
    if n < 4 or None in ni or None in eps:
        raise RuntimeError(f'exercícios incompletos de {t}: {ni} {eps}')
    prej = min(ni) <= 0
    g = None if eps[0] <= 0 or eps[-1] <= 0 else round(((eps[0] / eps[-1]) ** (1 / (n - 1)) - 1) * 100, 2)
    return {'ok5': not prej, 'g5': g}


def paralelo(f, ts, nome, minimo=0.8):
    out = {}

    def um(t):
        time.sleep(0.3)
        try:
            return t, f(t)
        except Exception as e:
            return t, e
    with cf.ThreadPoolExecutor(4) as ex:
        for t, r in ex.map(um, ts):
            if isinstance(r, Exception):
                print('  ', nome, t, repr(r))
            else:
                out[t] = r
    if len(out) < minimo * len(ts):
        raise RuntimeError(f'{nome}: só {len(out)} de {len(ts)}')
    return out


@bloco('ações dos EUA')
def acoes_us(d, varrer):
    casas = [i[0] for k in ('us_div', 'us_geral') for i in d['casas'][k]['itens']]
    velho = {x['t']: x for k in ('acoes_us', 'div_us') for x in d[k]}
    ts = list(dict.fromkeys(list(velho) + casas))
    S = paralelo(stats, ts, 'cotação')
    dia = max(s['dia'] for s in S.values())
    S = {t: s for t, s in S.items() if s['dia'] == dia}
    if len(S) < 0.8 * len(ts):
        raise RuntimeError('cotações de dias diferentes')
    nomes = {}
    if varrer:
        s = get(SA + 'list/sp-500-stocks/').decode('utf-8', 'replace')
        nomes = {t: html.unescape(n) for t, n in re.findall(r'(?s)<a href="/stocks/[^"]+/">([A-Z.]+)</a>.*?<td class="slw[^"]*">([^<]+)</td>', s)}
        if len(nomes) < 480:
            raise RuntimeError(f'lista do S&P 500 com {len(nomes)}')
        resto = paralelo(stats, [t for t in nomes if t not in S], 'varredura', 0.9)
        S.update({t: x for t, x in resto.items() if x['dia'] == dia})
    valor = lambda s: s['pl'] and 0 < s['pl'] < 15 and s['pvp'] and 0 < s['pvp'] < 2
    renda = lambda s: s['pl'] and s['pl'] > 0 and s['dy'] > 3
    cand = [t for t, s in S.items() if (t in velho or t in nomes) and (valor(s) or renda(s))]
    L = paralelo(lucro_us, cand, 'balanço') if varrer else {t: {'ok5': velho[t]['ok5'], 'g5': velho[t]['g5']} for t in cand}
    novos = [t for t in cand if t not in velho and t in L and L[t]['ok5'] and (L[t]['g5'] or 0) > 0]

    def setor(t):
        m = re.search(r'\|Sector\|([^|]+)', texto(get(f'{SA}stocks/{t.lower()}/company/')))
        return SETOR.get(m.group(1).strip(), m.group(1).strip()) if m else ''
    setores = paralelo(setor, novos, 'setor') if novos else {}

    def linha(t, ytd):
        s, v, l = S[t], velho.get(t), L[t]
        f = d['faixa12m'].get(t)
        x = {'t': t, 'n': v['n'] if v else nomes[t], 's': v['s'] if v else setores.get(t, ''), 'pl': s['pl'], 'pvp': s['pvp'], 'dy': s['dy'],
             'roe': s['roe'], 'g5': l['g5'], 'de': s['de'], 'p': s['p'], 'dd52': round((s['p'] / max(f[1], s['p']) - 1) * 100, 2) if f else None}
        if ytd:
            y = v.get('ytd') if v else None
            x['ytd'] = round(((1 + y / 100) * s['p'] / v['p'] - 1) * 100, 2) if y is not None else None
        x['ok5'] = l['ok5']
        return x
    # Empresa com prejuízo nos últimos exercícios, ou lucro em queda, sai das listas (regra do dono do site).
    bom = [t for t in cand if t in L and L[t]['ok5'] and (L[t]['g5'] or 0) > 0]
    a = sorted((linha(t, True) for t in bom if valor(S[t])), key=lambda x: x['pl'])[:40]
    v = sorted((linha(t, False) for t in bom if renda(S[t])), key=lambda x: -x['dy'])[:20]
    if len(a) < 8 or len(v) < 8:
        raise RuntimeError(f'listas curtas demais: {len(a)} e {len(v)}')
    print('   saíram:', [t for t in velho if t not in {x["t"] for x in a + v}], 'entraram:', [x['t'] for x in a + v if x['t'] not in velho])
    d['acoes_us'], d['div_us'] = a, v
    q = f'{dia:%d/%m/%Y}, S&P 500 '
    d['acoes_us_data'] = q + 'com P/L<15, P/VP<2, sem prejuízo e lucro por ação crescendo em 5 exercícios'
    d['div_us_data'] = q + 'lucrativas, DY>3%, sem prejuízo e lucro por ação crescendo em 5 exercícios'
    return S, dia


# ---------- fechamento ----------
@bloco('DY das demais ações')
def dy_resto(d, S, dia):
    na = {x['t'] for k in ('acoes_br', 'div_br', 'acoes_us', 'div_us') for x in d[k]}
    casas = list(dict.fromkeys(i[0] for b in d['casas'].values() if isinstance(b, dict) for i in b['itens'] if i[0] not in na))
    brs = [t for t in casas if re.search(r'\d', t)]
    novos = paralelo(dy_br, brs, 'DY', 0.5)
    d['dy12'].update(novos)
    d['dy12'].update({t: S[t]['dy'] for t in casas if t in S})
    velhos = [t for t in casas if t not in novos and t not in S]
    d['dy12_fonte'] = f'Investidor10 (Brasil) e StockAnalysis (EUA), {dia:%d/%m/%Y}' + (f'; {", ".join(velhos)} de dia anterior' if velhos else '')
    sem = [t for t in casas if d['dy12'].get(t) is None]
    if sem:
        raise RuntimeError(f'sem DY: {sem}')


@bloco('mínima e máxima de 12 meses')
def faixa(d, dia, fech, S):
    precos = {**{t: s['p'] for t, s in S.items()}, **fech}
    fx = d['faixa12m']
    for t in fx:
        if t in precos:
            fx[t] = [min(fx[t][0], precos[t]), max(fx[t][1], precos[t])]
    falta = {x['t'] for k in ('acoes_br', 'div_br') for x in d[k]} - set(fx)
    if falta:
        ini, vistos = (dia - dt.timedelta(days=365)).strftime('%Y%m%d'), {}
        for a in (dia.year - 1, dia.year):
            for l in cotahist(f'A{a}'):
                t = l[12:24].strip()
                if t in falta and l[24:27] == '010' and l[2:10] >= ini:
                    vistos.setdefault(t, []).append(int(l[108:121]) / 100)
        for t, ps in vistos.items():
            salto = max(max(b / a, a / b) for a, b in zip(ps, ps[1:])) if len(ps) > 1 else 9
            if len(ps) > 60 and salto < 1.8:  # salto maior indica desdobramento ou grupamento, que o arquivo não ajusta
                fx[t] = [min(ps), max(ps)]
    d['faixa12m_data'] = f'{dia:%d/%m/%Y} (mínima e máxima de 12 meses, atualizadas com o fechamento)'


FONTES = {
    'Tesouro Direto': ('Tesouro Direto (Investidor10)', I10 + 'tesouro-direto/'),
    'Treasury yields': ('Treasury yields (Tesouro dos EUA)', 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve'),
    'Ações EUA': ('Ações EUA (StockAnalysis, P/L<15, P/VP<2, sem prejuízo)', SA + 'list/sp-500-stocks/'),
    'Dividendos EUA': ('Dividendos EUA (StockAnalysis, DY>3%, sem prejuízo)', SA + 'list/sp-500-stocks/'),
    'Mínima e máxima': ('Preços de fechamento e opções (B3, cotações históricas)', 'https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/historico/mercado-a-vista/cotacoes-historicas/'),
}


def main():
    forcar, varrer = '--forcar' in sys.argv, '--varredura' in sys.argv
    d = json.load(open('data.json', encoding='utf-8'))
    op = json.load(open('opcoes.json', encoding='utf-8'))
    (dia, L0), (dia1, L1) = pregoes()
    if not (forcar or varrer) and f'B3 de {dia:%d/%m}' in d['acoes_br_data'] and op['atualizado'] == dia.isoformat():
        print('pregão de', dia, 'já está no site')
        return
    fech, ant = avista(L0), avista(L1)
    lucro_br(d)
    acoes_br(d, dia, fech)
    opcoes(op, dia, L0, fech)
    tesouro(d, dia)
    treasury(d)
    macro(d)
    renda_fixa(d)
    S, dia_us = acoes_us(d, varrer) or ({}, None)
    dy_resto(d, S, dia)
    faixa(d, dia, fech, S)
    brs = {x['t'] for k in ('acoes_br', 'div_br') for x in d[k]}
    uss = {x['t'] for k in ('acoes_us', 'div_us') for x in d[k]}
    if f'B3 de {dia:%d/%m}' in d['acoes_br_data']:
        d['cot_ant'] = {t: ant[t] for t in sorted(brs) if t in fech and t in ant}
        d['cot_ant'].update({t: S[t]['ant'] for t in sorted(uss) if t in S and dia_us == dia})
        d['cot_ant_data'] = f'{dia1:%d/%m/%Y}'
    agora = dt.datetime.now(BRT).isoformat(timespec='seconds')
    if d['cot_ant_ref'] == d['atualizado'] or d['cot_ant_data'] == f'{dia1:%d/%m/%Y}':
        d['cot_ant_ref'] = agora
    d['atualizado'] = agora
    for i, f in enumerate(d['fontes']):
        for k, (n, u) in FONTES.items():
            if f['n'].startswith(k):
                d['fontes'][i] = {'n': n, 'u': u}
    for nome, x in (('data.json', d), ('opcoes.json', op)):
        json.dump(x, open(nome, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('pregão', dia, '| falhas:', falhas or 'nenhuma')
    if len(falhas) > 4:
        sys.exit('muitas fontes falharam')


if __name__ == '__main__':
    main()

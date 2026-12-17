"""Baixa os ícones das empresas listadas em data.json para a pasta logos/.

Ações do Brasil: icons.brapi.dev. Ações dos EUA: financialmodelingprep.com.
Emissores de renda fixa: favicon do site do emissor (mapa DOMINIOS abaixo).
Gera logos/index.json com {chave: arquivo}. Só baixa o que ainda não existe.
"""
import json, os, re, struct, urllib.request, urllib.parse

DOMINIOS = {
    'BRB': 'brb.com.br', 'Banco de Brasília': 'brb.com.br', 'Banco Arbi': 'bancoarbi.com.br',
    'Digimais': 'bancodigimais.com.br', 'Mercado Livre': 'mercadolivre.com.br',
    'Minerva': 'minervafoods.com', 'PicPay (Original)': 'picpay.com', 'PicPay': 'picpay.com',
    'Águas do Rio 4 SPE': 'aguasdorio.com.br', 'ECO Securitizadora': 'ecoagro.agr.br',
    'Banco Inter': 'bancointer.com.br', 'Banco Master': 'bancomaster.com.br', 'Agibank': 'agibank.com.br',
    'Banco Pine': 'pine.com', 'Banco BMG': 'bancobmg.com.br', 'Banco Daycoval': 'daycoval.com.br',
    'Sofisa': 'sofisa.com.br', 'Banco Sofisa': 'sofisa.com.br', 'C6 Bank': 'c6bank.com.br',
    'Nubank': 'nubank.com.br', 'Banco Pan': 'bancopan.com.br', 'XP': 'xpi.com.br',
    'BTG Pactual': 'btgpactual.com', 'Tesouro Direto': 'tesourodireto.com.br',
}
UA = {'User-Agent': 'Mozilla/5.0 (radar-carteiras logo fetcher)'}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.headers.get('Content-Type', ''), r.read()


def png_w(b):
    return struct.unpack('>I', b[16:20])[0] if b[:8] == b'\x89PNG\r\n\x1a\n' else 0


def slug(s):
    s = re.sub(r'[^a-z0-9]+', '-', s.lower().encode('ascii', 'ignore').decode()).strip('-')
    return 'em-' + s


def main():
    d = json.load(open('data.json', encoding='utf-8'))
    tks = set()
    for k in ('acoes_br', 'div_br', 'acoes_us', 'div_us'):
        tks |= {x['t'] for x in d.get(k, [])}
    for k in ('br_geral', 'br_div', 'btg_div', 'us_div', 'us_geral'):
        tks |= {i[0] for i in d.get('casas', {}).get(k, {}).get('itens', [])}
    ems = {x['em'] for x in d.get('rf', [])} | {'Tesouro Direto'}
    os.makedirs('logos', exist_ok=True)
    idx_path = 'logos/index.json'
    idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
    for t in sorted(tks):
        if t in idx or not re.fullmatch(r'[A-Z0-9.]{1,8}', t):
            continue
        br = bool(re.search(r'\d', t))
        url = f'https://icons.brapi.dev/icons/{t}.svg' if br else f'https://financialmodelingprep.com/image-stock/{t}.png'
        try:
            st, ct, b = get(url)
            if st == 200 and len(b) > 200 and (b.lstrip().startswith(b'<svg') or png_w(b) > 16):
                fn = f'{t}.svg' if br else f'{t}.png'
                open('logos/' + fn, 'wb').write(b)
                idx[t] = fn
        except Exception as e:
            print('falhou', t, e)
    for em in sorted(ems):
        dom = DOMINIOS.get(em)
        if not dom or em in idx:
            continue
        try:
            st, ct, b = get('https://www.google.com/s2/favicons?' + urllib.parse.urlencode({'domain': dom, 'sz': 64}))
            if st == 200 and png_w(b) > 16:
                fn = slug(em) + '.png'
                open('logos/' + fn, 'wb').write(b)
                idx[em] = fn
        except Exception as e:
            print('falhou', em, e)
    json.dump(idx, open(idx_path, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    print(len(idx), 'ícones')


if __name__ == '__main__':
    main()

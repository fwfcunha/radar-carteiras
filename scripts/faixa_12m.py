"""Atualiza data.json com a mínima e a máxima de 52 semanas de cada ação (Yahoo Finance).

Grava em data.json: faixa12m = {ticker: [mínima, máxima]} e faixa12m_data.
Se uma ação falhar, mantém o valor anterior dela.
"""
import json, re, time, urllib.request
from datetime import datetime, timezone, timedelta

UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}


def faixa(t):
    sym = t + '.SA' if re.search(r'\d', t) else t
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1d'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        m = json.load(r)['chart']['result'][0]['meta']
    lo, hi = m.get('fiftyTwoWeekLow'), m.get('fiftyTwoWeekHigh')
    return [lo, hi] if lo and hi and hi >= lo else None


def main():
    d = json.load(open('data.json', encoding='utf-8'))
    tks = set()
    for k in ('acoes_br', 'div_br', 'acoes_us', 'div_us'):
        tks |= {x['t'] for x in d.get(k, [])}
    for k in ('br_geral', 'br_div', 'btg_div', 'us_div'):
        tks |= {i[0] for i in d.get('casas', {}).get(k, {}).get('itens', [])}
    old = d.get('faixa12m', {})
    new, ok = {}, 0
    for t in sorted(tks):
        try:
            f = faixa(t)
            if f:
                new[t] = f
                ok += 1
                continue
        except Exception as e:
            print('falhou', t, e)
        if t in old:
            new[t] = old[t]
        time.sleep(0.2)
    if ok == 0:
        print('nenhuma faixa obtida; data.json não foi alterado')
        return
    if new == old:
        print('sem mudança')
        return
    d['faixa12m'] = new
    hoje = datetime.now(timezone(timedelta(hours=-3))).strftime('%d/%m/%Y')
    d['faixa12m_data'] = f'{hoje} (Yahoo Finance, mínima e máxima intradiárias de 52 semanas)'
    json.dump(d, open('data.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(ok, 'de', len(tks), 'faixas atualizadas')


if __name__ == '__main__':
    main()

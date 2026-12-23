import re,sys;sys.path.insert(0,'scripts')
from atualizar import get,texto,I10
t=texto(get(I10+'pagina/termos-de-uso/'))
for m in re.finditer(r'(?i)rob[ôo]s?\b|automatiz|scrap|crawl|reprodu|republic|fins comerciais|uso pessoal',t):print('  ..',t[max(0,m.start()-250):m.end()+250].replace('|',' '))

"""Pasa los datos de un archivo SQLite antiguo (campeonato.db) a Neon.
Uso:  DATABASE_URL="postgresql://...neon.tech/neondb?sslmode=require"  python migrar_sqlite_a_neon.py campeonato.db
"""
import sys, sqlite3, psycopg2
import app   # crea las tablas en Neon (y carga seed.json si Neon está vacío)
src = sqlite3.connect(sys.argv[1]); src.row_factory = sqlite3.Row
def R(sql, *a):
    try: return [dict(r) for r in src.execute(sql, a)]
    except sqlite3.OperationalError: return []
h = R("select v from settings where k='hero'")
st = {'hero': h[0]['v'] if h else '', 'champs': []}
for ch in R('select * from championships order by id'):
    i = ch['id']; ms = R('select * from matches where champ_id=? order by id', i)
    for m in ms:
        mid = m.pop('id'); m.pop('champ_id'); m['f'] = bool(m['f']); m['cards'] = R('select p,tm,k,n from cards where match_id=? order by id', mid)
    gl = R('select u,y,m,e,v,t from gallery where champ_id=? order by id', i)
    for g in gl: g['v'] = bool(g['v'])
    ap = ch.get('apertura')
    st['champs'].append({'name': ch['name'], 'sub': ch['sub'], 'bases': ch['bases'], 'apertura': __import__('json').loads(ap) if ap else None,
        'teams': R('select id,n from teams where champ_id=? order by id', i), 'players': R('select n,a,b,lp,tel,ci,pr,dp,tm,num,img from players where champ_id=? order by id', i),
        'matches': ms, 'scorers': [dict(g, d=g.get('d') or '') for g in R('select * from scorers where champ_id=? order by id', i)], 'gallery': gl})
app.save_state(st)
n = 0
with app.cx() as c:
    for f in R('select name,mime,data from files'):
        app.q(c, 'insert into files(name,mime,data) values(%s,%s,%s) on conflict(name) do nothing', f['name'], f['mime'], psycopg2.Binary(f['data'])); n += 1
print('Listo: %d campeonato(s), %d partidos, %d jugadores, %d fotos copiadas a Neon' % (len(st['champs']), sum(len(c['matches']) for c in st['champs']), sum(len(c['players']) for c in st['champs']), n))

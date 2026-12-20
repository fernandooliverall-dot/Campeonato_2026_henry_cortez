import os, json, uuid, datetime
from contextlib import contextmanager
from urllib.parse import urlparse
import psycopg2, psycopg2.extras
from flask import Flask, request, jsonify, send_from_directory, session, Response
B = os.path.dirname(os.path.abspath(__file__)); UP = os.path.join(B, 'uploads'); os.makedirs(UP, exist_ok=True)
import re
RAW_URL = os.environ.get('DATABASE_URL', '')   # cadena de conexión de Neon (postgresql://...neon.tech/neondb?sslmode=require)
_m = re.search(r"postgres(?:ql)?://[^\s'\"]+", RAW_URL)   # limpia errores al pegar: comillas, espacios, 'psql' delante...
DATABASE_URL = _m.group(0) if _m else ''
if DATABASE_URL and 'neon.tech' in DATABASE_URL and 'sslmode' not in DATABASE_URL: DATABASE_URL += ('&' if '?' in DATABASE_URL else '?') + 'sslmode=require'
app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get('SECRET_KEY', 'cambia-esta-clave-secreta')
PWD = os.environ.get('ADMIN_PASSWORD', 'admin1234')   # CAMBIAR en el servidor
SCHEMA = """
create table if not exists settings(k text primary key, v text);
create table if not exists files(name text primary key, mime text, data bytea);
create table if not exists championships(id integer primary key, name text, sub text, bases text, apertura text, avisos text);
create table if not exists teams(champ_id integer, id integer, n text);
create table if not exists players(id serial primary key, champ_id integer, n text, a text, b text, lp text, tel text, ci text, pr text, dp text, tm integer, num text, img text);
create table if not exists matches(id serial primary key, champ_id integer, j integer, d text, t text, h integer, a integer, gh integer, ga integer, f integer, wo text);
create table if not exists cards(id serial primary key, match_id integer, p text, tm integer, k text, n text);
create table if not exists scorers(id serial primary key, champ_id integer, n text, tm integer, g integer, d text);
create table if not exists gallery(id serial primary key, champ_id integer, u text, y text, m integer, e text, v integer, t text);
"""
@contextmanager
def cx():
    c = psycopg2.connect(DATABASE_URL, connect_timeout=20)
    try:
        yield c; c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()
def q(c, sql, *a):
    cur = c.cursor(cursor_factory=psycopg2.extras.RealDictCursor); cur.execute(sql, a); return cur
def rows(c, sql, *a): return [dict(r) for r in q(c, sql, *a).fetchall()]
def get_state(admin):
    with cx() as c:   # pocas consultas grandes (no una por partido): mucho más rápido con una base remota
        h = q(c, "select v from settings where k='hero'").fetchone()
        chs = rows(c, 'select * from championships order by id')
        M = rows(c, 'select * from matches order by id'); CD = rows(c, 'select match_id,p,tm,k,n from cards order by id')
        P = rows(c, 'select champ_id,n,a,b,lp,tel,ci,pr,dp,tm,num,img from players order by id'); TM = rows(c, 'select champ_id,id,n from teams order by id')
        SC = rows(c, 'select champ_id,n,tm,g,d from scorers order by id'); G = rows(c, 'select champ_id,u,y,m,e,v,t from gallery order by id')
    cards = {}
    for k in CD: cards.setdefault(k.pop('match_id'), []).append(k)
    def of(L, i):
        out = []
        for r in L:
            if r['champ_id'] == i: r = dict(r); r.pop('champ_id'); out.append(r)
        return out
    s = {'hero': h['v'] if h else '', 'champs': []}
    for ch in chs:
        i = ch['id']; ms = []
        for m in M:
            if m['champ_id'] == i:
                m = dict(m); mid = m.pop('id'); m.pop('champ_id'); m['f'] = bool(m['f']); m['wo'] = m.get('wo') or ''; m['cards'] = cards.get(mid, []); ms.append(m)
        pl = of(P, i)
        if not admin:
            for p in pl: p['tel'] = ''
        gl = of(G, i)
        for g in gl: g['v'] = bool(g['v'])
        s['champs'].append({'name': ch['name'], 'sub': ch['sub'], 'bases': ch['bases'], 'apertura': json.loads(ch['apertura']) if ch['apertura'] else None, 'avisos': json.loads(ch['avisos']) if ch.get('avisos') else [],
            'teams': of(TM, i), 'players': pl, 'matches': ms, 'scorers': of(SC, i), 'gallery': gl})
    return s
def ins(c, table, cols, data):
    if data: psycopg2.extras.execute_values(c.cursor(), 'insert into %s(%s) values %%s' % (table, cols), data, page_size=2000)
def _save(c, s):
    q(c, 'delete from cards; delete from matches; delete from players; delete from teams; delete from scorers; delete from gallery; delete from championships')
    q(c, "insert into settings values('hero',%s) on conflict(k) do update set v=excluded.v", s.get('hero', ''))
    CH, TM, PL, MA, CA, SC, GA = [], [], [], [], [], [], []; mid = 0
    for k, ch in enumerate(s['champs'], 1):
        CH.append((k, ch['name'], ch.get('sub', ''), ch.get('bases', ''), json.dumps(ch['apertura']) if ch.get('apertura') is not None else None, json.dumps(ch.get('avisos') or [], ensure_ascii=False)))
        TM += [(k, t['id'], t['n']) for t in ch['teams']]
        PL += [(k, p.get('n'), p.get('a', ''), p.get('b', ''), p.get('lp', ''), p.get('tel', ''), p.get('ci', ''), p.get('pr', ''), p.get('dp', ''), p.get('tm'), str(p.get('num', '')), p.get('img', '')) for p in ch['players']]
        for m in ch['matches']:
            mid += 1; MA.append((mid, k, m['j'], m['d'], m['t'], m['h'], m['a'], m.get('gh'), m.get('ga'), 1 if m.get('f') else 0, m['wo'] if m.get('wo') in ('h', 'a') else ''))
            CA += [(mid, cd['p'], cd['tm'], cd['k'], cd.get('n', '')) for cd in m.get('cards', [])]
        SC += [(k, g['n'], g['tm'], g['g'], g.get('d') or '') for g in ch['scorers']]
        GA += [(k, g['u'], g.get('y', ''), g.get('m'), g.get('e', ''), 1 if g.get('v') else 0, g.get('t', '')) for g in ch['gallery']]
    ins(c, 'championships', 'id,name,sub,bases,apertura,avisos', CH); ins(c, 'teams', 'champ_id,id,n', TM)
    ins(c, 'players', 'champ_id,n,a,b,lp,tel,ci,pr,dp,tm,num,img', PL); ins(c, 'matches', 'id,champ_id,j,d,t,h,a,gh,ga,f,wo', MA)
    ins(c, 'cards', 'match_id,p,tm,k,n', CA); ins(c, 'scorers', 'champ_id,n,tm,g,d', SC); ins(c, 'gallery', 'champ_id,u,y,m,e,v,t', GA)
    q(c, "insert into settings values('ultimo_guardado',%s) on conflict(k) do update set v=excluded.v", datetime.datetime.now(datetime.timezone.utc).isoformat())
def save_state(s, c=None):
    if c is not None: return _save(c, s)
    with cx() as c2: _save(c2, s)
def init():
    with cx() as c:
        q(c, 'select pg_advisory_xact_lock(4242)')   # evita que dos procesos creen/siembren a la vez
        q(c, SCHEMA)
        # si en Neon ya existían tablas de una versión anterior, agrega las columnas que falten (sin borrar datos)
        COLS = {'settings': 'k text,v text', 'files': 'name text,mime text,data bytea', 'championships': 'name text,sub text,bases text,apertura text,avisos text',
                'teams': 'champ_id integer,id integer,n text', 'players': 'champ_id integer,n text,a text,b text,lp text,tel text,ci text,pr text,dp text,tm integer,num text,img text',
                'matches': 'champ_id integer,j integer,d text,t text,h integer,a integer,gh integer,ga integer,f integer,wo text', 'cards': 'match_id integer,p text,tm integer,k text,n text',
                'scorers': 'champ_id integer,n text,tm integer,g integer,d text', 'gallery': 'champ_id integer,u text,y text,m integer,e text,v integer,t text'}
        q(c, ';'.join('alter table %s add column if not exists %s' % (t, col) for t, cs in COLS.items() for col in cs.split(',')))
        if q(c, 'select count(*) n from championships').fetchone()['n'] == 0:
            p = os.path.join(B, 'seed.json')
            if os.path.exists(p): _save(c, json.load(open(p, encoding='utf-8')))
import threading, time, logging
_ready = False; _lk = threading.Lock()
def ensure():
    global _ready
    if _ready: return
    with _lk:
        if not _ready: init(); _ready = True
@app.before_request
def _antes():
    if request.path.startswith(('/api', '/uploads')) and request.path not in ('/api/login', '/api/me', '/api/salud'): ensure()
@app.errorhandler(Exception)
def _err(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException): return e
    logging.exception('Error en %s', request.path)
    return jsonify(ok=False, error='Error del servidor al usar la base de datos'), 500
def limpia(t):
    u = urlparse(DATABASE_URL)
    for x in filter(None, [DATABASE_URL, u.password]): t = t.replace(x, '***')
    return t[:400]
@app.route('/api/salud')
def salud():
    t = time.time(); u = urlparse(DATABASE_URL)
    cfg = {'DATABASE_URL_definida': bool(RAW_URL.strip()), 'formato_postgresql_valido': bool(DATABASE_URL), 'tiene_usuario': bool(u.username),
           'tiene_clave': bool(u.password), 'tiene_servidor': bool(u.hostname), 'es_neon': 'neon.tech' in (u.hostname or ''), 'tiene_sslmode': 'sslmode' in DATABASE_URL}
    try:
        ensure()
        with cx() as c: q(c, 'select 1')
        return jsonify(servidor='ok', base_de_datos='ok', ms=int((time.time() - t) * 1000), configuracion=cfg)
    except Exception as e:
        logging.exception('salud')
        out = dict(servidor='ok', base_de_datos='ERROR', tipo=type(e).__name__, configuracion=cfg)
        if admin(): out['detalle'] = limpia(str(e))   # el detalle solo lo ve el administrador
        return jsonify(out), 500
def admin(): return bool(session.get('admin'))
def valid(d): return bool(d.get('champs')) and d['champs'][0].get('name') != 'Cargando…'
@app.route('/')
def index(): return send_from_directory(os.path.join(B, 'static'), 'index.html')
@app.route('/uploads/<path:f>')
def uploads(f):
    if os.path.isfile(os.path.join(UP, f)): return send_from_directory(UP, f)
    with cx() as c: x = q(c, 'select mime,data from files where name=%s', f).fetchone()
    if not x: return ('', 404)
    return Response(bytes(x['data']), mimetype=x['mime'] or 'application/octet-stream', headers={'Cache-Control': 'public, max-age=86400'})
def dl(obj, name): return Response(json.dumps(obj, ensure_ascii=False, indent=1), mimetype='application/json', headers={'Content-Disposition': 'attachment; filename=' + name})
@app.route('/api/backup')
def backup():
    if not admin(): return jsonify(ok=False), 401
    return dl(get_state(True), 'campeonato_respaldo.json')
@app.route('/api/respaldo-anterior')
def prev():
    if not admin(): return jsonify(ok=False), 401
    with cx() as c: x = q(c, "select v from settings where k='respaldo_anterior'").fetchone()
    return dl(json.loads(x['v']) if x else {}, 'campeonato_antes_del_ultimo_guardado.json')
@app.route('/api/estado')
def estado():
    if not admin(): return jsonify(ok=False), 401
    u = urlparse(DATABASE_URL)
    with cx() as c:
        n = lambda t: q(c, 'select count(*) n from ' + t).fetchone()['n']
        ug = q(c, "select v from settings where k='ultimo_guardado'").fetchone()
        return jsonify(motor='PostgreSQL (Neon)', servidor=u.hostname, base=u.path.lstrip('/'), ultimo_guardado=ug['v'] if ug else None,
                       partidos=n('matches'), jugadores=n('players'), goleadores=n('scorers'), tarjetas=n('cards'), fotos_subidas=n('files'))
@app.route('/api/state')
def state(): return jsonify(get_state(admin()))
@app.route('/api/me')
def me(): return jsonify(admin=admin())
@app.route('/api/login', methods=['POST'])
def login():
    if (request.get_json(silent=True) or {}).get('p') == PWD:
        session['admin'] = True; return jsonify(ok=True)
    return jsonify(ok=False), 401
def guardar(d):
    if not valid(d): return jsonify(ok=False, error='Datos incompletos'), 400   # evita borrar la base por error
    prev = get_state(True)
    with cx() as c:
        _save(c, d)   # una sola transacción: o se guarda todo o nada
        q(c, "insert into settings values('respaldo_anterior',%s) on conflict(k) do update set v=excluded.v", json.dumps(prev, ensure_ascii=False))
    return jsonify(ok=True)
@app.route('/api/save', methods=['POST'])
def save():
    if not admin(): return jsonify(ok=False), 401
    return guardar(request.get_json(force=True))
@app.route('/api/import', methods=['POST'])
def importar():
    if not admin(): return jsonify(ok=False), 401
    return guardar(request.get_json(force=True))
@app.route('/api/upload', methods=['POST'])
def upload():
    if not admin(): return jsonify(ok=False), 401
    f = request.files['f']; ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp4', '.mov'): return jsonify(ok=False), 400
    n = uuid.uuid4().hex + ext
    with cx() as c: q(c, 'insert into files(name,mime,data) values(%s,%s,%s)', n, f.mimetype, psycopg2.Binary(f.read()))
    return jsonify(ok=True, url='/uploads/' + n)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

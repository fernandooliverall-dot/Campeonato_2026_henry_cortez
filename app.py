import os, sqlite3, json, uuid
from flask import Flask, request, jsonify, send_from_directory, session, Response
B = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(B, 'data', 'campeonato.db'); UP = os.path.join(B, 'uploads')
os.makedirs(os.path.dirname(DB), exist_ok=True); os.makedirs(UP, exist_ok=True)
app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get('SECRET_KEY', 'cambia-esta-clave-secreta')
PWD = os.environ.get('ADMIN_PASSWORD', 'admin1234')   # CAMBIAR en el servidor
SCHEMA = """
create table if not exists settings(k text primary key, v text);
create table if not exists files(name text primary key, mime text, data blob);
create table if not exists championships(id integer primary key, name text, sub text, bases text, apertura text);
create table if not exists teams(champ_id integer, id integer, n text);
create table if not exists players(id integer primary key autoincrement, champ_id integer, n text, a text, b text, lp text, tel text, ci text, pr text, dp text, tm integer, num text, img text);
create table if not exists matches(id integer primary key autoincrement, champ_id integer, j integer, d text, t text, h integer, a integer, gh integer, ga integer, f integer);
create table if not exists cards(id integer primary key autoincrement, match_id integer, p text, tm integer, k text, n text);
create table if not exists scorers(id integer primary key autoincrement, champ_id integer, n text, tm integer, g integer, d text);
create table if not exists gallery(id integer primary key autoincrement, champ_id integer, u text, y text, m integer, e text, v integer, t text);
"""
def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c
def rows(c, sql, *a): return [dict(r) for r in c.execute(sql, a)]
def get_state(admin):
    c = db(); h = c.execute("select v from settings where k='hero'").fetchone()
    s = {'hero': h[0] if h else '', 'champs': []}
    for ch in rows(c, 'select * from championships order by id'):
        i = ch['id']
        ms = rows(c, 'select * from matches where champ_id=? order by id', i)
        for m in ms:
            mid = m.pop('id'); m.pop('champ_id'); m['f'] = bool(m['f'])
            m['cards'] = rows(c, 'select p,tm,k,n from cards where match_id=? order by id', mid)
        pl = rows(c, 'select n,a,b,lp,tel,ci,pr,dp,tm,num,img from players where champ_id=? order by id', i)
        if not admin:
            for p in pl: p['tel'] = ''
        gl = rows(c, 'select u,y,m,e,v,t from gallery where champ_id=? order by id', i)
        for g in gl: g['v'] = bool(g['v'])
        s['champs'].append({'name': ch['name'], 'sub': ch['sub'], 'bases': ch['bases'], 'apertura': json.loads(ch['apertura']) if ch['apertura'] else None,
            'teams': rows(c, 'select id,n from teams where champ_id=? order by id', i), 'players': pl,
            'matches': ms, 'scorers': rows(c, 'select n,tm,g,d from scorers where champ_id=? order by id', i), 'gallery': gl})
    return s
def save_state(s):
    c = db()
    with c:
        for t in ['cards', 'matches', 'players', 'teams', 'scorers', 'gallery', 'championships']: c.execute('delete from ' + t)
        c.execute("insert or replace into settings values('hero',?)", (s.get('hero', ''),))
        for k, ch in enumerate(s['champs'], 1):
            c.execute('insert into championships(id,name,sub,bases,apertura) values(?,?,?,?,?)', (k, ch['name'], ch.get('sub', ''), ch.get('bases', ''), json.dumps(ch['apertura']) if ch.get('apertura') else None))
            for t in ch['teams']: c.execute('insert into teams values(?,?,?)', (k, t['id'], t['n']))
            for p in ch['players']:
                c.execute('insert into players(champ_id,n,a,b,lp,tel,ci,pr,dp,tm,num,img) values(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (k, p.get('n'), p.get('a', ''), p.get('b', ''), p.get('lp', ''), p.get('tel', ''), p.get('ci', ''), p.get('pr', ''), p.get('dp', ''), p.get('tm'), str(p.get('num', '')), p.get('img', '')))
            for m in ch['matches']:
                cur = c.execute('insert into matches(champ_id,j,d,t,h,a,gh,ga,f) values(?,?,?,?,?,?,?,?,?)',
                    (k, m['j'], m['d'], m['t'], m['h'], m['a'], m.get('gh'), m.get('ga'), 1 if m.get('f') else 0))
                for cd in m.get('cards', []):
                    c.execute('insert into cards(match_id,p,tm,k,n) values(?,?,?,?,?)', (cur.lastrowid, cd['p'], cd['tm'], cd['k'], cd.get('n', '')))
            for g in ch['scorers']: c.execute('insert into scorers(champ_id,n,tm,g,d) values(?,?,?,?,?)', (k, g['n'], g['tm'], g['g'], g.get('d') or ''))
            for g in ch['gallery']:
                c.execute('insert into gallery(champ_id,u,y,m,e,v,t) values(?,?,?,?,?,?,?)', (k, g['u'], g.get('y', ''), g.get('m'), g.get('e', ''), 1 if g.get('v') else 0, g.get('t', '')))
def init():
    with db() as c:
        c.executescript(SCHEMA)
        for tb, col, ty in (('scorers', 'd', 'text'), ('championships', 'apertura', 'text')):   # actualiza bases de datos antiguas
            if col not in [r[1] for r in c.execute('pragma table_info(%s)' % tb)]: c.execute('alter table %s add column %s %s' % (tb, col, ty))
    if not db().execute('select count(*) from championships').fetchone()[0]:
        p = os.path.join(B, 'seed.json')
        if os.path.exists(p): save_state(json.load(open(p, encoding='utf-8')))
init()
def admin(): return bool(session.get('admin'))
@app.route('/')
def index(): return send_from_directory(os.path.join(B, 'static'), 'index.html')
@app.route('/uploads/<path:f>')
def uploads(f):
    if os.path.isfile(os.path.join(UP, f)): return send_from_directory(UP, f)
    x = db().execute('select mime,data from files where name=?', (f,)).fetchone()
    if not x: return ('', 404)
    return Response(x['data'], mimetype=x['mime'] or 'application/octet-stream', headers={'Cache-Control': 'public, max-age=86400'})
@app.route('/api/backup')
def backup():
    if not admin(): return jsonify(ok=False), 401
    from flask import send_file
    return send_file(DB, as_attachment=True, download_name='campeonato.db')
@app.route('/api/state')
def state(): return jsonify(get_state(admin()))
@app.route('/api/me')
def me(): return jsonify(admin=admin())
@app.route('/api/login', methods=['POST'])
def login():
    if (request.get_json(silent=True) or {}).get('p') == PWD:
        session['admin'] = True; return jsonify(ok=True)
    return jsonify(ok=False), 401
@app.route('/api/save', methods=['POST'])
def save():
    if not admin(): return jsonify(ok=False), 401
    d = request.get_json(force=True)
    if not d.get('champs') or d['champs'][0].get('name') == 'Cargando…': return jsonify(ok=False, error='Datos incompletos'), 400   # evita borrar la base por error
    import shutil; shutil.copyfile(DB, os.path.join(os.path.dirname(DB), 'respaldo_anterior.db'))   # copia del estado previo
    save_state(d); return jsonify(ok=True)
@app.route('/api/upload', methods=['POST'])
def upload():
    if not admin(): return jsonify(ok=False), 401
    f = request.files['f']; ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp4', '.mov'): return jsonify(ok=False), 400
    n = uuid.uuid4().hex + ext
    with db() as c: c.execute('insert into files values(?,?,?)', (n, f.mimetype, f.read()))
    return jsonify(ok=True, url='/uploads/' + n)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

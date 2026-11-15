import json, os, sqlite3, uuid
from flask import Flask, jsonify, request, send_from_directory, session
import psycopg2
from psycopg2.extras import RealDictCursor

B = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(B, 'data', 'campeonato.db')
UP = os.path.join(B, 'uploads')
os.makedirs(UP, exist_ok=True)

app = Flask(__name__, static_folder=None)
app.secret_key = os.environ.get('SECRET_KEY', 'cambia-esta-clave-secreta')
PWD = os.environ.get('ADMIN_PASSWORD', 'admin1234')

DATABASE_URL = os.environ.get('DATABASE_URL')

SCHEMA_PG = """
create table if not exists settings(k text primary key, v text);
create table if not exists championships(id integer primary key, name text, sub text, bases text);
create table if not exists teams(champ_id integer, id integer, n text);
create table if not exists players(id serial primary key, champ_id integer, n text, a text, b text, lp text, tel text, ci text, pr text, dp text, tm integer, num text, img text);
create table if not exists matches(id serial primary key, champ_id integer, j integer, d text, t text, h integer, a integer, gh integer, ga integer, f integer);
create table if not exists cards(id serial primary key, match_id integer, p text, tm integer, k text, n text);
create table if not exists scorers(id serial primary key, champ_id integer, n text, tm integer, g integer);
create table if not exists gallery(id serial primary key, champ_id integer, u text, y text, m integer, e text, v integer, t text);
"""

SCHEMA_SQLITE = """
create table if not exists settings(k text primary key, v text);
create table if not exists championships(id integer primary key, name text, sub text, bases text);
create table if not exists teams(champ_id integer, id integer, n text);
create table if not exists players(id integer primary key autoincrement, champ_id integer, n text, a text, b text, lp text, tel text, ci text, pr text, dp text, tm integer, num text, img text);
create table if not exists matches(id integer primary key autoincrement, champ_id integer, j integer, d text, t text, h integer, a integer, gh integer, ga integer, f integer);
create table if not exists cards(id integer primary key autoincrement, match_id integer, p text, tm integer, k text, n text);
create table if not exists scorers(id integer primary key autoincrement, champ_id integer, n text, tm integer, g integer);
create table if not exists gallery(id integer primary key autoincrement, champ_id integer, u text, y text, m integer, e text, v integer, t text);
"""


def get_conn():
  if DATABASE_URL:
    url = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
    return psycopg2.connect(url), True
  os.makedirs(os.path.dirname(DB), exist_ok=True)
  c = sqlite3.connect(DB)
  c.row_factory = sqlite3.Row
  return c, False


def rows(cur, is_pg, sql, *a):
  if is_pg:
    sql = sql.replace('?', '%s')
  cur.execute(sql, a)
  return [dict(r) for r in cur.fetchall()]


def get_state(admin):
  c, is_pg = get_conn()
  cur = c.cursor(cursor_factory=RealDictCursor) if is_pg else c.cursor()
  try:
    cur.execute("select v from settings where k='hero'")
    h = cur.fetchone()
    hero_val = (h['v'] if is_pg else h[0]) if h else ''
    s = {'hero': hero_val, 'champs': []}
    for ch in rows(cur, is_pg, 'select * from championships order by id'):
      i = ch['id']
      ms = rows(cur, is_pg, 'select * from matches where champ_id=? order by id', i)
      for m in ms:
        mid = m.pop('id')
        m.pop('champ_id')
        m['f'] = bool(m['f'])
        m['cards'] = rows(
            cur, is_pg, 'select p,tm,k,n from cards where match_id=? order by id', mid
        )
      pl = rows(
          cur,
          is_pg,
          'select n,a,b,lp,tel,ci,pr,dp,tm,num,img from players where champ_id=? order by id',
          i,
      )
      if not admin:
        for p in pl:
          p['tel'] = ''
      gl = rows(
          cur, is_pg, 'select u,y,m,e,v,t from gallery where champ_id=? order by id', i
      )
      for g in gl:
        g['v'] = bool(g['v'])
      s['champs'].append({
          'name': ch['name'],
          'sub': ch['sub'],
          'bases': ch['bases'],
          'teams': rows(
              cur, is_pg, 'select id,n from teams where champ_id=? order by id', i
          ),
          'players': pl,
          'matches': ms,
          'scorers': rows(
              cur, is_pg, 'select n,tm,g from scorers where champ_id=? order by id', i
          ),
          'gallery': gl,
      })
    return s
  finally:
    cur.close()
    c.close()


def save_state(s):
  c, is_pg = get_conn()
  cur = c.cursor()
  ph = '%s' if is_pg else '?'
  try:
    for t in [
        'cards',
        'matches',
        'players',
        'teams',
        'scorers',
        'gallery',
        'championships',
    ]:
      cur.execute('delete from ' + t)
    if is_pg:
      cur.execute(
          "insert into settings values('hero', %s) on conflict (k) do update set v = excluded.v",
          (s.get('hero', ''),),
      )
    else:
      cur.execute(
          "insert or replace into settings values('hero', ?)",
          (s.get('hero', ''),),
      )
    for k, ch in enumerate(s['champs'], 1):
      cur.execute(
          f'insert into championships values({ph},{ph},{ph},{ph})',
          (k, ch['name'], ch.get('sub', ''), ch.get('bases', '')),
      )
      for t in ch['teams']:
        cur.execute(
            f'insert into teams values({ph},{ph},{ph})', (k, t['id'], t['n'])
        )
      for p in ch['players']:
        cur.execute(
            f'insert into players(champ_id,n,a,b,lp,tel,ci,pr,dp,tm,num,img) values({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})',
            (
                k,
                p.get('n'),
                p.get('a', ''),
                p.get('b', ''),
                p.get('lp', ''),
                p.get('tel', ''),
                p.get('ci', ''),
                p.get('pr', ''),
                p.get('dp', ''),
                p.get('tm'),
                str(p.get('num', '')),
                p.get('img', ''),
            ),
        )
      for m in ch['matches']:
        sql_m = f'insert into matches(champ_id,j,d,t,h,a,gh,ga,f) values({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})'
        if is_pg:
          sql_m += ' returning id'
        cur.execute(
            sql_m,
            (
                k,
                m['j'],
                m['d'],
                m['t'],
                m['h'],
                m['a'],
                m.get('gh'),
                m.get('ga'),
                1 if m.get('f') else 0,
            ),
        )
        mid = cur.fetchone()[0] if is_pg else cur.lastrowid
        for cd in m.get('cards', []):
          cur.execute(
              f'insert into cards(match_id,p,tm,k,n) values({ph},{ph},{ph},{ph},{ph})',
              (mid, cd['p'], cd['tm'], cd['k'], cd.get('n', '')),
          )
      for g in ch['scorers']:
        cur.execute(
            f'insert into scorers(champ_id,n,tm,g) values({ph},{ph},{ph},{ph})',
            (k, g['n'], g['tm'], g['g']),
        )
      for g in ch['gallery']:
        cur.execute(
            f'insert into gallery(champ_id,u,y,m,e,v,t) values({ph},{ph},{ph},{ph},{ph},{ph},{ph})',
            (
                k,
                g['u'],
                g.get('y', ''),
                g.get('m'),
                g.get('e', ''),
                1 if g.get('v') else 0,
                g.get('t', ''),
            ),
        )
    c.commit()
  except Exception:
    c.rollback()
    raise
  finally:
    cur.close()
    c.close()


def init():
  c, is_pg = get_conn()
  cur = c.cursor()
  try:
    if is_pg:
      for stmt in SCHEMA_PG.strip().split(';'):
        if stmt.strip():
          cur.execute(stmt)
    else:
      cur.executescript(SCHEMA_SQLITE)
    c.commit()
    cur.execute('select count(*) from championships')
    if not cur.fetchone()[0]:
      p = os.path.join(B, 'seed.json')
      if os.path.exists(p):
        save_state(json.load(open(p, encoding='utf-8')))
  finally:
    cur.close()
    c.close()


init()


def admin():
  return bool(session.get('admin'))


@app.route('/')
def index():
  return send_from_directory(os.path.join(B, 'static'), 'index.html')


@app.route('/uploads/<path:f>')
def uploads(f):
  return send_from_directory(UP, f)


@app.route('/api/state')
def state():
  return jsonify(get_state(admin()))


@app.route('/api/me')
def me():
  return jsonify(admin=admin())


@app.route('/api/login', methods=['POST'])
def login():
  if (request.get_json(silent=True) or {}).get('p') == PWD:
    session['admin'] = True
    return jsonify(ok=True)
  return jsonify(ok=False), 401


@app.route('/api/save', methods=['POST'])
def save():
  if not admin():
    return jsonify(ok=False), 401
  save_state(request.get_json(force=True))
  return jsonify(ok=True)


@app.route('/api/upload', methods=['POST'])
def upload():
  if not admin():
    return jsonify(ok=False), 401
  f = request.files['f']
  ext = os.path.splitext(f.filename)[1].lower()
  if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.mp4', '.mov'):
    return jsonify(ok=False), 400
  n = uuid.uuid4().hex + ext
  f.save(os.path.join(UP, n))
  return jsonify(ok=True, url='/uploads/' + n)


app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
if __name__ == '__main__':
  app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
import sqlite3, os
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-in-production')
DB = os.environ.get('DATABASE_PATH', 'fuel.db')
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
MAX_AGE_HOURS = 6

DEMO_STATIONS = [
    ('Puma Area 3', 'Lilongwe', -13.9839, 33.7741, '0999 111 222'),
    ('Total Capital Hill', 'Lilongwe', -13.9626, 33.7743, '0999 333 444'),
    ('Engen Area 18', 'Lilongwe', -13.9400, 33.7800, '0999 555 666'),
    ('Gulf M1 Road', 'Lilongwe', -13.9700, 33.7600, '0999 777 888'),
    ('Puma Chichiri', 'Blantyre', -15.7861, 35.0053, '0888 111 222'),
    ('Total Ginnery Corner', 'Blantyre', -15.8000, 35.0167, '0888 333 444'),
    ('Puma Mzuzu', 'Mzuzu', -11.4580, 34.0200, '0877 111 222'),
]

# Keep official prices editable through environment variables; do not hard-code a claim of current MERA prices.
DEFAULT_PRICES = {'Petrol': 0, 'Diesel': 0, 'Paraffin': 0, 'LPG': 0}

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    c = db()
    c.execute('''CREATE TABLE IF NOT EXISTS stations (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL,
        lat REAL NOT NULL, lon REAL NOT NULL, contact TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY, station_id INTEGER NOT NULL, fuel_type TEXT NOT NULL,
        price INTEGER NOT NULL, status TEXT NOT NULL, queue TEXT NOT NULL,
        photo TEXT, report_time TEXT NOT NULL, verified INTEGER DEFAULT 0,
        FOREIGN KEY(station_id) REFERENCES stations(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL)''')
    if c.execute('SELECT COUNT(*) FROM stations').fetchone()[0] == 0:
        c.executemany('INSERT INTO stations(name,city,lat,lon,contact) VALUES (?,?,?,?,?)', DEMO_STATIONS)
    if c.execute('SELECT COUNT(*) FROM admins').fetchone()[0] == 0:
        c.execute('INSERT INTO admins(username,password) VALUES (?,?)',
                  (os.environ.get('ADMIN_USERNAME', 'admin'), os.environ.get('ADMIN_PASSWORD', 'change-me')))
    c.commit(); c.close()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return redirect(url_for('login', next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def fresh_reports(conn):
    cutoff = datetime.now() - timedelta(hours=MAX_AGE_HOURS)
    return conn.execute('''SELECT r.*, s.name, s.city FROM reports r JOIN stations s ON r.station_id=s.id
                           WHERE r.verified=1 AND r.report_time >= ? ORDER BY r.report_time DESC''', (cutoff,)).fetchall()

def price_table():
    return {k: int(os.environ.get('PRICE_'+k.upper(), v)) for k,v in DEFAULT_PRICES.items()}

@app.route('/')
def home():
    city = request.args.get('city', '')
    fuel = request.args.get('fuel', '')
    conn = db()
    stations = conn.execute('SELECT * FROM stations ORDER BY city,name').fetchall()
    reports = fresh_reports(conn)
    latest = {}
    for r in reports:
        key = (r['station_id'], r['fuel_type'])
        if key not in latest: latest[key] = r
    counts = {'Available':0, 'Low':0, 'Out':0}
    for r in reports:
        if r['fuel_type'] == fuel or not fuel:
            counts[r['status']] = counts.get(r['status'],0)+1
    conn.close()
    return render_template('index.html', stations=stations, latest=latest, counts=counts,
                           cities=sorted({s['city'] for s in stations}), city=city, fuel=fuel,
                           last_update=datetime.now().strftime('%d %b %Y %H:%M'))

@app.route('/report', methods=['GET','POST'])
def report():
    conn = db(); stations = conn.execute('SELECT * FROM stations ORDER BY city,name').fetchall()
    if request.method == 'POST':
        data = request.form
        photo = request.files.get('photo'); filename = None
        if photo and photo.filename:
            filename = secure_filename(photo.filename)
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            photo.save(os.path.join(UPLOAD_FOLDER, filename))
        conn.execute('''INSERT INTO reports(station_id,fuel_type,price,status,queue,photo,report_time)
                        VALUES (?,?,?,?,?,?,?)''', (data['station_id'],data['fuel_type'],data['price'],
                        data['status'],data['queue'],filename,datetime.now().isoformat(timespec='minutes')))
        conn.commit(); conn.close()
        flash('Zikomo! Report submitted and is waiting for verification.')
        return redirect(url_for('home'))
    conn.close(); return render_template('report.html', stations=stations)

@app.route('/stations')
def stations():
    city = request.args.get('city','')
    conn = db()
    rows = conn.execute('SELECT * FROM stations WHERE city LIKE ? ORDER BY city,name', ('%'+city+'%',)).fetchall()
    conn.close(); return render_template('stations.html', stations=rows, city=city)

@app.route('/prices')
def prices():
    return render_template('prices.html', prices=price_table(), date=datetime.now().strftime('%d %b %Y'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        c=db(); admin=c.execute('SELECT * FROM admins WHERE username=? AND password=?',
                                (request.form['username'],request.form['password'])).fetchone(); c.close()
        if admin:
            session['admin']=True; return redirect(request.args.get('next') or url_for('admin'))
        flash('Invalid admin credentials.')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin',None); return redirect(url_for('home'))

@app.route('/admin')
@admin_required
def admin():
    c=db(); pending=c.execute('''SELECT r.*,s.name,s.city FROM reports r JOIN stations s ON r.station_id=s.id
                                WHERE r.verified=0 ORDER BY r.report_time DESC''').fetchall(); c.close()
    return render_template('admin.html', pending=pending)

@app.route('/verify/<int:id>')
@admin_required
def verify(id):
    c=db(); c.execute('UPDATE reports SET verified=1 WHERE id=?',(id,)); c.commit(); c.close()
    return redirect(url_for('admin'))

@app.route('/reject/<int:id>')
@admin_required
def reject(id):
    c=db(); c.execute('DELETE FROM reports WHERE id=? AND verified=0',(id,)); c.commit(); c.close()
    return redirect(url_for('admin'))

@app.route('/health')
def health(): return {'status':'ok','service':'Pali Mafuta Fuel Tracker'}

if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True); init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT',5000)), debug=os.environ.get('FLASK_DEBUG')=='1')

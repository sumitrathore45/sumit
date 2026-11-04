import os, sqlite3
from functools import wraps
from datetime import date
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, session, flash, g

BASE=os.path.dirname(os.path.abspath(__file__))
app=Flask(__name__); app.secret_key=os.environ.get('FPS_SECRET_KEY','change-this-secret-before-deployment')
DB=os.path.join(BASE,'fps_accsoft.db'); UPLOAD=os.path.join(BASE,'static','uploads')
os.makedirs(UPLOAD,exist_ok=True)
ADMIN_MOBILE='9753285462'; ADMIN_PASSWORD='@sumit321'

def conn():
    if 'db' not in g:
        g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
    return g.db
@app.teardown_appcontext
def close_db(e=None):
    d=g.pop('db',None)
    if d: d.close()
def init_db():
    d=sqlite3.connect(DB); d.execute('PRAGMA foreign_keys=ON')
    d.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL, must_change INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS classes(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, faculty_id INTEGER, FOREIGN KEY(faculty_id) REFERENCES users(id) ON DELETE SET NULL);
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, roll TEXT UNIQUE NOT NULL, name TEXT NOT NULL, class_id INTEGER, mobile TEXT, email TEXT, photo TEXT, FOREIGN KEY(class_id) REFERENCES classes(id) ON DELETE SET NULL);
    CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, day TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Present','Absent')), marked_by INTEGER, UNIQUE(student_id,day), FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE, FOREIGN KEY(marked_by) REFERENCES users(id) ON DELETE SET NULL);
    CREATE TABLE IF NOT EXISTS fees(id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL, amount REAL NOT NULL, paid REAL DEFAULT 0, note TEXT, FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE);
    ''')
    row=d.execute("SELECT id FROM users WHERE role='admin'").fetchone()
    if not row: d.execute('INSERT INTO users(username,password,role,must_change) VALUES(?,?,?,0)',(ADMIN_MOBILE,generate_password_hash(ADMIN_PASSWORD),'admin'))
    else: d.execute('UPDATE users SET username=?,password=?,must_change=0 WHERE role=\'admin\'',(ADMIN_MOBILE,generate_password_hash(ADMIN_PASSWORD)))
    d.commit(); d.close()
def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def inner(*a,**kw):
            if not session.get('uid'): return redirect(url_for('login'))
            if roles and session.get('role') not in roles: return redirect(url_for('home'))
            if session.get('must_change') and request.endpoint!='change_password': return redirect(url_for('change_password'))
            return fn(*a,**kw)
        return inner
    return deco
def user_login(username,password,role):
    u=conn().execute('SELECT * FROM users WHERE username=? AND role=?',(username,role)).fetchone()
    if u and check_password_hash(u['password'],password):
        session.clear(); session.update(uid=u['id'],username=u['username'],role=u['role'],must_change=u['must_change']); return True
    return False
@app.context_processor
def common(): return {'today':date.today().isoformat()}
@app.route('/')
def home():
    if not session.get('uid'): return redirect(url_for('login'))
    return redirect(url_for({'admin':'admin_dash','faculty':'faculty_dash','student':'student_dash'}[session['role']]))
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        role=request.form.get('role','student'); username=request.form.get('username','').strip(); password=request.form.get('password','')
        if role in ('admin','faculty','student') and user_login(username,password,role): return redirect(url_for('home'))
        flash('Login details sahi nahi hain.','error')
    return render_template('login.html')
@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login'))
@app.route('/change-password',methods=['GET','POST'])
@login_required('admin','faculty','student')
def change_password():
    if request.method=='POST':
        old=request.form.get('old',''); new=request.form.get('new',''); confirm=request.form.get('confirm','')
        u=conn().execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone()
        if not check_password_hash(u['password'],old): flash('Current password galat hai.','error')
        elif len(new)<6: flash('Password kam se kam 6 characters ka rakhein.','error')
        elif new!=confirm: flash('New passwords match nahi karte.','error')
        else:
            conn().execute('UPDATE users SET password=?,must_change=0 WHERE id=?',(generate_password_hash(new),session['uid'])); conn().commit(); session['must_change']=0; flash('Password update ho gaya.','success'); return redirect(url_for('home'))
    return render_template('change_password.html')
@app.route('/admin')
@login_required('admin')
def admin_dash():
    d=conn(); return render_template('admin.html',students=d.execute('SELECT COUNT(*) n FROM students').fetchone()['n'],faculty=d.execute("SELECT COUNT(*) n FROM users WHERE role='faculty'").fetchone()['n'],classes=d.execute('SELECT COUNT(*) n FROM classes').fetchone()['n'],fees=d.execute('SELECT COALESCE(SUM(amount-paid),0) n FROM fees').fetchone()['n'])
@app.route('/admin/classes',methods=['GET','POST'])
@login_required('admin')
def classes():
    d=conn()
    if request.method=='POST':
        name=request.form.get('name','').strip(); fid=request.form.get('faculty_id') or None
        try: d.execute('INSERT INTO classes(name,faculty_id) VALUES(?,?)',(name,fid)); d.commit(); flash('Class saved.','success')
        except sqlite3.IntegrityError: flash('Class already exists.','error')
        return redirect(url_for('classes'))
    return render_template('classes.html',classes=d.execute('SELECT c.*,u.username faculty FROM classes c LEFT JOIN users u ON c.faculty_id=u.id ORDER BY c.name').fetchall(),faculty=d.execute("SELECT * FROM users WHERE role='faculty'").fetchall())
@app.route('/admin/faculty',methods=['GET','POST'])
@login_required('admin')
def faculty():
    d=conn()
    if request.method=='POST':
        username=request.form['username'].strip(); password=request.form['password']
        try: d.execute('INSERT INTO users(username,password,role,must_change) VALUES(?,?,\'faculty\',1)',(username,generate_password_hash(password))); d.commit(); flash('Faculty account created.','success')
        except sqlite3.IntegrityError: flash('Faculty ID already exists.','error')
        return redirect(url_for('faculty'))
    return render_template('faculty.html',faculty=d.execute("SELECT * FROM users WHERE role='faculty'").fetchall())
@app.route('/admin/students',methods=['GET','POST'])
@login_required('admin')
def students():
    d=conn()
    if request.method=='POST':
        roll=request.form['roll'].strip(); name=request.form['name'].strip(); cid=request.form.get('class_id') or None
        try:
            d.execute('INSERT INTO students(roll,name,class_id,mobile,email) VALUES(?,?,?,?,?)',(roll,name,cid,request.form.get('mobile'),request.form.get('email')))
            d.execute('INSERT INTO users(username,password,role,must_change) VALUES(?,?,\'student\',1)',(roll,generate_password_hash(roll))); d.commit(); flash('Student add hua. Student login username/password dono roll number hain.','success')
        except sqlite3.IntegrityError: flash('Roll number pehle se use ho raha hai.','error')
        return redirect(url_for('students'))
    return render_template('students.html',students=d.execute('SELECT s.*,c.name class_name FROM students s LEFT JOIN classes c ON c.id=s.class_id ORDER BY s.roll').fetchall(),classes=d.execute('SELECT * FROM classes').fetchall())
@app.route('/admin/student/<int:sid>/delete',methods=['POST'])
@login_required('admin')
def delete_student(sid):
    d=conn(); s=d.execute('SELECT roll FROM students WHERE id=?',(sid,)).fetchone()
    if s: d.execute('DELETE FROM students WHERE id=?',(sid,)); d.execute("DELETE FROM users WHERE username=? AND role='student'",(s['roll'],)); d.commit()
    return redirect(url_for('students'))
@app.route('/admin/fees',methods=['GET','POST'])
@login_required('admin')
def fees():
    d=conn()
    if request.method=='POST':
        d.execute('INSERT INTO fees(student_id,amount,paid,note) VALUES(?,?,?,?)',(request.form['student_id'],float(request.form['amount']),float(request.form.get('paid') or 0),request.form.get('note',''))); d.commit(); flash('Fee record saved.','success'); return redirect(url_for('fees'))
    return render_template('fees.html',students=d.execute('SELECT * FROM students ORDER BY roll').fetchall(),fees=d.execute('SELECT f.*,s.name,s.roll FROM fees f JOIN students s ON s.id=f.student_id ORDER BY f.id DESC').fetchall())
@app.route('/faculty')
@login_required('faculty')
def faculty_dash():
    d=conn(); cls=d.execute('SELECT * FROM classes WHERE faculty_id=?',(session['uid'],)).fetchall()
    return render_template('faculty_dash.html',classes=cls)
@app.route('/faculty/class/<int:cid>',methods=['GET','POST'])
@login_required('faculty')
def mark_attendance(cid):
    d=conn(); c=d.execute('SELECT * FROM classes WHERE id=? AND faculty_id=?',(cid,session['uid'])).fetchone()
    if not c: return 'Access denied',403
    day=request.values.get('day',date.today().isoformat())
    if request.method=='POST':
        for s in d.execute('SELECT id FROM students WHERE class_id=?',(cid,)).fetchall():
            status=request.form.get('s'+str(s['id']))
            if status in ('Present','Absent'): d.execute("INSERT INTO attendance(student_id,day,status,marked_by) VALUES(?,?,?,?) ON CONFLICT(student_id,day) DO UPDATE SET status=excluded.status,marked_by=excluded.marked_by",(s['id'],day,status,session['uid']))
        d.commit(); flash('Attendance save ho gayi.','success'); return redirect(url_for('mark_attendance',cid=cid,day=day))
    students=d.execute('SELECT s.*,a.status FROM students s LEFT JOIN attendance a ON a.student_id=s.id AND a.day=? WHERE s.class_id=? ORDER BY s.roll',(day,cid)).fetchall()
    return render_template('mark_attendance.html',classroom=c,students=students,day=day)
@app.route('/student')
@login_required('student')
def student_dash():
    d=conn(); s=d.execute('SELECT s.*,c.name class_name FROM students s LEFT JOIN classes c ON c.id=s.class_id WHERE s.roll=?',(session['username'],)).fetchone()
    if not s: return 'Student profile missing',404
    att=d.execute('SELECT day,status FROM attendance WHERE student_id=? ORDER BY day DESC',(s['id'],)).fetchall(); fees=d.execute('SELECT * FROM fees WHERE student_id=?',(s['id'],)).fetchall()
    total=len(att); present=sum(1 for a in att if a['status']=='Present'); pct=round(present*100/total,1) if total else 0
    return render_template('student_dash.html',student=s,attendance=att,fees=fees,pct=pct)
@app.route('/student/photo',methods=['POST'])
@login_required('student')
def student_photo():
    f=request.files.get('photo')
    if not f or not f.filename: flash('Photo select karein.','error'); return redirect(url_for('student_dash'))
    ext=os.path.splitext(secure_filename(f.filename))[1].lower()
    if ext not in ('.png','.jpg','.jpeg','.webp'): flash('JPG, PNG ya WEBP photo upload karein.','error'); return redirect(url_for('student_dash'))
    d=conn(); s=d.execute('SELECT id FROM students WHERE roll=?',(session['username'],)).fetchone(); name=f"student_{s['id']}{ext}"; f.save(os.path.join(UPLOAD,name)); d.execute('UPDATE students SET photo=? WHERE id=?',(name,s['id'])); d.commit(); flash('Profile photo update ho gayi.','success'); return redirect(url_for('student_dash'))
if __name__=='__main__':
    init_db(); app.run(debug=True)

from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_babel import Babel, gettext as _, lazy_gettext as _l
import sqlite3
from datetime import datetime, date, timedelta
from dateutil.relativedelta import relativedelta
import os

app = Flask(__name__)
app.config['BABEL_DEFAULT_LOCALE'] = 'en'
app.config['LANGUAGES'] = {
    'en': 'English',
    'de': 'Deutsch'
}


def get_locale():
    # priority: querystring ?lang=de -> session -> header
    lang = request.args.get('lang')
    if lang and lang in app.config['LANGUAGES']:
        session['lang'] = lang
        return lang
    return session.get('lang', request.accept_languages.best_match(app.config['LANGUAGES'].keys()))

# Initialize Babel with locale selector
babel = Babel(app, locale_selector=get_locale)

@app.route('/set_language/<lang_code>')
def set_language(lang_code):
    if lang_code in app.config['LANGUAGES']:
        session['lang'] = lang_code
        flash(_('Language changed.'), 'success')
    else:
        flash(_('Unsupported language.'), 'warning')
    return redirect(request.referrer or url_for('index'))
app.secret_key = "secret123"
DB_FILE = "jobs.db"

# DB Helpers
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
   # Cleaners table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS cleaners (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL
    )""")
   # Jobs table
    cur.execute("""
   CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        client TEXT,
        description TEXT,
        pay_rate REAL,
       cleaner_id INTEGER,
        date TEXT,
        FOREIGN KEY (cleaner_id) REFERENCES cleaners (id)
    )""")
    conn.commit()
    conn.close()

#def get_db():
#    conn = sqlite3.connect(DB_FILE)
#    conn.row_factory = sqlite3.Row
#    return conn

#def init_db():
#    if not os.path.exists(DB_FILE):
#        conn = get_db()
#        conn.execute('''
#            CREATE TABLE cleaners (
#                id INTEGER PRIMARY KEY AUTOINCREMENT,
#                name TEXT NOT NULL,
#                phone TEXT,
#                rate_per_hour REAL NOT NULL
#            )
#        ''')
#        conn.execute('''
#            CREATE TABLE jobs (
#                id INTEGER PRIMARY KEY AUTOINCREMENT,
#                date TEXT NOT NULL,
#                client_name TEXT NOT NULL,
#                location TEXT NOT NULL,
#                job_type TEXT,
#                notes TEXT,
#                hours REAL NOT NULL,
#                rate REAL NOT NULL,
#                cleaner_id INTEGER,
#                FOREIGN KEY(cleaner_id) REFERENCES cleaners(id)
#            )
#        ''')
#        conn.commit()
#        conn.close()

# Repeat dates generator
def generate_repeat_dates(rule):
    today = date.today()
    end_date = today + timedelta(days=60)
    dates = []

    if rule == "weekly_monday":
        weekday = 0
        dates = [today + timedelta(days=i)
                 for i in range((end_date - today).days + 1)
                 if (today + timedelta(days=i)).weekday() == weekday]

    elif rule == "weekly_mon_thu":
        weekdays = {0, 3}
        dates = [today + timedelta(days=i)
                 for i in range((end_date - today).days + 1)
                 if (today + timedelta(days=i)).weekday() in weekdays]

    elif rule == "first_third_wed":
        weekday = 2
        for month_offset in range(0, 3):
            month_start = (today.replace(day=1) + relativedelta(months=month_offset))
            wednesdays = [month_start + timedelta(days=i)
                          for i in range(31)
                          if (month_start + timedelta(days=i)).weekday() == weekday
                          and (month_start + timedelta(days=i)).month == month_start.month]
            if len(wednesdays) >= 3:
                dates.append(wednesdays[0])
                dates.append(wednesdays[2])

    return [d.strftime("%Y-%m-%d") for d in dates]

#@app.route("/")
#def index():
#    conn = get_db()
#    jobs = conn.execute("""
#        SELECT jobs.*, cleaners.name as cleaner_name
#        FROM jobs
#        LEFT JOIN cleaners ON cleaners.id = jobs.cleaner_id
#        ORDER BY date
#    """).fetchall()
#    conn.close()
#    return render_template("index.html", jobs=jobs)

@app.route("/")
def index():
    conn = get_db()
    jobs = conn.execute("""
        SELECT jobs.*, cleaners.name AS cleaner_name
        FROM jobs
        LEFT JOIN cleaners ON jobs.cleaner_id = cleaners.id
        ORDER BY jobs.date DESC
    """).fetchall()
    cleaners = conn.execute("SELECT * FROM cleaners ORDER BY name").fetchall()

    # Calculate totals
    totals_query = '''
        SELECT
            COUNT(jobs.id) AS total_jobs,
            SUM(jobs.pay_rate) AS total_pay
        FROM jobs
    '''
    totals = conn.execute(totals_query).fetchone()
    conn.close()

    total_jobs = totals['total_jobs'] or 0

    total_pay = float(totals['total_pay'] or 0)

    return render_template(
        'index.html',
        jobs=jobs,
        total_jobs=total_jobs,
        total_pay=total_pay
    )

    conn.close()
    return render_template("index.html", jobs=jobs, cleaners=cleaners, filter_start=None, filter_end=None, filter_cleaner='all')


@app.route("/jobs/add", methods=["GET", "POST"])
def add_job():
    conn = get_db()
    cleaners = conn.execute("SELECT * FROM cleaners").fetchall()
    jobs = conn.execute("SELECT * FROM jobs").fetchall()
    conn.close()

    if request.method == "POST":
        job_id = request.form["job_id"]
        cleaner_ids = request.form.getlist("cleaner_ids")
        selected_dates = request.form.get("dates", "").split(",")
        repeat_rule = request.form.get("repeat_rule")

        if repeat_rule:
            selected_dates = generate_repeat_dates(repeat_rule)

        conn = get_db()
        cur = conn.cursor()

        job_template = cur.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

        for date_str in selected_dates:
            if not date_str.strip():
                continue
            job_date = date_str.strip()
            for cleaner_id in cleaner_ids:
                cur.execute("""
                    INSERT INTO jobs (title, client, description, pay_rate, cleaner_id, date)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    job_template["title"],
                    job_template["client"],
                    job_template["description"],
                    job_template["pay_rate"],
                    cleaner_id,
                    job_date
                ))

        conn.commit()
        conn.close()
        flash("Bulk jobs added successfully!", "success")
        return redirect(url_for("index"))

    return render_template("bulk_add_jobs.html", jobs=jobs, cleaners=cleaners)


@app.route("/jobs/create", methods=["GET", "POST"])
def create_job():
    # Fetch cleaners for the dropdown (optional assignment)
    conn = get_db()
    cleaners = conn.execute("SELECT * FROM cleaners ORDER BY name").fetchall()
    conn.close()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        client = request.form.get("client", "").strip()
        description = request.form.get("description", "").strip()
        date_val = request.form.get("date", "").strip()
        cleaner_id_raw = request.form.get("cleaner_id", "").strip()
        pay_rate_raw = request.form.get("pay_rate", "").strip()

        # Validate required fields
        if not title:
            flash("Title is required.", "danger")
            return redirect(url_for("create_job"))
        if not date_val:
            flash("Date is required.", "danger")
            return redirect(url_for("create_job"))

        # Optional numeric field
        try:
            pay_rate = float(pay_rate_raw) if pay_rate_raw != "" else None
        except ValueError:
            flash("Pay rate must be a number.", "danger")
            return redirect(url_for("create_job"))

        # Optional cleaner
        cleaner_id = int(cleaner_id_raw) if cleaner_id_raw else None

        conn = get_db()
        conn.execute("""
            INSERT INTO jobs (title, client, description, pay_rate, cleaner_id, date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (title, client, description, pay_rate, cleaner_id, date_val))
        conn.commit()
        conn.close()

        flash("Job created successfully!", "success")
        return redirect(url_for("index"))

    # GET: render form
    return render_template("create_job.html", cleaners=cleaners)

@app.route("/jobs/delete/<int:job_id>", methods=["POST"])
def delete_job(job_id):
    conn = get_db()
    conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()
    flash("Job deleted successfully!", "success")
    return redirect(url_for("index"))


# app.py
#from flask import Flask
#app = Flask(__name__)

# Define custom filter
@app.template_filter('currency')
def currency_format(value):
    """Format a number as currency with 2 decimal places and a $ sign."""
    try:
        return "€{:,.2f}".format(float(value))
    except (ValueError, TypeError):
        return value

@app.route('/cleaners/add', methods=['GET', 'POST'])
def add_cleaner():
    if request.method == 'POST':
        name = request.form['name'].strip()
        phone = request.form.get('phone','').strip()
        try:
            rate = float(request.form['rate'])
        except ValueError:
            flash('Rate must be a number.', 'danger')
            return redirect(url_for('add_cleaner'))

        conn = get_db()
        conn.execute('INSERT INTO cleaners (name, phone, rate_per_hour) VALUES (?, ?, ?)', (name, phone, rate))
        conn.commit()
        conn.close()
        flash('Cleaner added.', 'success')
        return redirect(url_for('index'))
    return render_template('add_cleaner.html')

@app.route('/cleaners/<int:cid>/edit', methods=['GET','POST'])
def edit_cleaner(cid):
    conn = get_db()
    cleaner = conn.execute('SELECT * FROM cleaners WHERE id = ?', (cid,)).fetchone()
    if not cleaner:
        conn.close()
        flash('Cleaner not found.', 'warning')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name'].strip()
        phone = request.form.get('phone','').strip()
        try:
            rate = float(request.form['rate'])
        except ValueError:
            flash('Rate must be a number.', 'danger')
            return redirect(url_for('edit_cleaner', cid=cid))
        conn.execute('UPDATE cleaners SET name=?, phone=?, rate_per_hour=? WHERE id=?', (name, phone, rate, cid))
        conn.commit()
        conn.close()
        flash('Cleaner updated.', 'success')
        return redirect(url_for('index'))

    conn.close()
    return render_template('edit_cleaner.html', cleaner=cleaner)

@app.route('/cleaners/<int:cid>/delete', methods=['POST'])
def delete_cleaner(cid):
    conn = get_db()
    conn.execute('DELETE FROM cleaners WHERE id = ?', (cid,))
    conn.commit()
    conn.close()
    flash('Cleaner deleted (any jobs remain but will show unassigned).', 'info')
    return redirect(url_for('index'))

@app.route('/cleaners')
def cleaners():
    conn = get_db()
    cleaners_list = conn.execute('SELECT * FROM cleaners').fetchall()
    conn.close()
    return render_template('cleaners.html', cleaners=cleaners_list)


@app.route('/report', methods=['GET'])
def report():
    start = request.args.get('start_date')
    end = request.args.get('end_date')
    cleaner_id = request.args.get('cleaner_id', 'all')
    export = request.args.get('export')  # 'csv' or 'excel'

    conn = get_db()
    cleaners = conn.execute('SELECT * FROM cleaners ORDER BY name').fetchall()

    params = []
    conds = []
    if start:
        conds.append('date(jobs.date) >= date(?)')
        params.append(start)
    if end:
        conds.append('date(jobs.date) <= date(?)')
        params.append(end)
    if cleaner_id and cleaner_id != 'all':
        conds.append('cleaner_id = ?')
        params.append(cleaner_id)

    where_clause = (' WHERE ' + ' AND '.join(conds)) if conds else ''

    query = f'''
        SELECT cleaners.id AS cleaner_id, cleaners.name AS cleaner_name,
               SUM(jobs.hours) AS total_hours, SUM(jobs.hours * jobs.rate) AS total_pay, COUNT(jobs.id) AS job_count
        FROM jobs
        LEFT JOIN cleaners ON jobs.cleaner_id = cleaners.id
        {where_clause}
        GROUP BY cleaners.id
        ORDER BY cleaners.name
    '''

    rows = conn.execute(query, params).fetchall()
    conn.close()

    # Convert to list of dicts
    data = []
    for r in rows:
        data.append({
            'cleaner_id': r['cleaner_id'],
            'cleaner_name': r['cleaner_name'] or 'Unassigned',
            'total_hours': float(r['total_hours'] or 0),
            'total_pay': float(r['total_pay'] or 0),
            'job_count': int(r['job_count'] or 0)
        })

    # Export if requested
    if export in ('csv', 'excel'):
        if export == 'csv':
            si = io.StringIO()
            cw = csv.writer(si)
            cw.writerow(['Cleaner ID','Cleaner Name','Total Hours','Total Pay','Job Count'])
            for d in data:
                cw.writerow([d['cleaner_id'], d['cleaner_name'], d['total_hours'], f"{d['total_pay']:.2f}", d['job_count']])
            mem = io.BytesIO(si.getvalue().encode('utf-8'))
            mem.seek(0)
            return send_file(mem, download_name='payment_report.csv', as_attachment=True, mimetype='text/csv')
        else:
            if pd is None:
                flash('Pandas not installed - cannot export to Excel. Install pandas and openpyxl.', 'danger')
                return redirect(url_for('report'))

            df = pd.DataFrame(data)
            mem = io.BytesIO()
            with pd.ExcelWriter(mem, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='report')
            mem.seek(0)
            return send_file(mem, download_name='payment_report.xlsx', as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

    return render_template('report.html', cleaners=cleaners, data=data, filter_start=start, filter_end=end, filter_cleaner=cleaner_id)



if __name__ == "__main__":
    init_db()
    # Demo data
    conn = get_db()
    if conn.execute("SELECT COUNT(*) FROM cleaners").fetchone()[0] == 0:
        conn.executemany("INSERT INTO cleaners (name) VALUES (?)", [("Sarah",), ("Mike",), ("John",)])
        conn.execute("""
            INSERT INTO jobs (title, client, description, pay_rate, cleaner_id, date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("Clean Office A", "Client X", "Weekly cleaning", 50, 1, date.today().strftime("%Y-%m-%d")))
        conn.commit()
    conn.close()
    app.run(debug=True)


from flask import Flask, render_template, request, redirect, session, flash, jsonify
import sqlite3
from datetime import datetime, timedelta
import os
from werkzeug.security import generate_password_hash, check_password_hash

print("Running from:", os.getcwd())

app = Flask(__name__)
app.secret_key = "secret123_genz_mail_2026"


# ================= DB CONNECTION =================
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    # Add scheduled_at column if not exists
    try:
        conn.execute("ALTER TABLE mails ADD COLUMN scheduled_at TEXT DEFAULT NULL")
        conn.commit()
    except:
        pass
    # Add attachment column if not exists
    try:
        conn.execute("ALTER TABLE mails ADD COLUMN attachment TEXT DEFAULT NULL")
        conn.commit()
    except:
        pass
    conn.close()


init_db()


# ================= LOGIN =================
@app.route('/', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect('/inbox')
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=?", (u,)
        ).fetchone()
        conn.close()

        if user:
            # Support both hashed and plain passwords (migration-safe)
            stored_pw = user['password']
            if stored_pw.startswith('pbkdf2:') or stored_pw.startswith('scrypt:'):
                valid = check_password_hash(stored_pw, p)
            else:
                valid = (stored_pw == p)

            if valid:
                session['user'] = u
                return redirect('/inbox')

        flash("Wrong credentials 😕")

    return render_template('login.html')


# ================= REGISTER =================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        u = request.form['username'].strip()
        p = request.form['password']

        if len(u) < 3:
            flash("Username too short 😐")
        elif len(p) < 4:
            flash("Password too short 😐")
        else:
            try:
                conn = get_db()
                conn.execute(
                    "INSERT INTO users (username, password) VALUES (?,?)",
                    (u, generate_password_hash(p))
                )
                conn.commit()
                conn.close()
                flash("Account created ✔️ Login now!")
                return redirect('/')
            except:
                flash("Username already taken 😐")

    return render_template('register.html')


# ================= INBOX =================
@app.route('/inbox')
def inbox():
    if 'user' not in session:
        return redirect('/')

    search = request.args.get('search', '').strip()
    filter_type = request.args.get('filter', 'all')  # all, unread, read

    conn = get_db()

    base_query = "SELECT * FROM mails WHERE receiver=? AND (scheduled_at IS NULL OR scheduled_at <= ?)"
    params = [session['user'], datetime.now().strftime("%Y-%m-%d %H:%M")]

    if search:
        base_query += " AND (sender LIKE ? OR subject LIKE ? OR message LIKE ?)"
        params += [f"%{search}%", f"%{search}%", f"%{search}%"]

    if filter_type == 'unread':
        base_query += " AND status='unread'"
    elif filter_type == 'read':
        base_query += " AND status='read'"

    base_query += " ORDER BY id DESC"

    mails = conn.execute(base_query, params).fetchall()

    unread_count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE receiver=? AND status='unread'",
        (session['user'],)
    ).fetchone()[0]

    conn.close()

    return render_template('inbox.html', mails=mails, user=session['user'],
                           search=search, filter_type=filter_type, unread_count=unread_count)


# ================= SENT =================
@app.route('/sent')
def sent():
    if 'user' not in session:
        return redirect('/')

    conn = get_db()
    mails = conn.execute(
        "SELECT * FROM mails WHERE sender=? ORDER BY id DESC",
        (session['user'],)
    ).fetchall()
    conn.close()

    return render_template('sent.html', mails=mails, user=session['user'])


# ================= SEND MAIL =================
@app.route('/send', methods=['GET', 'POST'])
def send():
    if 'user' not in session:
        return redirect('/')

    if request.method == 'POST':
        r = request.form['receiver'].strip()
        m = request.form['message'].strip()
        subject = request.form.get('subject', '').strip()
        attachment = request.form.get('attachment', '').strip()
        schedule_str = request.form.get('schedule_at', '').strip()

        if not r or not m:
            flash("Fields cannot be empty 😕")
        else:
            conn = get_db()
            # Check if receiver exists
            receiver_exists = conn.execute(
                "SELECT id FROM users WHERE username=?", (r,)
            ).fetchone()

            if not receiver_exists:
                flash(f"User '{r}' doesn't exist 😕")
                conn.close()
            else:
                time_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                scheduled_at = schedule_str if schedule_str else None

                conn.execute("""
                    INSERT INTO mails (sender, receiver, subject, message, time, status, starred, scheduled_at, attachment)
                    VALUES (?,?,?,?,?,?,?,?,?)
                """, (
                    session['user'], r,
                    subject if subject else "No Subject",
                    m, time_str, "unread", 0,
                    scheduled_at,
                    attachment if attachment else None
                ))
                conn.commit()
                conn.close()

                if scheduled_at:
                    flash(f"Mail scheduled for {scheduled_at} 🕐")
                else:
                    flash("Mail sent 🚀")

    # Get all users for autocomplete
    conn = get_db()
    users = conn.execute("SELECT username FROM users WHERE username!=?", (session['user'],)).fetchall()
    conn.close()

    now_str = datetime.now().strftime("%Y-%m-%dT%H:%M")
    return render_template('send.html', user=session['user'], users=[u['username'] for u in users], now_str=now_str)


# ================= DELETE =================
@app.route('/delete/<int:id>')
def delete(id):
    if 'user' not in session:
        return redirect('/')

    conn = get_db()
    conn.execute("""
        DELETE FROM mails WHERE id=? AND (sender=? OR receiver=?)
    """, (id, session['user'], session['user']))
    conn.commit()
    conn.close()

    return redirect(request.referrer or '/inbox')


# ================= BULK DELETE =================
@app.route('/bulk_delete', methods=['POST'])
def bulk_delete():
    if 'user' not in session:
        return redirect('/')

    ids = request.form.getlist('mail_ids')
    if ids:
        conn = get_db()
        for mail_id in ids:
            conn.execute("""
                DELETE FROM mails WHERE id=? AND (sender=? OR receiver=?)
            """, (mail_id, session['user'], session['user']))
        conn.commit()
        conn.close()
        flash(f"Deleted {len(ids)} mail(s) 🗑")

    return redirect('/inbox')


# ================= BULK MARK READ =================
@app.route('/bulk_read', methods=['POST'])
def bulk_read():
    if 'user' not in session:
        return redirect('/')

    ids = request.form.getlist('mail_ids')
    if ids:
        conn = get_db()
        for mail_id in ids:
            conn.execute("UPDATE mails SET status='read' WHERE id=? AND receiver=?",
                         (mail_id, session['user']))
        conn.commit()
        conn.close()
        flash(f"Marked {len(ids)} as read ✔")

    return redirect('/inbox')


# ================= MARK AS READ =================
@app.route('/read/<int:id>')
def mark_read(id):
    conn = get_db()
    conn.execute("UPDATE mails SET status='read' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect('/inbox')


# ================= STAR =================
@app.route('/star/<int:id>')
def star_mail(id):
    conn = get_db()
    conn.execute("""
        UPDATE mails SET starred = CASE WHEN starred=0 THEN 1 ELSE 0 END WHERE id=?
    """, (id,))
    conn.commit()
    conn.close()
    return redirect(request.referrer or '/inbox')


# ================= STARRED =================
@app.route('/starred')
def starred():
    if 'user' not in session:
        return redirect('/')

    conn = get_db()
    mails = conn.execute("""
        SELECT * FROM mails WHERE (receiver=? OR sender=?) AND starred=1 ORDER BY id DESC
    """, (session['user'], session['user'])).fetchall()
    conn.close()

    return render_template('starred.html', mails=mails, user=session['user'])


# ================= VIEW MAIL =================
@app.route('/mail/<int:id>')
def view_mail(id):
    if 'user' not in session:
        return redirect('/')

    conn = get_db()
    mail = conn.execute("SELECT * FROM mails WHERE id=?", (id,)).fetchone()

    if not mail:
        flash("Mail not found 😕")
        return redirect('/inbox')

    # Mark as read
    conn.execute("UPDATE mails SET status='read' WHERE id=?", (id,))
    conn.commit()

    # Thread logic
    subject = mail['subject'] if mail['subject'] else "No Subject"
    base_subject = subject.replace("Re: ", "").strip()

    thread_mails = conn.execute("""
        SELECT * FROM mails WHERE subject LIKE ? ORDER BY id ASC
    """, (f"%{base_subject}%",)).fetchall()

    conn.close()

    return render_template('view_mail.html', mail=mail,
                           thread_mails=thread_mails, user=session['user'])


# ================= INLINE REPLY (AJAX) =================
@app.route('/reply_inline/<int:id>', methods=['POST'])
def reply_inline(id):
    if 'user' not in session:
        return jsonify({'success': False}), 401

    conn = get_db()
    mail = conn.execute("SELECT * FROM mails WHERE id=?", (id,)).fetchone()

    if not mail:
        return jsonify({'success': False}), 404

    message = request.form.get('message', '').strip()
    if not message:
        return jsonify({'success': False, 'error': 'Empty message'})

    time_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    subject = "Re: " + (mail['subject'] if mail['subject'] else "No Subject")

    conn.execute("""
        INSERT INTO mails (sender, receiver, subject, message, time, status, starred)
        VALUES (?,?,?,?,?,?,?)
    """, (session['user'], mail['sender'], subject, message, time_str, "unread", 0))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'time': time_str, 'message': message})


# ================= REPLY (traditional fallback) =================
@app.route('/reply/<int:id>', methods=['GET', 'POST'])
def reply(id):
    if 'user' not in session:
        return redirect('/')

    conn = get_db()
    mail = conn.execute("SELECT * FROM mails WHERE id=?", (id,)).fetchone()

    if request.method == 'POST':
        message = request.form['message']
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        subject = "Re: " + (mail['subject'] if mail['subject'] else "No Subject")

        conn.execute("""
            INSERT INTO mails (sender, receiver, subject, message, time, status, starred)
            VALUES (?,?,?,?,?,?,?)
        """, (session['user'], mail['sender'], subject, message, time_str, "unread", 0))
        conn.commit()
        conn.close()

        flash("Reply sent 🔥")
        return redirect(f'/mail/{id}')

    conn.close()
    return render_template('reply.html', mail=mail)


# ================= PROFILE =================
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user' not in session:
        return redirect('/')

    conn = get_db()

    if request.method == 'POST':
        bio = request.form.get('bio', '')
        conn.execute("UPDATE users SET bio=? WHERE username=?", (bio, session['user']))
        conn.commit()
        flash("Profile updated ✔")

    bio_row = conn.execute(
        "SELECT bio FROM users WHERE username=?", (session['user'],)
    ).fetchone()
    bio = bio_row["bio"] if bio_row and bio_row["bio"] else ""

    inbox_count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE receiver=?", (session['user'],)
    ).fetchone()[0]

    sent_count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE sender=?", (session['user'],)
    ).fetchone()[0]

    starred_count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE (receiver=? OR sender=?) AND starred=1",
        (session['user'], session['user'])
    ).fetchone()[0]

    unread_count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE receiver=? AND status='unread'",
        (session['user'],)
    ).fetchone()[0]

    # Activity last 7 days
    activity = []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        count = conn.execute(
            "SELECT COUNT(*) FROM mails WHERE (sender=? OR receiver=?) AND time LIKE ?",
            (session['user'], session['user'], f"{day}%")
        ).fetchone()[0]
        activity.append({'day': day[-5:], 'count': count})

    conn.close()

    return render_template('profile.html', user=session['user'], bio=bio,
                           inbox_count=inbox_count, sent_count=sent_count,
                           starred_count=starred_count, unread_count=unread_count,
                           activity=activity)


# ================= NOTIFICATION COUNT (API) =================
@app.route('/api/unread_count')
def unread_count():
    if 'user' not in session:
        return jsonify({'count': 0})
    conn = get_db()
    count = conn.execute(
        "SELECT COUNT(*) FROM mails WHERE receiver=? AND status='unread'",
        (session['user'],)
    ).fetchone()[0]
    conn.close()
    return jsonify({'count': count})


# ================= LOGOUT =================
@app.route('/logout')
def logout():
    session.pop('user', None)
    flash("Logged out successfully 👋")
    return redirect('/')


# ================= RUN =================
if __name__ == '__main__':
    app.run(debug=True)
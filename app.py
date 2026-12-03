import os, sqlite3, csv, io, random, calendar, statistics
from datetime import date, datetime, timedelta
from functools import wraps
from flask import Flask, g, request, session, redirect, render_template, jsonify, Response
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
DB = os.environ.get("EXPENSE_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "expense.db"))
CATS = ["Food", "Shopping", "Transportation", "Education", "Entertainment", "Healthcare", "Bills", "Salary", "Freelancing", "Other"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL, theme TEXT DEFAULT 'light', currency TEXT DEFAULT '₹');
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK(type IN('income','expense')), amount REAL NOT NULL CHECK(amount>0),
  category TEXT NOT NULL, date TEXT NOT NULL, description TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS budgets(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  month TEXT NOT NULL, amount REAL NOT NULL CHECK(amount>0), UNIQUE(user_id, month));
CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL, target REAL NOT NULL CHECK(target>0), saved REAL NOT NULL DEFAULT 0);
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d: d.close()

def init_db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA); c.commit(); c.close()

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if "uid" not in session:
            if request.path.startswith("/api/"): return jsonify(error="Please log in"), 401
            return redirect("/login")
        return f(*a, **k)
    return w

def err(msg, code=400): return jsonify(error=msg), code
def rows(sql, *p): return [dict(r) for r in db().execute(sql, p).fetchall()]
def uid(): return session["uid"]

# ---------- auth ----------
@app.route("/")
@login_required
def index():
    u = db().execute("SELECT name,theme,currency FROM users WHERE id=?", (uid(),)).fetchone()
    return render_template("app.html", user=u, cats=CATS)

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE email=?", (request.form.get("email", "").strip().lower(),)).fetchone()
        if u and check_password_hash(u["password"], request.form.get("password", "")):
            session.clear(); session["uid"] = u["id"]; return redirect("/")
        error = "Incorrect email or password."
    return render_template("login.html", mode="login", error=error)

@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        n, e, p = request.form.get("name", "").strip(), request.form.get("email", "").strip().lower(), request.form.get("password", "")
        if len(n) < 2: error = "Enter your name (at least 2 characters)."
        elif "@" not in e or "." not in e: error = "Enter a valid email address."
        elif len(p) < 6: error = "Password must be at least 6 characters."
        elif db().execute("SELECT 1 FROM users WHERE email=?", (e,)).fetchone(): error = "That email is already registered."
        else:
            cur = db().execute("INSERT INTO users(name,email,password) VALUES(?,?,?)", (n, e, generate_password_hash(p)))
            db().commit(); session.clear(); session["uid"] = cur.lastrowid; return redirect("/")
    return render_template("login.html", mode="register", error=error)

@app.route("/demo")
def demo():
    d = db(); u = d.execute("SELECT id FROM users WHERE email='demo@example.com'").fetchone()
    if not u:
        cur = d.execute("INSERT INTO users(name,email,password) VALUES('Demo User','demo@example.com',?)", (generate_password_hash("demo-" + os.urandom(6).hex()),))
        i = cur.lastrowid; rnd = random.Random(7); today = date.today()
        spend = {"Food": (80, 450), "Shopping": (300, 2500), "Transportation": (50, 400), "Education": (200, 1500),
                 "Entertainment": (150, 900), "Healthcare": (200, 1200), "Bills": (500, 2500)}
        for mo in range(5, -1, -1):
            y, m = today.year, today.month - mo
            while m < 1: m += 12; y -= 1
            d.execute("INSERT INTO transactions(user_id,type,amount,category,date,description) VALUES(?,?,?,?,?,?)", (i, "income", 45000, "Salary", f"{y}-{m:02d}-01", "Monthly salary"))
            if rnd.random() > .4: d.execute("INSERT INTO transactions(user_id,type,amount,category,date,description) VALUES(?,?,?,?,?,?)", (i, "income", rnd.randint(3000, 9000), "Freelancing", f"{y}-{m:02d}-15", "Freelance project"))
            last = today.day if mo == 0 else 28
            for _ in range(14):
                c = rnd.choice(list(spend)); lo, hi = spend[c]
                d.execute("INSERT INTO transactions(user_id,type,amount,category,date,description) VALUES(?,?,?,?,?,?)", (i, "expense", rnd.randint(lo, hi), c, f"{y}-{m:02d}-{rnd.randint(1, max(1, last)):02d}", f"{c} spending"))
            d.execute("INSERT INTO budgets(user_id,month,amount) VALUES(?,?,?)", (i, f"{y}-{m:02d}", 24000))
        d.execute("INSERT INTO transactions(user_id,type,amount,category,date,description) VALUES(?,?,?,?,?,?)", (i, "expense", 18000, "Shopping", today.isoformat(), "New laptop bag & accessories (large purchase)"))
        d.executemany("INSERT INTO goals(user_id,name,target,saved) VALUES(?,?,?,?)", [(i, "Emergency fund", 100000, 42000), (i, "New phone", 60000, 15000)])
        d.commit(); u = {"id": i}
    session.clear(); session["uid"] = u["id"]; return redirect("/")

@app.route("/logout")
def logout():
    session.clear(); return redirect("/login")

# ---------- validation ----------
def clean_tx(j):
    t = j.get("type")
    if t not in ("income", "expense"): raise ValueError("Choose income or expense.")
    try: a = round(float(j.get("amount")), 2)
    except (TypeError, ValueError): raise ValueError("Amount must be a number.")
    if not 0 < a < 1e9: raise ValueError("Amount must be greater than 0.")
    if j.get("category") not in CATS: raise ValueError("Choose a category.")
    try: datetime.strptime(j.get("date", ""), "%Y-%m-%d")
    except ValueError: raise ValueError("Enter a valid date.")
    return t, a, j["category"], j["date"], str(j.get("description", ""))[:200].strip()

def month_ok(m):
    try: datetime.strptime(m, "%Y-%m"); return m
    except (TypeError, ValueError): return date.today().strftime("%Y-%m")

def shift(m, n):
    y, mo = int(m[:4]), int(m[5:]) - 1 + n
    return f"{y + mo // 12}-{mo % 12 + 1:02d}"

# ---------- transactions ----------
@app.route("/api/tx", methods=["GET", "POST"])
@login_required
def tx_list():
    if request.method == "POST":
        try: v = clean_tx(request.get_json(silent=True) or {})
        except ValueError as e: return err(str(e))
        db().execute("INSERT INTO transactions(user_id,type,amount,category,date,description) VALUES(?,?,?,?,?,?)", (uid(), *v)); db().commit()
        return jsonify(ok=True), 201
    return jsonify(rows("SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC,id DESC", uid()))

@app.route("/api/tx/<int:i>", methods=["PUT", "DELETE"])
@login_required
def tx_one(i):
    if not db().execute("SELECT 1 FROM transactions WHERE id=? AND user_id=?", (i, uid())).fetchone(): return err("Not found", 404)
    if request.method == "DELETE":
        db().execute("DELETE FROM transactions WHERE id=?", (i,))
    else:
        try: v = clean_tx(request.get_json(silent=True) or {})
        except ValueError as e: return err(str(e))
        db().execute("UPDATE transactions SET type=?,amount=?,category=?,date=?,description=? WHERE id=?", (*v, i))
    db().commit(); return jsonify(ok=True)

# ---------- budget ----------
@app.route("/api/budget", methods=["POST", "DELETE"])
@login_required
def budget():
    j = request.get_json(silent=True) or {}; m = month_ok(j.get("month"))
    if request.method == "DELETE":
        db().execute("DELETE FROM budgets WHERE user_id=? AND month=?", (uid(), m))
    else:
        try: a = round(float(j.get("amount")), 2); assert 0 < a < 1e9
        except (TypeError, ValueError, AssertionError): return err("Budget must be a number greater than 0.")
        db().execute("INSERT INTO budgets(user_id,month,amount) VALUES(?,?,?) ON CONFLICT(user_id,month) DO UPDATE SET amount=excluded.amount", (uid(), m, a))
    db().commit(); return jsonify(ok=True)

# ---------- goals ----------
def clean_goal(j):
    n = str(j.get("name", "")).strip()[:60]
    try: t, s = float(j.get("target")), float(j.get("saved") or 0)
    except (TypeError, ValueError): raise ValueError("Target and saved amounts must be numbers.")
    if not n: raise ValueError("Give your goal a name.")
    if t <= 0 or s < 0: raise ValueError("Target must be above 0 and saved amount cannot be negative.")
    return n, t, s

@app.route("/api/goals", methods=["GET", "POST"])
@login_required
def goals():
    if request.method == "POST":
        try: v = clean_goal(request.get_json(silent=True) or {})
        except ValueError as e: return err(str(e))
        db().execute("INSERT INTO goals(user_id,name,target,saved) VALUES(?,?,?,?)", (uid(), *v)); db().commit(); return jsonify(ok=True), 201
    return jsonify(rows("SELECT * FROM goals WHERE user_id=? ORDER BY id DESC", uid()))

@app.route("/api/goals/<int:i>", methods=["PUT", "DELETE"])
@login_required
def goal_one(i):
    if not db().execute("SELECT 1 FROM goals WHERE id=? AND user_id=?", (i, uid())).fetchone(): return err("Not found", 404)
    if request.method == "DELETE": db().execute("DELETE FROM goals WHERE id=?", (i,))
    else:
        try: v = clean_goal(request.get_json(silent=True) or {})
        except ValueError as e: return err(str(e))
        db().execute("UPDATE goals SET name=?,target=?,saved=? WHERE id=?", (*v, i))
    db().commit(); return jsonify(ok=True)

# ---------- profile ----------
@app.route("/api/profile", methods=["PUT"])
@login_required
def profile():
    j = request.get_json(silent=True) or {}; u = db().execute("SELECT * FROM users WHERE id=?", (uid(),)).fetchone()
    name = str(j.get("name", u["name"])).strip(); theme = j.get("theme", u["theme"]); cur = str(j.get("currency", u["currency"]))[:3]
    if len(name) < 2: return err("Name must be at least 2 characters.")
    if theme not in ("light", "dark"): return err("Invalid theme.")
    pw = u["password"]
    if j.get("password"):
        if len(j["password"]) < 6: return err("Password must be at least 6 characters.")
        pw = generate_password_hash(j["password"])
    db().execute("UPDATE users SET name=?,theme=?,currency=?,password=? WHERE id=?", (name, theme, cur, pw, uid())); db().commit()
    return jsonify(ok=True)

# ---------- summary + insights ----------
@app.route("/api/summary")
@login_required
def summary():
    m = month_ok(request.args.get("month")); p = shift(m, -1); today = date.today()
    tot = lambda t: db().execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type=?", (uid(), t)).fetchone()[0]
    inc, exp = tot("income"), tot("expense")
    saved = db().execute("SELECT COALESCE(SUM(saved),0) FROM goals WHERE user_id=?", (uid(),)).fetchone()[0]
    def mt(mm, t): return db().execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type=? AND substr(date,1,7)=?", (uid(), t, mm)).fetchone()[0]
    mi, me, pe = mt(m, "income"), mt(m, "expense"), mt(p, "expense")
    b = db().execute("SELECT amount FROM budgets WHERE user_id=? AND month=?", (uid(), m)).fetchone(); budget = b["amount"] if b else None
    cats = rows("SELECT category, SUM(amount) total FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=? GROUP BY category ORDER BY total DESC", uid(), m)
    pcats = {r["category"]: r["total"] for r in rows("SELECT category, SUM(amount) total FROM transactions WHERE user_id=? AND type='expense' AND substr(date,1,7)=? GROUP BY category", uid(), p)}
    series = [{"month": mm, "income": mt(mm, "income"), "expense": mt(mm, "expense")} for mm in (shift(m, -k) for k in range(5, -1, -1))]
    pct = round(me / budget * 100, 1) if budget else None
    status = None if budget is None else "over" if me > budget else "warn" if me >= .8 * budget else "ok"
    alerts = []
    if status == "over": alerts.append({"level": "danger", "text": f"Budget exceeded by {me - budget:,.0f} in {m}."})
    elif status == "warn": alerts.append({"level": "warn", "text": f"{pct}% of your {m} budget is used."})
    # insights
    ins = []; allexp = rows("SELECT * FROM transactions WHERE user_id=? AND type='expense'", uid())
    if cats: ins.append({"icon": "trophy", "text": f"Highest spending category in {m}: {cats[0]['category']} ({cats[0]['total']:,.0f}, {cats[0]['total'] / me * 100:.0f}% of expenses)."})
    if pe: 
        ch = (me - pe) / pe * 100
        ins.append({"icon": "trending-up" if ch > 0 else "trending-down", "text": f"Expenses are {abs(ch):.0f}% {'higher' if ch > 0 else 'lower'} than {p} ({me:,.0f} vs {pe:,.0f})."})
    for c, t in list(pcats.items()):
        cur = next((x["total"] for x in cats if x["category"] == c), 0)
        if t >= 500 and cur > t * 1.5: ins.append({"icon": "alert-triangle", "text": f"{c} spending rose {((cur - t) / t * 100):.0f}% compared with last month."}); break
    if len(allexp) >= 5:
        amts = [x["amount"] for x in allexp]; lim = statistics.mean(amts) + 2 * statistics.pstdev(amts)
        odd = [x for x in allexp if x["amount"] > lim and x["date"][:7] == m]
        for x in odd[:2]: ins.append({"icon": "zap", "text": f"Unusually high expense: {x['amount']:,.0f} on {x['category']} ({x['date']}), well above your average of {statistics.mean(amts):,.0f}."})
    if budget and m == today.strftime("%Y-%m"):
        dim = calendar.monthrange(today.year, today.month)[1]; proj = me / today.day * dim
        ins.append({"icon": "target", "text": f"At your current pace you will spend about {proj:,.0f} this month — " + (f"that is {proj - budget:,.0f} over budget." if proj > budget else "within your budget.")})
    rate = (mi - me) / mi * 100 if mi else None
    if rate is None: health = {"label": "No income recorded", "score": None}
    else:
        s = max(0, min(100, int(50 + rate * 1.25 - (20 if status == "over" else 0))))
        health = {"score": s, "label": "Excellent" if s >= 75 else "Good" if s >= 55 else "Needs attention", "rate": round(rate, 1)}
        ins.append({"icon": "heart-pulse", "text": f"Financial health: {health['label']} — you saved {rate:.0f}% of this month's income."})
    if cats and me:
        top = cats[0]; ins.append({"icon": "lightbulb", "text": f"Tip: cutting {top['category']} spending by 10% would save about {top['total'] * .1:,.0f} per month."})
    if rate is not None and rate < 20: ins.append({"icon": "lightbulb", "text": "Tip: aim to save at least 20% of your income. Try setting a budget and a savings goal."})
    return jsonify(income=inc, expense=exp, balance=inc - exp, savings=saved, month_income=mi, month_expense=me, prev_expense=pe,
                   budget=budget, remaining=None if budget is None else budget - me, pct=pct, status=status, categories=cats, series=series,
                   recent=rows("SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC,id DESC LIMIT 6", uid()),
                   alerts=alerts, insights=ins, health=health)

@app.route("/api/export")
@login_required
def export():
    m = month_ok(request.args.get("month")); out = io.StringIO(); w = csv.writer(out)
    w.writerow(["Date", "Type", "Category", "Amount", "Description"])
    for r in rows("SELECT * FROM transactions WHERE user_id=? AND substr(date,1,7)=? ORDER BY date", uid(), m):
        w.writerow([r["date"], r["type"], r["category"], r["amount"], r["description"]])
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=transactions-{m}.csv"})

init_db()
if __name__ == "__main__":
    app.run(debug=False)

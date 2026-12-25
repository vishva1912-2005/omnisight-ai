"""OmniSight AI - Research Reading List
Flask app: mobile+PIN login, paper search (Semantic Scholar free API + fallback
sample papers), extractive AI summary + keywords, reading list, notes, dashboard.
SQLite local, DATABASE_URL (Neon Postgres) support for deploy.
"""
import os, re, json, urllib.request, urllib.parse
from collections import Counter
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "omnisight-dev-secret-change-me")

db_url = os.environ.get("DATABASE_URL", "")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
db_url = db_url.replace("&channel_binding=require", "").replace("?channel_binding=require&", "?").replace("?channel_binding=require", "")
app.config["SQLALCHEMY_DATABASE_URI"] = db_url or "sqlite:///omnisight.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ---------------- Models ----------------
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120))
    mobile = db.Column(db.String(15), unique=True, index=True)
    email = db.Column(db.String(160), unique=True)
    pin_hash = db.Column(db.String(255))

class Paper(db.Model):
    __tablename__ = "papers"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.Text)
    authors = db.Column(db.Text)
    year = db.Column(db.Integer)
    abstract = db.Column(db.Text)
    link = db.Column(db.Text)
    source = db.Column(db.String(60))
    ext_id = db.Column(db.String(200), unique=True, index=True)

class ReadingItem(db.Model):
    __tablename__ = "reading_list"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    paper_id = db.Column(db.Integer, db.ForeignKey("papers.id"))
    status = db.Column(db.String(20), default="To Read")
    favourite = db.Column(db.Boolean, default=False)
    added = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    paper = db.relationship("Paper")

class Note(db.Model):
    __tablename__ = "notes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    paper_id = db.Column(db.Integer, db.ForeignKey("papers.id"))
    text = db.Column(db.Text)
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

# ---------------- Sample fallback papers ----------------
SAMPLE_PAPERS = [
    {"ext_id":"sample-1","title":"Attention Is All You Need","authors":"Ashish Vaswani et al.","year":2017,
     "abstract":"The dominant sequence transduction models are based on complex recurrent or convolutional neural networks. We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely. Experiments on two machine translation tasks show these models to be superior in quality while being more parallelizable and requiring significantly less time to train. The Transformer achieves state of the art results and generalizes well to other tasks involving large and limited training data.",
     "link":"https://arxiv.org/abs/1706.03762","source":"Sample"},
    {"ext_id":"sample-2","title":"Deep Residual Learning for Image Recognition","authors":"Kaiming He et al.","year":2016,
     "abstract":"Deeper neural networks are more difficult to train. We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously. We explicitly reformulate the layers as learning residual functions with reference to the layer inputs, instead of learning unreferenced functions. Residual networks are easier to optimize and gain accuracy from considerably increased depth, achieving excellent results on image recognition benchmarks.",
     "link":"https://arxiv.org/abs/1512.03385","source":"Sample"},
    {"ext_id":"sample-3","title":"BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding","authors":"Jacob Devlin et al.","year":2019,
     "abstract":"We introduce a new language representation model called BERT, which stands for Bidirectional Encoder Representations from Transformers. Unlike recent language representation models, BERT is designed to pre-train deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context in all layers. The pre-trained BERT model can be fine-tuned with just one additional output layer to create state of the art models for a wide range of natural language processing tasks.",
     "link":"https://arxiv.org/abs/1810.04805","source":"Sample"},
    {"ext_id":"sample-4","title":"Generative Adversarial Networks","authors":"Ian J. Goodfellow et al.","year":2014,
     "abstract":"We propose a new framework for estimating generative models via an adversarial process, in which we simultaneously train two models: a generative model that captures the data distribution, and a discriminative model that estimates the probability that a sample came from the training data rather than the generative model. The training procedure for the generative model is to maximize the probability of the discriminator making a mistake, leading to realistic generated samples.",
     "link":"https://arxiv.org/abs/1406.2661","source":"Sample"},
    {"ext_id":"sample-5","title":"Playing Atari with Deep Reinforcement Learning","authors":"Volodymyr Mnih et al.","year":2013,
     "abstract":"We present the first deep learning model to successfully learn control policies directly from high-dimensional sensory input using reinforcement learning. The model is a convolutional neural network, trained with a variant of Q-learning, whose input is raw pixels and whose output is a value function estimating future rewards. We apply our method to seven Atari 2600 games, with no adjustment of the architecture or learning algorithm, and outperform previous approaches on six of them.",
     "link":"https://arxiv.org/abs/1312.5602","source":"Sample"},
    {"ext_id":"sample-6","title":"Robot Learning for Autonomous Navigation in Unstructured Environments","authors":"Sample Research Group","year":2024,
     "abstract":"Autonomous robots operating in unstructured environments must perceive obstacles, plan safe paths and adapt to changing conditions in real time. This paper presents a learning based navigation system combining depth sensing, sensor fusion and reinforcement learning for obstacle avoidance. Experiments on a mobile robot platform show improved navigation success, reduced collision rate and robust performance in indoor and outdoor settings compared with classical planning methods.",
     "link":"","source":"Sample"},
]

STOP = set("the a an and or of to in for on with is are was were be been by at from as it its this that these those we our their they can using used use based model models data results show shows paper approach method system all you need not no than then into over under between".split())

def summarize(text, n=3):
    """Extractive summary: score sentences by word frequency (TF)."""
    if not text:
        return "No abstract available for summary."
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20]
    if len(sentences) <= n:
        return " ".join(sentences)
    words = [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2]
    freq = Counter(words)
    scored = []
    for i, s in enumerate(sentences):
        sw = [w for w in re.findall(r"[a-z]+", s.lower()) if w in freq]
        score = sum(freq[w] for w in sw) / (len(sw) + 1)
        scored.append((score, i, s))
    top = sorted(sorted(scored, reverse=True)[:n], key=lambda x: x[1])
    return " ".join(s for _, _, s in top)

def keywords(text, n=8):
    if not text:
        return []
    words = [w for w in re.findall(r"[a-z][a-z\-]{2,}", text.lower()) if w not in STOP]
    return [w for w, _ in Counter(words).most_common(n)]

def search_papers(query):
    """Semantic Scholar free API; fallback to sample papers on any failure."""
    try:
        q = urllib.parse.quote(query)
        url = (f"https://api.semanticscholar.org/graph/v1/paper/search?query={q}"
               "&limit=10&fields=title,authors,year,abstract,externalIds,url")
        req = urllib.request.Request(url, headers={"User-Agent": "OmniSightAI/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
        results = []
        for p in data.get("data", []):
            if not p.get("title"):
                continue
            results.append({
                "ext_id": "ss-" + str(p.get("paperId") or p["title"][:80]),
                "title": p["title"],
                "authors": ", ".join(a.get("name", "") for a in (p.get("authors") or [])[:4]),
                "year": p.get("year"),
                "abstract": p.get("abstract") or "",
                "link": p.get("url") or "",
                "source": "Semantic Scholar",
            })
        if results:
            return results, "Semantic Scholar"
    except Exception as e:
        print("Search API failed, using samples:", e)
    ql = query.lower()
    matched = [p for p in SAMPLE_PAPERS if ql in (p["title"] + " " + p["abstract"]).lower()]
    return (matched or SAMPLE_PAPERS), "Sample papers (offline mode)"

def save_paper(d):
    p = Paper.query.filter_by(ext_id=d["ext_id"]).first()
    if not p:
        p = Paper(ext_id=d["ext_id"], title=d["title"], authors=d["authors"],
                  year=d.get("year"), abstract=d.get("abstract", ""),
                  link=d.get("link", ""), source=d.get("source", ""))
        db.session.add(p); db.session.commit()
    return p

def current_user():
    uid = session.get("user_id")
    return User.query.get(uid) if uid else None

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrap(*a, **kw):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrap

# ---------------- Routes ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip().lower()
        pin = request.form.get("pin", "").strip()
        if not re.fullmatch(r"[6-9]\d{9}", mobile):
            flash("Enter a valid 10-digit mobile number."); return render_template("auth.html", mode="register")
        if not re.fullmatch(r"\d{4}", pin):
            flash("PIN must be 4 digits."); return render_template("auth.html", mode="register")
        if User.query.filter((User.mobile == mobile) | (User.email == email)).first():
            flash("Mobile or email already registered. Please login."); return redirect(url_for("login"))
        u = User(name=name, mobile=mobile, email=email, pin_hash=generate_password_hash(pin))
        db.session.add(u); db.session.commit()
        session["user_id"] = u.id
        return redirect(url_for("home"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        mobile = request.form.get("mobile", "").strip()
        pin = request.form.get("pin", "").strip()
        u = User.query.filter_by(mobile=mobile).first()
        if u and check_password_hash(u.pin_hash, pin):
            session["user_id"] = u.id
            return redirect(url_for("home"))
        flash("Wrong mobile number or PIN.")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def home():
    u = current_user()
    items = ReadingItem.query.filter_by(user_id=u.id).all()
    counts = {"total": len(items),
              "to_read": sum(1 for i in items if i.status == "To Read"),
              "reading": sum(1 for i in items if i.status == "Reading"),
              "completed": sum(1 for i in items if i.status == "Completed")}
    recent = sorted(items, key=lambda i: i.added or datetime.min, reverse=True)[:5]
    return render_template("index.html", user=u, counts=counts, recent=recent,
                           results=None, query="", source="")

@app.route("/search", methods=["GET", "POST"])
@login_required
def search():
    u = current_user()
    query = (request.form.get("query") or request.args.get("q") or "").strip()
    results, source = ([], "")
    if query:
        found, source = search_papers(query)
        results = []
        saved_ids = {i.paper_id for i in ReadingItem.query.filter_by(user_id=u.id).all()}
        for d in found:
            p = save_paper(d)
            results.append({"paper": p, "summary": summarize(p.abstract, 2),
                            "keywords": keywords(p.title + " " + (p.abstract or ""), 5),
                            "saved": p.id in saved_ids})
    items = ReadingItem.query.filter_by(user_id=u.id).all()
    counts = {"total": len(items), "to_read": sum(1 for i in items if i.status == "To Read"),
              "reading": sum(1 for i in items if i.status == "Reading"),
              "completed": sum(1 for i in items if i.status == "Completed")}
    return render_template("index.html", user=u, counts=counts, recent=[],
                           results=results, query=query, source=source)

@app.route("/paper/<int:pid>")
@login_required
def paper_detail(pid):
    u = current_user()
    p = Paper.query.get_or_404(pid)
    item = ReadingItem.query.filter_by(user_id=u.id, paper_id=pid).first()
    notes = Note.query.filter_by(user_id=u.id, paper_id=pid).order_by(Note.created.desc()).all()
    return render_template("paper.html", user=u, paper=p, item=item, notes=notes,
                           summary=summarize(p.abstract, 3),
                           keywords=keywords(p.title + " " + (p.abstract or "")))

@app.route("/save/<int:pid>", methods=["POST"])
@login_required
def save_to_list(pid):
    u = current_user()
    if not ReadingItem.query.filter_by(user_id=u.id, paper_id=pid).first():
        db.session.add(ReadingItem(user_id=u.id, paper_id=pid, status="To Read"))
        db.session.commit()
        flash("Saved to your reading list 📚")
    return redirect(request.referrer or url_for("reading"))

@app.route("/reading")
@login_required
def reading():
    u = current_user()
    status = request.args.get("status", "")
    q = ReadingItem.query.filter_by(user_id=u.id)
    if status in ("To Read", "Reading", "Completed"):
        q = q.filter_by(status=status)
    items = q.order_by(ReadingItem.added.desc()).all()
    return render_template("reading.html", user=u, items=items, status=status)

@app.route("/status/<int:item_id>", methods=["POST"])
@login_required
def update_status(item_id):
    u = current_user()
    item = ReadingItem.query.filter_by(id=item_id, user_id=u.id).first_or_404()
    st = request.form.get("status", "")
    if st in ("To Read", "Reading", "Completed"):
        item.status = st; db.session.commit()
        flash(f"Status updated: {st}")
    return redirect(request.referrer or url_for("reading"))

@app.route("/note/<int:pid>", methods=["POST"])
@login_required
def add_note(pid):
    u = current_user()
    text = request.form.get("note", "").strip()
    if text:
        db.session.add(Note(user_id=u.id, paper_id=pid, text=text)); db.session.commit()
        flash("Note saved 📝")
    return redirect(url_for("paper_detail", pid=pid))

@app.route("/health")
def health():
    return {"status": "ok", "app": "OmniSight AI"}

with app.app_context():
    db.create_all()
    if not User.query.filter_by(mobile="9876543210").first():
        db.session.add(User(name="Demo User", mobile="9876543210",
                            email="demo@omnisight.ai",
                            pin_hash=generate_password_hash("1234")))
        db.session.commit()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)

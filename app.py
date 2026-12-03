import os, json, uuid, re, base64
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template, abort, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.exc import IntegrityError
from cryptography.fernet import Fernet
from fiscal.provider import FiscalProvider

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ["SECRET_KEY"], SQLALCHEMY_DATABASE_URI=os.environ["DATABASE_URL"],
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE","1")=="1",
    SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=1024*1024)
db=SQLAlchemy(app)
CSRFProtect(app)
def load_vault():
    raw = os.environ.get("FERNET_KEY", "").strip().strip('"').strip("'")
    # Normalize equivalent encodings only; never silently replace an encryption key.
    if re.fullmatch(r"[0-9a-fA-F]{64}", raw):
        raw = base64.urlsafe_b64encode(bytes.fromhex(raw)).decode()
    if re.fullmatch(r"[A-Za-z0-9_-]{43}=?", raw):
        try:
            return Fernet((raw.rstrip("=") + "=").encode())
        except ValueError:
            pass
    app.logger.error("FERNET_KEY ausente ou inválida. Configure uma chave Fernet de 32 bytes; operações bloqueadas.")
    return None

vault = load_vault()

@app.before_request
def check_vault():
    if vault is None:
        return ("Fiscal Pro: configuração de criptografia pendente. Contate o administrador.", 503)

KINDS=("nfe","nfse","cte","mdfe","ciot")
class Company(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    cnpj=db.Column(db.String(14),unique=True,nullable=False)
    name=db.Column(db.String(200),nullable=False)
    token=db.Column(db.LargeBinary)
class User(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    company_id=db.Column(db.Integer,db.ForeignKey("company.id"),nullable=False)
    email=db.Column(db.String(254),unique=True,nullable=False)
    password=db.Column(db.String(512),nullable=False)
class Document(db.Model):
    id=db.Column(db.String(32),primary_key=True)
    company_id=db.Column(db.Integer,db.ForeignKey("company.id"),nullable=False,index=True)
    kind=db.Column(db.String(8),nullable=False)
    status=db.Column(db.String(40),nullable=False,default="rascunho")
    payload=db.Column(db.LargeBinary,nullable=False)
    response=db.Column(db.LargeBinary)
    created=db.Column(db.DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Registry(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    company_id=db.Column(db.Integer,db.ForeignKey("company.id"),nullable=False,index=True)
    kind=db.Column(db.String(30),nullable=False)
    name=db.Column(db.String(200),nullable=False)
    details=db.Column(db.LargeBinary,nullable=False)
def seal(value): return vault.encrypt(json.dumps(value,ensure_ascii=False).encode())
def unseal(value): return json.loads(vault.decrypt(value))
def current():
    return db.session.get(User,session.get("uid")) if session.get("uid") else None
def protected(fn):
    @wraps(fn)
    def wrapper(*a,**kw):
        if not current(): return redirect(url_for("login"))
        return fn(*a,**kw)
    return wrapper
@app.cli.command("init-db")
def init_db(): db.create_all()
@app.get("/health")
def health():
    db.session.execute(db.text("SELECT 1"))
    return {"status":"ok","environment":"homologacao"}
@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        cnpj=re.sub(r"\D","",request.form["cnpj"])
        name=request.form["name"].strip()
        email=request.form["email"].strip().lower()
        password=request.form["password"]
        if len(cnpj)!=14 or not name or len(name)>200 or len(email)>254 or "@" not in email or not 12<=len(password)<=128:
            abort(400)
        try:
            c=Company(cnpj=cnpj,name=name)
            db.session.add(c); db.session.flush()
            db.session.add(User(company_id=c.id,email=email,password=generate_password_hash(password)))
            db.session.commit()
        except IntegrityError:
            db.session.rollback(); flash("Cadastro indisponível. Entre em contato com suporte."); return redirect(url_for("register"))
        return redirect(url_for("login"))
    return render_template("portal.html",page="register")
@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=User.query.filter_by(email=request.form["email"].strip().lower()).first()
        if u and check_password_hash(u.password,request.form["password"]):
            session.clear(); session["uid"]=u.id; return redirect(url_for("index"))
        flash("Credenciais inválidas.")
    return render_template("portal.html",page="login")
@app.post("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))
@app.get("/")
@protected
def index():
    u=current()
    return render_template("portal.html",page="dashboard",company=db.session.get(Company,u.company_id),
        docs=Document.query.filter_by(company_id=u.company_id).order_by(Document.created.desc()).limit(100).all(),
        records=Registry.query.filter_by(company_id=u.company_id).limit(100).all(),kinds=KINDS)
@app.post("/settings")
@protected
def settings():
    c=db.session.get(Company,current().company_id)
    token=request.form["token"].strip()
    if not token or len(token)>512: abort(400)
    c.token=vault.encrypt(token.encode()); db.session.commit()
    flash("Token de homologação armazenado."); return redirect(url_for("index"))
@app.post("/registry")
@protected
def registry():
    kind=request.form["kind"]
    if kind not in ("cliente","produto","servico","motorista","veiculo","fornecedor"): abort(400)
    name=request.form["name"].strip()
    if not name or len(name)>200: abort(400)
    db.session.add(Registry(company_id=current().company_id,kind=kind,name=name,details=seal(request.form["details"])))
    db.session.commit(); return redirect(url_for("index"))
@app.post("/documents")
@protected
def create_document():
    kind=request.form["kind"]
    if kind not in KINDS: abort(400)
    try: payload=json.loads(request.form["payload"])
    except ValueError: abort(400)
    if not isinstance(payload,dict) or not payload: abort(400)
    d=Document(id=uuid.uuid4().hex,company_id=current().company_id,kind=kind,payload=seal(payload))
    db.session.add(d); db.session.commit(); return redirect(url_for("detail",doc_id=d.id))
def get_doc(doc_id):
    return Document.query.filter_by(id=doc_id,company_id=current().company_id).first_or_404()
@app.get("/documents/<doc_id>")
@protected
def detail(doc_id):
    d=get_doc(doc_id)
    return render_template("portal.html",page="detail",doc=d,payload=unseal(d.payload),result=unseal(d.response) if d.response else None)
@app.post("/documents/<doc_id>/<action>")
@protected
def transmit(doc_id,action):
    d=get_doc(doc_id)
    c=db.session.get(Company,current().company_id)
    if d.kind=="ciot" or not c.token:
        flash("Integração indisponível ou token ausente."); return redirect(url_for("detail",doc_id=d.id))
    provider=FiscalProvider(vault.decrypt(c.token).decode())
    if action=="send":
        count=Document.query.filter_by(id=d.id,company_id=c.id,status="rascunho").update({"status":"envio_iniciado"})
        db.session.commit()
        if count!=1: abort(409)
    elif action!="query" or d.status=="rascunho": abort(400)
    try:
        result=provider.submit(d.kind,d.id,unseal(d.payload)) if action=="send" else provider.query(d.kind,d.id)
        d.response=seal(result)
        d.status="retorno_recebido"
    except Exception:
        d.status="consultar_situacao"
    db.session.commit()
    return redirect(url_for("detail",doc_id=d.id))

if __name__ == "__main__":
    if vault is not None:
        with app.app_context():
            db.create_all()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")), debug=False)

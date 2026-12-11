import os
import sys

# Permite rodar só com "python3 app.py": prepara a pasta "ambiente" na primeira vez e usa o Python dela.
# Não afeta o Docker/gunicorn, que apenas importam este arquivo.
if __name__ == "__main__":
    pasta = os.path.dirname(os.path.abspath(__file__))
    ambiente = os.path.join(pasta, "ambiente")
    python = os.path.join(ambiente, "bin", "python")
    if os.path.realpath(sys.prefix) != os.path.realpath(ambiente):
        import subprocess

        pronto = os.path.exists(python) and subprocess.run(
            [python, "-c", "import flask, tzdata"], capture_output=True
        ).returncode == 0
        if not pronto:
            print("Primeira execução: instalando o que o site precisa...", flush=True)
            subprocess.check_call([sys.executable, "-m", "venv", "--clear", ambiente])
            subprocess.check_call(
                [python, "-m", "pip", "install", "-r", os.path.join(pasta, "requirements.txt")]
            )
        os.execv(python, [python, os.path.abspath(__file__), *sys.argv[1:]])

import json
import re
import sqlite3
from datetime import date, datetime, time, timedelta
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from flask import Flask, g, jsonify, render_template, request, url_for

app = Flask(__name__)

DB_PATH = os.environ.get("DB_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "agenda.db")
TZ = ZoneInfo(os.environ.get("TZ", "America/Sao_Paulo"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")

# WhatsApp da Bianca (DDI + DDD + número, só dígitos)
WHATSAPP_NUMBER = os.environ.get("WHATSAPP_NUMBER", "5531984980880")
WHATSAPP_TEXT = "Olá, Bianca! Gostaria de agendar um horário."

# Avaliações do Google (Places API). O ID identifica o perfil "Bianca Alves Beauty".
GOOGLE_PLACE_ID = os.environ.get("GOOGLE_PLACE_ID", "ChIJddQZAsD_rwARiS75sUauXlY")
GOOGLE_PLACES_API_KEY = os.environ.get("GOOGLE_PLACES_API_KEY", "")


@app.context_processor
def inject_globals():
    return {
        "reviews_url": f"https://search.google.com/local/reviews?placeid={GOOGLE_PLACE_ID}",
        "write_review_url": f"https://search.google.com/local/writereview?placeid={GOOGLE_PLACE_ID}",
        "whatsapp_url": f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(WHATSAPP_TEXT)}",
        "whatsapp_base": f"https://wa.me/{WHATSAPP_NUMBER}",
    }


@app.template_global()
def asset(filename):
    """URL de arquivo estático com ?v=<data de modificação>, para o navegador nunca usar CSS/JS antigo."""
    path = os.path.join(app.static_folder, filename)
    try:
        version = int(os.path.getmtime(path))
    except OSError:
        version = 0
    return url_for("static", filename=filename, v=version)


# Atendimento: segunda a sábado, 09:00 – 18:00 (último horário às 17:00)
HORARIOS = [f"{h:02d}:00" for h in range(9, 18)]

SERVICOS = {
    "Alongamento em gel (molde F1)",
    "Manutenção de alongamento em gel",
    "Banho de gel",
    "Manutenção de banho de gel",
    "Maquiagem social",
    "Maquiagem e penteado social",
    "Maquiagem e escova modelada",
    "Maquiagem e definição de cachos",
    "Noivas",
    "Noiva civil (make e penteado)",
    "Daminhas",
    "Debutante",
}


# ---------- Banco de dados ----------
def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS agendamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                telefone TEXT NOT NULL,
                servico TEXT NOT NULL,
                data TEXT NOT NULL,
                hora TEXT NOT NULL,
                notas TEXT,
                criado_em TEXT NOT NULL
            )"""
        )
        # Migração: bancos antigos tinham a coluna "email" (NOT NULL). Recria a tabela sem ela.
        colunas = [r[1] for r in db.execute("PRAGMA table_info(agendamentos)")]
        if "email" in colunas:
            db.execute("ALTER TABLE agendamentos RENAME TO agendamentos_old")
            db.execute("DROP INDEX IF EXISTS ux_data_hora")
            db.execute(
                """CREATE TABLE agendamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    telefone TEXT NOT NULL,
                    servico TEXT NOT NULL,
                    data TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    notas TEXT,
                    criado_em TEXT NOT NULL
                )"""
            )
            db.execute(
                """INSERT INTO agendamentos (id, nome, telefone, servico, data, hora, notas, criado_em)
                   SELECT id, nome, telefone, servico, data, hora, notas, criado_em FROM agendamentos_old"""
            )
            db.execute("DROP TABLE agendamentos_old")
        # Impede dois pedidos no mesmo dia/horário
        db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_data_hora ON agendamentos(data, hora)"
        )


init_db()


# ---------- Páginas ----------
@app.route("/")
def home():
    return render_template("index.html", page="home", depoimentos=ler_depoimentos())


def ler_depoimentos():
    """Depoimentos escolhidos à mão em depoimentos.json: [{"nome": "...", "texto": "...", "nota": 5}]."""
    try:
        with open(os.path.join(app.root_path, "depoimentos.json"), encoding="utf-8") as f:
            return [d for d in json.load(f) if d.get("nome") and d.get("texto")]
    except (OSError, ValueError, AttributeError, TypeError):
        app.logger.exception("Não foi possível ler depoimentos.json")
        return []


@app.route("/servicos")
def services():
    return render_template("services.html", page="services")


@app.route("/portfolio")
def portfolio():
    return render_template("portfolio.html", page="portfolio")


@app.route("/agendamento")
def booking():
    return render_template("booking.html", page="booking")


@app.route("/contacto")
def contact():
    return render_template("contact.html", page="contact")


@app.route("/health")
def health():
    return jsonify(status="ok")


# ---------- Avaliações do Google ----------
# Buscadas na hora, sem guardar cópia: os termos do Google não permitem armazenar as avaliações.
@app.route("/api/avaliacoes")
def api_avaliacoes():
    if not GOOGLE_PLACES_API_KEY:
        return jsonify(reviews=[])
    req = Request(
        f"https://places.googleapis.com/v1/places/{GOOGLE_PLACE_ID}?languageCode=pt-BR",
        headers={
            "X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
            "X-Goog-FieldMask": "rating,userRatingCount,reviews",
        },
    )
    try:
        with urlopen(req, timeout=6) as resp:
            data = json.load(resp)
    except (OSError, ValueError):
        app.logger.exception("Falha ao buscar avaliações do Google")
        return jsonify(reviews=[]), 502

    reviews = []
    for r in data.get("reviews", []):
        autor = r.get("authorAttribution", {})
        reviews.append({
            "nome": autor.get("displayName", ""),
            "foto": autor.get("photoUri", ""),
            "perfil": autor.get("uri", ""),
            "nota": r.get("rating", 0),
            "texto": r.get("text", {}).get("text", ""),
            "quando": r.get("relativePublishTimeDescription", ""),
        })
    return jsonify(nota=data.get("rating"), total=data.get("userRatingCount"), reviews=reviews)


# ---------- API de agendamento ----------
def parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def horarios_livres(dia: date):
    if dia.weekday() == 6:  # domingo
        return []
    agora = datetime.now(TZ)
    if dia < agora.date():
        return []
    ocupados = {
        r["hora"]
        for r in get_db().execute("SELECT hora FROM agendamentos WHERE data = ?", (dia.isoformat(),))
    }
    livres = []
    for h in HORARIOS:
        if h in ocupados:
            continue
        if dia == agora.date():
            hh, mm = map(int, h.split(":"))
            if datetime.combine(dia, time(hh, mm), TZ) <= agora:
                continue
        livres.append(h)
    return livres


@app.route("/api/horarios")
def api_horarios():
    dia = parse_date(request.args.get("data"))
    if not dia:
        return jsonify(horarios=[], message="Data inválida."), 400
    if dia < datetime.now(TZ).date():
        return jsonify(horarios=[], message="Não é possível consultar datas passadas."), 400
    if dia.weekday() == 6:
        return jsonify(horarios=[], message="Não há atendimento aos domingos."), 200
    return jsonify(horarios=horarios_livres(dia))


@app.route("/api/agendar", methods=["POST"])
def api_agendar():
    d = request.get_json(silent=True) or {}
    nome = (d.get("name") or "").strip()
    telefone = (d.get("phone") or "").strip()
    servico = (d.get("service") or "").strip()
    dia = parse_date(d.get("date"))
    hora = (d.get("time") or "").strip()
    notas = (d.get("notes") or "").strip()[:1000]

    if not (nome and telefone and servico and dia and hora):
        return jsonify(message="Preencha todos os campos obrigatórios."), 400
    if len(nome.split()) < 2:
        return jsonify(message="Informe seu nome completo."), 400
    if not 10 <= len(re.sub(r"\D", "", telefone)) <= 13:
        return jsonify(message="Telefone inválido. Informe o DDD e o número."), 400
    if servico not in SERVICOS:
        return jsonify(message="Serviço inválido."), 400
    if dia < datetime.now(TZ).date():
        return jsonify(message="Escolha uma data futura ou a data de hoje."), 400
    if dia.weekday() == 6:
        return jsonify(message="Não há atendimento aos domingos. Escolha outro dia."), 400
    if hora not in horarios_livres(dia):
        return jsonify(message="Esse horário já não está disponível. Escolha outro."), 409

    try:
        db = get_db()
        db.execute(
            """INSERT INTO agendamentos
               (nome, telefone, servico, data, hora, notas, criado_em)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (nome[:120], telefone[:40], servico, dia.isoformat(), hora, notas,
             datetime.now(TZ).isoformat(timespec="seconds")),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(message="Esse horário acabou de ser reservado. Escolha outro."), 409

    return jsonify(message="Pedido enviado com sucesso! Entraremos em contacto para confirmar.")


# ---------- Admin simples (só ativa se ADMIN_TOKEN estiver definido) ----------
@app.route("/admin/agendamentos")
def admin_agendamentos():
    if not ADMIN_TOKEN or request.args.get("token") != ADMIN_TOKEN:
        return jsonify(message="Não autorizado."), 401
    rows = get_db().execute(
        "SELECT * FROM agendamentos ORDER BY data, hora"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)

"""Backend Flask : saisie -> prédiction (Colab) -> plan de progression motivant."""
import os, sqlite3, requests
from datetime import datetime
from flask import Flask, request, jsonify

COLAB_URL = os.getenv("COLAB_URL", "").rstrip("/")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
DB = os.getenv("DB_PATH", "etudiants.db")
app = Flask(__name__, static_folder="static", static_url_path="")

CHAMPS = ["heures_etude", "absences", "moyenne_precedente", "participation", "sommeil"]

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS etudiants(
          id INTEGER PRIMARY KEY, nom TEXT, heures_etude REAL, absences REAL,
          moyenne_precedente REAL, participation REAL, sommeil REAL,
          probabilite REAL, risque TEXT, source TEXT, cree TEXT);
        CREATE TABLE IF NOT EXISTS plans(
          id INTEGER PRIMARY KEY, etudiant_id INTEGER, action TEXT, priorite TEXT, cree TEXT);""")

# ---------- 1. Prédiction ----------
def predire_local(f):
    """Modèle de secours réaliste et équilibré."""
    import math
    z = (-4.5 + 0.18*f["heures_etude"] - 0.10*f["absences"] + 0.32*f["moyenne_precedente"]
         + 0.12*f["participation"] - 0.12*abs(f["sommeil"] - 7.5))
    return 1 / (1 + math.exp(-z))

def predire(f):
    if COLAB_URL:
        try:
            r = requests.post(f"{COLAB_URL}/predict", json=f, timeout=20,
                              headers={"ngrok-skip-browser-warning": "1"})
            r.raise_for_status()
            return float(r.json()["probabilite"]), "Google Colab"
        except Exception as e:
            app.logger.warning("Colab indisponible (%s) : bascule sur le modèle local", e)
    return predire_local(f), "Modèle IA local"

def niveau_elan(p):
    return "en pleine lancée" if p >= 0.7 else "bon potentiel" if p >= 0.45 else "à booster"

# ---------- 2. Plan d'action motivant ----------
def generer_plan(f, p):
    a = []
    if p < 0.45:
        a.append(("Tu as tout pour rebondir ! Commence par un petit objectif cette semaine pour lancer la machine.", "boost"))
    if f["heures_etude"] < 8:
        a.append((f"Passe doucement de {f['heures_etude']:.0f} h à 10 h de révision perso par semaine (sessions courtes de 45 min).", "objectif"))
    if f["absences"] >= 4:
        a.append(("Récupère les notes des cours manqués avec un camarade : chaque cours rattrapé fait grimper ta moyenne.", "boost"))
    if f["moyenne_precedente"] < 11:
        a.append(("Concentre ton énergie sur 1 ou 2 matières clés pour décrocher une victoire rapide.", "objectif"))
    if f["participation"] < 5:
        a.append(("Pose une petite question en TD ou révise en binôme : expliquer un concept aide à le retenir à 90 %.", "bonus"))
    if f["sommeil"] < 6.5:
        a.append(("Vise 7 à 8 h de sommeil : un cerveau reposé mémorise deux fois plus vite !", "bonus"))
    if p >= 0.7:
        a.append(("Super dynamique ! Garde ce cap et vise l'excellence sur tes projets.", "top"))
    return a or [("Continue sur cette belle lancée avec un bilan chaque semaine !", "top")]

def notifier(nom, p, plan):
    if WEBHOOK_URL:
        try:
            requests.post(WEBHOOK_URL, timeout=8, json={
                "text": f"🚀 {nom} ({p:.0%} d'élan) — Conseils : " + " | ".join(x[0] for x in plan[:3])})
        except Exception as e:
            app.logger.warning("Webhook en échec : %s", e)

# ---------- 3. Pipeline automatique ----------
def traiter(eid):
    with db() as c:
        e = dict(c.execute("SELECT * FROM etudiants WHERE id=?", (eid,)).fetchone())
        f = {k: e[k] for k in CHAMPS}
        p, source = predire(f)
        elan = niveau_elan(p)
        plan = generer_plan(f, p)
        now = datetime.now().isoformat(timespec="seconds")
        c.execute("UPDATE etudiants SET probabilite=?, risque=?, source=? WHERE id=?", (p, elan, source, eid))
        c.execute("DELETE FROM plans WHERE etudiant_id=?", (eid,))
        c.executemany("INSERT INTO plans(etudiant_id,action,priorite,cree) VALUES(?,?,?,?)",
                      [(eid, act, pri, now) for act, pri in plan])
    if elan == "à booster":
        notifier(e["nom"], p, plan)

def lire():
    with db() as c:
        res = [dict(r) for r in c.execute("SELECT * FROM etudiants ORDER BY id DESC")]
        for r in res:
            r["plan"] = [dict(x) for x in c.execute(
                "SELECT action, priorite FROM plans WHERE etudiant_id=?", (r["id"],))]
    return res

# ---------- Routes ----------
@app.get("/")
def accueil():
    return app.send_static_file("index.html")

@app.get("/api/etudiants")
def liste():
    return jsonify(lire())

@app.post("/api/etudiants")
def ajouter():
    d = request.get_json(force=True)
    try:
        vals = [float(d[k]) for k in CHAMPS]
        nom = str(d["nom"]).strip()[:80]
        assert nom and 0 <= vals[2] <= 20 and 0 <= vals[3] <= 10 and 0 <= vals[4] <= 24
    except Exception:
        return jsonify(erreur="Données invalides : vérifiez les champs."), 400
    with db() as c:
        cur = c.execute("INSERT INTO etudiants(nom,heures_etude,absences,moyenne_precedente,participation,sommeil,cree) VALUES(?,?,?,?,?,?,?)",
                        [nom, *vals, datetime.now().isoformat(timespec="seconds")])
        eid = cur.lastrowid
    traiter(eid)
    return jsonify(next(e for e in lire() if e["id"] == eid)), 201

@app.post("/api/recalculer")
def recalculer():
    with db() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM etudiants")]
    for i in ids: traiter(i)
    return jsonify(recalcules=len(ids))

@app.delete("/api/etudiants/<int:eid>")
def supprimer(eid):
    with db() as c:
        c.execute("DELETE FROM plans WHERE etudiant_id=?", (eid,))
        c.execute("DELETE FROM etudiants WHERE id=?", (eid,))
    return "", 204

@app.post("/api/calculateur")
def calculateur():
    d = request.get_json(force=True)
    try:
        notes = [(float(n["note"]), float(n["coef"])) for n in d["notes"]]
        objectif, coef_r = float(d["objectif"]), float(d["coef_restant"])
        assert coef_r > 0
    except Exception:
        return jsonify(erreur="Entrées invalides."), 400
    total = sum(c for _, c in notes)
    requis = (objectif * (total + coef_r) - sum(n * c for n, c in notes)) / coef_r
    msg = ("Bravo, ton objectif est déjà atteint !" if requis <= 0 else
           "Vise un palier intermédiaire d'abord, chaque point compte !" if requis > 20 else
           f"Tu peux le faire ! Il te faut {requis:.2f}/20 à la prochaine évaluation.")
    return jsonify(requis=round(requis, 2), faisable=requis <= 20, message=msg)

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
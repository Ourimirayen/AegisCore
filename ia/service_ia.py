"""Service IA temps réel : MQTT -> classification -> SQLite -> alertes -> commandes.
Lancer :  python service_ia.py          (test sans matériel : python service_ia.py --simulate)"""
import json, os, sys, time, sqlite3, smtplib, collections
from email.message import EmailMessage
import joblib, pandas as pd
from common import *
import train_model

DB, FEEDBACK = "data/historique.db", "data/feedback.csv"
if not os.path.exists("data/model.joblib"):
    train_model.train(verbose=False)
M = joblib.load("data/model.joblib")
win, last_feats, recent = collections.deque(maxlen=WINDOW), None, collections.deque(maxlen=2)
last_alert = 0


def db():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS mesures(ts REAL, pir INT, dist REAL, temp REAL, hum REAL,
                 gas REAL, label TEXT, proba REAL, anomalie INT, alerte INT)""")
    return c


def classify(feats):
    X = pd.DataFrame([feats], columns=FEATURES)
    p = M["clf"].predict_proba(X)[0]; i = p.argmax()
    return M["clf"].classes_[i], float(p[i]), int(M["iso"].predict(X)[0] == -1)


def notify(label, proba):
    msg = f"ALERTE {label} (confiance {proba:.0%})"
    print("!!!", msg)
    if os.getenv("SMTP_HOST"):      # e-mail optionnel : définir SMTP_HOST, SMTP_USER, SMTP_PASS, MAIL_TO
        m = EmailMessage(); m["Subject"] = msg; m["From"] = os.environ["SMTP_USER"]
        m["To"] = os.environ["MAIL_TO"]; m.set_content(msg)
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], 465) as s:
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"]); s.send_message(m)


def process(r, publish=lambda t, p: None):
    """Traite une mesure {pir,dist,temp,hum,gas}. Retourne (label, proba, anomalie, alerte)."""
    global last_feats, last_alert
    t0 = time.time(); win.append(r)
    if len(win) < WINDOW:
        return None
    last_feats = compute_features(list(win))
    label, proba, anomalie = classify(last_feats)
    recent.append(label)
    # alerte "confirmée" : 2 fenêtres consécutives dangereuses + confiance > 70 %
    alerte = int(len(recent) == 2 and all(x in DANGER for x in recent) and proba > .7)
    c = db(); c.execute("INSERT INTO mesures VALUES(?,?,?,?,?,?,?,?,?,?)",
        (t0, r["pir"], r["dist"], r["temp"], r.get("hum", 0), r["gas"], label, proba, anomalie, alerte))
    c.commit(); c.close()
    publish(f"{PREFIX}/analyse", json.dumps({"label": label, "proba": round(proba, 2),
                                             "anomalie": anomalie, "alerte": alerte}))
    if alerte and time.time() - last_alert > 30:
        last_alert = time.time(); notify(label, proba)
        publish(f"{PREFIX}/commande", json.dumps({"sirene": True, "lumiere": True}))
    return label, proba, anomalie, alerte


def feedback(label):
    """Auto-apprentissage : l'utilisateur corrige la dernière décision ; ré-entraînement tous les 10 retours."""
    global M
    if last_feats is None or label not in LABELS:
        return
    pd.DataFrame([last_feats + [label]], columns=FEATURES + ["label"]).to_csv(
        FEEDBACK, mode="a", header=not os.path.exists(FEEDBACK), index=False)
    n = len(pd.read_csv(FEEDBACK)); print(f"retour utilisateur #{n}: {label}")
    if n % 10 == 0:
        clf, iso = train_model.train(verbose=False); M = {"clf": clf, "iso": iso}; print("modèle ré-entraîné")


def run_mqtt():
    import paho.mqtt.client as mqtt
    try: cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError: cl = mqtt.Client()
    pub = lambda t, p: cl.publish(t, p)

    def on_connect(c, *a): c.subscribe([(f"{PREFIX}/capteurs", 0), (f"{PREFIX}/feedback", 0)]); print("connecté")

    def on_message(c, u, msg):
        d = json.loads(msg.payload)
        if msg.topic.endswith("/capteurs"):
            out = process(d, pub)
            if out: print(time.strftime("%H:%M:%S"), out)
        else:
            feedback(d.get("label"))
    cl.on_connect, cl.on_message = on_connect, on_message
    cl.connect(BROKER, PORT); cl.loop_forever()


def simulate():
    """Test hors-ligne : rejoue des scénarios et mesure la latence de décision."""
    import generate_dataset as g
    for name in LABELS:
        win.clear(); recent.clear(); t = time.perf_counter()
        for r in g.GEN[name]() + g.GEN[name](): out = process(r)
        print(f"{name:22s} -> {out}   ({(time.perf_counter()-t)*1000/10:.1f} ms/mesure)")


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    simulate() if "--simulate" in sys.argv else run_mqtt()

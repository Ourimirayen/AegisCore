"""Dashboard temps réel.  Lancer :  streamlit run dashboard.py"""
import json, sqlite3, pandas as pd, streamlit as st
import paho.mqtt.publish as publish
from common import *

st.set_page_config(page_title="Maison sécurisée", layout="wide")
st.title("🏠 Surveillance domestique intelligente")


def cmd(**kw):
    publish.single(f"{PREFIX}/commande", json.dumps(kw), hostname=BROKER, port=PORT)


def fb(label):
    publish.single(f"{PREFIX}/feedback", json.dumps({"label": label}), hostname=BROKER, port=PORT)


with st.sidebar:
    st.header("Commandes")
    c1, c2 = st.columns(2)
    if c1.button("🔔 Sirène ON"): cmd(sirene=True)
    if c2.button("🔕 Sirène OFF"): cmd(sirene=False)
    if c1.button("💡 Lumière ON"): cmd(lumiere=True)
    if c2.button("🌙 Lumière OFF"): cmd(lumiere=False)
    st.header("Corriger l'IA")
    for l in LABELS:
        if st.button(f"C'était : {l}"): fb(l)


@st.fragment(run_every=2)
def live():
    try:
        df = pd.read_sql("SELECT * FROM mesures ORDER BY ts DESC LIMIT 200", sqlite3.connect("data/historique.db"))
    except Exception:
        st.info("En attente de données…"); return
    if df.empty: st.info("En attente de données…"); return
    d = df.iloc[0]
    (st.error if d.alerte else st.success)(f"État : **{d.label}**  (confiance {d.proba:.0%})"
                                           + ("  — ⚠️ ALERTE CONFIRMÉE" if d.alerte else ""))
    a, b, c, e = st.columns(4)
    a.metric("Température °C", f"{d.temp:.1f}"); b.metric("Gaz/fumée (ADC)", f"{d.gas:.0f}")
    c.metric("Distance cm", f"{d.dist:.0f}"); e.metric("Mouvement", "OUI" if d.pir else "non")
    df = df.sort_values("ts").assign(t=lambda x: pd.to_datetime(x.ts, unit="s"))
    st.line_chart(df.set_index("t")[["temp"]]); st.line_chart(df.set_index("t")[["gas"]])
    st.line_chart(df.set_index("t")[["dist"]])
    st.subheader("Dernières alertes")
    st.dataframe(df[df.alerte == 1].sort_values("ts", ascending=False)[["t", "label", "proba"]].head(10))


live()

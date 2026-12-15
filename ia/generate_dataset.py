"""Génère un jeu de données synthétique étiqueté (4 classes) -> data/dataset.csv"""
import os, numpy as np, pandas as pd
from common import WINDOW, FEATURES, LABELS, compute_features

rng = np.random.default_rng(42)
N = WINDOW


def base():
    return dict(dist=rng.uniform(150, 400), temp=rng.uniform(18, 28), gas=rng.uniform(200, 700))


def build(pir_p, dist, temp, gas):
    p = np.broadcast_to(np.asarray(pir_p, dtype=float), (N,))
    return [dict(pir=int(rng.random() < p[i]), dist=float(dist[i]), temp=float(temp[i]),
                 gas=float(np.clip(gas[i], 0, 4095))) for i in range(N)]


def normal():
    b = base()
    return build(0.03, b["dist"] + rng.normal(0, 4, N), b["temp"] + rng.normal(0, .2, N),
                 b["gas"] + rng.normal(0, 30, N))


def intrusion():
    b = base(); end = rng.uniform(30, 130)
    return build(rng.uniform(.6, .95), np.linspace(b["dist"], end, N) + rng.normal(0, 5, N),
                 b["temp"] + rng.normal(0, .2, N), b["gas"] + rng.normal(0, 30, N))


def incident():
    b = base(); k = np.arange(N)
    if rng.random() < .7:   # incendie franc : température + gaz
        temp = rng.uniform(22, 35) + k * rng.uniform(.8, 4) + rng.normal(0, .3, N)
        gas = rng.uniform(500, 1500) + k * rng.uniform(250, 800) + rng.normal(0, 40, N)
    else:                   # feu couvant : surtout gaz
        temp = b["temp"] + k * rng.uniform(.1, .6) + rng.normal(0, .2, N)
        gas = rng.uniform(900, 1800) + k * rng.uniform(300, 700) + rng.normal(0, 40, N)
    return build(rng.uniform(0, .3), b["dist"] + rng.normal(0, 4, N), temp, gas)


def fausse_alerte():
    b = base(); k = np.arange(N); v = rng.choice(["blip", "animal", "soleil", "cuisine"])
    if v == "blip":      # déclenchement PIR isolé
        pir = np.zeros(N); pir[rng.integers(N)] = 1
        return build(pir, b["dist"] + rng.normal(0, 6, N), b["temp"] + rng.normal(0, .2, N),
                     b["gas"] + rng.normal(0, 30, N))
    if v == "animal":    # petit animal : mouvement, objet proche mais sans approche franche
        d0 = rng.uniform(15, 70)
        return build(rng.uniform(.3, .7), d0 + rng.normal(0, 4, N), b["temp"] + rng.normal(0, .2, N),
                     b["gas"] + rng.normal(0, 30, N))
    if v == "soleil":    # chaleur ambiante sans gaz
        return build(0.03, b["dist"] + rng.normal(0, 4, N),
                     rng.uniform(28, 38) + k * rng.uniform(.1, .5) + rng.normal(0, .2, N),
                     b["gas"] + rng.normal(0, 30, N))
    return build(rng.uniform(0, .3), b["dist"] + rng.normal(0, 4, N),   # cuisine : gaz modéré
                 rng.uniform(24, 32) + rng.normal(0, .2, N),
                 rng.uniform(800, 1300) + k * rng.uniform(0, 60) + rng.normal(0, 40, N))


GEN = {"normal": normal, "intrusion": intrusion, "incident_domestique": incident,
       "fausse_alerte": fausse_alerte}


def make(n_per_class=1000):
    rows = [compute_features(GEN[l]()) + [l] for l in LABELS for _ in range(n_per_class)]
    return pd.DataFrame(rows, columns=FEATURES + ["label"]).sample(frac=1, random_state=1)


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    df = make(); df.to_csv("data/dataset.csv", index=False)
    print(df.label.value_counts()); print("-> data/dataset.csv")

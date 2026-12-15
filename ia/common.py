"""Configuration et extraction de caractéristiques (partagées par tous les scripts IA)."""
import numpy as np

BROKER, PORT = "broker.hivemq.com", 1883
PREFIX = "maison_x7k2"          # CHANGEZ-LE (unique) pour ne pas croiser les messages d'autres étudiants
WINDOW = 5                      # nombre de mesures par fenêtre d'analyse
FEATURES = ["pir_ratio", "dist_min", "dist_delta", "temp", "temp_delta", "gas", "gas_delta"]
LABELS = ["normal", "intrusion", "incident_domestique", "fausse_alerte"]
DANGER = {"intrusion", "incident_domestique"}


def compute_features(w):
    """w : liste de WINDOW dicts {pir, dist, temp, gas}."""
    pir = [r["pir"] for r in w]; d = [r["dist"] for r in w]
    t = [r["temp"] for r in w];  g = [r["gas"] for r in w]
    return [float(np.mean(pir)), float(min(d)), d[-1] - d[0],
            t[-1], t[-1] - t[0], g[-1], g[-1] - g[0]]

"""Entraîne le classifieur (RandomForest) + détecteur d'anomalies (IsolationForest)."""
import os, joblib, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, IsolationForest
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, ConfusionMatrixDisplay
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from common import FEATURES, LABELS
import generate_dataset


def train(verbose=True):
    os.makedirs("data", exist_ok=True)
    if not os.path.exists("data/dataset.csv"):
        generate_dataset.make().to_csv("data/dataset.csv", index=False)
    df = pd.read_csv("data/dataset.csv")
    if os.path.exists("data/feedback.csv"):          # auto-apprentissage : retours de l'utilisateur
        fb = pd.read_csv("data/feedback.csv")
        df = pd.concat([df] + [fb] * 5, ignore_index=True)   # les retours réels pèsent plus
    X, y = df[FEATURES], df["label"]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=.25, stratify=y, random_state=0)

    if verbose:   # comparaison de modèles
        for name, m in {"RandomForest": RandomForestClassifier(200, random_state=0),
                        "GradientBoosting": GradientBoostingClassifier(random_state=0),
                        "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier(7))}.items():
            print(f"{name:18s} CV F1 macro = {cross_val_score(m, Xtr, ytr, cv=5, scoring='f1_macro').mean():.3f}")

    clf = RandomForestClassifier(300, random_state=0).fit(Xtr, ytr)
    pred = clf.predict(Xte)
    if verbose:
        print("\n", classification_report(yte, pred, digits=3))
        ConfusionMatrixDisplay.from_predictions(yte, pred, labels=LABELS, xticks_rotation=30)
        plt.tight_layout(); plt.savefig("data/confusion_matrix.png", dpi=120)
        imp = sorted(zip(FEATURES, clf.feature_importances_), key=lambda a: -a[1])
        print("Importance des variables:", [(n, round(v, 3)) for n, v in imp])

    clf = RandomForestClassifier(300, random_state=0).fit(X, y)       # modèle final sur tout
    iso = IsolationForest(contamination=.02, random_state=0).fit(X[y == "normal"])
    joblib.dump({"clf": clf, "iso": iso}, "data/model.joblib")
    return clf, iso


if __name__ == "__main__":
    train()

# À coller dans UNE cellule Google Colab (après : !pip -q install flask pyngrok scikit-learn)
# Remplacez les données synthétiques par votre jeu de données réel (colonne cible : reussi = 0/1).
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from flask import Flask, request, jsonify
from pyngrok import ngrok
from google.colab import userdata   # secret Colab nommé NGROK_TOKEN

CH = ["heures_etude", "absences", "moyenne_precedente", "participation", "sommeil"]
rng = np.random.default_rng(0); n = 3000
X = pd.DataFrame({"heures_etude": rng.uniform(0, 25, n), "absences": rng.integers(0, 15, n),
                  "moyenne_precedente": rng.uniform(4, 19, n), "participation": rng.uniform(0, 10, n),
                  "sommeil": rng.uniform(4, 10, n)})
z = (-6 + .18*X.heures_etude - .15*X.absences + .35*X.moyenne_precedente + .1*X.participation
     - .15*abs(X.sommeil - 7.5))
y = (rng.random(n) < 1/(1+np.exp(-z))).astype(int)
modele = GradientBoostingClassifier().fit(X, y)

api = Flask(__name__)
@api.post("/predict")
def predict():
    d = request.get_json(force=True)
    ligne = pd.DataFrame([[float(d[k]) for k in CH]], columns=CH)
    return jsonify(probabilite=float(modele.predict_proba(ligne)[0, 1]))

ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))
print("COLAB_URL =", ngrok.connect(5000).public_url)   # copiez cette URL dans le backend
api.run(port=5000)

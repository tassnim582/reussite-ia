# Réussite des étudiants — application web

## Lancer le backend
    pip install -r requirements.txt
    export COLAB_URL="https://xxxx.ngrok-free.app"   # optionnel (sans lui : modèle local de démonstration)
    export WEBHOOK_URL="https://..."                  # optionnel : alerte si risque élevé
    python app.py     # puis ouvrir http://localhost:5000

## Brancher Google Colab
1. Ouvrez un notebook Colab, installez : `!pip -q install flask pyngrok scikit-learn`
2. Ajoutez votre jeton ngrok dans les Secrets Colab (`NGROK_TOKEN`).
3. Collez `colab_modele.py` dans une cellule, exécutez, copiez l'URL affichée dans `COLAB_URL`.
Le notebook doit rester ouvert pendant l'utilisation.

## Automatisation (dans app.py)
Enregistrer un étudiant déclenche `traiter()` : prédiction (Colab, sinon secours local) → niveau de risque
→ plan d'action selon des règles → alerte webhook si risque élevé. `/api/recalculer` relance tout.

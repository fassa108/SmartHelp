# SmartHelp

Application d'analyse automatisée de réclamations clients. L'utilisateur envoie un texte, une photo ou un message vocal, et SmartHelp propose un statut pour sa réclamation, avec une explication.

## Fonctionnement

1. **Audio** : transcription du message vocal avec Whisper.
2. **Image** : description de la photo du produit par un modèle de vision.
3. **RAG** : recherche de la règle applicable dans la FAQ, avec ChromaDB.
4. **Diagnostic** : un LLM (via Groq) propose un statut, un niveau de confiance et une explication.

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| [`backend/`](backend/) | API REST (Python, FastAPI) |
| [`frontend/`](frontend/) | Interface web (Vue.js 3, Vite, Bootstrap) |

## Démarrage rapide

Créer un fichier `backend/.env` avec une clé Groq :

```
GROQ_API_KEY=votre_cle_groq
```

Lancer l'API :

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Lancer l'interface, dans un autre terminal :

```bash
cd frontend
npm install
npm run dev
```

L'interface s'ouvre sur `http://127.0.0.1:5173` et la documentation de l'API sur `http://127.0.0.1:8000/docs`.

Les détails sont dans le [README du backend](backend/README.md) et celui du [frontend](frontend/README.md).

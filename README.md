# SmartHelp

Application d'analyse automatisée de réclamations clients. L'utilisateur envoie un texte, une photo ou un message vocal, et SmartHelp propose un statut pour sa réclamation, avec une explication.

## Fonctionnement

1. **Audio** : transcription du message vocal avec Whisper (via Groq).
2. **Image** : description de la photo et des défauts visibles par un modèle de vision (Qwen, via Groq).
3. **RAG** : recherche de la règle applicable dans la FAQ, avec ChromaDB et des embeddings all-MiniLM-L6-v2.
4. **Diagnostic** : un LLM (via Groq) propose un statut, un niveau de confiance et une explication.
5. **Historique** : la réclamation et son résultat sont enregistrés dans PostgreSQL. Les photos et les enregistrements audio ne sont pas conservés.

## Branches

- `modeles-locaux` : première version, avec Whisper et le modèle de vision exécutés sur le serveur (PyTorch, Transformers).
- `deploiement` : version en ligne, où ces modèles sont appelés par API chez Groq.

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| [`backend/`](backend/) | API REST (Python, FastAPI) |
| [`frontend/`](frontend/) | Interface web (Vue.js 3, Vite, Bootstrap) |

## Démarrage rapide

Copier `backend/.env.example` vers `backend/.env`, puis renseigner la clé Groq. `DATABASE_URL` est facultative : sans elle, les réclamations ne sont pas enregistrées.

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

## Déploiement sur Vercel

Le fichier `vercel.json` publie l'interface et l'API dans un seul projet, sous la même adresse. À l'import du dépôt, garder la racine du dépôt comme « Root Directory », puis ajouter ces variables d'environnement :

| Variable | Valeur |
|---|---|
| `GROQ_API_KEY` | Clé API Groq |
| `DATABASE_URL` | Adresse de connexion PostgreSQL (sur Supabase : « Transaction pooler ») |

La table `smarthelp.tickets` est créée automatiquement à la première réclamation.

Les détails sont dans le [README du backend](backend/README.md) et celui du [frontend](frontend/README.md).

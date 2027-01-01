# Support Ticket Assistant

> Assistant API pour la création automatisée de tickets de support à partir d'audio, d'images et de texte.

## Description

Ce projet fournit une API FastAPI qui reçoit un audio, une image et/ou une description textuelle, puis exécute une chaîne de traitements (transcription audio, analyse d'image, recherche RAG et diagnostic LLM) pour produire un ticket de support structuré.

## Caractéristiques

- Transcription audio (Whisper, via Groq)
- Analyse d'image (description et défauts visibles, modèle de vision via Groq)
- Recherche augmentée par récupération (RAG) sur la FAQ locale
- Diagnostic / recommandation via un LLM externe (clé GROQ)
- Historique des réclamations dans PostgreSQL
- Points d'entrée d'API pour tests unitaires des services

## Structure du projet

- [app/](app/) : code principal de l'application
- [app/main.py](app/main.py) : point d'entrée FastAPI
- [app/routes.py](app/routes.py) : routes exposées (endpoint principal `/support-ticket` et endpoints de test)
- [app/config.py](app/config.py) : configuration via `.env` et `pydantic-settings`
- [app/services/](app/services/) : implémentations des services (audio, vision, rag, diagnostic)
- [app/database.py](app/database.py) : table des réclamations (PostgreSQL, SQLAlchemy)
- [app/core/](app/core/) : orchestrateur qui compose les services
- [app/data/](app/data/) : données projet (ex. `faq.txt`, base Chroma)
- `requirements.txt` : dépendances Python

## Installation

1. Cloner le dépôt et se placer dans le dossier `backend`.
2. Créer et activer un environnement virtuel :

```bash
python -m venv venv
source venv/bin/activate
```

3. Installer les dépendances :

```bash
pip install -r requirements.txt
```

## Configuration

Les paramètres sont gérés par `app/config.py` et peuvent être fournis via un fichier `.env` dans le dossier `backend`. Variables importantes :

- `GROQ_API_KEY` : clé API pour le service LLM externe (si utilisé)
- `GROQ_MODEL` : modèle Groq utilisé pour le diagnostic (par défaut `openai/gpt-oss-120b`)
- `PORT` : port d'exécution (par défaut `8000`)
- `WHISPER_MODEL` : modèle de transcription (par défaut `whisper-large-v3-turbo`)
- `VISION_MODEL` : modèle de vision (par défaut `qwen/qwen3.8-27b`, encore en préversion chez Groq)
- `DATABASE_URL` : adresse de connexion PostgreSQL (facultative)
- `DEBUG` : `true` pour activer les endpoints `/test/*` (désactivés par défaut)

Créer un fichier `.env` minimal si nécessaire :

```
GROQ_API_KEY=your_groq_api_key_here
PORT=8000
```

## Lancer l'application

Démarrer en mode développement avec Uvicorn :

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

L'API sera disponible sur `http://localhost:8000`. L'interface interactive Swagger est accessible via `http://localhost:8000/docs`.

## Endpoints principaux

- `GET /` : message d'accueil
- `GET /health` : état de santé
- `POST /support-ticket` : endpoint principal qui accepte `audio` (fichier), `image` (fichier) et/ou `description` (form field). Retourne `TicketResponse`.

Exemple d'appel minimal (description textuelle) :

```bash
curl -X POST "http://localhost:8000/support-ticket" -F "description=Mon imprimante ne s'allume plus"
```

Exemple d'envoi d'un fichier audio :

```bash
curl -X POST "http://localhost:8000/support-ticket" -F "audio=@/chemin/vers/audio.mp3" -F "description=Problème vocal"
```

Endpoints de test (unitaires pour chaque service, actifs seulement avec `DEBUG=true`) :

- `POST /test/audio` : teste uniquement le service audio
- `POST /test/image` : teste uniquement le service vision
- `POST /test/rag` : teste uniquement le service RAG
- `POST /test/diagnostic` : teste le service de diagnostic

## Schéma de réponse

La réponse principale est définie par `app/models/schemas.py` (`TicketResponse`) et contient :

- `ticket_id` : numéro de la réclamation, si elle a été enregistrée
- `transcription` : transcription audio (optionnel)
- `description_image` : description / diagnostic image (optionnel)
- `rag_rule` : résultat de la recherche RAG (optionnel)
- `ticket_status` : statut suggéré du ticket
- `confidence` : confiance du diagnostic (float)
- `reasoning` : explication / raisonnement (optionnel)

## Données & persistance

Le dossier `app/data/` contient les ressources locales (ex. `faq.txt`). La FAQ est indexée par ChromaDB, dans le dossier temporaire du serveur, à la première réclamation ; le modèle d'embeddings est téléchargé à ce moment-là.

Chaque réclamation est enregistrée dans la table `smarthelp.tickets` : textes, statut, confiance, explication et date. Les photos et les fichiers audio ne sont pas conservés.

## Tests et développement

- Utilisez les endpoints `/test/*` pour vérifier rapidement les services.
- Pour le développement, activez `DEBUG` dans `.env` ou via `app/config.py`.

## Contribution

Les contributions sont bienvenues : ouvrez une issue pour discuter d'une fonctionnalité, puis soumettez une Pull Request.

## Licence

Ajoutez ici la licence souhaitée (ex. MIT) ou supprimez cette section si le dépôt est privé.

# Support Ticket Assistant API
API FastAPI pour l'automatisation des réclamations clients.
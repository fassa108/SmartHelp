# SmartHelp Frontend

Interface Vue 3 minimaliste pour envoyer une réclamation à l’API SmartHelp. Elle accepte un message texte, une image, un enregistrement vocal, ou n’importe quelle combinaison de ces éléments. L’interface ne garde pas d’historique ; l’API enregistre le texte des réclamations si une base est configurée.

## Démarrage local

1. Depuis le dossier `backend`, démarrer l’API :

   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```

2. Dans un autre terminal, depuis le dossier `frontend`, installer les dépendances et démarrer l’interface :

   ```powershell
   npm install
   npm run dev
   ```

3. Ouvrir l’adresse affichée par Vite, par défaut `http://127.0.0.1:5173`.

Le serveur Vite transmet `/support-ticket` à l’API sur `http://127.0.0.1:8000`. L’enregistrement audio est converti en WAV mono 16 kHz dans le navigateur (90 secondes au maximum) et la photo est réduite avant l’envoi, pour respecter la limite de 4,5 Mo par requête de Vercel.

L’accès au microphone nécessite l’autorisation du navigateur et une origine sécurisée (HTTPS ou localhost).

La taille maximale côté interface est de 50 Mo, comme la valeur par défaut de l’API. Si `MAX_FILE_SIZE_MB` est modifiée dans l’environnement de l’API, définissez la même valeur dans `VITE_MAX_FILE_SIZE_MB` (voir `.env.example`).

## Build

```powershell
npm run build
```

Le dossier de sortie est `dist/`. Sur Vercel, le fichier `vercel.json` à la racine transmet `/support-ticket` à l’API.

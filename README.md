# SmartHelp Frontend

Interface Vue 3 minimaliste pour envoyer une réclamation à l’API SmartHelp. Elle accepte un message texte, une image, un enregistrement vocal, ou n’importe quelle combinaison de ces éléments. Aucun historique de conversation n’est conservé.

## Démarrage local

1. Depuis le dossier `SmartHelp`, démarrer l’API :

   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```

2. Dans un autre terminal, depuis le dossier `SmartHelp-frontend`, installer les dépendances et démarrer l’interface :

   ```powershell
   npm install
   npm run dev
   ```

3. Ouvrir l’adresse affichée par Vite, par défaut `http://127.0.0.1:5173`.

Le serveur Vite transmet `/support-ticket` à l’API sur `http://127.0.0.1:8000`. L’enregistrement audio est converti en WAV dans le navigateur, format accepté par l’API existante.

L’accès au microphone nécessite l’autorisation du navigateur et une origine sécurisée (HTTPS ou localhost).

La taille maximale côté interface est de 50 Mo, comme la valeur par défaut de l’API. Si `MAX_FILE_SIZE_MB` est modifiée dans l’environnement de l’API, définissez la même valeur dans `VITE_MAX_FILE_SIZE_MB` (voir `.env.example`).

## Build

```powershell
npm run build
```

## Tests

```powershell
npm test
```

Le dossier de sortie est `dist/`. En production, configurez le serveur web pour transmettre `/support-ticket` à l’API SmartHelp.

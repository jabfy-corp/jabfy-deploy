# Jabfy Deploy

Point d'entrée unique pour assembler, démarrer et arrêter Jabfy. Les dépôts
applicatifs fournissent leurs images et bibliothèques ; Deploy possède la topologie,
les connexions, les volumes et les contrôles de santé.

Documentation du composant : [docs/README.md](docs/README.md). Ces pages sont la
source destinée à la section Composants de `jabfy-docs`, après fusion sur `main`.

Pour déployer le regroupement `regroupement-1412` (branche `deploy-regroupement-1412`),
suivre [la page dédiée](docs/regroupement-1412.md).

## Deploy V1 — lancer la maison virtuelle

Depuis ce dépôt, avec Docker Compose 2.24.4 ou ultérieur, Git et Python 3.9 ou ultérieur :

```bash
cp .env.exemple .env  # première installation
python3 scripts/deploy.py up
python3 scripts/deploy.py model
python3 scripts/deploy.py status
```

Ouvrir [la maison virtuelle](http://127.0.0.1:8080). La commande `model` installe
le modèle local pour l'onglet IA. Pour arrêter les services et conserver maison,
audit et modèle, utiliser `python3 scripts/deploy.py down`.

Dans `.env`, choisir **un moteur** avec `JABFY_AI_BACKEND` :

| Valeur | Préparation du modèle |
|---|---|
| `ollama` (par défaut) | `deploy.py model` télécharge `JABFY_OLLAMA_MODEL` dans le volume Ollama. |
| `llama.cpp` | Définir `JABFY_GGUF_PATH` vers un fichier GGUF compatible déjà téléchargé. `up` démarre llama.cpp et charge ce fichier en lecture seule. `model` affiche son alias `jabfy`. |

Après un changement de moteur ou de modules, relancer `python3 scripts/deploy.py up`.
La maison et les modèles Ollama sont conservés.

| Module | Lancement avec Deploy V1 |
|---|---|
| Core, Simulation, Bus, Guard | Démarrés par défaut. Bus et Guard sont embarqués dans le simulateur. Core écoute sur la boucle locale au port 8000. |
| Desktop | Dans un autre terminal après `up`, lancer `python3 scripts/deploy.py desktop`. Requiert le dépôt frère `jabfy-desktop`, Node/npm, Rust et les prérequis Tauri du système. La fenêtre utilise le Core sur le port 8000. |
| STT | Ajouter `stt` à `JABFY_MODULES` sur Linux avec un micro ALSA. Définir `JABFY_AUDIO_GID` avec `stat -c %g /dev/snd/controlC0`. La première transcription nécessite le téléchargement du modèle Whisper. Suivi sur [localhost:5000/state](http://127.0.0.1:5000/state). L’envoi au Core est désactivé tant que le contrat de la branche STT est en revue. |
| Website | Ajouter `website` à `JABFY_MODULES`. Site sur [localhost:8082](http://localhost:8082), API sur [localhost:3001/api/health](http://localhost:3001/api/health). |
| TTS | Service Kokoro natif. Avec le dépôt frère contenant le serveur, installer espeak-ng et les modèles selon son README, puis définir `JABFY_TTS_ASSETS` et `JABFY_TTS_URL` dans `.env` (exemple macOS fourni). Lancer `python3 scripts/deploy.py tts` dans un second terminal. Le Core utilise cette URL pour les lectures audio. |
| Web, Mobile | Dépôts réservés aux futures interfaces. Aucun processus à démarrer. |
| Docs, Prototype | Documentation et ancien prototype, hors du lancement V1. |

Pour combiner les options, utiliser `JABFY_MODULES=stt,website`. Une valeur vide
démarre uniquement la maison et son moteur IA. `python3 scripts/deploy.py modules`
affiche l’inventaire et les options sélectionnées.
Voir le [guide V1 et les tests reproductibles](docs/deploy-v1.md).

## V0.0.1 — lancement historique depuis les copies de travail

Placer `jabfy-deploy`, `jabfy-core`, `jabfy-bus`, `jabfy-guard` et `jabfy-simulation`
côte à côte avec les changements V0.0.1. Ouvrir Docker Desktop, puis, depuis ce dépôt :

```bash
python3 scripts/start.py --check  # vérifie la configuration, sans démarrer
python3 scripts/start.py          # construit, démarre et télécharge le modèle
```

Ouvrir **http://127.0.0.1:8080**. `--no-ai` évite le téléchargement du modèle ; les
contrôles manuels restent disponibles. Python 3 est nécessaire pour le lanceur.

```bash
docker compose -f compose.local.yml ps
docker compose -f compose.local.yml logs --tail=100
docker compose -f compose.local.yml down # conserve les données, ne pas ajouter -v
```

Sans lanceur : `docker compose -f compose.local.yml up --build -d --wait`, puis
`docker compose -f compose.local.yml exec ollama ollama pull qwen2.5:1.5b` pour l'IA.

Cette configuration construit les sources locales tant que les images intégrées
ne sont pas publiées. Elle lance Simulation, Core, Ollama et MQTT. **Guard est une
bibliothèque et Bus reste embarqué dans le runtime Simulation** : pas de faux
services indépendants. Seuls les appareils virtuels sont pilotés.

Le nom technique du projet Compose reste `jabfy-simulation` pour conserver les
conteneurs/volumes existants. Le plan et l'audit restent dans `../jabfy-simulation/data`.
Ne pas lancer l'ancienne stack en parallèle. Plus de détails : [guide V0.0.1](docs/v0.0.1.md).

Tests de l'orchestration : `python3 -m pytest -q tests` (installer `pytest` et `PyYAML`).

## Déploiement par images publiées — configuration historique

Le fichier `docker-compose.yml` conserve la configuration GHCR historique, séparée
de `compose.local.yml`. Ses digests dans `deployment.env` sont encore des placeholders :
ce n'est pas le lancement de la V0.0.1 et il ne faut pas démarrer les deux stacks ensemble.
Le chemin par images immuables reste prévu pour la distribution, sans build local.

### Setup

1. Replace every placeholder in the versioned `deployment.env` lock file with
   the digest shown by a successful source
   repository publishing workflow.
2. Authenticate the target machine to GHCR if the images remain private.
3. Start the stack:

```bash
docker compose --env-file deployment.env up -d
```

The optional STT listener requires a published daemon image and a Linux host
with an ALSA microphone. Select the corresponding control device below. Compose
mounts the microphone and preserves the downloaded Whisper model in `stt-models`.
The `voice` profile remains an alias. Capture can be monitored at
`http://127.0.0.1:5000/state`. End-to-end forwarding to Core is tracked in deploy#7.

```bash
JABFY_AUDIO_GID="$(stat -c %g /dev/snd/controlC0)" docker compose --env-file deployment.env --profile stt up -d
```

## Image updates

Producer workflows can send an `image-published` repository-dispatch event. The
`update-image-digest` workflow validates the SHA-256 digest and opens a pull
request that updates `deployment.env`. Configure these repository secrets before
enabling cross-repository updates:

- `JABFY_DEPLOY_DISPATCH_TOKEN` in each producer repository: a fine-grained
  token or GitHub App token with access to dispatch events in `jabfy-deploy`.
- `JABFY_DEPLOY_PR_TOKEN` in this repository when `GITHUB_TOKEN` cannot create
  pull requests under the organisation's branch policies.

Review each generated pull request before merging it. The merged file is the
auditable record of the exact images deployed.

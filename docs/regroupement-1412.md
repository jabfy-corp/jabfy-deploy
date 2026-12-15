# Déployer le regroupement du 14 décembre (`regroupement-1412`)

Cette branche de `jabfy-deploy` (`deploy-regroupement-1412`) fige les sources du
regroupement : chaque dépôt applicatif a une branche `regroupement-1412`, et
[sources.lock.json](../sources.lock.json) pointe sur leurs têtes exactes. Un
membre du groupe n'a donc besoin de cloner que `jabfy-deploy` ; le lanceur
récupère lui-même les bons commits.

## Révisions déployées

| Composant | Branche ou tag | Commit |
|---|---|---|
| jabfy-core | `regroupement-1412` | `1c7902bc26980ce49f4836ff6854d331783e1826` |
| jabfy-guard | `regroupement-1412` | `c3b29ee17c55fd89ae79ef8cd06c8d62d877dc38` |
| jabfy-simulation | `regroupement-1412` | `8b59a834b5ecd38c4988a55740d91c6c221767df` |
| jabfy-bus | tag `v0.1.0` | `170c7f3721ad4beb1f38fbe8f4fbd52226a29c99` |
| jabfy-desktop | `regroupement-1412` | `a02db892a6e80f9772c52261548fc58dc19e2a43` (optionnel, voir plus bas) |
| jabfy-docs | `regroupement-1412` | `ad803387a574bbd666e499f61927afe428c8efb4` (documentation, non déployée) |

Les commits de `jabfy-core` et de `jabfy-simulation` sont ceux des têtes locales
du 15 décembre (core : avance rapide jusqu'à la correction du message coupé, doc
de l'agent ; simulation : fusion de `sim-interface-retouches`, doc). Ils ne sont
valides qu'une fois les branches `regroupement-1412` de ces deux dépôts poussées :
avant, `deploy.py` ne retrouve pas ces commits sur GitHub.

Core installe Bus (tag `v0.1.0`) et Guard (commit `1c923db`, ancêtre de la tête de
Guard ci-dessus) depuis GitHub pendant le build de son image. La simulation
embarque Bus et Guard aux commits du verrou. Les modules optionnels STT et site web
gardent leurs commits précédents.

## Prérequis

- Git, avec un accès en lecture à l'organisation `jabfy-corp` (clé SSH enregistrée sur GitHub).
- Python 3.9 ou plus.
- Docker avec Compose 2.24.4 ou plus (option `up --wait`), daemon démarré.
- Internet pour le premier build et le téléchargement du modèle ; quelques Go de disque.
- Ports locaux 8080 (maison virtuelle), 8000 (Core) et 1883 (MQTT) libres.
  Sinon, voir « Si un port est pris ».

## Lancer

```bash
git clone --branch deploy-regroupement-1412 git@github.com:jabfy-corp/jabfy-deploy.git
cd jabfy-deploy
cp .env.exemple .env
python3 scripts/deploy.py up
python3 scripts/deploy.py model
```

- `up` lit le verrou, récupère les quatre commits (aucun clone frère nécessaire),
  construit les images et attend que les services soient sains. Le premier
  lancement dure plusieurs minutes.
- `model` télécharge le modèle local `qwen2.5:1.5b` dans Ollama. Les contrôles
  manuels fonctionnent sans modèle.
- `.env` est local : il n'est jamais commité. Les réglages possibles
  (moteur d'IA, modules, ports) sont commentés dans `.env.exemple`.

## Vérifier que ça marche

```bash
python3 scripts/deploy.py status
curl -fsS http://127.0.0.1:8000/health
```

- `status` doit montrer `core`, `jabfy-sim`, `mosquitto` et `ollama` en état `running`
  (`healthy` pour ceux qui ont un contrôle de santé).
- La commande `curl` doit répondre sans erreur.
- Ouvrir http://127.0.0.1:8080 : la maison virtuelle s'affiche et les contrôles
  manuels répondent.

## Arrêter

```bash
python3 scripts/deploy.py down
```

Les données (maison, journal d'audit, modèles) sont conservées dans des volumes
Docker. `down` ne les supprime pas.

## Si un port est pris

```bash
SIM_PORT=8082 MQTT_PORT=1884 CORE_PORT=8001 python3 scripts/deploy.py up
```

Utiliser les mêmes variables pour `status` et `down`. Pour une instance séparée
d'une autre déjà lancée, ajouter `COMPOSE_PROJECT_NAME=jabfy-regroupement`
à toutes les commandes.

## Application Desktop (optionnel)

Le lanceur ne la construit pas dans Docker. Il faut Node.js, npm et les prérequis Tauri.
Cloner Desktop à côté de `jabfy-deploy`, puis, la stack étant démarrée :

```bash
cd ..
git clone --branch regroupement-1412 git@github.com:jabfy-corp/jabfy-desktop.git
cd jabfy-deploy
python3 scripts/deploy.py desktop
```

Dans l'application, ouvrir **Maison 3D** et indiquer le port de la simulation
dans Configuration si `SIM_PORT` a été changé.

## Mettre à jour

Sur cette branche, un nouveau commit de composant se déclare en changeant son SHA complet
dans `sources.lock.json`, puis en relançant `up`. Pour contrôler les valeurs
sans rien construire : `python3 -m json.tool sources.lock.json`.

## Limites

- Le lanceur ne vérifie pas que le commit du verrou appartient bien à `regroupement-1412` :
  c'est le tableau ci-dessus qui fait foi.
- Les images Python et les dépendances transitives sont résolues au build, pas figées.
- Si le build échoue pendant l'installation de Bus ou de Guard par Core, vérifier l'accès
  réseau à GitHub.

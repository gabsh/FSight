# Kubernetes

```
k8s/
  base/             commun à tous les environnements, un dossier par composant
  overlays/local/   cluster sur votre machine : images locales, HTTP sans domaine
  overlays/prod/    VPS : domaines, certificat, redirection
```

Chaque dossier contient un `kustomization.yaml` qui liste ce qu'il assemble.
Voir le YAML final sans rien appliquer :

```bash
kubectl kustomize k8s/overlays/local
```

## Tester en local avec k3d

Il faut Docker, k3d et kubectl. Toutes les commandes se lancent à la racine du dépôt.

```bash
k3d cluster create fsight -p "8080:80@loadbalancer"
```

```bash
docker build -f app/Dockerfile.api -t gabinn/fsight-api:dev app
docker build -f frontend/Dockerfile.prod -t gabinn/fsight-frontend:dev frontend
k3d image import gabinn/fsight-api:dev gabinn/fsight-frontend:dev -c fsight
```

Vérifier que `kubectl config current-context` affiche `k3d-fsight`, puis :

```bash
kubectl apply -k k8s/overlays/local
```

Puis les clés, une seule fois (les variables doivent être définies dans votre terminal) :

```bash
kubectl -n fsight create secret generic fsight-secrets \
  --from-literal=OPENAI_API_KEY="$OPENAI_API_KEY" \
  --from-literal=VOYAGE_API_KEY="$VOYAGE_API_KEY"
```

Le site répond sur http://localhost:8080. Après un changement de code : reconstruire
l'image, la réimporter, puis `kubectl -n fsight rollout restart deployment/<nom>`.
Tout effacer : `k3d cluster delete fsight`.

Qdrant démarre vide : `/dates` et `/search` échouent tant que l'ingestion n'a pas tourné
(`kubectl apply -f jobs/ingestor-job.yaml`). Elle appelle l'API d'embeddings, qui est payante.

## Déploiement en production

Un push sur `main` lance `.github/workflows` : validation des manifestes, construction
des images (taguées `latest` et avec le numéro du commit), puis sur le VPS
`overlays/prod` avec le tag du commit.

Revenir à la version précédente d'un composant :

```bash
sudo kubectl -n fsight rollout undo deployment/<nom>
```

Ne pas lancer `kubectl apply -k k8s/overlays/prod` à la main : les images reviendraient à `latest`.

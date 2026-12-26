# Détection d'anomalies sur métriques de serveurs AWS

Pipeline de données de bout en bout : ingestion de métriques CloudWatch réelles, contrôle qualité,
stockage PostgreSQL, détection d'anomalies, API REST et dashboard.

![Dashboard](docs/dashboard.png)

```mermaid
flowchart LR
  A[CSV et annotations<br/>GitHub] -->|extract| B[Cache local]
  B -->|transform<br/>contrôle qualité| C[(PostgreSQL)]
  C -->|detect| D[Alertes<br/>et évaluation]
  D --> C
  C --> E[API FastAPI]
  C --> F[Dashboard Streamlit]
```

## Démarrage

```bash
docker compose up --build
```

- Dashboard : http://localhost:8501
- API et documentation : http://localhost:8000/docs

## Données

17 séries AWS (EC2, RDS, ELB) du [Numenta Anomaly Benchmark](https://github.com/numenta/NAB)
(licence MIT), une mesure toutes les 5 minutes, avec les incidents annotés. Les données sont
téléchargées à un commit figé et ne sont pas copiées dans ce dépôt.

## Résultats

Seuil et persistance sont réglés sur 8 séries `dev`. Les chiffres ci-dessous viennent de 9 autres
séries `test`, avec 19 incidents. Référence : le même nombre d'alertes placées au hasard.

| Détecteur | Incidents détectés | Fausses alertes | F1 dev | F1 test | F1 hasard |
|---|---|---|---|---|---|
| Isolation Forest | 7 / 19 | 26 | 0,29 | **0,27** | 0,13 |
| Z-score robuste | 7 / 19 | 67 | 0,53 | 0,15 | 0,16 |

**Lecture.** Le z-score semblait le meilleur sur `dev`, mais il ne fait pas mieux que le hasard sur de
nouvelles séries : c'est du surapprentissage du réglage. L'Isolation Forest généralise mieux, sans
être assez fiable pour une astreinte (environ un incident sur trois).

**Limites.** 19 incidents, c'est peu : les scores bougent beaucoup d'un réglage à l'autre. Une première
version sans règle de persistance donnait l'ordre inverse sur `test` (z-score 0,30, Isolation
Forest 0,11). Les séries `test` ont donc été consultées deux fois.

## Choix techniques

- **Rejouable** : `COPY` vers une table temporaire puis `ON CONFLICT DO UPDATE`, une transaction par série.
- **Trous conservés** : une mesure absente reste `NULL` et est comptée dans `load_audit`.
- **Pas de fuite du futur** : le score à l'instant *t* n'utilise que le passé, et un test le vérifie.
- **Évaluation par incident** : une alerte regroupe les points espacés de moins d'une heure.

## Développement

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
docker compose up -d db
export TEST_DATABASE_URL=postgresql://metrics:metrics@localhost:5432/metrics
pytest && ruff check .
anomaly-pipeline run
```

| Dossier | Contenu |
|---|---|
| `src/anomaly_pipeline/` | `extract`, `transform`, `db`, `detect`, `evaluate`, `api`, `dashboard` |
| `sql/schema.sql` | Tables, contraintes et vues analytiques |
| `tests/` | Tests unitaires et tests d'intégration PostgreSQL |

## Pistes

Saisonnalité hebdomadaire, ordonnancement avec Airflow, ingestion en continu avec Kafka.

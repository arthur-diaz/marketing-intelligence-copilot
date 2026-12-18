# Marketing Intelligence Copilot

**Une plateforme d'analyse marketing augmentée par l'intelligence artificielle, de la transformation des données à l'aide à la décision.**

Ce projet personnel combine Data Engineering, Data Analytics, Machine Learning et IA générative afin de transformer des données transactionnelles e-commerce en informations directement exploitables par les équipes marketing.

Il associe un entrepôt de données BigQuery, des transformations dbt, un modèle prédictif de réachat, un tableau de bord interactif et un assistant conversationnel capable d'interroger les données en langage naturel.

## Aperçu du dashboard

Le tableau de bord Streamlit réunit les analyses marketing, le ciblage prédictif et le Copilot IA dans une même interface.

![Vue d'ensemble : ventes, commandes et panier moyen](docs/screenshots/overview.webp)

<details>
<summary><strong>Segmentation RFM — profils et contribution monétaire</strong></summary>

![Segmentation des clients et contribution monétaire par segment RFM](docs/screenshots/segmentation.webp)

</details>

<details>
<summary><strong>Analyse de la rétention — matrice des cohortes</strong></summary>

![Matrice de rétention des cohortes mensuelles](docs/screenshots/retention.webp)

</details>

<details>
<summary><strong>Scoring de réachat à 30 jours — distributions, déciles et ciblage</strong></summary>

![Scoring LightGBM, déciles et sélection des clients](docs/screenshots/scoring.webp)

</details>

<details>
<summary><strong>Copilot IA — question métier, résultats BigQuery et traçabilité SQL</strong></summary>

![Copilot IA avec une réponse métier, la requête SQL et les métadonnées BigQuery](docs/screenshots/copilot.webp)

</details>

*Captures de l'application locale sur les données historiques du projet.*

## 1. Objectifs du projet

Le projet répond à plusieurs problématiques métier :

- **Pilotage commercial** : suivre les ventes, les commandes, le panier moyen et l'évolution de la clientèle.
- **Segmentation client** : identifier des profils comportementaux grâce à la méthode RFM (Récence, Fréquence, Montant).
- **Fidélisation** : mesurer la rétention des clients par cohorte d'achat.
- **Scoring prédictif** : estimer la probabilité de réachat à 30 jours et prioriser les clients à cibler.
- **Interprétabilité** : comprendre les facteurs associés aux prédictions grâce aux contributions SHAP.
- **Accessibilité des données** : permettre à des utilisateurs métier d'interroger les indicateurs en langage naturel, sans écrire de SQL.

## 2. Architecture

```mermaid
flowchart TD
    A["Données transactionnelles e-commerce"] --> B["BigQuery — marketing_raw"]
    B --> C["dbt — marketing_staging"]
    C --> D["dbt — marketing_marts"]
    D --> E["Préparation et entraînement ML"]
    E --> F["LightGBM + Optuna"]
    F --> G["Scoring client + SHAP"]
    G --> H["BigQuery — marketing_scores"]
    H --> I["Vue client enrichie"]
    D --> I
    D --> J["Tableau de bord Streamlit"]
    I --> J
    D --> K["Copilot IA — Gemini / Text-to-SQL"]
    I --> K
    K --> L["Requêtes GoogleSQL en lecture seule"]
    L --> M["BigQuery"]
    M --> N["Réponses et visualisations"]
    N --> J
```

L'architecture sépare les transformations de données, la modélisation prédictive et la restitution analytique afin de faciliter la maintenance, la vérification des indicateurs et l'évolution du projet.

## 3. Technologies utilisées

| Domaine | Technologies |
|---|---|
| Langages | Python, SQL (GoogleSQL) |
| Entrepôt de données | Google BigQuery |
| Transformation et qualité des données | dbt |
| Analyse et visualisation | pandas, NumPy, Plotly, Streamlit |
| Machine Learning | scikit-learn, LightGBM, Optuna |
| Interprétabilité | Contributions SHAP |
| IA générative | Google Gemini, Text-to-SQL |
| Gestion des dépendances | uv |
| Tests et industrialisation | pytest, Docker, Docker Compose, GitHub Actions |

## 4. Données et modélisation analytique

Le projet repose sur un historique de transactions e-commerce allant du **1er décembre 2009 au 9 décembre 2011**. Les montants sont exprimés en livres sterling (GBP).

Les données sont organisées dans les datasets BigQuery suivants :

| Dataset | Rôle |
|---|---|
| `marketing_raw` | Données sources |
| `marketing_staging` | Nettoyage, standardisation et préparation |
| `marketing_marts` | Tables analytiques, indicateurs, segmentation, cohortes et préparation du Machine Learning |
| `marketing_scores` | Résultats du scoring prédictif |

Les principales tables et vues exposées au Copilot sont :

| Table ou vue | Granularité | Contenu |
|---|---|---|
| `monthly_kpis` | Un mois | Ventes, commandes, clients actifs et panier moyen |
| `customer_intelligence` | Un client identifié | Segmentation RFM, statut d'éligibilité, score de réachat et contributions SHAP |
| `cohort_retention` | Une cohorte et un mois d'activité | Taille de cohorte, clients actifs et taux de rétention |

Les transformations et tests dbt contribuent à la fiabilité des données et à la cohérence des définitions métier.

## 5. Fonctionnalités marketing

### Analyse de la performance commerciale

Le tableau de bord permet de suivre les indicateurs commerciaux, notamment le montant brut positif des ventes, le montant net signé des transactions, le nombre de commandes et le panier moyen.

### Segmentation RFM

La segmentation RFM caractérise les clients à partir de la récence du dernier achat, de la fréquence des commandes et du montant des achats. Elle permet notamment d'identifier les clients fidèles, les clients à risque et les clients inactifs.

La segmentation du 10 décembre 2011 couvre **5 878 clients identifiés**.

### Analyse des cohortes

Les clients sont regroupés selon le mois de leur premier achat observé dans l'historique. Les taux de rétention permettent ensuite d'observer l'évolution de l'activité des différentes cohortes.

### Prédiction du réachat à 30 jours

Le modèle estime la probabilité qu'un client éligible effectue un nouvel achat dans les 30 jours suivant la date de référence.

Les variables explicatives sont construites à partir de l'historique d'achat : récence, fréquence, montant, panier moyen et nombre de jours d'activité, sur différentes fenêtres temporelles.

La démarche de modélisation est documentée dans le notebook `05_repurchase_model.ipynb` et comprend :

1. La construction de 48 079 observations client-date (5 236 clients distincts, 16 dates de référence).
2. Un découpage temporel des données en apprentissage, validation et test.
3. La comparaison d'une référence fondée sur la récence avec une régression logistique, une Random Forest et LightGBM.
4. L'optimisation des hyperparamètres avec Optuna et une validation croisée temporelle.
5. La sélection de LightGBM et son réentraînement sur les données d'apprentissage et de validation.
6. L'évaluation sur le jeu de test temporel indépendant.
7. L'analyse des déciles, du lift, des gains cumulés et de la calibration.
8. L'interprétation des prédictions par les contributions SHAP et la sauvegarde du modèle avec ses métadonnées.

#### Performances du modèle

Jeu de test : juillet à septembre 2011, soit 8 267 observations client-date.

| Indicateur | Résultat |
|---|---:|
| ROC-AUC | 0,7476 |
| Average Precision (AP) | 0,6037 |
| Score de Brier | 0,1652 |
| Taux de réachat observé dans le test | 28,34 % |
| Taux de réachat du meilleur décile | 76,84 % |
| Lift du meilleur décile | 2,71 |
| Réacheteurs captés dans le meilleur décile | 27,19 % |

Le ciblage des quelque 10 % d'observations les mieux classées capte ainsi environ 27 % des réacheteurs du jeu de test. Leur taux de réachat est 2,71 fois supérieur à celui de l'ensemble du test.

Le modèle de scoring est appliqué à **3 477 clients** à la date de référence du 10 décembre 2011. Les clients non éligibles ne sont pas assimilés à des clients ayant une probabilité de réachat nulle.

Ce score mesure une propension naturelle au réachat et non l'effet causal d'une campagne marketing.

## 6. Copilot marketing

Le Copilot permet d'interroger les données analytiques en français à partir de questions métier.

Exemples de questions :

- Quel est le montant brut positif des ventes en novembre 2011 ?
- Combien de clients appartiennent au segment Dormant ?
- Quels clients ont les probabilités de réachat les plus élevées à 30 jours ?
- Comment évolue la rétention des différentes cohortes ?

### Principe de fonctionnement

```mermaid
flowchart LR
    A["Question utilisateur"] --> B["LLM + catalogue métier"]
    B --> C{"Demande exploitable ?"}
    C -->|Oui| D["Génération SQL"]
    C -->|Ambiguë| E["Demande de précision"]
    C -->|Non| F["Refus motivé"]
    D --> G["Validation et exécution BigQuery"]
    G --> H["Résultats réels"]
    H --> I["Restitution en langage naturel / graphique"]
```

Le LLM s'appuie sur un catalogue décrivant les tables, les colonnes, leurs types, leur granularité ainsi que les règles de calcul des indicateurs.

La génération SQL est séparée de la restitution des résultats. Les réponses chiffrées s'appuient sur les résultats effectivement retournés par BigQuery.

Le Copilot est conçu pour :

- Générer des requêtes GoogleSQL en lecture seule.
- Limiter les données interrogées aux tables et colonnes autorisées.
- Refuser les demandes hors périmètre et les tentatives de modification des données.
- Demander des précisions lorsque l'information nécessaire est ambiguë.
- Respecter les périodes couvertes et la granularité disponible.
- Restituer les résultats sous forme textuelle, tabulaire ou graphique selon la demande.

### Évaluation du Copilot

Deux jeux de questions permettent de vérifier séparément les comportements attendus pendant le développement et sur des cas conservés à part (holdout).

| Jeu d'évaluation | Cas réussis | Taux de réussite | Latence médiane |
|---|---:|---:|---:|
| Développement | 13 / 13 | 100 % | 4,15 s |
| Holdout | 12 / 12 | 100 % | 3,70 s |

Les tests couvrent notamment l'exactitude des réponses chiffrées, les demandes ambiguës, les classements, les indicateurs non disponibles, les contraintes temporelles, la granularité des données et les tentatives de modification des données.

Ces scores correspondent aux jeux d'évaluation définis pour ce projet ; ils ne garantissent pas une exactitude de 100 % sur toute question future. La latence varie notamment selon les appels au modèle et à BigQuery.

## 7. Organisation du dépôt

Arborescence simplifiée :

```text
marketing-intelligence-copilot/
├── .github/
│   └── workflows/
│       └── ci.yml
├── copilot/                  # Logique du Copilot, catalogue et prompts
├── dashboard/                # Application Streamlit
│   ├── app.py
│   ├── chart_renderer.py
│   └── copilot_page.py
├── evaluation/               # Évaluation du Copilot
│   ├── cases.json
│   └── cases_holdout.json
├── marketing_analytics/      # Projet dbt (modèles, macros, tests)
│   └── README.md
├── scripts/                  # Scripts d'exécution et de scoring
│   ├── check_gemini.py
│   └── score_customers.py
├── .env.example              # Exemple de configuration
├── compose.yaml
├── Dockerfile
├── pyproject.toml
└── README.md
```

## 8. Installation et démarrage

### Prérequis

- Python et uv.
- Un projet Google Cloud avec BigQuery et les datasets nécessaires.
- Des identifiants Google Cloud autorisés pour les opérations nécessaires.
- Une clé API Gemini pour utiliser le Copilot.

### Installation locale

Depuis la racine du dépôt :

```bash
uv sync
```

Créer un fichier `.env` à partir de `.env.example` et compléter les variables de configuration nécessaires. Ne jamais versionner les clés API ou les identifiants.

Vérifier la configuration de Gemini :

```bash
uv run python scripts/check_gemini.py
```

Le projet BigQuery utilisé dans le développement est `marketing-intelligence-copilot`, dans la région `EU`. L'exécution sur un autre projet nécessite d'adapter la configuration et de disposer des tables au format attendu.

Consulter [la documentation du projet dbt](marketing_analytics/README.md) pour la préparation des données et la construction des modèles analytiques.

### Lancer le tableau de bord

```bash
uv run python -m streamlit run dashboard/app.py
```

L'application est ensuite accessible depuis l'adresse locale affichée par Streamlit.

### Exécution avec Docker

```bash
docker compose up -d
```

Les identifiants et paramètres requis doivent également être disponibles pour l'environnement conteneurisé.

### Lancer les tests unitaires

```bash
uv run pytest
```

### Lancer l'évaluation du Copilot

```bash
uv run python -m evaluation.run_evaluation
```

Cette évaluation requiert un accès fonctionnel à Gemini, à BigQuery et aux tables attendues. Les appels aux services cloud peuvent entraîner des coûts.

## 9. Qualité, sécurité et industrialisation

- Séparation des composants analytiques, prédictifs et conversationnels.
- Contrôles de qualité et tests dbt.
- **29 tests unitaires** pour vérifier les composants du projet.
- Évaluation du Copilot de manière distincte du jeu de développement.
- Règles SQL de lecture seule, validation des requêtes et périmètre de données limité.
- Gestion de la configuration et des secrets en dehors du code source.
- Conteneurisation Docker et workflow d'intégration continue GitHub Actions.

## 10. Limites et perspectives

Le projet constitue une démonstration de bout en bout sur un historique de données et non une plateforme connectée à des transactions en temps réel.

- Décembre 2011 est incomplet, et les bilans annuels 2009 et 2011 couvrent des années partielles.
- Les données disponibles ne permettent pas de mesurer les marges, le CAC ou le ROAS.
- Les cohortes correspondent au premier achat observé, pas nécessairement à l'acquisition réelle du client.
- Le seul horizon de prédiction implémenté est le réachat à 30 jours.
- Les contributions SHAP expliquent le comportement du modèle mais ne prouvent pas de relation causale.
- Les résultats d'évaluation du Copilot restent limités aux cas testés.

Des évolutions possibles incluent l'automatisation de bout en bout du réentraînement et du scoring, le suivi de la dérive des données et des performances, l'élargissement du catalogue et du benchmark du Copilot ainsi que le déploiement sur un environnement cloud dédié.

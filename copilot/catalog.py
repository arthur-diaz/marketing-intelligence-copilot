import json

from google.cloud import bigquery


PROJECT_ID = "marketing-intelligence-copilot"
DATASET = "marketing_marts"
LOCATION = "EU"


TABLE_DEFINITIONS = {

    "monthly_kpis": {

        "description": (
            "Indicateurs de performance commerciale mensuels."
        ),

        "grain": "Une ligne par mois.",

        "columns": {

            "month_start":
                "Premier jour du mois agrégé. Couverture : décembre 2009 à décembre 2011 (dernier mois incomplet).",

            "nb_positive_orders":
                "Nombre de commandes positives.",

            "nb_active_identified_customers":
                "Nombre de clients identifiés actifs dans le mois.",

            "gross_positive_amount":
                "Montant brut des lignes positives, en GBP.",

            "net_signed_amount":
                "Montant signé des transactions, en GBP. Ce montant net ne mesure pas un bénéfice.",

            "cancellation_amount":
                "Montant signé des annulations, en GBP.",

            "negative_quantity_amount":
                "Montant associé aux quantités négatives "
                "hors catégorie des annulations, en GBP.",

            "average_order_value":
                "Montant brut positif moyen par commande.",

            "identified_order_rate":
                "Proportion de commandes associées "
                "à un client identifié."
        }
    },

    "customer_intelligence": {

        "description": (
            "Vue client enrichie par la segmentation RFM, "
            "les probabilités de réachat et les contributions SHAP."
        ),

        "grain": "Une ligne par client identifié au snapshot.",

        "columns": {

            "customer_id":
                "Identifiant client.",

            "as_of_date":
                "Date de référence de la segmentation.",

            "first_order_date":
                "Date du premier achat observé dans cet historique, pas nécessairement la date réelle d'acquisition.",

            "last_order_date":
                "Date du dernier achat observé.",

            "recency_days":
                "Nombre de jours depuis le dernier achat.",

            "frequency_365d":
                "Nombre de commandes positives sur 365 jours.",

            "monetary_365d":
                "Montant brut positif par client identifié sur les 365 jours précédant as_of_date, en GBP.",

            "r_score":
                "Score de récence entre 1 et 5.",

            "f_score":
                "Score de fréquence entre 1 et 5.",

            "m_score":
                "Score monétaire entre 1 et 5.",

            "rfm_code":
                "Concaténation des trois scores RFM.",

            "rfm_total":
                "Somme des trois scores RFM.",

            "segment":
                "Segment RFM du client.",

            "is_scored":
                "Indique si le client dispose d'une prédiction.",

            "scoring_status":
                "Statut : Scored, Not eligible ou Missing prediction.",

            "scoring_snapshot_date":
                "Date de référence du scoring.",

            "repurchase_probability":
                "Probabilité estimée de réachat à 30 jours, "
                "comprise entre 0 et 1.",

            "score_rank":
                "Classement global par score décroissant.",

            "score_decile":
                "Décile de score, 1 correspondant aux meilleurs scores.",

            "model_version":
                "Version du modèle de prédiction.",

            "prediction_horizon_days":
                "Horizon de prédiction en jours ; seule la prédiction à 30 jours est disponible.",

            "shap_base_value":
                "Valeur de référence SHAP sur l'échelle log-odds.",

            "prediction_log_odds":
                "Score brut LightGBM sur l'échelle log-odds."
        }
    },

    "cohort_retention": {

        "description": (
            "Analyse de la rétention des clients par cohorte mensuelle."
        ),

        "grain": (
            "Une ligne par cohorte et mois d'activité."
        ),

        "columns": {

            "cohort_month":
                "Mois du premier achat observé dans l'historique disponible, pas nécessairement celui de l'acquisition réelle.",

            "activity_month":
                "Mois d'activité du client.",

            "month_number":
                "Nombre de mois depuis le mois de cohorte.",

            "cohort_size":
                "Nombre de clients dans la cohorte à M0 ; cette valeur est répétée aux différents âges de la cohorte.",

            "active_customers":
                "Nombre de clients actifs pendant le mois.",

            "retention_rate":
                "Proportion de clients de la cohorte "
                "actifs pendant le mois, sous forme de ratio entre 0 et 1."
        }
    }
}


# Variables d'explication individuelle

for i in range(1, 4):

    TABLE_DEFINITIONS["customer_intelligence"]["columns"].update({

        f"top_feature_{i}":
            f"Variable classée {i} par importance SHAP absolue.",

        f"top_feature_{i}_value":
            f"Valeur observée de la variable classée {i}.",

        f"top_feature_{i}_shap":
            f"Contribution SHAP signée de la variable classée {i}, "
            "sur l'échelle log-odds."
    })

BUSINESS_RULES = [

    "Les transactions couvrent du 1er décembre 2009 au 9 décembre 2011. "
    "Les mois disponibles pour les KPI mensuels vont de décembre 2009 à décembre 2011 inclus. "
    "En 2009, seul décembre est disponible.",
    "Décembre 2011 est incomplet. Les bilans annuels 2009 et 2011 ne couvrent pas "
    "une année civile complète. Les données ne décrivent pas la situation actuelle.",
    "monthly_kpis contient des agrégats mensuels ; il ne permet pas de reconstituer "
    "des indicateurs par jour ou par semaine.",
    "Les montants sont exprimés en livres sterling (GBP). Par défaut, montant des "
    "ventes désigne gross_positive_amount ; montant net signé désigne net_signed_amount.",
    "Les montants bruts positifs ne correspondent pas nécessairement au chiffre "
    "d'affaires comptable. Le montant net signé n'est ni une marge ni un bénéfice.",
    "Le panier moyen global doit être calculé en divisant la somme des montants "
    "bruts positifs par la somme des commandes positives (SAFE_DIVIDE).",
    "Le nombre de clients actifs mensuels ne doit pas être additionné pour obtenir "
    "un nombre de clients distincts sur plusieurs mois.",
    "La segmentation RFM est calculée au 10 décembre 2011. La fréquence et le montant "
    "utilisent les 365 jours précédant cette date ; monetary_365d est un montant brut "
    "positif des clients identifiés, et non le montant net ou le total toutes transactions.",
    "Les segments possibles sont Champions, Loyal Customers, At Risk, Dormant, "
    "New Customers, Promising et Other.",
    "Seuls les clients ayant acheté au cours des 180 derniers jours sont éligibles "
    "au scoring. Les prédictions correspondent au snapshot du 10 décembre 2011 "
    "et au seul horizon de 30 jours.",
    "Une probabilité NULL signifie que le client n'est pas scoré ou que sa "
    "prédiction est manquante. Elle ne vaut pas zéro. scoring_status distingue "
    "Scored, Not eligible et Missing prediction.",
    "Le modèle prédit une propension naturelle au réachat et non l'impact "
    "incrémental d'une campagne. Le décile 1 représente environ les 10 % des "
    "clients scorés ayant les probabilités les plus élevées.",
    "Les contributions SHAP sont exprimées en log-odds et ne démontrent pas de causalité.",
    "Le mois 0 d'une cohorte est celui du premier achat observé dans les données, "
    "pas nécessairement celui de la véritable acquisition du client. "
    "Un premier achat observé n'est pas la preuve d'une première commande à vie.",
    "cohort_size est répété aux différents âges d'une cohorte. Pour sa taille "
    "initiale, sélectionner M0 ; ne pas sommer la taille sur plusieurs âges.",
    "Le taux de rétention pondéré entre cohortes à un même âge se calcule par "
    "SAFE_DIVIDE(SUM(active_customers), SUM(cohort_size)). Une absence de période "
    "future non observée ne correspond pas à une rétention nulle.",
    "Les probabilités et taux sont stockés sous forme de ratios entre 0 et 1.",
    "Les dépenses marketing, marges, bénéfices, CAC, ROAS et performances des "
    "campagnes publicitaires ne sont pas disponibles.",
    "Utiliser le dialecte GoogleSQL de BigQuery."
]


ALLOWED_TABLES = tuple(
    f"{PROJECT_ID}.{DATASET}.{table}"
    for table in TABLE_DEFINITIONS
)


def build_catalog(client):

    catalog = {

        "sql_dialect": "BigQuery GoogleSQL",

        "business_rules": BUSINESS_RULES,

        "tables": []
    }

    for table_name, definition in TABLE_DEFINITIONS.items():

        table_id = (
            f"{PROJECT_ID}.{DATASET}.{table_name}"
        )

        table = client.get_table(table_id)

        actual_schema = {
            field.name: field.field_type
            for field in table.schema
        }

        expected_columns = definition["columns"]

        missing_columns = (
            set(expected_columns)
            - set(actual_schema)
        )

        if missing_columns:

            raise ValueError(
                f"Colonnes manquantes dans {table_id} : "
                f"{sorted(missing_columns)}"
            )

        columns = []

        for column_name, description in expected_columns.items():

            columns.append({

                "name": column_name,

                "type": actual_schema[column_name],

                "description": description
            })

        catalog["tables"].append({

            "table_id": table_id,

            "description": definition["description"],

            "grain": definition["grain"],

            "columns": columns
        })

    return catalog


def render_catalog(catalog):

    return json.dumps(
        catalog,
        ensure_ascii=False,
        indent=2
    )


if __name__ == "__main__":

    client = bigquery.Client(
        project=PROJECT_ID,
        location=LOCATION
    )

    catalog = build_catalog(client)

    for table in catalog["tables"]:

        print(f"\nTable : {table['table_id']}")

        print(f"Grain : {table['grain']}")

        print(f"Nombre de colonnes : {len(table['columns'])}")

        for column in table["columns"]:

            print(
                f"  - {column['name']} "
                f"({column['type']})"
            )

    print("\nCatalogue généré avec succès.")

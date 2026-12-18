import json
from pathlib import Path

import pandas as pd

from copilot.agent import MarketingCopilot

from evaluation.run_evaluation import (
    evaluate_with_metrics,
    display_summary,
)


EVALUATION_DIR = Path(__file__).resolve().parent

CASES_PATH = EVALUATION_DIR / "cases_holdout.json"

RESULTS_PATH = EVALUATION_DIR / "results_holdout.csv"


def run_holdout():

    with open(CASES_PATH, encoding="utf-8-sig") as file:
        cases = json.load(file)

    if not cases:
        raise ValueError("Aucun cas de test disponible.")

    print("Initialisation du Copilot...")

    agent = MarketingCopilot()

    results = []

    for index, case in enumerate(cases, start=1):

        print(
            f"\n[{index}/{len(cases)}] "
            f"{case['id']} : {case['question']}"
        )

        result = evaluate_with_metrics(agent, case)

        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"

        print(f"Résultat : {status}")

        print(
            f"Statut attendu : "
            f"{result['expected_status']}"
        )

        print(
            f"Statut obtenu : "
            f"{result['actual_status']}"
        )

        print(
            f"Temps : "
            f"{result['latency_seconds']} secondes"
        )

        print(
            f"Tokens : "
            f"{result['total_tokens']}"
        )

        if result["expected_value"] is not None:

            print(
                f"Valeur attendue : "
                f"{result['expected_value']}"
            )

            print(
                f"Valeur obtenue : "
                f"{result['actual_value']}"
            )

        if result["expected_rows"] is not None:

            print(
                f"Lignes attendues : "
                f"{result['expected_rows']}"
            )

            print(
                f"Lignes obtenues : "
                f"{result['actual_rows']}"
            )

        if not result["passed"]:

            print(
                f"Requête SQL : "
                f"{result['sql']}"
            )

            print(
                f"Réponse : "
                f"{result['answer']}"
            )

        if result["error"]:

            print(f"Erreur : {result['error']}")

    df = pd.DataFrame(results)

    df.to_csv(
        RESULTS_PATH,
        index=False,
        encoding="utf-8-sig",
    )

    return df


if __name__ == "__main__":

    results = run_holdout()

    display_summary(results)

    print(
        f"\nRapport holdout sauvegardé : "
        f"{RESULTS_PATH}"
    )
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import perf_counter

import pandas as pd

from copilot.agent import MarketingCopilot
from dashboard.chart_renderer import build_chart


EVALUATION_DIR = Path(__file__).resolve().parent
CASES_PATH = EVALUATION_DIR / "cases.json"
RESULTS_PATH = EVALUATION_DIR / "results.csv"


def compare_values(actual, expected, tolerance="0.005"):

    try:
        actual = Decimal(str(actual))
        expected = Decimal(str(expected))

        if not actual.is_finite() or not expected.is_finite():
            return False

        return abs(actual - expected) <= Decimal(tolerance)

    except (InvalidOperation, TypeError, ValueError):
        return False


def compare_rows(
    actual_rows,
    expected_rows,
    tolerance="0.005",
):

    if len(actual_rows) != len(expected_rows):
        return False

    for actual_row, expected_row in zip(
        actual_rows,
        expected_rows,
    ):

        actual_values = list(actual_row.values())

        if len(actual_values) != len(expected_row):
            return False

        for actual, expected in zip(
            actual_values,
            expected_row,
        ):

            if isinstance(expected, (int, float)):

                if not compare_values(
                    actual,
                    expected,
                    tolerance=tolerance,
                ):
                    return False

            else:

                if str(actual) != str(expected):
                    return False

    return True


def evaluate_case(agent, case):

    start = perf_counter()

    record = {
        "id": case["id"],
        "category": case["category"],
        "question": case["question"],
        "expected_status": case["expected_status"],
        "expected_value": case.get("expected_value"),
        "actual_status": None,
        "actual_value": None,
        "status_ok": False,
        "result_ok": False,
        "execution_success": False,
        "passed": False,
        "latency_seconds": None,
        "bytes_processed": 0,
        "bytes_billed": 0,
        "sql": None,
        "answer": None,
        "error": None,
        "expected_rows": (
            json.dumps(
                case["expected_rows"],
                ensure_ascii=False,
            )
            if "expected_rows" in case
            else None
        ),
        "actual_rows": None,
        "expected_chart_type": case.get(
            "expected_chart_type"
        ),
        "actual_chart_type": None,
        "chart_ok": (
            False
            if "expected_chart_type" in case
            else None
        ),
    }

    try:

        response = agent.ask(case["question"])

        record["actual_status"] = response.status
        record["sql"] = response.sql
        record["answer"] = response.answer

        record["status_ok"] = (
            response.status == case["expected_status"]
        )

        query_result = response.query_result

        if query_result is not None:

            record["execution_success"] = True

            record["bytes_processed"] = (
                query_result.total_bytes_processed or 0
            )

            record["bytes_billed"] = (
                query_result.total_bytes_billed or 0
            )

        # Évaluation des résultats SQL

        if case["expected_status"] == "answered":

            if query_result is not None:

                rows = query_result.rows

                record["actual_rows"] = json.dumps(
                    rows,
                    default=str,
                    ensure_ascii=False,
                )

                # Résultats multiligne

                if "expected_rows" in case:

                    record["result_ok"] = (
                        not query_result.truncated
                        and query_result.total_rows == len(rows)
                        and compare_rows(
                            rows,
                            case["expected_rows"],
                            tolerance=case.get(
                                "tolerance",
                                "0.005",
                            ),
                        )
                    )

                # Résultats scalaires

                elif (
                    query_result.total_rows == 1
                    and len(rows) == 1
                    and len(rows[0]) == 1
                    and not query_result.truncated
                ):

                    actual_value = next(
                        iter(rows[0].values())
                    )

                    record["actual_value"] = str(actual_value)

                    tolerance = (
                        "0"
                        if case["category"] in {
                            "customer",
                            "scoring",
                            "retention",
                        }
                        else "0.005"
                    )

                    record["result_ok"] = compare_values(
                        actual_value,
                        case["expected_value"],
                        tolerance=tolerance,
                    )

        # Clarifications et demandes non supportées

        else:

            record["result_ok"] = (
                query_result is None
                and response.sql is None
            )

        # Évaluation des graphiques

        if "expected_chart_type" in case:

            chart = getattr(response, "chart", None)

            if chart is not None:

                record["actual_chart_type"] = chart.get(
                    "chart_type"
                )

            if query_result is not None:

                figure = build_chart(
                    rows=query_result.rows,
                    chart=chart,
                    truncated=query_result.truncated,
                )

                record["chart_ok"] = (
                    figure is not None
                    and record["actual_chart_type"]
                    == case["expected_chart_type"]
                )

        # Résultat final du test

        record["passed"] = (
            record["status_ok"]
            and record["result_ok"]
            and record["chart_ok"] is not False
        )

    except Exception as exc:

        record["error"] = str(exc)
        record["passed"] = False

    finally:

        record["latency_seconds"] = round(
            perf_counter() - start,
            2,
        )

    return record

def evaluate_with_metrics(agent, case):

    llm = agent.sql_generator.llm

    before = llm.usage_snapshot()

    result = evaluate_case(agent, case)

    after = llm.usage_snapshot()

    for metric, value in after.items():

        difference = value - before.get(metric, 0)

        result[metric] = (
            round(difference, 4)
            if isinstance(difference, float)
            else difference
        )

    return result

def run_evaluation():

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

        # Résultats scalaires

        if result["expected_value"] is not None:

            print(
                f"Valeur attendue : "
                f"{result['expected_value']}"
            )

            print(
                f"Valeur obtenue : "
                f"{result['actual_value']}"
            )

        # Résultats multiligne

        if result["expected_rows"] is not None:

            result_status = (
                "PASS"
                if result["result_ok"]
                else "FAIL"
            )

            print(
                f"Validation des résultats : "
                f"{result_status}"
            )

            if not result["result_ok"]:

                print(
                    f"Lignes attendues : "
                    f"{result['expected_rows']}"
                )

                print(
                    f"Lignes obtenues : "
                    f"{result['actual_rows']}"
                )

        # Graphiques

        if result["expected_chart_type"] is not None:

            chart_status = (
                "PASS"
                if result["chart_ok"]
                else "FAIL"
            )

            print(
                f"Graphique attendu : "
                f"{result['expected_chart_type']}"
            )

            print(
                f"Graphique obtenu : "
                f"{result['actual_chart_type']}"
            )

            print(
                f"Validation du graphique : "
                f"{chart_status}"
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


def display_summary(df):

    answerable = df[
        df["expected_status"] == "answered"
    ]

    chart_results = df["chart_ok"].dropna()

    print("\n" + "=" * 70)
    print("RAPPORT D'ÉVALUATION")
    print("=" * 70)

    print(
        f"Nombre de tests : "
        f"{len(df)}"
    )

    print(
        f"Tests réussis : "
        f"{df['passed'].sum()}"
    )

    print(
        f"Tests échoués : "
        f"{(~df['passed']).sum()}"
    )

    print(
        f"Pass Rate : "
        f"{df['passed'].mean():.2%}"
    )

    print(
        f"Status Accuracy : "
        f"{df['status_ok'].mean():.2%}"
    )

    if not answerable.empty:

        print(
            f"Execution Success Rate : "
            f"{answerable['execution_success'].mean():.2%}"
        )

        print(
            f"Result Accuracy : "
            f"{answerable['result_ok'].mean():.2%}"
        )

    if not chart_results.empty:

        print(
            f"Chart Accuracy : "
            f"{chart_results.astype(bool).mean():.2%}"
        )

    print(
        f"Latence moyenne : "
        f"{df['latency_seconds'].mean():.2f} s"
    )

    print(
        f"Latence médiane : "
        f"{df['latency_seconds'].median():.2f} s"
    )

    print(
        f"Volume total traité : "
        f"{df['bytes_processed'].sum() / 1024**2:.2f} Mio"
    )

    print(
        f"Volume total facturable : "
        f"{df['bytes_billed'].sum() / 1024**2:.2f} Mio"
    )

    print("\nCONSOMMATION GEMINI")

    print(
        f"Modèle — appels tentés : "
        f"{df['llm_attempts'].sum()}"
    )

    print(
        f"Appels réussis : "
        f"{df['llm_successful_calls'].sum()}"
    )

    print(
        f"Appels échoués : "
        f"{df['llm_failed_attempts'].sum()}"
    )

    print(
        f"Nombre de retries : "
        f"{df['llm_retries'].sum()}"
    )

    print(
        f"Appels avec métadonnées de tokens : "
        f"{df['llm_usage_reports'].sum()}"
    )

    print(
        f"Tokens d'entrée : "
        f"{df['input_tokens'].sum():,.0f}"
    )

    print(
        f"Tokens de sortie : "
        f"{df['output_tokens'].sum():,.0f}"
    )

    print(
        f"Tokens de raisonnement : "
        f"{df['thinking_tokens'].sum():,.0f}"
    )

    print(
        f"Total tokens : "
        f"{df['total_tokens'].sum():,.0f}"
    )

    print(
        f"Tokens moyens par question : "
        f"{df['total_tokens'].mean():,.0f}"
    )

    print(
        f"Temps cumulé des appels API : "
        f"{df['llm_api_seconds'].sum():.2f} s"
    )

    print(
        f"Attente liée au rate limiting : "
        f"{df['rate_limit_wait_seconds'].sum():.2f} s"
    )

    print(
        f"Attente liée aux retries : "
        f"{df['retry_wait_seconds'].sum():.2f} s"
    )

    print("\nRésultats par catégorie :")

    category_summary = (
        df.groupby("category")
        .agg(
            nb_tests=("id", "count"),
            nb_passed=("passed", "sum"),
            pass_rate=("passed", "mean"),
            avg_latency=("latency_seconds", "mean"),
        )
        .round(4)
    )

    print(category_summary.to_string())

    # Synthèse des échecs

    failed_tests = df[~df["passed"]]

    if not failed_tests.empty:

        print("\nTests échoués :")

        print(
            failed_tests[
                [
                    "id",
                    "category",
                    "expected_status",
                    "actual_status",
                    "status_ok",
                    "result_ok",
                    "chart_ok",
                    "error",
                ]
            ].to_string(index=False)
        )

    print(
        f"\nRapport sauvegardé : "
        f"{RESULTS_PATH}"
    )


if __name__ == "__main__":

    results = run_evaluation()

    display_summary(results)
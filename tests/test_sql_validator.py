import pytest

from copilot.sql_validator import (
    validate_sql,
    SQLValidationError,
)


MONTHLY_KPIS = (
    "marketing-intelligence-copilot"
    ".marketing_marts.monthly_kpis"
)

CUSTOMER_INTELLIGENCE = (
    "marketing-intelligence-copilot"
    ".marketing_marts.customer_intelligence"
)

RAW_TRANSACTIONS = (
    "marketing-intelligence-copilot"
    ".marketing_raw.transactions"
)


@pytest.mark.parametrize(
    "sql, expected_tables",
    [
        (
            f"""
            SELECT gross_positive_amount
            FROM `{MONTHLY_KPIS}`
            WHERE month_start = '2010-11-01'
            """,
            [MONTHLY_KPIS],
        ),
        (
            f"""
            SELECT customer_id, repurchase_probability
            FROM `{CUSTOMER_INTELLIGENCE}`
            WHERE repurchase_probability IS NOT NULL
            ORDER BY repurchase_probability DESC
            LIMIT 10
            """,
            [CUSTOMER_INTELLIGENCE],
        ),
        (
            f"""
            SELECT
                segment,
                SUM(monetary_365d) AS total_monetary
            FROM `{CUSTOMER_INTELLIGENCE}`
            GROUP BY segment
            ORDER BY total_monetary DESC
            """,
            [CUSTOMER_INTELLIGENCE],
        ),
        (
            f"""
            WITH segment_summary AS (
                SELECT
                    segment,
                    SUM(monetary_365d) AS total
                FROM `{CUSTOMER_INTELLIGENCE}`
                GROUP BY segment
            )
            SELECT segment, total
            FROM segment_summary
            """,
            [CUSTOMER_INTELLIGENCE],
        ),
    ],
)
def test_valid_queries(sql, expected_tables):

    result = validate_sql(
        sql,
        expected_tables=expected_tables,
    )

    assert set(result.tables) == set(expected_tables)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        f"DELETE FROM `{MONTHLY_KPIS}` WHERE TRUE",
        f"DROP TABLE `{MONTHLY_KPIS}`",
        f"UPDATE `{MONTHLY_KPIS}` SET nb_positive_orders = 0",
        f"""
        SELECT month_start FROM `{MONTHLY_KPIS}`;
        DROP TABLE `{MONTHLY_KPIS}`;
        """,
        f"SELECT * FROM `{RAW_TRANSACTIONS}`",
        "SELECT * FROM monthly_kpis",
        "SELECT * FROM `another-project.dataset.table`",
        f"""
        WITH forbidden_data AS (
            SELECT * FROM `{RAW_TRANSACTIONS}`
        )
        SELECT * FROM forbidden_data
        """,
        f"""
        SELECT
            unknown_function(gross_positive_amount)
        FROM `{MONTHLY_KPIS}`
        """,
        "SELECT 1",
    ],
)
def test_forbidden_queries(sql):

    with pytest.raises(SQLValidationError):
        validate_sql(sql)


def test_declared_tables_mismatch():

    sql = f"""
    SELECT gross_positive_amount
    FROM `{MONTHLY_KPIS}`
    """

    with pytest.raises(SQLValidationError):

        validate_sql(
            sql,
            expected_tables=[CUSTOMER_INTELLIGENCE],
        )
"""Tests des agrégations et des règles métier du dashboard."""

import unittest
from decimal import Decimal

import pandas as pd

from dashboard.analytics import (
    cohort_matrix,
    cohort_summary,
    individual_explanations,
    month_label,
    prepare_cohorts,
    prepare_customers,
    prepare_monthly,
    sales_summary,
    scored_customers,
    segment_summary,
    shortlist,
    weighted_retention,
)


class TestDashboardAnalytics(unittest.TestCase):
    def test_sales_weighted_average(self):
        df = prepare_monthly(pd.DataFrame({
            "month_start": ["2011-02-01", "2011-01-01"],
            "gross_positive_amount": [Decimal("900"), Decimal("100")],
            "net_signed_amount": [Decimal("850"), Decimal("95")],
            "nb_positive_orders": [30, 20],
        }))
        self.assertEqual(month_label(df.iloc[0]["month_start"]), "janv. 2011")
        result = sales_summary(df)
        self.assertEqual(result["gross"], 1000)
        self.assertEqual(result["net"], 945)
        self.assertEqual(result["orders"], 50)
        self.assertAlmostEqual(result["average_order"], 20)

    def test_zero_orders(self):
        df = prepare_monthly(pd.DataFrame({
            "month_start": ["2010-01-01"],
            "gross_positive_amount": [0],
            "net_signed_amount": [0],
            "nb_positive_orders": [0],
        }))
        self.assertTrue(pd.isna(sales_summary(df)["average_order"]))

    def test_scoring_null_not_zero_and_filters(self):
        df = prepare_customers(pd.DataFrame({
            "customer_id": [1, 2, 3, 4],
            "segment": ["Champions", "Champions", "Dormant", "Dormant"],
            "is_scored": [True, False, True, True],
            "repurchase_probability": [0.8, None, 0.1, None],
            "score_decile": [1, None, 10, None],
            "score_rank": [1, None, 2, None],
            "monetary_365d": [100, 50, 20, 10],
        }))
        summary = segment_summary(df).set_index("segment")
        self.assertAlmostEqual(summary.loc["Champions", "avg_probability"], 0.8)
        self.assertAlmostEqual(summary.loc["Champions", "scoring_coverage"], 0.5)
        self.assertTrue(pd.isna(df.loc[1, "repurchase_probability"]))
        scored = scored_customers(df)
        self.assertEqual(scored["customer_id"].tolist(), [1, 3])
        self.assertEqual(shortlist(scored, ["Champions"], 3)["customer_id"].tolist(), [1])
        self.assertTrue(shortlist(scored, [], 3).empty)

    def test_cohorts_preserve_unobserved_months(self):
        df = prepare_cohorts(pd.DataFrame({
            "cohort_month": ["2010-01-01", "2010-01-01", "2010-01-01", "2010-02-01", "2010-02-01"],
            "month_number": [0, 1, 2, 0, 1],
            "cohort_size": [100, 100, 100, 50, 50],
            "active_customers": [100, 20, 0, 50, 30],
            "retention_rate": [1, 0.2, 0, 1, 0.6],
        }))
        matrix = cohort_matrix(df)
        self.assertTrue(pd.isna(matrix.loc[pd.Timestamp("2010-02-01"), 2]))
        self.assertEqual(matrix.loc[pd.Timestamp("2010-01-01"), 2], 0)
        summary = cohort_summary(df)
        self.assertEqual(summary["initial_customers"], 150)
        self.assertEqual(summary["cohorts"], 2)
        self.assertAlmostEqual(summary["retention_m1"], 50 / 150)
        trend = weighted_retention(df).set_index("month_number")
        self.assertAlmostEqual(trend.loc[1, "retention"], 50 / 150)
        self.assertEqual(trend.loc[2, "cohort_size"], 100)
        self.assertEqual(trend.loc[2, "retention"], 0)

    def test_cohort_summary_with_no_m1(self):
        df = prepare_cohorts(pd.DataFrame({
            "cohort_month": ["2011-12-01"],
            "month_number": [0],
            "cohort_size": [10],
            "active_customers": [10],
            "retention_rate": [1],
        }))
        summary = cohort_summary(df)
        self.assertTrue(pd.isna(summary["retention_m1"]))
        self.assertEqual(summary["m1_cohorts"], 0)

    def test_shap_explanations_preserve_signs(self):
        customer = pd.Series({
            "top_feature_1": "recency_days",
            "top_feature_1_value": 10,
            "top_feature_1_shap": 0.25,
            "top_feature_2": "orders_30d",
            "top_feature_2_value": 1,
            "top_feature_2_shap": -0.51,
            "top_feature_3": None,
        })
        explanations = individual_explanations(customer)
        self.assertEqual(explanations["Contribution SHAP"].tolist(), [0.25, -0.51])
        self.assertEqual(explanations["Variable"].tolist(), ["recency_days", "orders_30d"])


if __name__ == "__main__":
    unittest.main()

from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.scope import Scope, traverse_scope

from copilot.catalog import ALLOWED_TABLES


MAX_SQL_LENGTH = 20_000

FORBIDDEN_NODES = {
    "insert",
    "update",
    "delete",
    "merge",
    "create",
    "drop",
    "alter",
    "truncate_table",
    "command",
    "execute",
    "call",
    "export",
    "copy",
    "grant",
    "revoke",
    "transaction",
    "commit",
    "rollback",
    "into",
    "set",
    "load_data",
    "unnest",
}

ALLOWED_FUNCTIONS = {
    "SUM",
    "COUNT",
    "COUNT_IF",
    "COUNTIF",
    "AVG",
    "MIN",
    "MAX",
    "SAFE_DIVIDE",
    "ROUND",
    "ABS",
    "COALESCE",
    "NULLIF",
    "IF",
    "IFNULL",
    "CASE",
    "AND",
    "OR",
    "NOT",
    "CAST",
    "TRY_CAST",
    "SAFE_CAST",
    "DATE",
    "DATE_TRUNC",
    "DATE_DIFF",
    "DATE_ADD",
    "DATE_SUB",
    "EXTRACT",
    "FORMAT_DATE",
    "TS_OR_DS_TO_DATE",
    "LOWER",
    "UPPER",
    "CONCAT",
    "ROW_NUMBER",
    "RANK",
    "DENSE_RANK",
    "LAG",
    "LEAD",
    "NTILE",
    "FIRST_VALUE",
    "LAST_VALUE",
    "FLOOR",
    "CEIL",
}


class SQLValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ValidatedSQL:
    sql: str
    tables: tuple[str, ...]


def validate_sql(
    sql: str,
    expected_tables: list[str] | None = None,
) -> ValidatedSQL:

    # Contrôle de la requête

    if not isinstance(sql, str) or not sql.strip():
        raise SQLValidationError("La requête SQL est vide.")

    if len(sql) > MAX_SQL_LENGTH:
        raise SQLValidationError("La requête SQL est trop longue.")

    # Analyse syntaxique

    try:
        statements = sqlglot.parse(
            sql,
            read="bigquery",
        )

    except SqlglotError as exc:
        raise SQLValidationError(
            f"Erreur de syntaxe SQL : {exc}"
        ) from exc

    if len(statements) != 1:
        raise SQLValidationError(
            "Une seule instruction SQL est autorisée."
        )

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        raise SQLValidationError(
            "Seules les requêtes SELECT sont autorisées."
        )

    # Contrôle des opérations interdites

    for node in statement.walk():

        if node.key in FORBIDDEN_NODES:
            raise SQLValidationError(
                f"Opération interdite : {node.key}"
            )

    # Interdiction des CTE récursives

    for with_expression in statement.find_all(exp.With):

        if with_expression.args.get("recursive"):
            raise SQLValidationError(
                "Les CTE récursives sont interdites."
            )

    # Contrôle des fonctions

    for function in statement.find_all(exp.Func):

        if isinstance(function, exp.Anonymous):
            function_name = function.name.upper()
        else:
            function_name = function.sql_name().upper()

        if function.find_ancestor(exp.Dot) is not None:
            raise SQLValidationError(
                "Les fonctions qualifiées ne sont pas autorisées."
            )

        if function_name not in ALLOWED_FUNCTIONS:
            raise SQLValidationError(
                f"Fonction non autorisée : {function_name}"
            )

    # Identification des références aux CTE

    cte_references = set()

    try:
        for scope in traverse_scope(statement):

            for node, source in scope.selected_sources.values():

                if (
                    isinstance(node, exp.Table)
                    and isinstance(source, Scope)
                    and source.is_cte
                ):
                    cte_references.add(id(node))

    except SqlglotError as exc:
        raise SQLValidationError(
            f"Impossible d'analyser les sources SQL : {exc}"
        ) from exc

    # Contrôle des tables physiques

    actual_tables = set()

    for table in statement.find_all(exp.Table):

        if not isinstance(table.this, exp.Identifier):
            raise SQLValidationError(
                "Les fonctions de table sont interdites."
            )

        if any(
            value
            for key, value in table.args.items()
            if key not in {"this", "catalog", "db", "alias"}
        ):
            raise SQLValidationError(
                "Modificateur de table non autorisé."
            )

        # Les CTE ne sont pas des tables BigQuery physiques

        if (
            not table.catalog
            and not table.db
            and id(table) in cte_references
        ):
            continue

        # Les tables physiques doivent être entièrement qualifiées

        if not table.catalog or not table.db:
            raise SQLValidationError(
                f"Table non entièrement qualifiée : {table.sql()}"
            )

        table_id = (
            f"{table.catalog}.{table.db}.{table.name}"
        )

        if table_id not in ALLOWED_TABLES:
            raise SQLValidationError(
                f"Table non autorisée : {table_id}"
            )

        actual_tables.add(table_id)

    if not actual_tables:
        raise SQLValidationError(
            "Aucune table autorisée référencée."
        )

    # Comparaison avec les tables déclarées par Gemini

    if expected_tables is not None:

        if actual_tables != set(expected_tables):
            raise SQLValidationError(
                "Les tables réellement utilisées ne "
                "correspondent pas aux tables déclarées."
            )

    return ValidatedSQL(
        sql=sql,
        tables=tuple(sorted(actual_tables)),
    )
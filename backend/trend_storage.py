import json
from datetime import date

from psycopg import connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from database import CONNECTION


def _as_dict(report):
    """Accept the WeeklyTrendReport pydantic object or a plain dict."""
    return report.model_dump() if hasattr(report, "model_dump") else report


def _as_date(d):
    return date.fromisoformat(d) if isinstance(d, str) else d


def save_weekly_report(week_start, report, input_report, model=None) -> int:
    """Save one week's approved digest. Returns the report id.
    - report: the WeeklyTrendReport (or its dict): summary, no_clear_trends, trends, data_caveats.
    - input_report: what the LLM was given (trends.get_week_report() dict, or its JSON string).
    One transaction: if any trend row is invalid, nothing changes (an older report for the
    same week stays as it was). Saving a week that already has a report REPLACES it."""
    r = _as_dict(report)
    if isinstance(input_report, str):
        input_report = json.loads(input_report)

    with connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO weekly_reports
                    (week_start, summary, no_clear_trends, data_caveats, input_json, model)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (week_start) DO UPDATE SET
                    summary = EXCLUDED.summary,
                    no_clear_trends = EXCLUDED.no_clear_trends,
                    data_caveats = EXCLUDED.data_caveats,
                    input_json = EXCLUDED.input_json,
                    model = EXCLUDED.model,
                    created_at = now()
                RETURNING id""",
                (_as_date(week_start), r["summary"], r["no_clear_trends"],
                 r["data_caveats"], Jsonb(input_report), model))
            report_id = cur.fetchone()[0]

            # a replaced report must not keep the old trends
            cur.execute("DELETE FROM report_trends WHERE report_id = %s", (report_id,))
            cur.executemany("""
                INSERT INTO report_trends (report_id, position, technology, kind, confidence, evidence)
                VALUES (%s, %s, %s, %s, %s, %s)""",
                [(report_id, i, t["technology"], t["kind"], t["confidence"], t["evidence"])
                 for i, t in enumerate(r["trends"])])
    return report_id


def report_exists(week_start) -> bool:
    """True if that week already has a saved report (use it to skip a duplicate run)."""
    with connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM weekly_reports WHERE week_start = %s", (_as_date(week_start),))
            return cur.fetchone() is not None


def get_weekly_report(week_start=None) -> dict | None:
    """One report with its trends, JSON-safe. week_start=None -> the newest report. None if there is none.
    input_json is left out (it is big); use get_report_input() if you need it."""
    with connect(CONNECTION) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            if week_start is None:
                cur.execute("""SELECT id, week_start, summary, no_clear_trends, data_caveats, model, created_at
                               FROM weekly_reports ORDER BY week_start DESC LIMIT 1""")
            else:
                cur.execute("""SELECT id, week_start, summary, no_clear_trends, data_caveats, model, created_at
                               FROM weekly_reports WHERE week_start = %s""", (_as_date(week_start),))
            row = cur.fetchone()
            if row is None:
                return None
            cur.execute("""SELECT technology, kind, confidence, evidence FROM report_trends
                           WHERE report_id = %s ORDER BY position""", (row["id"],))
            row["trends"] = cur.fetchall()
    row["week_start"] = row["week_start"].isoformat()
    row["created_at"] = row["created_at"].isoformat()
    return row


def get_report_input(week_start) -> dict | None:
    """The exact data the LLM saw for that week (to audit what it was told)."""
    with connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT input_json FROM weekly_reports WHERE week_start = %s", (_as_date(week_start),))
            row = cur.fetchone()
            return row[0] if row else None


def list_weekly_reports(limit=20) -> list[dict]:
    """Newest first, without the trends: for a history list in the UI."""
    with connect(CONNECTION) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT r.week_start, r.summary, r.no_clear_trends, COUNT(t.id) AS n_trends
                FROM weekly_reports r LEFT JOIN report_trends t ON t.report_id = r.id
                GROUP BY r.id ORDER BY r.week_start DESC LIMIT %s""", (limit,))
            rows = cur.fetchall()
    for r in rows:
        r["week_start"] = r["week_start"].isoformat()
    return rows


def get_trend_history(technology) -> list[dict]:
    """Every week the LLM called this technology a trend, oldest first: how it moved over time."""
    with connect(CONNECTION) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT r.week_start, t.kind, t.confidence, t.evidence
                FROM report_trends t JOIN weekly_reports r ON r.id = t.report_id
                WHERE t.technology = %s ORDER BY r.week_start""", (technology,))
            rows = cur.fetchall()
    for r in rows:
        r["week_start"] = r["week_start"].isoformat()
    return rows
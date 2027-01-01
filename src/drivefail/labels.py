def label_query(source: str, horizon: int) -> str:
    return f"""
        WITH info AS (
            SELECT serial_number, max(date) AS last_date,
                   min(date) FILTER (WHERE failure = 1) AS fail_date
            FROM {source} GROUP BY serial_number),
        span AS (SELECT max(date) AS end_date FROM {source})
        SELECT s.serial_number, s.date,
               CASE WHEN date_diff('day', s.date, i.fail_date) <= {horizon}
                    THEN 1 ELSE 0 END AS label
        FROM {source} s
        JOIN info i ON s.serial_number = i.serial_number
        CROSS JOIN span
        WHERE (i.fail_date IS NULL OR s.date < i.fail_date)
          AND date_diff('day', s.date, span.end_date) >= {horizon}
          AND (date_diff('day', s.date, i.fail_date) <= {horizon}
               OR date_diff('day', s.date, i.last_date) >= {horizon})
    """
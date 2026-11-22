"""SQL-рівень. Усі запити параметризовані (захист від SQL injection),
імена колонок беруться лише з білого списку."""
from psycopg import sql

from .db import pool

PLAN_COLUMNS = ("title", "description", "start_date", "end_date",
                "budget", "currency", "is_public")
LOCATION_COLUMNS = ("name", "address", "latitude", "longitude", "arrival_date",
                    "departure_date", "budget", "notes")


class NotFound(Exception):
    pass


class VersionConflict(Exception):
    def __init__(self, current_version: int):
        self.current_version = current_version


# ---------------------------------------------------------------- travel plans

def list_plans():
    with pool.connection() as conn:
        return conn.execute(
            """SELECT p.*, COUNT(l.id)::int AS location_count
                 FROM travel_plans p
                 LEFT JOIN locations l ON l.travel_plan_id = p.id
             GROUP BY p.id
             ORDER BY p.updated_at DESC"""
        ).fetchall()


def create_plan(data: dict):
    cols = [c for c in PLAN_COLUMNS if c in data]
    query = sql.SQL("INSERT INTO travel_plans ({}) VALUES ({}) RETURNING *").format(
        sql.SQL(", ").join(map(sql.Identifier, cols)),
        sql.SQL(", ").join(sql.Placeholder() * len(cols)),
    )
    with pool.connection() as conn:
        return conn.execute(query, [data[c] for c in cols]).fetchone()


def get_plan(plan_id):
    with pool.connection() as conn:
        plan = conn.execute("SELECT * FROM travel_plans WHERE id = %s", (plan_id,)).fetchone()
        if plan is None:
            raise NotFound("Travel plan not found")
        plan["locations"] = conn.execute(
            "SELECT * FROM locations WHERE travel_plan_id = %s ORDER BY visit_order",
            (plan_id,),
        ).fetchall()
        return plan


def update_plan(plan_id, data: dict, expected_version: int):
    """Проблема 1: optimistic locking.
    UPDATE спрацює лише якщо версія в БД дорівнює версії, яку прочитав клієнт.
    0 оновлених рядків => або плану немає (404), або його вже змінив інший користувач (409)."""
    cols = [c for c in PLAN_COLUMNS if c in data]
    assignments = [sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder()) for c in cols]
    assignments.append(sql.SQL("version = version + 1"))
    query = sql.SQL(
        "UPDATE travel_plans SET {} WHERE id = %s AND version = %s RETURNING *"
    ).format(sql.SQL(", ").join(assignments))

    with pool.connection() as conn:
        row = conn.execute(query, [data[c] for c in cols] + [plan_id, expected_version]).fetchone()
        if row is not None:
            return row
        current = conn.execute(
            "SELECT version FROM travel_plans WHERE id = %s", (plan_id,)
        ).fetchone()
        if current is None:
            raise NotFound("Travel plan not found")
        raise VersionConflict(current["version"])


def delete_plan(plan_id):
    with pool.connection() as conn:
        cur = conn.execute("DELETE FROM travel_plans WHERE id = %s", (plan_id,))
        if cur.rowcount == 0:
            raise NotFound("Travel plan not found")


# ------------------------------------------------------------------- locations

def add_location(plan_id, data: dict):
    """Проблема 2: автоматичний visit_order без дублікатів.
    У транзакції спочатку блокуємо батьківський рядок плану (SELECT ... FOR NO KEY UPDATE).
    Паралельні вставки в той самий план чекають одна на одну, тому тригер
    MAX(visit_order)+1 завжди бачить актуальне значення. UNIQUE(travel_plan_id, visit_order)
    залишається останньою лінією захисту на рівні БД."""
    cols = [c for c in LOCATION_COLUMNS if c in data]
    query = sql.SQL(
        "INSERT INTO locations (travel_plan_id, {}) VALUES (%s, {}) RETURNING *"
    ).format(
        sql.SQL(", ").join(map(sql.Identifier, cols)),
        sql.SQL(", ").join(sql.Placeholder() * len(cols)),
    )
    with pool.connection() as conn, conn.transaction():
        locked = conn.execute(
            "SELECT id FROM travel_plans WHERE id = %s FOR NO KEY UPDATE", (plan_id,)
        ).fetchone()
        if locked is None:
            raise NotFound("Travel plan not found")
        return conn.execute(query, [plan_id] + [data[c] for c in cols]).fetchone()


def update_location(location_id, data: dict, expected_version: int):
    """Проблема 3: атомарне часткове оновлення + optimistic locking локації.
    1) Оновлюємо ЛИШЕ ті колонки, які прийшли в запиті, одним UPDATE,
       тож зміна budget від A не перезаписує notes від B старим значенням.
    2) Клієнт передає version, яку він прочитав. Якщо за цей час локацію
       хтось змінив - отримує 409 і має перечитати дані (жодних «тихих» перезаписів)."""
    new_order = data.pop("visit_order", None)
    cols = [c for c in LOCATION_COLUMNS if c in data]

    with pool.connection() as conn, conn.transaction():
        if new_order is not None:
            # порядок блокувань завжди "план -> локація", щоб уникнути deadlock
            conn.execute(
                """SELECT p.id FROM travel_plans p JOIN locations l ON l.travel_plan_id = p.id
                    WHERE l.id = %s FOR NO KEY UPDATE OF p""", (location_id,))
        loc = conn.execute(
            "SELECT * FROM locations WHERE id = %s FOR UPDATE", (location_id,)
        ).fetchone()
        if loc is None:
            raise NotFound("Location not found")
        if loc["version"] != expected_version:
            raise VersionConflict(loc["version"])

        if new_order is not None and new_order != loc["visit_order"]:
            _move_location(conn, loc, new_order)

        assignments = [sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder()) for c in cols]
        assignments.append(sql.SQL("version = version + 1"))
        query = sql.SQL(
            "UPDATE locations SET {} WHERE id = %s AND version = %s RETURNING *"
        ).format(sql.SQL(", ").join(assignments))
        return conn.execute(
            query, [data[c] for c in cols] + [location_id, expected_version]
        ).fetchone()


def _move_location(conn, loc, new_order):
    """Зміна порядку: якщо позиція зайнята - міняємо локації місцями.
    План уже заблоковано в update_location, тож паралельні перестановки не створять дублікатів."""
    other = conn.execute(
        "SELECT id FROM locations WHERE travel_plan_id = %s AND visit_order = %s",
        (loc["travel_plan_id"], new_order),
    ).fetchone()
    if other is not None:
        conn.execute("UPDATE locations SET visit_order = NULL WHERE id = %s", (loc["id"],))
        conn.execute(
            "UPDATE locations SET visit_order = %s, version = version + 1 WHERE id = %s",
            (loc["visit_order"], other["id"]))
    conn.execute("UPDATE locations SET visit_order = %s WHERE id = %s", (new_order, loc["id"]))


def delete_location(location_id):
    with pool.connection() as conn:
        cur = conn.execute("DELETE FROM locations WHERE id = %s", (location_id,))
        if cur.rowcount == 0:
            raise NotFound("Location not found")


def ping():
    with pool.connection() as conn:
        conn.execute("SELECT 1")

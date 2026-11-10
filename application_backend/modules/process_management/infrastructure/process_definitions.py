from sqlalchemy import text

from database import engine

LIST_PROCESSES = text("""
    SELECT process_id, name, description, first_tier_required_code
    FROM process
    WHERE CAST(:tier_code AS integer) IS NULL OR first_tier_required_code = :tier_code
    ORDER BY name COLLATE "es-x-icu", process_id
""")

FIND_PROCESS = text("""
    SELECT process_id, name, description, first_tier_required_code
    FROM process
    WHERE process_id = :process_id
""")

FIND_PROCESS_STEPS = text("""
    SELECT ps.step_position, s.subprocess_id, s.name, s.tier_code, s.viewport_rules_id, v.code AS viewport_rules_code
    FROM process_subprocess ps
    JOIN subprocess s USING (subprocess_id)
    JOIN viewport_rules v USING (viewport_rules_id)
    WHERE ps.process_id = :process_id
    ORDER BY ps.step_position
""")

FIND_SUBPROCESS = text("""
    SELECT s.subprocess_id, s.name, s.tier_code, s.viewport_rules_id, v.code AS viewport_rules_code
    FROM subprocess s
    JOIN viewport_rules v USING (viewport_rules_id)
    WHERE s.subprocess_id = :subprocess_id
""")

FIND_SUBPROCESS_METHODS = text("""
    SELECT method_id, subprocess_id, code
    FROM method
    WHERE subprocess_id = :subprocess_id
    ORDER BY code, method_id
""")

FIND_METHOD = text("SELECT method_id, subprocess_id, code FROM method WHERE method_id = :method_id")


def list_processes(tier_code=None):
    """All processes, or only those a user of tier_code can start."""
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(LIST_PROCESSES, {"tier_code": tier_code}).mappings()]


def find_process(process_id):
    with engine.connect() as connection:
        return connection.execute(FIND_PROCESS, {"process_id": process_id}).mappings().first()


def find_process_steps(process_id):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(FIND_PROCESS_STEPS, {"process_id": process_id}).mappings()]


def find_subprocess(subprocess_id):
    with engine.connect() as connection:
        return connection.execute(FIND_SUBPROCESS, {"subprocess_id": subprocess_id}).mappings().first()


def find_subprocess_methods(subprocess_id):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(FIND_SUBPROCESS_METHODS, {"subprocess_id": subprocess_id}).mappings()]


def find_method(method_id):
    with engine.connect() as connection:
        return connection.execute(FIND_METHOD, {"method_id": method_id}).mappings().first()
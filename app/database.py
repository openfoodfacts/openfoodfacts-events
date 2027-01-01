from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import time
import logging
import os

SQLALCHEMY_DATABASE_URL = os.environ.get(
    "SQLALCHEMY_DATABASE_URI", "sqlite:///./sql_app.db"
)

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

logging.basicConfig()
logger = logging.getLogger("openfoodfacts_events.sqltime")
logger.setLevel(logging.INFO)


@event.listens_for(Engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    conn.info.setdefault("query_start_time", []).append(time.time())
    logger.debug("Start Query: %s", statement)


@event.listens_for(Engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    total = time.time() - conn.info["query_start_time"].pop(-1)
    logger.debug("Query Complete!")
    logger.debug("Total Time: %f", total)


def ensure_barcode_is_text(engine):
    """Turn an existing integer barcode column into text.

    create_all() leaves an existing column unchanged. An integer column drops
    leading zeros and rejects organization-prefixed barcodes.
    """
    if engine.dialect.name != "postgresql":
        return

    inspector = inspect(engine)
    if not inspector.has_table("events"):
        return
    barcode = next(
        (
            column
            for column in inspector.get_columns("events")
            if column["name"] == "barcode"
        ),
        None,
    )
    if barcode is None or "INT" not in str(barcode["type"]).upper():
        return
    with engine.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE events ALTER COLUMN barcode TYPE VARCHAR "
                "USING barcode::text"
            )
        )

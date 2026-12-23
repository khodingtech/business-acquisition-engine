import os
from sqlalchemy import create_engine, event
from alembic import command
from alembic.config import Config

path = os.environ.get("KH_DB", "data/local.db")
engine = create_engine("sqlite:///" + path, connect_args={"timeout": 5})


@event.listens_for(engine, "connect")
def configure(db, _):
    db.execute("pragma foreign_keys=on")
    db.execute("pragma journal_mode=wal")


def migrate():
    command.upgrade(Config("alembic.ini"), "head")


def rows(c, sql, *args):
    return [dict(r) for r in c.exec_driver_sql(sql, args).mappings()]


def log(c, bid, kind, detail):
    c.exec_driver_sql(
        "insert into activity(bid,kind,detail) values(?,?,?)", (bid, kind, detail)
    )


if __name__ == "__main__":
    migrate()

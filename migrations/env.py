from alembic import context
from backend.db import engine

with engine.begin() as connection:
    # SQLite legacy transaction control does not begin on DDL.
    connection.exec_driver_sql("BEGIN IMMEDIATE")
    context.configure(connection=connection, transactional_ddl=True)
    context.run_migrations()

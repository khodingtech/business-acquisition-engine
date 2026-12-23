from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    for field in ("town", "province", "municipality"):
        op.execute(f"alter table business add column {field} text not null default ''")
    op.execute("alter table business add column retain_until text")
    op.execute("create index geography on business(province,municipality,town)")
    op.execute("create index category on business(industry)")
    op.execute(
        "create table attribution(id integer primary key,bid integer not null references business(id) on delete cascade,source text not null,observed text default current_timestamp)"
    )
    op.execute(
        "insert into attribution(bid,source,observed) select id,source,created from business"
    )
    op.execute("create index provenance on attribution(bid,id)")
    op.execute(
        "create table feed(id integer primary key,url text unique not null,permission text not null,created text default current_timestamp,last_fetch integer)"
    )
    op.execute("alter table job add column feed_id integer references feed(id)")
    op.execute(
        "create table discovery(id integer primary key,created text default current_timestamp,origin text,saved integer,duplicates integer,invalid integer,merged integer,job_id integer references job(id))"
    )

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    for sql in [
        "create table audit(id integer primary key,bid integer not null references business(id) on delete cascade,job integer unique references job(id) on delete cascade,url text not null,state text not null,progress integer default 0,created text default current_timestamp,finished text,settings text not null,scores text default '{}',summary text default '{}')",
        "create index audit_history on audit(bid,id)",
        "create unique index active_audit on audit(bid) where state in ('PENDING','RUNNING')",
        "create table observation(id integer primary key,audit integer not null references audit(id) on delete cascade,code text not null,data text not null)",
        "create index observations on observation(audit,id)",
        "create table opportunity(id integer primary key,finding integer not null references observation(id) on delete cascade,details text not null,approved integer default 0)",
        "create table audit_event(id integer primary key,audit integer not null references audit(id) on delete cascade,created text default current_timestamp,message text not null)",
        "create table peer(bid integer references business(id) on delete cascade,other integer references business(id) on delete cascade,primary key(bid,other),check(bid!=other))",
        "create table audit_config(id integer primary key check(id=1),settings text not null)",
    ]:
        op.execute(sql)

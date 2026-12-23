from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for sql in [
        "create table owner(id integer primary key check(id=1),agency text,password text,token text,expires integer)",
        "create table business(id integer primary key,name text,identity text unique,location text,industry text,contact text,url text,source text,stage text default 'Discovered',created text default current_timestamp)",
        "create table activity(id integer primary key,bid integer references business(id),kind text,detail text,created text default current_timestamp)",
        "create index timeline on activity(bid,kind,id)",
        "create table job(id integer primary key,bid integer references business(id),kind text,note text,due integer,state text default 'PENDING',attempts integer default 0,request text unique,updated integer default (unixepoch()))",
        "create index queue on job(state,due)",
        "create table document(id integer primary key,bid integer references business(id),kind text,body text,cents integer check(cents>=0),created text default current_timestamp)",
        "create table payment(id integer primary key,invoice integer references document(id),cents integer check(cents>0),reference text unique,created text default current_timestamp)",
    ]:
        op.execute(sql)

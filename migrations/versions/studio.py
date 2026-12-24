"""Versioned studio documents extend existing document numbers and jobs."""

from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    for sql in [
        "create table studio_setting(name text primary key,data text not null)",
        "create table studio(doc integer primary key references document,author integer not null references employee,version integer not null,state text not null,reviewer integer references employee,expiry text,retain text,archived integer default 0,request text unique not null)",
        "create table edition(doc integer references studio,version integer,author integer not null references employee,created text default current_timestamp,data text not null,checksum text not null,primary key(doc,version))",
        "create table doc_action(id integer primary key,doc integer,version integer,actor integer references employee,state text,comment text,created text default current_timestamp,foreign key(doc,version) references edition)",
        "create index doc_history on doc_action(doc,id)",
        "create index pending_docs on studio(state,expiry,reviewer)",
        "create index folder on document(bid,kind,id)",
        "create table preparation(job integer primary key references job on delete cascade,author integer references employee,data text not null,result integer references studio)",
        "create trigger freeze_edition before update on edition begin select raise(abort,'Immutable edition'); end",
    ]:
        op.execute(sql)

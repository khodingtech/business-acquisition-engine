"""One live sales_opportunity per business. Preserve stage, history and owner."""

from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    c = op.get_bind()
    for sql in [
        "create table employee(id integer primary key, login text unique collate nocase not null, role text not null,status text not null default 'Active',password text,token text unique,expires integer,reset integer default 1)",
        "insert into employee(id,login,role,reset) values(1,'owner','Owner',0)",
        "create table grant_role(role text,permission text,primary key(role,permission))",
        "create table pipeline(stage text primary key,position integer unique)",
        "create table sales_opportunity(bid integer primary key references business on delete cascade, rep integer references employee default 1, priority text default 'Normal',estimate integer,decision text,archived integer default 0,entered text default current_timestamp,paused integer default 0)",
        "create index assigned on sales_opportunity(rep,archived,bid)",
        "insert into sales_opportunity(bid,entered) select id,coalesce((select max(created) from activity where bid=business.id and kind='Stage'),created) from business",
        "create trigger track_sale after insert on business begin insert into sales_opportunity(bid) values(new.id); end",
        "create table sales_event(id integer primary key,bid integer references business on delete cascade,actor integer references employee,kind text,detail text,created text default current_timestamp)",
        "create index sales_history on sales_event(bid,id)",
        "create table channel(id integer primary key,bid integer references business on delete cascade,label text,phone text,email text,preference text,source text,verified text,permission text,proof text,archived integer default 0)",
        "create index channels on channel(bid)",
        "create table suppression(bid integer primary key references business on delete cascade,created text default current_timestamp)",
        "create table work(id integer primary key,bid integer references business on delete cascade,employee integer references employee,title text,kind text,due integer,priority text,state text default 'PENDING',dependency integer references work on delete cascade,interval integer,origin text unique,notified integer default 0)",
        "create index todo on work(employee,state,due)",
        "create index business_work on work(bid,state)",
        "alter table job add column work_id integer references work on delete cascade",
        "create table offer(id integer primary key,bid integer references business on delete cascade,actor integer references employee,kind text,cents integer,months integer,scope text,terms text,expiry text,status text default 'Proposed',reference text,created text default current_timestamp)",
        "create index offers on offer(bid,id)",
        "create table client(bid integer primary key references business on delete cascade,offer integer unique references offer,manager integer references employee,start text,renewal text,status text default 'ONBOARDING',handover text,created text default current_timestamp)",
        "create index clients on client(manager,status)",
    ]:
        c.exec_driver_sql(sql)
    for i, s in enumerate(
        "Discovered|Researching|Qualified|Proposal preparation|Proposal ready|Contacted|Responded|Meeting scheduled|Negotiating|Decision pending|Closed won|Closed lost|Dormant|Disqualified|Active client".split(
            "|"
        )
    ):
        c.exec_driver_sql("insert into pipeline values(?,?)", (s, i))
    for role, rights in {
        "Administrator": "all sell research tasks assign prices approve finance onboard reports",
        "Sales": "sell research tasks prices",
        "Researcher": "research tasks",
        "Finance": "all finance prices approve reports",
        "Observer": "",
    }.items():
        for perm in rights.split():
            c.exec_driver_sql("insert into grant_role values(?,?)", (role, perm))

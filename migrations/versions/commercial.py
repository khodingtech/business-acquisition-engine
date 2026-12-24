"""Day 4. Only configuration is seeded. Business data is retained."""

import json

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    c = op.get_bind()
    for sql in [
        "create table scoring_rule(version integer primary key,weights text not null,days integer not null,reason text not null,created text default current_timestamp)",
        "create table service(id integer primary key,name text collate nocase unique not null,version integer not null,data text not null)",
        "create table lead_review(bid integer primary key references business(id) on delete cascade,data text not null,created text default current_timestamp)",
        "create table lead_snapshot(bid integer primary key references business(id) on delete cascade,data text not null,changed text default current_timestamp,checked text)",
        "create table lead_dirty(bid integer primary key references business(id) on delete cascade)",
        "create table service_match(id integer primary key,bid integer not null references business(id) on delete cascade,sid integer not null references service(id),audit integer not null references audit(id) on delete cascade,version integer not null,evidence text not null,decision text default 'Pending',amendment text default '{}',current integer not null default 1,created text default current_timestamp,unique(bid,sid,audit,version))",
        "create unique index active_match on service_match(bid,sid) where current=1",
        "create table package_version(id integer primary key,bid integer not null references business(id) on delete cascade,version integer not null,data text not null,created text default current_timestamp,unique(bid,version))",
        "create table commercial_event(id integer primary key,bid integer references business(id) on delete cascade,kind text not null,detail text not null,created text default current_timestamp)",
        "create index commercial_history on commercial_event(bid,kind,id)",
        "create table segment(name text primary key,data text not null)",
        "create table briefing(id integer primary key,job integer unique references job(id) on delete cascade,data text not null,created text default current_timestamp)",
        "alter table job add column repeat_daily integer default 0",
        "alter table job add column acknowledged integer default 0",
        "create index website_duplicate on business(lower(rtrim(url,'/')))",
        "insert into lead_dirty select id from business",
        "create trigger invalidate_contact after update of contact on business when old.contact is not new.contact begin update lead_review set data=json_set(data,'$.published',json('false'),'$.permission',case when json_extract(data,'$.permission')='Denied' then 'Denied' else 'Unknown' end) where bid=new.id; end",
        "create trigger invalidate_identity after update of name,location,url on business when old.name is not new.name or old.location is not new.location or old.url is not new.url begin update lead_review set data=json_set(data,'$.verified',json('false'),'$.distinct',json('false'),'$.capable',json('false')) where bid=new.id; end",
        "create trigger duplicate_added after insert on business when new.url!='' begin insert or ignore into lead_dirty select id from business where lower(rtrim(url,'/'))=lower(rtrim(new.url,'/')); end",
        "create trigger duplicate_removed after delete on business when old.url!='' begin insert or ignore into lead_dirty select id from business where lower(rtrim(url,'/'))=lower(rtrim(old.url,'/')); end",
        "create trigger duplicate_updated after update of url on business begin insert or ignore into lead_dirty select id from business where url!='' and lower(rtrim(url,'/')) in (lower(rtrim(old.url,'/')),lower(rtrim(new.url,'/'))); end",
        "create trigger new_lead after insert on business begin insert or ignore into lead_dirty values(new.id); end",
        "create trigger edited_lead after update on business begin insert or ignore into lead_dirty values(new.id); end",
        "create trigger lead_input after insert on activity when new.kind in ('Website','Assessment','Proposal','Reminder') begin insert or ignore into lead_dirty values(new.bid); end",
    ]:
        c.exec_driver_sql(sql)
    c.exec_driver_sql(
        "insert into scoring_rule(weights,days,reason) values(?,90,'Initial defaults')",
        (
            json.dumps(
                dict(
                    Digital=30, Suitability=25, Commercial=20, Contact=15, Geographic=10
                )
            ),
        ),
    )
    for name, codes in [
        ("Website development", ["viewport"]),
        ("Website maintenance", ["links", "images", "alt", "labels"]),
        ("Responsive design", ["overflow"]),
        ("SEO", ["title", "description", "headings"]),
        ("Social media management", []),
        ("Content creation", []),
        ("Digital product catalogues", []),
        ("Business profile optimisation", []),
        ("Advertising management", []),
        ("Customer communication systems", []),
        ("Business automation", []),
        ("Business analytics", []),
    ]:
        c.exec_driver_sql(
            "insert into service(name,version,data) values(?,1,?)",
            (name, json.dumps(dict(category=name, codes=codes, active=True))),
        )

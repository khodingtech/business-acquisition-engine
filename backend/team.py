"""Session checks and permissions run inside each CRM transaction."""

import json
from hashlib import sha256
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import Field, SecretStr

from backend.db import engine, rows
from intelligence.commercial import ID, Input

router = APIRouter(prefix="/sales")
roles = ["Administrator", "Sales", "Researcher", "Finance", "Observer"]
rights = "all sell research tasks assign prices approve finance onboard reports".split()


def check(ok, message="Access denied", code=403):
    if not ok:
        raise HTTPException(code, message)


def digest(token):
    return sha256(token.encode()).hexdigest()


def audit(c, user, event, bid=None, **data):
    c.exec_driver_sql(
        "insert into sales_event(bid,actor,kind,detail) values(?,?,?,?)",
        (bid, user["id"], event, json.dumps(data, default=str)),
    )


def principal(c, token):
    key = digest(token)
    if c.exec_driver_sql(
        "select id from owner where token=? and expires>unixepoch()", (key,)
    ).scalar():
        return dict(id=1, login="owner", role="Owner", rights=rights, reset=False)
    found = rows(
        c,
        "select id,login,role,reset from employee where id>1 and status='Active' and token=? and expires>unixepoch()",
        key,
    )
    check(found, "Sign in again", 401)
    u = found[0]
    u["rights"] = [
        x["permission"]
        for x in rows(c, "select permission from grant_role where role=?", u["role"])
    ]
    return u


def transaction(authorization: str = Header("")):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        yield c, principal(c, authorization)


Session = Annotated[tuple, Depends(transaction)]


def access(session, permission=None, owner=False):
    c, u = session
    check(not u["reset"], "Change temporary password first")
    check(not owner or u["id"] == 1)
    check(not permission or permission in u["rights"])
    return c, u


@router.get("/me")
def me(session: Session):
    return session[1]


@router.post("/logout")
def logout(session: Session):
    c, u = session
    if u["id"] == 1:
        c.exec_driver_sql("update owner set token=null")
    else:
        c.exec_driver_sql("update employee set token=null where id=?", (u["id"],))


class Password(Input):
    current: SecretStr
    password: SecretStr


def hashed(password):
    s = password.get_secret_value()
    check(12 <= len(s) <= 256 and s.strip(), "Use 12–256 characters", 400)
    return PasswordHasher().hash(s)


@router.post("/password")
def password(d: Password, session: Session):
    c, u = session
    table = "owner" if u["id"] == 1 else "employee"
    old = c.exec_driver_sql(
        f"select password from {table} where id=?", (u["id"],)
    ).scalar()
    try:
        PasswordHasher().verify(old, d.current.get_secret_value())
    except VerifyMismatchError:
        raise HTTPException(400, "Incorrect password")
    check(d.current != d.password, "Choose a different password", 400)
    c.exec_driver_sql(
        f"update {table} set password=?,token=null where id=?",
        (hashed(d.password), u["id"]),
    )
    c.exec_driver_sql("update employee set reset=0 where id=?", (u["id"],))
    audit(c, u, "Password changed")


@router.get("/team")
def team(session: Session):
    c, u = access(session, owner=True)
    return dict(
        accounts=rows(
            c,
            "select id,login,role,status,reset,token is not null and expires>unixepoch() online from employee",
        ),
        roles=roles,
        permissions=rights,
        grants=rows(c, "select * from grant_role"),
        history=rows(
            c,
            "select actor,kind,bid,created from sales_event order by id desc limit 100",
        ),
    )


class Account(Input):
    id: ID | None = None
    login: str = Field(pattern=r"^[a-zA-Z0-9_.-]{2,40}$")
    role: str
    status: str = "Active"
    password: SecretStr | None = None


@router.post("/team")
def account(d: Account, session: Session):
    c, u = access(session, owner=True)
    check(d.id != 1 and d.login.lower() != "owner")
    check(
        d.role in roles and d.status in ["Active", "Suspended", "Deactivated"],
        "Invalid role or status",
        400,
    )
    key = hashed(d.password) if d.password else None
    if d.id:
        check(
            c.exec_driver_sql(
                "update employee set role=?,status=?,token=null,password=coalesce(?,password),reset=case when ? is null then reset else 1 end where id=? and login=?",
                (d.role, d.status, key, key, d.id, d.login),
            ).rowcount,
            "Unknown account",
            400,
        )
        eid = d.id
    else:
        check(
            key and not rows(c, "select id from employee where login=?", d.login),
            "Unique login and initial password required",
            400,
        )
        eid = c.exec_driver_sql(
            "insert into employee(login,role,status,password) values(?,?,?,?)",
            (d.login, d.role, d.status, key),
        ).lastrowid
    audit(
        c,
        u,
        "Account updated",
        employee=eid,
        status=d.status,
        role=d.role,
        reset=bool(key),
    )
    return eid


class Grant(Input):
    role: str
    permissions: list[str]


@router.post("/permissions")
def permissions(d: Grant, session: Session):
    c, u = access(session, owner=True)
    check(d.role in roles and set(d.permissions) <= set(rights), "Invalid grants", 400)
    c.exec_driver_sql("delete from grant_role where role=?", (d.role,))
    for p in set(d.permissions):
        c.exec_driver_sql("insert into grant_role values(?,?)", (d.role, p))
    c.exec_driver_sql("update employee set token=null where role=?", (d.role,))
    audit(c, u, "Permissions changed", **d.model_dump())

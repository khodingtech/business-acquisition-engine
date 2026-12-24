import { useEffect, useState } from "react";
type R = Record<string, any>;
const money = (n: number) =>
  n == null
    ? "Unpriced"
    : (n / 100).toLocaleString("en-ZA", { style: "currency", currency: "ZAR" });
const priorities = ["Normal", "High", "Urgent"];
const local = (n: number) =>
  new Date(n * 1000).toLocaleString("en-ZA", {
    timeZone: "Africa/Johannesburg",
  });
function input(
  k: string,
  label: string,
  d: R = {},
  type = "text",
  required = false,
) {
  return (
    <label key={k}>
      {label}
      <input
        type={type}
        name={k}
        defaultValue={d[k] ?? ""}
        required={required}
        step={type === "number" ? ".01" : undefined}
      />
    </label>
  );
}
function select(k: string, label: string, items: any[], d: R = {}) {
  return (
    <label>
      {label}
      <select aria-label={label} name={k} defaultValue={d[k] ?? ""}>
        {items.map((x) => (
          <option key={x.id ?? x} value={x.id ?? x}>
            {x.login ?? (x === "" ? "All" : x)}
          </option>
        ))}
      </select>
    </label>
  );
}
function box(k: string, label: string, d: R = {}) {
  return (
    <label>
      <input name={k} type="checkbox" defaultChecked={!!d[k]} /> {label}
    </label>
  );
}
function form(title: string, submit: (v: R) => void, fields: React.ReactNode) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        let f = new FormData(e.currentTarget),
          v: R = Object.fromEntries(f);
        for (let k of [
          "archived",
          "paused",
          "approved",
          "archive",
          "history",
          "mine",
        ])
          if (e.currentTarget.elements.namedItem(k)) v[k] = f.has(k);
        for (let k of [
          "employee",
          "manager",
          "rep",
          "offer",
          "dependency",
          "interval",
          "months",
          "duration",
        ])
          if (k in v && v[k]) v[k] = Number(v[k]);
        for (let k of [
          "estimate",
          "verified",
          "decision",
          "offer",
          "follow",
          "dependency",
          "due",
          "password",
        ])
          if (v[k] === "") delete v[k];
        if (e.currentTarget.elements.namedItem("permissions"))
          v.permissions = f.getAll("permissions");
        submit(v);
      }}
    >
      <div className="leadgrid">{fields}</div>
      <button className="primary">{title}</button>
    </form>
  );
}
function list(title: string, items: R[] = []) {
  return (
    <details>
      <summary>
        {title} · {items.length}
      </summary>
      {items.map((x, i) => (
        <div key={i} className="stat">
          {Object.entries(x)
            .filter(([k, v]) => v != null)
            .map(([k, v]) => (
              <p key={k}>
                <b>{k}</b> {k === "cents" ? money(v) : String(v)}
              </p>
            ))}
        </div>
      ))}
    </details>
  );
}
export default function Sales({
  api,
  me,
  token,
}: {
  api: (p: string, d?: R) => Promise<any>;
  me: R;
  token: string;
}) {
  const [tab, set] = useState(me.reset ? "Password" : "Pipeline"),
    [data, put] = useState<R>(),
    [busy, wait] = useState(false),
    [msg, say] = useState(""),
    [f, filters] = useState<R>({}),
    [offset, page] = useState(0),
    [kanban, boardMode] = useState(true),
    [version, refresh] = useState(0);
  const can = (k: string) => me.rights.includes(k),
    owner = me.id === 1;
  const call = (path: string, v?: R) => api("/sales/" + path, v);
  async function run(fn: () => Promise<void>) {
    wait(true);
    say("");
    try {
      await fn();
    } catch (e) {
      say(String(e));
    } finally {
      wait(false);
    }
  }
  async function load(t = tab, params = f, o = offset) {
    if (params.rep === "") delete params.rep;
    let key = new URLSearchParams({ ...params, offset: String(o) }).toString(),
      r: R = {};
    if (t === "Team") r = await call("team");
    else if (t === "Briefing") r = await call("brief?" + key);
    else if (t === "Analytics") r = await call("analytics?" + key);
    else if (t !== "Password") {
      r = await call("board?" + key + (t === "Clients" ? "&clients=true" : ""));
      if (t === "Profile") {
        r.profile = await call("profile?" + key);
        if (can("tasks")) r.jobs = await call("tasks?bid=" + params.bid);
      }
      if (t === "Tasks") r.jobs = await call("tasks?" + key);
    }
    filters(params);
    set(t);
    page(o);
    put(r);
    refresh((i) => i + 1);
  }
  useEffect(() => {
    run(() => load());
  }, []);
  function save(path: string, v: R) {
    run(async () => {
      await call(path, v);
      if (path === "password") {
        location.reload();
        return;
      }
      await load();
      say("Saved");
    });
  }
  function pages(n: number) {
    return (
      <div className="flex gap-2">
        {offset > 0 && (
          <button onClick={() => run(() => load(tab, f, offset - 50))}>
            Previous 50
          </button>
        )}
        {n >= 50 && (
          <button onClick={() => run(() => load(tab, f, offset + 50))}>
            Next 50
          </button>
        )}
      </div>
    );
  }
  function move(x: R, stage: string, offer?: number) {
    if (x.stage === stage) return;
    let reason = "";
    if (
      ["Closed lost", "Disqualified"].includes(stage) ||
      ["Closed lost", "Dormant", "Disqualified"].includes(x.stage)
    ) {
      reason = prompt("Reason for closing or reopening") || "";
      if (!reason) return;
    }
    if (stage === "Closed won" && !offer) {
      say("Open the opportunity and choose its accepted offer.");
      return;
    }
    if (confirm("Move " + x.name + " to " + stage + "?"))
      save("move", { bid: x.id, previous: x.stage, stage, reason, offer });
  }
  function card(x: R) {
    return (
      <article
        key={x.id}
        className="stat"
        draggable={can("sell") && !x.archived}
        onDragStart={(e) => e.dataTransfer.setData("text/plain", String(x.id))}
      >
        <button onClick={() => run(() => load("Profile", { bid: x.id }, 0))}>
          {x.name}
        </button>
        <p>
          {x.stage} · {x.days}d · {x.priority}
        </p>
        <p>
          {x.status || x.qualification} · Rep #{x.rep}
        </p>
        {can("prices") && <p>Estimate {money(x.estimate ?? x.package)}</p>}
        <p>{x.decision}</p>
        {can("sell") && !x.archived && (
          <label>
            Move stage
            <select value={x.stage} onChange={(e) => move(x, e.target.value)}>
              {data?.stages.map((s: string) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
        )}
      </article>
    );
  }
  const d = data,
    p = d?.profile,
    b = p?.business,
    bid = b?.id,
    accepted = p?.offers.find((x: R) => x.status === "Accepted");
  function tasks() {
    return (
      <section>
        <h2>Tasks & calendar · SAST</h2>
        {tab === "Tasks" &&
          form(
            "Filter tasks",
            (v) => run(() => load(tab, v, 0)),
            <>
              {box("mine", "My tasks", f)}
              {box("history", "Completed and cancelled", f)}
            </>,
          )}
        <details>
          <summary>New {bid ? "business" : "personal or team"} task</summary>
          {form(
            "Create task",
            (v) => save("task", { bid, ...v }),
            <>
              {input("title", "Task title", {}, "text", true)}
              {select("employee", "Assigned to", d!.staff, { employee: me.id })}
              {select("kind", "Type", [
                "Task",
                "Meeting",
                "Review",
                ...(bid ? ["Follow-up", "Proposal expiry"] : []),
              ])}
              {input("due", "Due SAST", {}, "datetime-local", true)}
              {select("priority", "Priority", priorities)}
              {input(
                "interval",
                "Repeat every N days (0 disables)",
                { interval: 0 },
                "number",
                true,
              )}
              {input("dependency", "Prerequisite task ID", {}, "number")}
            </>,
          )}
        </details>
        {!d!.jobs.length && <p>No matching tasks.</p>}
        {d!.jobs.map((x: R) => (
          <details key={x.id}>
            <summary>
              #{x.id} · {x.kind} · {x.title} · {local(x.due)}{" "}
              {x.overdue ? "Overdue" : ""} {x.notified ? "· Reminder" : ""}
            </summary>
            <p>
              {x.state} · {x.priority} · Employee #{x.employee} · Business{" "}
              {x.bid ?? "—"} · Dependency {x.dependency ?? "—"}
            </p>
            {!["COMPLETED", "CANCELLED"].includes(x.state) &&
              form(
                "Update task",
                (v) => {
                  if (v.state !== "CANCELLED" || confirm("Cancel task?"))
                    save("progress", { id: x.id, ...v });
                },
                <>
                  {select(
                    "state",
                    "State",
                    [
                      "PENDING",
                      "IN_PROGRESS",
                      "BLOCKED",
                      "COMPLETED",
                      "CANCELLED",
                    ],
                    x,
                  )}
                  {input("due", "Reschedule SAST", {}, "datetime-local")}
                </>,
              )}
          </details>
        ))}
        {tab === "Tasks" && pages(d!.jobs.length)}
      </section>
    );
  }
  return (
    <fieldset disabled={busy} className="leads">
      <nav className="flex flex-wrap gap-2">
        {(me.reset
          ? ["Password"]
          : [
              "Pipeline",
              "Clients",
              ...(can("tasks") ? ["Tasks"] : []),
              "Briefing",
              ...(can("reports") && can("finance") && can("all")
                ? ["Analytics"]
                : []),
              ...(owner ? ["Team"] : []),
              "Password",
            ]
        ).map((t) => (
          <button
            key={t}
            className={tab === t ? "primary" : ""}
            onClick={() => run(() => load(t, {}, 0))}
          >
            {t}
          </button>
        ))}
      </nav>
      <div className="notice" role="status">
        {busy ? "Loading…" : msg}
      </div>
      {d && (
        <div key={version}>
          {tab === "Password" && (
            <section>
              <h2>Change password and sign out</h2>
              {form(
                "Change password",
                (v) => save("password", v),
                <>
                  {input("current", "Current password", {}, "password", true)}
                  {input(
                    "password",
                    "New password (12+ characters)",
                    {},
                    "password",
                    true,
                  )}
                </>,
              )}
            </section>
          )}
          {tab === "Team" && (
            <section>
              <h2>Team management</h2>
              <p>
                Use a unique temporary password. Share privately. Changes end
                that employee’s session.
              </p>
              {[{}, ...d.accounts.filter((a: R) => a.id !== 1)].map((a: R) => (
                <details key={a.id || 0}>
                  <summary>
                    {a.login
                      ? a.login + " · " + a.role + " · " + a.status
                      : "Create employee"}
                  </summary>
                  {form(
                    a.id ? "Update account" : "Add employee",
                    (v) => {
                      if (
                        !a.id ||
                        confirm("Update account and revoke session?")
                      )
                        save("team", { id: a.id, login: a.login, ...v });
                    },
                    <>
                      {!a.id &&
                        input("login", "Employee login", {}, "text", true)}
                      {select("role", "Role", d.roles, {
                        role: "Observer",
                        ...a,
                      })}
                      {select(
                        "status",
                        "Account status",
                        ["Active", "Suspended", "Deactivated"],
                        a,
                      )}
                      {input(
                        "password",
                        a.id
                          ? "Reset password (optional)"
                          : "Temporary password",
                        {},
                        "password",
                        !a.id,
                      )}
                    </>,
                  )}
                </details>
              ))}
              {d.roles.map((role: string) => (
                <details key={role}>
                  <summary>{role} permissions</summary>
                  {form(
                    "Apply permissions",
                    (v) => {
                      if (
                        confirm(
                          "Change permissions for this role and revoke sessions?",
                        )
                      )
                        save("permissions", { role, ...v });
                    },
                    d.permissions.map((k: string) => (
                      <label key={k}>
                        <input
                          type="checkbox"
                          name="permissions"
                          value={k}
                          defaultChecked={d.grants.some(
                            (g: R) => g.role === role && g.permission === k,
                          )}
                        />{" "}
                        {k}
                      </label>
                    )),
                  )}
                </details>
              ))}
              {list("Employee activity", d.history)}
            </section>
          )}
          {["Pipeline", "Clients"].includes(tab) && (
            <section>
              <h2>
                {tab === "Pipeline" ? "Sales pipeline" : "Client accounts"} ·{" "}
                {d.total}
              </h2>
              {form(
                "Search opportunities",
                (v) => run(() => load(tab, v, 0)),
                <>
                  {input("q", "Name, industry or location", f, "search")}
                  {select("stage", "Stage", ["", ...d.stages], f)}
                  {select("priority", "Priority", ["", ...priorities], f)}
                  {select("rep", "Representative", ["", ...d.staff], f)}
                  {box("archive", "Archived only", f)}
                </>,
              )}
              {owner && (
                <details>
                  <summary>Configure stages</summary>
                  {form(
                    "Add pipeline stage",
                    (v) => save("stage", v),
                    input("name", "Stage name", {}, "text", true),
                  )}
                </details>
              )}
              <button onClick={() => boardMode(!kanban)}>
                {kanban ? "Table view" : "Kanban view"}
              </button>
              {!d.total && (
                <p>No matching records. Register or assign a business first.</p>
              )}
              <div className="overflow-x-auto">
                {kanban ? (
                  <div className="flex gap-3">
                    {d.stages.map((s: string) => (
                      <div
                        className="min-w-56 w-56 border-t-2 pt-2"
                        key={s}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={(e) => {
                          e.preventDefault();
                          let x = d.rows.find(
                            (a: R) =>
                              a.id ===
                              Number(e.dataTransfer.getData("text/plain")),
                          );
                          if (x) move(x, s);
                        }}
                      >
                        <h2>{s}</h2>
                        {d.rows.filter((x: R) => x.stage === s).map(card)}
                      </div>
                    ))}
                  </div>
                ) : (
                  <table className="w-full">
                    <thead>
                      <tr>
                        <th>Opportunity</th>
                        <th>Industry</th>
                        <th>Location</th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.rows.map((x: R) => (
                        <tr key={x.id}>
                          <td>{card(x)}</td>
                          <td>{x.industry}</td>
                          <td>{x.location}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
              {pages(d.total - offset > 50 ? 50 : 0)}
            </section>
          )}
          {tab === "Tasks" && tasks()}
          {tab === "Briefing" && (
            <section>
              <h2>Daily team briefing</h2>
              {can("assign") &&
                form(
                  "Refresh briefing",
                  (v) => run(() => load(tab, v, 0)),
                  box("mine", "My records", { mine: true, ...f }),
                )}
              {Object.entries(d).map(([k, v]: any) => (
                <div className="leadrow" key={k}>
                  <b>{k}</b>
                  <span>{v.length}</span>
                  <span>{v.join(", ") || "—"}</span>
                </div>
              ))}
            </section>
          )}
          {tab === "Analytics" && (
            <section>
              <h2>Sales analytics</h2>
              <p>
                Opportunity counts use discovery dates and exclude archives.
                Financial totals use transaction dates. Client and task counts
                are current.
              </p>
              {form(
                "Apply dates",
                (v) => run(() => load(tab, v, 0)),
                <>
                  {input("start", "From", f, "date", true)}
                  {input("end", "Through", f, "date", true)}
                </>,
              )}
              <button
                onClick={() =>
                  run(async () => {
                    const res = await fetch(
                      "/sales/analytics?export=true&" + new URLSearchParams(f),
                      { headers: { Authorization: token } },
                    );
                    if (!res.ok) throw Error("Export failed");
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(await res.blob());
                    a.download = "sales.csv";
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
                  })
                }
              >
                Export sales CSV
              </button>
              {Object.entries(d).map(([k, v]) => (
                <div className="leadrow" key={k}>
                  {k}
                  <b>{v ?? "Unknown"}</b>
                </div>
              ))}
            </section>
          )}
          {p && (
            <>
              <section>
                <h2>
                  {b.name} · #{bid}
                </h2>
                <p>
                  {b.industry} · {b.location} · {b.url}
                </p>
                <p>
                  {b.stage} · {p.lead.state} · Score {p.lead.score ?? "Unknown"}{" "}
                  · {p.lead.action}
                </p>
                <p>{b.contact}</p>
                {can("sell") && (
                  <>
                    <details>
                      <summary>Assignment and value</summary>
                      {form(
                        "Save opportunity",
                        (v) => save("assign", { bid, rep: b.rep, ...v }),
                        <>
                          {can("assign") &&
                            select("rep", "Representative", d.staff, b)}
                          {select("priority", "Priority", priorities, b)}
                          {can("prices") &&
                            input(
                              "estimate",
                              "Indicative value (R)",
                              {
                                estimate:
                                  b.estimate == null ? "" : b.estimate / 100,
                              },
                              "number",
                            )}
                          {input("decision", "Expected decision", b, "date")}
                          {box("paused", "Pause communication", b)}
                          {box("archived", "Archive", b)}
                        </>,
                      )}
                    </details>
                    {!b.archived &&
                      form(
                        "Move opportunity",
                        (v) => move(b, v.stage, accepted?.id),
                        select("stage", "Destination stage", d.stages, b),
                      )}
                  </>
                )}
                {list("Public sources", p.sources)}
                {list("Audit history", p.audits)}
                {list("Recommendations and evidence", p.matches)}
                {list("Documents", p.documents)}
                {list("Payments", p.payments)}
                {list("Billing summary (cents)", p.billing)}
              </section>
              {(can("research") || can("sell")) && (
                <section>
                  <h2>Contacts & compliance</h2>
                  <p>
                    {p.restricted
                      ? "Suppressed"
                      : p.allowed
                        ? "Documented channel available"
                        : "Permission unavailable"}{" "}
                    · Public listings alone do not grant consent.
                  </p>
                  {can("research")
                    ? [{}, ...p.channels].map((x: R) => (
                        <details key={x.id || 0}>
                          <summary>
                            {x.id
                              ? x.label +
                                " · " +
                                x.permission +
                                (x.archived ? " · Archived" : "")
                              : "Add business contact"}
                          </summary>
                          {form(
                            "Save contact",
                            (v) => save("contact", { bid, id: x.id, ...v }),
                            <>
                              {input("label", "Business role", x, "text", true)}
                              {input("phone", "Business telephone", x)}
                              {input("email", "Business email", x, "email")}
                              {select(
                                "preference",
                                "Channel",
                                [
                                  "Email",
                                  "Phone",
                                  "WhatsApp",
                                  "SMS",
                                  "In-person",
                                  "None",
                                ],
                                x,
                              )}
                              {input(
                                "source",
                                "Public source",
                                x,
                                "text",
                                true,
                              )}
                              {input("verified", "Last verified", x, "date")}
                              {select(
                                "permission",
                                "Permission",
                                ["Unknown", "Consent", "Denied", "Opt-out"],
                                x,
                              )}
                              {input("proof", "Consent reference", x)}
                              {box("archived", "Archive contact", x)}
                            </>,
                          )}
                          {owner && x.id && (
                            <>
                              <button
                                onClick={() => {
                                  if (
                                    confirm(
                                      "Erase this contact? Suppression remains.",
                                    )
                                  )
                                    save("erase", { bid, id: x.id });
                                }}
                              >
                                Erase contact
                              </button>
                              {p.restricted && x.permission === "Consent" && (
                                <button
                                  onClick={() => {
                                    if (
                                      confirm(
                                        "Verified renewed consent and resolved all restrictions?",
                                      )
                                    )
                                      save("release", { bid, id: x.id });
                                  }}
                                >
                                  Review and release suppression
                                </button>
                              )}
                            </>
                          )}
                        </details>
                      ))
                    : list("Business channels", p.channels)}
                  <details>
                    <summary>Record sales activity</summary>
                    {form(
                      "Log activity",
                      (v) => save("activity", { bid, ...v }),
                      <>
                        {select(
                          "kind",
                          "Activity",
                          can("sell")
                            ? d.activities
                            : ["Research activity", "Internal note"],
                        )}
                        {input(
                          "occurred",
                          "Occurred SAST",
                          {},
                          "datetime-local",
                          true,
                        )}
                        {input(
                          "duration",
                          "Minutes",
                          { duration: 0 },
                          "number",
                          true,
                        )}
                        {input("notes", "Notes", {}, "text", true)}
                        {input("outcome", "Outcome")}
                        {input("reference", "Reference")}
                        {input("next_action", "Next action")}
                        {can("tasks") &&
                          input(
                            "follow",
                            "Follow-up SAST",
                            {},
                            "datetime-local",
                          )}
                      </>,
                    )}
                  </details>
                </section>
              )}
              {can("tasks") && tasks()}
              {can("prices") && (
                <section>
                  <h2>Negotiations</h2>
                  {can("sell") && !accepted && (
                    <details>
                      <summary>New offer</summary>
                      {form(
                        "Record offer",
                        (v) => save("offer", { bid, ...v }),
                        <>
                          {select("kind", "Offer type", [
                            "Initial",
                            "Counteroffer",
                            "Revision",
                            "Discount request",
                          ])}
                          {input(
                            "amount",
                            "Total term price (R)",
                            {},
                            "number",
                            true,
                          )}
                          {input(
                            "discount",
                            "Discount (R)",
                            { discount: 0 },
                            "number",
                            true,
                          )}
                          {input(
                            "months",
                            "Months",
                            { months: 12 },
                            "number",
                            true,
                          )}
                          {input(
                            "scope",
                            "Package and scope",
                            {},
                            "text",
                            true,
                          )}
                          {input("terms", "Payment terms", {}, "text", true)}
                          {input("expiry", "Offer expiry", {}, "date", true)}
                        </>,
                      )}
                    </details>
                  )}
                  {p.offers.map((x: R) => (
                    <details key={x.id}>
                      <summary>
                        #{x.id} · {x.kind} · {money(x.cents)} · {x.status}
                      </summary>
                      <p>
                        {x.scope} · {x.months} months · {x.terms} · expires{" "}
                        {x.expiry} · {x.reference}
                      </p>
                      {can("approve") &&
                        !accepted &&
                        x.status !== "Rejected" &&
                        form(
                          "Save offer decision",
                          (v) => {
                            if (confirm("Confirm documented decision?"))
                              save("decision", { bid, id: x.id, ...v });
                          },
                          <>
                            {select("status", "Decision", [
                              x.status === "Proposed" ? "Approved" : "Accepted",
                              "Rejected",
                            ])}
                            {input(
                              "reference",
                              "Approval or customer evidence reference",
                              {},
                              "text",
                              true,
                            )}
                          </>,
                        )}
                    </details>
                  ))}
                </section>
              )}
              {b.stage === "Closed won" && (
                <section>
                  <h2>Client onboarding</h2>
                  {list("Client record", p.client)}
                  {can("onboard") &&
                    (p.client.length
                      ? form(
                          "Update client",
                          (v) => save("client", { bid, ...v }),
                          <>
                            {select("status", "Client status", [
                              "ACTIVE",
                              "PAUSED",
                              "AT_RISK",
                              "COMPLETED",
                              "CANCELLED",
                            ])}
                            {input("reason", "Change reason", {}, "text", true)}
                          </>,
                        )
                      : accepted &&
                        form(
                          "Start onboarding",
                          (v) =>
                            save("onboard", { bid, id: accepted.id, ...v }),
                          <>
                            {select("manager", "Account manager", d.staff)}
                            {input("start", "Service start", {}, "date", true)}
                            {input("renewal", "Renewal", {}, "date", true)}
                            {input(
                              "handover",
                              "Requirements, documents, milestones and handover",
                              {},
                              "text",
                              true,
                            )}
                            {box("approved", "I approve onboarding")}
                          </>,
                        ))}
                </section>
              )}
              <section>
                {list("Activity timeline", p.timeline)}
                {pages(p.timeline.length)}
              </section>
            </>
          )}
        </div>
      )}
    </fieldset>
  );
}

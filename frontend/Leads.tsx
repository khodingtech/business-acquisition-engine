import { useState, useEffect } from "react";
type Row = Record<string, any>;
const zar = (v: number | null) =>
  v == null
    ? "Unknown"
    : (v / 100).toLocaleString("en-ZA", { style: "currency", currency: "ZAR" });
const names: Row = {
  once: "Once-off fee",
  monthly: "Monthly fee",
  cost: "Setup cost",
  monthly_cost: "Monthly delivery cost",
  hours: "Implementation hours",
  monthly_hours: "Monthly hours",
  scope: "Custom deliverables",
  third_party: "Third-party costs (term)",
  advertising: "Ad spend (term)",
  discount: "Discount %",
  months: "Contract months",
  verified: "Identity verified",
  published: "Public channel confirmed",
  capable: "Skills and capacity confirmed",
  duplicate: "Possible duplicate",
  distinct: "Shared website verified distinct",
  override: "Score override",
  permission_reference: "Consent evidence reference",
  industry: "Industry / category",
  region: "Geographic fit",
  fit: "Service suitability",
  potential: "Commercial potential",
};
function field(
  k: string,
  d: Row = {},
  type = "text",
  required = false,
  title?: string,
) {
  return (
    <label key={k}>
      {title || names[k] || k.replaceAll("_", " ")}
      <input
        name={k}
        required={required}
        type={type === "percent" || type === "money" ? "number" : type}
        min={type === "percent" || type === "money" ? 0 : undefined}
        max={type === "percent" ? 100 : undefined}
        step={type === "money" ? ".01" : undefined}
        defaultValue={d[k] ?? ""}
      />
    </label>
  );
}
function pick(k: string, options: any[], d: Row = {}, empty = false) {
  return (
    <label key={k}>
      {k}
      <select name={k} defaultValue={d[k] ?? ""}>
        {empty && <option value="">All</option>}
        {options.map((o) => (
          <option value={o.id ?? o} key={o.id ?? o}>
            {o.name ?? o}
          </option>
        ))}
      </select>
    </label>
  );
}
function check(k: string, d: Row) {
  return (
    <label key={k}>
      <input type="checkbox" name={k} defaultChecked={d[k]} /> {names[k] || k}
    </label>
  );
}
function many(k: string, options: any[], d: Row = {}) {
  return (
    <details>
      <summary>
        {k} · {(d[k] || []).length} saved
      </summary>
      <div className="leadgrid">
        {options.map((o) => (
          <label key={o.id ?? o}>
            <input
              type="checkbox"
              name={k}
              value={o.id ?? o}
              defaultChecked={d[k]?.includes(o.id ?? o)}
            />{" "}
            {o.name ?? o}
          </label>
        ))}
      </div>
    </details>
  );
}
function form(
  label: string,
  send: (v: Row) => void,
  children: React.ReactNode,
) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget),
          v: Row = Object.fromEntries(f);
        for (const k of [
          "score",
          "confidence",
          "completeness",
          "service",
          "fit",
          "region",
          "potential",
          "override",
          "proposal",
          "months",
          "days",
          "Digital",
          "Suitability",
          "Commercial",
          "Contact",
          "Geographic",
        ])
          if (k in v) v[k] = v[k] === "" ? null : Number(v[k]);
        for (const k of [
          "once",
          "monthly",
          "hours",
          "monthly_hours",
          "cost",
          "monthly_cost",
          "contract",
          "costs",
          "value",
        ])
          if (v[k] === "") v[k] = null;
        for (const k of [
          "selected",
          "optional",
          "purchased",
          "dependencies",
          "codes",
        ])
          if (e.currentTarget.elements.namedItem(k))
            v[k] = f.getAll(k).map((x) => (k === "codes" ? x : Number(x)));
        for (const k of [
          "verified",
          "published",
          "capable",
          "duplicate",
          "distinct",
          "suppressed",
          "active",
          "daily",
        ])
          if (e.currentTarget.elements.namedItem(k)) v[k] = f.has(k);
        send(v);
      }}
    >
      {children}
      <button className="primary">{label}</button>
    </form>
  );
}
const reason = () =>
  field("reason", {}, "text", true, "Decision reason / evidence");
function stats(data: Row) {
  return (
    <div className="leadgrid">
      {Object.entries(data).map(([k, v]) => (
        <div className="stat" key={k}>
          {k.replaceAll("_", " ")}
          <strong>{v ?? "Unknown"}</strong>
        </div>
      ))}
    </div>
  );
}
function history(title: string, rows: Row[]) {
  return (
    <details>
      <summary>
        {title} · {rows.length}
      </summary>
      {rows.map((r, i) => (
        <details key={i}>
          <summary>
            {r.created} UTC · {r.kind || "v" + (r.version ?? "legacy")}
          </summary>
          <pre>{JSON.stringify(r.details || r, null, 2)}</pre>
        </details>
      ))}
    </details>
  );
}
function Builder({
  p,
  c,
  submit,
}: {
  p: Row;
  c: Row;
  submit: (v: Row, cb?: (a: Row) => void) => void;
}) {
  const [preset, set] = useState<Row>(
      p.packages[0]?.input || { name: "Custom" },
    ),
    [estimate, show] = useState<Row>();
  const active = c.services.filter((s: Row) => s.active);
  return (
    <section>
      <h2>Package builder</h2>
      <p>
        Illustrative monthly fees in ZAR. Edit before use. Package totals
        replace service fees. Blank fees use catalogue or approved prices.
        Optional items are excluded.
      </p>
      <div className="flex flex-wrap gap-2">
        {Object.entries(c.templates).map(([name, monthly]) => (
          <button
            key={name}
            onClick={() => {
              set({ name, monthly });
              show(undefined);
            }}
          >
            {name} {monthly ? zar(Number(monthly) * 100) : ""}
          </button>
        ))}
      </div>
      <div key={JSON.stringify(preset)} onChange={() => show(undefined)}>
        {form(
          "Preview estimate",
          (v) =>
            submit(v, (r) => {
              show(r.estimate);
              set(v);
            }),
          <>
            {many("selected", active, preset)}
            {many("optional", active, preset)}
            <div className="leadgrid">
              {field("name", preset, "text", true)}
              {[
                "once",
                "monthly",
                "discount",
                "third_party",
                "advertising",
              ].map((k) =>
                field(
                  k,
                  { discount: 0, advertising: 0, third_party: 0, ...preset },
                  "money",
                  !["once", "monthly"].includes(k),
                ),
              )}
              {field("months", { months: 12, ...preset }, "number", true)}
              {field("scope", preset)}
            </div>
          </>,
        )}
      </div>
      {estimate && (
        <>
          <h3>Estimate · agency fees exclude ad spend and third parties</h3>
          {stats(
            Object.fromEntries(
              Object.entries(estimate).map(([k, v]) => [
                k,
                k.includes("hours")
                  ? v
                  : k === "margin"
                    ? v == null
                      ? null
                      : v + "%"
                    : zar(v),
              ]),
            ),
          )}
          <button
            className="primary"
            onClick={() => submit({ ...preset, save: true })}
          >
            Save package version
          </button>
        </>
      )}
      {p.packages.map((v: Row) => (
        <details key={v.version}>
          <summary>
            v{v.version} · {v.input.name} · estimated {zar(v.estimate.contract)}
          </summary>
          <button
            onClick={() => {
              set(v.input);
              show(undefined);
            }}
          >
            Edit as new version
          </button>
          <pre>{JSON.stringify(v, null, 2)}</pre>
        </details>
      ))}
    </section>
  );
}
export default function Leads({
  api,
  token,
}: {
  api: (path: string, data?: any) => Promise<any>;
  token: string;
}) {
  const [c, config] = useState<Row>(),
    [q, queue] = useState<Row>(),
    [p, profile] = useState<Row>(),
    [b, brief] = useState<Row>(),
    [tab, view] = useState("Queue"),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [msg, say] = useState(""),
    [filters, filter] = useState<Row>({}),
    [offset, page] = useState(0),
    [revision, rev] = useState(0);
  const call = (path: string, v?: Row) => api("/api/leads/" + path, v);
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    say("");
    try {
      await fn();
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  async function load(
    t: string,
    id?: number,
    f = filters,
    o = offset,
    save = "",
  ) {
    if (!c || t === "Catalogue" || t === "Scoring")
      config(await call("config"));
    if (t === "Queue") {
      queue(await call("queue", { filters: f, offset: o, save }));
      filter(f);
      page(o);
    }
    if (t === "Profile") profile(await call("profile/" + id));
    if (t === "Daily briefing") brief(await call("brief"));
    view(t);
    rev((i) => i + 1);
  }
  useEffect(() => {
    run(() => load("Queue"));
  }, []);
  function update(path: string, v: Row, cb?: (x: Row) => void) {
    run(async () => {
      let x = await api("/api/" + path, v);
      if (cb) {
        cb(x);
        return;
      }
      await load(tab, p?.business.id);
      say(path.endsWith("schedule") ? "Scheduled job #" + x : "Saved");
    });
  }
  function download(report = false) {
    run(async () => {
      const res = await fetch(
        "/api/leads/" + (report ? "brief?export=true" : "queue"),
        {
          headers: { Authorization: token, "Content-Type": "application/json" },
          ...(report
            ? {}
            : {
                method: "POST",
                body: JSON.stringify({ filters, export: true }),
              }),
        },
      );
      if (!res.ok) throw Error("Export failed. Check session.");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = report ? "brief.csv" : "segment.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    });
  }
  const id = p?.business.id,
    r = p?.review,
    s = p?.score,
    l = p?.lead,
    w = c?.rules[0];
  return (
    <fieldset className="leads" disabled={busy}>
      <nav className="flex flex-wrap gap-2">
        {["Queue", "Catalogue", "Scoring", "Daily briefing"].map((t) => (
          <button
            key={t}
            className={tab === t ? "primary" : ""}
            onClick={() => run(() => load(t))}
          >
            {t}
          </button>
        ))}
      </nav>
      <div className="notice" role={error ? "alert" : "status"}>
        {busy ? "Loading…" : error || msg}
      </div>
      {c && (
        <div key={revision}>
          {tab === "Queue" && q && (
            <>
              {stats({
                businesses: q.total,
                "High priority": q.priority,
                "Proposal review": q.ready,
                "Estimated pipeline": zar(q.pipeline),
              })}
              <section>
                <h2>Opportunity queue</h2>
                {form(
                  "Apply filters",
                  (v) => run(() => load("Queue", undefined, v, 0)),
                  <>
                    {field(
                      "query",
                      filters,
                      "search",
                      false,
                      "Business search",
                    )}
                    <details>
                      <summary>
                        Segment filters · scores and estimates are minimums
                      </summary>
                      <div className="leadgrid">
                        {["province", "municipality", "town", "industry"].map(
                          (k) => field(k, filters),
                        )}
                        {["score", "confidence", "completeness"].map((k) =>
                          field(k, filters, "percent"),
                        )}
                        {field(
                          "value",
                          filters,
                          "money",
                          false,
                          "Contract value (R)",
                        )}
                        {pick("state", c.states, filters, true)}
                        {pick("service", c.services, filters, true)}
                        {pick(
                          "recency",
                          ["Current", "Expired", "Failed", "Missing"],
                          filters,
                          true,
                        )}
                        {pick("customer", ["Yes", "No"], filters, true)}
                      </div>
                    </details>
                  </>,
                )}
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => run(() => load("Queue", undefined, {}, 0))}
                  >
                    Clear
                  </button>
                  <button onClick={() => download()}>Export segment CSV</button>
                </div>
                <details>
                  <summary>Saved segments</summary>
                  {Object.entries(q.segments).map(([k, v]) => (
                    <button
                      key={k}
                      onClick={() =>
                        run(() => load("Queue", undefined, v as Row, 0))
                      }
                    >
                      {k}
                    </button>
                  ))}
                  {form(
                    "Save applied filters",
                    (v) => {
                      if (
                        !Object.hasOwn(q.segments, v.save) ||
                        confirm("Replace segment?")
                      )
                        run(() => load("Queue", undefined, filters, 0, v.save));
                    },
                    field("save", {}, "text", true, "Segment name"),
                  )}
                </details>
                {!q.rows.length && (
                  <p>
                    No matching businesses. Check filters or register a
                    business.
                  </p>
                )}
                {q.rows.map((a: Row) => (
                  <div className="leadrow" key={a.id}>
                    <button onClick={() => run(() => load("Profile", a.id))}>
                      {a.name}
                    </button>
                    <span>
                      {a.state}
                      <br />
                      {a.action}
                    </span>
                    <span>
                      Score {a.score ?? "—"} · {a.confidence}% confidence
                      <br />
                      Estimate {zar(a.value)}
                    </span>
                  </div>
                ))}
                {offset > 0 && (
                  <button
                    onClick={() =>
                      run(() => load("Queue", undefined, filters, offset - 50))
                    }
                  >
                    Previous 50
                  </button>
                )}
                {offset + 50 < q.total && (
                  <button
                    onClick={() =>
                      run(() => load("Queue", undefined, filters, offset + 50))
                    }
                  >
                    Next 50
                  </button>
                )}
              </section>
            </>
          )}
          {tab === "Scoring" && (
            <section>
              <h2>Scoring rules · v{w.version}</h2>
              <p>
                Weights must total 100%. Known dimensions are reweighted.
                Confidence is the mean evidence grade. Scores describe
                opportunity, never conversion probability.
              </p>
              {form(
                "Publish rules",
                ({ reason, days, ...weights }) =>
                  update("leads/rules", { reason, days, weights }),
                <>
                  <div className="leadgrid">
                    {Object.keys(w.weights).map((k) =>
                      field(k, w.weights, "percent", true),
                    )}
                    {field(
                      "days",
                      w,
                      "number",
                      true,
                      "Evidence lifetime (days)",
                    )}
                  </div>
                  {reason()}
                </>,
              )}
              {history("Rule versions", c.rules)}
            </section>
          )}
          {tab === "Catalogue" && (
            <section>
              <h2>Service catalogue · ZAR</h2>
              <p>
                Blank amounts and hours are unknown. Only verified issues
                trigger recommendations. Editing a service requires fresh
                approval.
              </p>
              {[...c.services, { active: true }].map((x: Row) => (
                <details key={x.id || 0}>
                  <summary>
                    {x.name || "Add service"} {x.id && " · v" + x.version}{" "}
                    {!x.active && "· inactive"}
                  </summary>
                  {form(
                    "Save service",
                    (v) => update("leads/service", { ...v, id: x.id }),
                    <>
                      <div className="leadgrid">
                        {[
                          "name",
                          "category",
                          "description",
                          "deliverables",
                          "skills",
                        ].map((k) =>
                          field(k, x, "text", ["name", "category"].includes(k)),
                        )}
                        {pick(
                          "model",
                          ["Custom", "Monthly", "Once-off", "Both"],
                          x,
                        )}
                        {[
                          "once",
                          "monthly",
                          "cost",
                          "monthly_cost",
                          "hours",
                          "monthly_hours",
                        ].map((k) => field(k, x, "money"))}
                        {check("active", x)}
                      </div>
                      {many("codes", c.codes, x)}
                      {many(
                        "dependencies",
                        c.services.filter((a: Row) => a.id !== x.id),
                        x,
                      )}
                    </>,
                  )}
                </details>
              ))}
            </section>
          )}
          {tab === "Profile" && p && (
            <>
              <section>
                <h2>
                  {p.business.name} · {l.state}
                </h2>
                <p>{l.reasons.join(" · ")}</p>
                <strong>Next · {l.action}</strong>
                {stats({
                  score: s.score,
                  base: s.base,
                  "Coverage %": s.coverage,
                  "Confidence %": s.confidence,
                })}
                <h3>Score breakdown · v{s.version}</h3>
                {Object.keys(s.weights_and_values).map((k) => (
                  <div className="leadrow" key={k}>
                    <b>
                      {k} · {s.weights_and_values[k][0]}%
                    </b>
                    <span>{s.weights_and_values[k][1] ?? "Unknown"}</span>
                    <span>Evidence grade {s.grades[k] ?? "—"}</span>
                  </div>
                ))}
                <p>
                  {s.source} {s.observed} {l.stale && "Expired"} ·{" "}
                  {s.assessment.reason}
                </p>
                <details>
                  <summary>Assess fit and territory</summary>
                  {form(
                    "Save assessment",
                    (v) => update("score/" + id, v),
                    <>
                      {["fit", "potential", "region"].map((k) =>
                        field(k, s.assessment, "percent"),
                      )}
                      {reason()}
                    </>,
                  )}
                </details>
                <details>
                  <summary>Qualification, permissions and override</summary>
                  <p>
                    {p.business.contact ||
                      "Add public contact in Businesses first."}{" "}
                    Confirm facts again before renewing. Do not enter private
                    personal data.
                  </p>
                  {form(
                    "Save review",
                    (v) => update("leads/review/" + id, v),
                    <>
                      <div className="leadgrid">
                        {[
                          "verified",
                          "published",
                          "capable",
                          "duplicate",
                          "distinct",
                          "suppressed",
                        ].map((k) => check(k, r))}
                        {pick(
                          "disposition",
                          ["Automatic", "Dormant", "Disqualified"],
                          r,
                        )}
                        {pick(
                          "permission",
                          ["Unknown", "Consent", "Denied"],
                          r,
                        )}
                        {pick(
                          "preference",
                          ["Unknown", "Phone", "Email", "None"],
                          r,
                        )}
                        {field("permission_reference", r)}
                        {field("override", r, "percent")}
                      </div>
                      {reason()}
                    </>,
                  )}
                </details>
                {history("Qualification and decisions", p.history)}
                {history("Score history", p.scores)}
              </section>
              <section>
                <h2>Service recommendations</h2>
                {!p.matches.length && <p>No current verified matches.</p>}
                {p.matches.map((m: Row) => (
                  <details key={m.id}>
                    <summary>
                      {m.name} · {m.decision} · {m.priority} priority
                    </summary>
                    <p>
                      {m.reason} · confidence {m.confidence}
                    </p>
                    <p>
                      {m.deliverables} · effort {m.effort} · {m.skills}{" "}
                      {m.prerequisites.join(", ")}
                    </p>
                    {m.evidence.map((e: Row) => (
                      <p key={e.id}>
                        #{e.id} {e.title} · {e.source} · {e.observed}
                      </p>
                    ))}
                    <p>
                      Indicative ZAR · once {m.once ?? "unknown"} · monthly{" "}
                      {m.monthly ?? "unknown"}
                    </p>
                    {form(
                      "Record decision",
                      (v) => update("leads/match/" + m.id, v),
                      <>
                        {pick(
                          "decision",
                          ["Pending", "Accepted", "Rejected"],
                          m,
                        )}
                        {field("scope", m.amendment)}
                        {["once", "monthly"].map((k) =>
                          field(k, m.amendment, "money"),
                        )}
                        {reason()}
                      </>,
                    )}
                  </details>
                ))}
              </section>
              <Builder
                p={p}
                c={c}
                submit={(v, cb) => update("leads/package/" + id, v, cb)}
              />
              <section>
                <h2>Proposal outcomes</h2>
                {!p.proposals.length
                  ? "No prepared proposal."
                  : form(
                      "Record final outcome",
                      (v) => {
                        if (confirm("Record final decision?"))
                          update("leads/outcome/" + id, v);
                      },
                      <>
                        {pick(
                          "proposal",
                          p.proposals.map((x: Row) => ({
                            id: x.id,
                            name: "#" + x.id + " · " + x.created,
                          })),
                        )}
                        {pick("decision", ["Accepted", "Declined"])}
                        {many("purchased", c.services)}
                        {field(
                          "contract",
                          {},
                          "money",
                          false,
                          "Actual contract (R)",
                        )}
                        {field(
                          "costs",
                          {},
                          "money",
                          false,
                          "Actual delivery costs (R)",
                        )}
                        {reason()}
                      </>,
                    )}
              </section>
            </>
          )}
          {tab === "Daily briefing" && b && (
            <>
              <section className="printbrief">
                <h2>Daily opportunity briefing · {b.day} SAST</h2>
                <p>
                  Estimated pipeline · {zar(b.pipeline)} across {b.valued} ready
                  packages. Internal IDs below refer to businesses,
                  recommendations or jobs.
                </p>
                {Object.entries<number[]>(b.groups).map(([k, v]) => (
                  <div key={k} className="leadrow">
                    <strong>{k}</strong>
                    <b>{v.length}</b>
                    <span>{v.join(", ") || "—"}</span>
                  </div>
                ))}
                <h3>Recorded outcomes · all time</h3>
                {b.feedback.map((x: Row) => (
                  <p key={x.kind}>
                    {x.kind} · {x.total}
                  </p>
                ))}
                {b.contracts.map((x: Row, i: number) => (
                  <p key={i}>
                    Contract R{x.amount} · cost{" "}
                    {x.costs == null ? "unknown" : "R" + x.costs}
                  </p>
                ))}
                <h3>Current recommendations</h3>
                {b.decisions.map((x: Row) => (
                  <p key={x.decision}>
                    {x.decision} · {x.total}
                  </p>
                ))}
              </section>
              <section>
                <button onClick={() => download(true)}>
                  Export briefing CSV
                </button>
                <button onClick={() => window.print()}>Print briefing</button>
                {b.groups["Outstanding reminders"].map((j: number) => (
                  <button key={j} onClick={() => update("leads/ack/" + j, {})}>
                    Acknowledge completed reminder #{j}
                  </button>
                ))}
                {form(
                  "Schedule job",
                  (v) =>
                    update("leads/schedule", {
                      ...v,
                      request: crypto.randomUUID(),
                    }),
                  <>
                    {pick("kind", ["Briefing", "Lead refresh"])}
                    {field(
                      "due",
                      {},
                      "datetime-local",
                      true,
                      "Johannesburg time",
                    )}
                    {check("daily", {})}
                  </>,
                )}
                {history("Archived briefings", b.archive)}
              </section>
            </>
          )}
        </div>
      )}
    </fieldset>
  );
}

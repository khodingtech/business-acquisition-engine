import Studio from "./Studio";
import Sales from "./Sales";
import Leads from "./Leads";
import Intelligence from "./Intelligence";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  LayoutDashboard,
  Building2,
  CalendarClock,
  Users,
  Wallet,
  LogOut,
  Moon,
  ScanSearch,
  Target,
} from "lucide-react";
import "./style.css";
let token = "";
async function api(path: string, data?: any) {
  const r = await fetch(path, {
    headers: { Authorization: token, "Content-Type": "application/json" },
    method: data ? "POST" : "GET",
    body: JSON.stringify(data),
  });
  if (r.status === 401 && token) {
    token = "";
    location.reload();
    throw Error("Sign in again");
  }
  const v = await r.json();
  if (!r.ok)
    throw Error(
      typeof v.detail === "string"
        ? v.detail
        : "Check the fields and try again.",
    );
  return v;
}
function Form({
  children,
  submit,
  label,
}: {
  children?: React.ReactNode;
  submit: (d: any) => Promise<any>;
  label: string;
}) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const d = Object.fromEntries(new FormData(e.currentTarget));
        run(() => submit(d));
      }}
    >
      {children}
      <button className="primary">{label}</button>
    </form>
  );
}
function field(
  name: string,
  title: string,
  type = "text",
  value = "",
  required = true,
) {
  return (
    <label>
      {title}
      {type === "area" ? (
        <textarea name={name} required={required} defaultValue={value} />
      ) : (
        <input
          name={name}
          type={type}
          required={required}
          defaultValue={value}
        />
      )}
    </label>
  );
}
let run: (fn: () => Promise<any>) => void;
function App() {
  const [setup, S] = useState<boolean>(),
    [info, I] = useState<any>(),
    [msg, M] = useState(""),
    [busy, B] = useState(false),
    [page, P] = useState("Overview");
  run = async (fn) => {
    B(true);
    M("");
    try {
      await fn();
      if (token) {
        const me = info?.me ?? (await api("/sales/me"));
        if (me.id !== 1) {
          I({ me, agency: me.login });
          P("Sales CRM");
          return;
        }
        I({
          me,
          ...(await api("/api/overview")),
          breakdown: await api("/api/breakdown"),
        });
      }
    } catch (e) {
      M(String(e));
    } finally {
      B(false);
    }
  };
  useEffect(() => {
    run(async () => S(await api("/setup")));
  }, []);
  const notice = <div role="status">{busy ? "Working…" : msg}</div>;
  return (
    <fieldset disabled={busy}>
      {!info ? (
        <main className="login">
          <Layers size={40} />
          <h1>Khoding</h1>
          <p>Business Acquisition Engine</p>
          {setup !== undefined && (
            <Form
              label={setup ? "Create local account" : "Sign in"}
              submit={async (d) => {
                token = await api("/session", d);
                S(false);
              }}
            >
              {setup
                ? field("agency", "Organisation")
                : field(
                    "login",
                    "Employee login (blank for owner)",
                    "text",
                    "",
                    false,
                  )}
              {field("password", "Password (12+ characters)", "password")}
            </Form>
          )}
          {notice}
        </main>
      ) : (
        <div className="shell">
          <aside>
            <h2>
              <Layers /> Khoding
            </h2>
            {[
              "Overview",
              "Businesses",
              "Automations",
              "Finance",
              "Intelligence",
              "Lead intelligence",
              "Sales CRM",
              "Document Studio",
            ].map((n, i) => {
              if (
                info.me.id !== 1 &&
                n !== "Sales CRM" &&
                (n !== "Document Studio" || info.me.reset)
              )
                return null;
              const Icon = [
                LayoutDashboard,
                Building2,
                CalendarClock,
                Wallet,
                ScanSearch,
                Target,
                Users,
                Layers,
              ][i];
              return (
                <button
                  key={n}
                  className={page === n ? "active" : ""}
                  onClick={() => {
                    P(n);
                    if (n === "Overview") run(async () => {});
                  }}
                >
                  <Icon size={18} />
                  {n}
                </button>
              );
            })}
            <button onClick={() => document.body.classList.toggle("dark")}>
              <Moon size={18} />
              Theme
            </button>
            <button
              onClick={() =>
                run(async () => {
                  await api("/sales/logout", {});
                  token = "";
                  location.reload();
                })
              }
            >
              <LogOut size={18} />
              Sign out
            </button>
          </aside>
          <main>
            <p>{info.agency} / Workspace</p>
            <h1>{page}</h1>
            {notice}
            {page === "Document Studio" && (
              <Studio api={api} token={token} me={info.me} />
            )}
            {page === "Sales CRM" && (
              <Sales api={api} me={info.me} token={token} />
            )}
            {page === "Businesses" && <Directory />}
            {page === "Automations" && <Records />}
            {page === "Intelligence" && (
              <Intelligence api={api} token={token} />
            )}
            {page === "Lead intelligence" && <Leads api={api} token={token} />}
            {page === "Finance" && <Records finance />}
            {page === "Overview" && (
              <>
                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                  {[
                    ["Businesses", info.businesses, Building2],
                    ["Qualified", info.qualified, Users],
                    ["Pending jobs", info.pending, CalendarClock],
                    ["Received", money(info.received), Wallet],
                  ].map(([key, v, Icon]) => (
                    <section key={key}>
                      <Icon />
                      <p>{key}</p>
                      <h2>{v}</h2>
                    </section>
                  ))}
                </div>
                <section>
                  <h2>Pipeline by stage</h2>
                  {info.businesses === 0 ? (
                    <>
                      <p>
                        Start with your first business or import a list to see
                        stage counts here.
                      </p>
                      <button
                        className="primary"
                        onClick={() => P("Businesses")}
                      >
                        Add businesses
                      </button>
                    </>
                  ) : (
                    info.breakdown.map((r: any) => (
                      <div key={r.stage}>
                        <p>
                          {r.stage} · {r.total}
                        </p>
                        <progress
                          aria-label={r.stage}
                          className="w-full accent-teal-700"
                          value={r.total}
                          max={info.businesses}
                        />
                      </div>
                    ))
                  )}
                </section>
              </>
            )}
          </main>
        </div>
      )}
    </fieldset>
  );
}
function money(c: number) {
  return (c / 100).toLocaleString("en-ZA", {
    style: "currency",
    currency: "ZAR",
  });
}
createRoot(document.getElementById("root")!).render(<App />);
function Directory() {
  const [stats, setStats] = useState<any>(),
    [filters, setFilters] = useState<any>({}),
    [ids, setIds] = useState<number[]>([]),
    [origin, setOrigin] = useState("Manual");
  async function refresh() {
    setStats(await api("/api/discovery"));
  }
  const [committed, setCommitted] = useState(false);
  const [items, L] = useState<any[]>([]),
    [b, D] = useState<any>(),
    [q, Q] = useState(""),
    [offset, O] = useState(0),
    [text, T] = useState(""),
    [result, R] = useState<any[]>([]),
    [stages, S] = useState<string[]>([]);
  async function list(query = q, start = offset, criteria = filters) {
    setIds([]);
    setFilters(criteria);
    L(
      await api(
        "/api/business?q=" +
          encodeURIComponent(query) +
          "&offset=" +
          start +
          "&" +
          new URLSearchParams(criteria),
      ),
    );
    O(start);
    Q(query);
  }
  async function open(id: number) {
    D(await api("/api/business/" + id));
    window.scrollTo(0, 0);
  }
  useEffect(
    () =>
      void run(async () => {
        S(await api("/api/stages"));
        await refresh();
        await list();
      }),
    [],
  );
  async function action(path: string, d: any) {
    await api("/api/" + path + "/" + b.id, d);
    await open(b.id);
  }
  if (b)
    return (
      <>
        <button
          onClick={() =>
            run(async () => {
              await list();
              D(null);
            })
          }
        >
          ← All businesses
        </button>
        <h2>{b.name}</h2>
        <p>
          {[b.industry, b.location, b.url, b.source, b.created + " UTC"]
            .filter(Boolean)
            .join(" · ")}
        </p>
        <div className="grid lg:grid-cols-2 gap-4">
          <section>
            <h2>Pipeline</h2>
            <Form
              key={b.history[0].id}
              label="Save changes"
              submit={(d) => action("crm", d)}
            >
              <label>
                Stage
                <select name="stage" defaultValue={b.stage}>
                  {Array.from(new Set([...stages, b.stage])).map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
              {field("contact", "Business contact", "text", b.contact, false)}
              {field("note", "Activity note", "area", "", false)}
            </Form>
          </section>
          <section>
            <h2>Intelligence</h2>
            {b.url ? (
              <button
                onClick={() =>
                  confirm(
                    "Confirm permission to audit " +
                      b.url +
                      " including same-host HTTPS, robots, sitemap and a bounded internal sample?",
                  ) && run(() => action("audit", { permitted: true }))
                }
              >
                Audit website
              </button>
            ) : (
              <p>No website supplied</p>
            )}
            <p>
              Rate known factors from 0 to 100. Leave unknowns blank. Scores use
              available weights only.
            </p>
            <Form
              label="Calculate score"
              submit={(d) =>
                action(
                  "score",
                  Object.fromEntries(
                    Object.entries(d).filter(([, v]) => v !== ""),
                  ),
                )
              }
            >
              {["fit", "potential", "region"].map((k, i) => (
                <label key={k}>
                  {
                    [
                      "Service fit",
                      "Commercial potential",
                      "Regional relevance",
                    ][i]
                  }
                  <input type="number" name={k} min="0" max="100" />
                </label>
              ))}
              {field("reason", "Evidence or reasoning")}
            </Form>
          </section>
        </div>
        <section>
          <details>
            <summary>Correct business details</summary>
            <p>
              Update related location fields together. Names on existing
              documents are protected.
            </p>
            <Form
              key={b.history[0].id}
              label="Save correction"
              submit={(d) => action("correct", { fields: d })}
            >
              <div className="grid gap-x-4 md:grid-cols-2">
                {Object.keys(labels).map((k) =>
                  businessField(k, b[k], "Correct "),
                )}
              </div>
            </Form>
          </details>
          <details>
            <summary>Sources and retention</summary>
            <p>Review date · {b.retain_until || "Unset"}</p>
            {b.sources.map((s: any, i: number) => (
              <p key={i}>
                {s.observed} UTC · {s.source}
              </p>
            ))}
          </details>
        </section>
        <Tools b={b} action={action} />
        <h2>Activity</h2>
        {b.history.map((h: any) => (
          <section key={h.id}>
            <p>
              {h.created} UTC · {h.kind}
            </p>
            <Evidence entry={h} />
          </section>
        ))}
      </>
    );
  async function preview(
    value: string,
    save = false,
    merge = false,
    source = origin,
  ) {
    R([]);
    T(value);
    setOrigin(source);
    setCommitted(save);
    R(await api("/api/import", { text: value, save, merge, origin: source }));
    if (save) {
      await list(q, 0);
      await refresh();
    }
  }
  return (
    <>
      <DiscoveryPanel
        stats={stats}
        refresh={async () => {
          await refresh();
          await list();
        }}
      />
      <div className="grid lg:grid-cols-2 gap-4">
        <section>
          <h2>Register a business</h2>
          <Form
            label="Preview business"
            submit={(d) => preview(JSON.stringify([d]), false, false, "Manual")}
          >
            {["name", "location", "industry", "contact", "url", "source"].map(
              (k) => businessField(k, k === "source" ? "Manual entry" : ""),
            )}
            <details>
              <summary>Geographic classification</summary>
              {["town", "municipality", "province"].map((k) =>
                businessField(k),
              )}
            </details>
          </Form>
        </section>
        <section>
          <h2>Import records</h2>
          <p>
            Choose a UTF-8 CSV or JSON array. Use name, location, industry,
            contact, url, source, town, municipality, province. Only name is
            required. Use public URLs without credentials, query strings or
            fragments.
          </p>
          <label>
            Preview file
            <input
              type="file"
              accept=".csv,.json"
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                R([]);
                if (f)
                  run(async () => {
                    if (f.size > 800000) throw Error("Maximum 800 KB");
                    await preview(
                      new TextDecoder("utf-8", { fatal: true }).decode(
                        await f.arrayBuffer(),
                      ),
                      false,
                      false,
                      f.name.toLowerCase().endsWith(".json") ? "JSON" : "CSV",
                    );
                  });
              }}
            />
          </label>
          {result.some((r) => r.result === "Ready") && (
            <button
              className="primary"
              onClick={() => run(() => preview(text, true))}
            >
              Save ready records
            </button>
          )}
          {!committed &&
            result.some((r) => r.match && r.result === "Duplicate") &&
            !result.some(
              (r) => r.result === "Saved" || r.result === "Merged",
            ) && (
              <button
                onClick={() =>
                  confirm(
                    "Save new rows and merge matching records? Existing values stay. Only missing fields and sources are added.",
                  ) && run(() => preview(text, true, true))
                }
              >
                Save and merge duplicates
              </button>
            )}
          <div className="max-h-64 overflow-auto">
            {result.map((r, i) => (
              <p key={i}>
                {i + 1}. {r.name} · {r.location} — {r.result} {r.error}{" "}
                {r.match && " #" + r.match}{" "}
                {r.additions &&
                  Object.entries(r.additions).map(
                    ([k, v]) => " " + k + " = " + v,
                  )}
              </p>
            ))}
          </div>
        </section>
      </div>
      <h2>Sales pipeline</h2>
      <Form
        label="Search"
        submit={({ q, ...criteria }) => list(q, 0, criteria)}
      >
        {field("q", "Name, area, industry or stage", "search", q, false)}
        <details>
          <summary>Filter by area, category or retention</summary>
          <div className="grid gap-x-3 md:grid-cols-2">
            {["industry", "province", "municipality", "town"].map((k) =>
              businessField(k, filters[k] || "", "Filter "),
            )}
          </div>
          <label>
            <input
              type="checkbox"
              name="expired"
              value="true"
              defaultChecked={!!filters.expired}
            />{" "}
            Due for retention review
          </label>
        </details>
      </Form>
      {!!items.length && (
        <button
          onClick={() =>
            setIds(ids.length === items.length ? [] : items.map((r) => r.id))
          }
        >
          {ids.length === items.length ? "Clear selection" : "Select page"}
        </button>
      )}
      {!!ids.length && <Bulk ids={ids} refresh={() => list(q, 0)} />}
      {!items.length && <p>No matching records. Register or import above.</p>}
      {items.map((r) => (
        <div key={r.id} className="flex gap-3 items-center">
          <input
            type="checkbox"
            aria-label={"Select " + r.name}
            checked={ids.includes(r.id)}
            onChange={(e) =>
              setIds(
                e.target.checked
                  ? [...ids, r.id]
                  : ids.filter((id) => id !== r.id),
              )
            }
          />
          <button
            className="w-full justify-between border-b"
            onClick={() => run(() => open(r.id))}
          >
            <span>
              {r.name} · {r.location}
            </span>
            <span>
              {r.score == null ? "Unscored" : r.score + "/100"} · {r.stage}
            </span>
          </button>
        </div>
      ))}
      {offset > 0 && (
        <button onClick={() => run(() => list(q, offset - 50))}>
          Previous
        </button>
      )}
      {items.length === 50 && (
        <button onClick={() => run(() => list(q, offset + 50))}>Next</button>
      )}
    </>
  );
}
function Tools({ b, action }: any) {
  const [kind, K] = useState("Proposal");
  const h = b.history.find((x: any) => x.kind === "Score");
  const services = h ? JSON.parse(h.detail).services : {};
  const evidence = Object.entries(services)
    .map(([k, v]) => k + " — " + v)
    .join("\n");
  const [key, setKey] = useState(crypto.randomUUID());
  const draft =
    kind === "Outreach"
      ? "Internal preparation only. Review source, lawful basis, consent and preferred channel in Document Studio."
      : kind === "Invoice"
        ? "Services supplied\n\nPayment terms"
        : "Executive summary\nProposed work for " +
          b.name +
          "\n\nOpportunities for review\n" +
          evidence +
          "\n\nScope and deliverables\n\nTimeline\n\nTerms, expiry and exclusions";
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section>
        <h2>Documents</h2>
        <label>
          Type
          <select value={kind} onChange={(e) => K(e.target.value)}>
            {["Proposal", "Quotation", "Outreach", "Invoice"]
              .filter((v) => v !== "Outreach" || !b.outreach_restricted)
              .map((v) => (
                <option key={v}>{v}</option>
              ))}
          </select>
        </label>
        <p>
          Edit and verify all details before saving. Outreach stays local. Check
          consent before any contact.
        </p>
        <Form
          key={kind}
          label={"Save " + kind}
          submit={async (d) => {
            if (
              kind === "Invoice" &&
              !confirm("Approve and record this invoice?")
            )
              return;
            await action("document", {
              ...d,
              kind,
              approved: kind === "Invoice",
            });
          }}
        >
          {field("body", "Content", "area", draft)}
          {kind !== "Outreach" && field("amount", "Total (ZAR)")}
        </Form>
        {b.history
          .filter((x: any) =>
            ["Proposal", "Invoice", "Outreach", "Quotation"].includes(x.kind),
          )
          .map((x: any) => (
            <button
              key={x.id}
              onClick={() =>
                run(async () => {
                  if (x.kind === "Outreach") {
                    const note = await api(
                      "/api/preparation/" + x.detail.slice(1),
                    );
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(
                      new Blob(["INTERNAL PREPARATION ONLY\n", note], {
                        type: "text/plain",
                      }),
                    );
                    a.download = "preparation.txt";
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
                    return;
                  }
                  const r = await fetch("/api/pdf/" + x.detail.slice(1), {
                    headers: { Authorization: token },
                  });
                  if (!r.ok) throw Error("Download failed");
                  const a = document.createElement("a");
                  a.href = URL.createObjectURL(await r.blob());
                  a.download = x.kind + x.detail + ".pdf";
                  a.click();
                  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
                })
              }
            >
              Download {x.kind} {x.detail}{" "}
              {x.kind === "Outreach" ? "internal notes" : "PDF"}
            </button>
          ))}
      </section>
      <section>
        <h2>Schedule automation</h2>
        <p>
          Runs locally while open. Overdue jobs resume at startup. Check
          Automations for results.
        </p>
        <Form
          key={key}
          label="Schedule"
          submit={async (d) => {
            await action("jobs", { ...d, request: key });
            setKey(crypto.randomUUID());
            alert("Saved. See Automations for status.");
          }}
        >
          <label>
            Task
            <select name="kind">
              <option>Reminder</option>
              <option>Score</option>
            </select>
          </label>
          {field("note", "Task note")}
          {field("due", "Run at (Johannesburg)", "datetime-local")}
        </Form>
      </section>
    </div>
  );
}
function Records({ finance = false }) {
  const [rows, L] = useState<any[]>([]);
  async function refresh() {
    L(await api(finance ? "/api/ledger" : "/api/jobs"));
  }
  useEffect(() => {
    run(refresh);
  }, []);
  return (
    <>
      <button onClick={() => run(refresh)}>Refresh</button>
      {finance ? (
        <h2>
          Outstanding {money(rows.reduce((a, b) => a + b.cents - b.paid, 0))}
        </h2>
      ) : (
        <p>Latest 100 jobs · Johannesburg time</p>
      )}
      {!rows.length && (
        <p>
          Open a business to {finance ? "create an invoice" : "schedule a task"}
          .
        </p>
      )}
      {rows.map((r) => (
        <section key={r.id}>
          <h2>
            {r.name} #{r.id}
          </h2>
          {finance ? (
            <>
              <p>
                Invoiced {money(r.cents)} · Paid {money(r.paid)} · Due{" "}
                {money(r.cents - r.paid)}
              </p>
              {r.paid < r.cents && (
                <Form
                  key={r.paid}
                  label="Record payment"
                  submit={async (d) => {
                    if (confirm("Record received payment?")) {
                      await api("/api/payment/" + r.id, d);
                      await refresh();
                    }
                  }}
                >
                  {field("amount", "Amount (ZAR)")}
                  {field("reference", "Unique reference")}
                </Form>
              )}
            </>
          ) : (
            <>
              <p>
                {r.kind} · {r.state} ·{" "}
                {new Date(r.due * 1000).toLocaleString("en-ZA", {
                  timeZone: "Africa/Johannesburg",
                })}{" "}
                · Attempts {r.attempts}
              </p>
              {r.note}
              {(r.state === "PENDING" ||
                (r.kind === "Audit" && r.state === "RUNNING")) && (
                <button
                  onClick={() =>
                    confirm("Cancel this job?") &&
                    run(async () => {
                      await api("/api/cancel/" + r.id, {});
                      await refresh();
                    })
                  }
                >
                  Cancel
                </button>
              )}
            </>
          )}
        </section>
      ))}
    </>
  );
}

function Evidence({ entry }: any) {
  if (!["Score", "Website", "Assessment"].includes(entry.kind))
    return <pre>{entry.detail}</pre>;
  const data = JSON.parse(entry.detail);
  if (entry.kind === "Score")
    return (
      <>
        <h2>
          {data.score === null ? "Insufficient evidence" : data.score + "/100"}{" "}
          · {data.coverage}% weight covered
        </h2>
        <p>
          Only known ratings count. This is a priority score, not a conversion
          probability.
        </p>
        {Object.entries(data.weights_and_values).map(([label, pair]: any) => (
          <div key={label} className="flex justify-between border-b py-2">
            <span>
              {label} ({pair[0]}%)
            </span>
            <strong>{pair[1] ?? "Unknown"}</strong>
          </div>
        ))}
        {Object.entries(data.services).map(([service, why]: any) => (
          <p key={service}>
            <strong>{service}</strong> · {why}
          </p>
        ))}
        {data.assessment.reason && (
          <p>Operator assessment · {data.assessment.reason}</p>
        )}
      </>
    );
  const labels: Record<string, string> = {
    source: "Source",
    status: "HTTP status",
    https: "HTTPS used",
    redirect: "Redirect observed",
    confidence: "Evidence",
    load_ms: "Load time (ms)",
    title: "Title found",
    viewport: "Viewport found",
    description: "Description found",
    missing_alt: "Images without alt attribute",
    contact_link: "Phone or email link found",
    fit: "Service fit",
    potential: "Commercial potential",
    region: "Region",
    reason: "Reason",
    error: "Error",
  };
  return (
    <dl>
      {Object.entries(data).map(([k, v]: any) => (
        <div key={k} className="flex flex-wrap gap-2 justify-between py-1">
          <dt>{labels[k] || k}</dt>
          <dd>
            {typeof v === "boolean" ? (v ? "Yes" : "No") : (v ?? "Unknown")}
          </dd>
        </div>
      ))}
    </dl>
  );
}
const labels: Record<string, string> = {
  name: "Business name",
  location: "Town / province",
  industry: "Industry",
  contact: "Business contact",
  url: "Website URL",
  source: "Source",
  town: "Town",
  municipality: "Municipality",
  province: "Province",
};
function businessField(k: string, value = "", prefix = "") {
  return (
    <label key={k}>
      {prefix + labels[k]}
      <input
        name={k}
        list={"options-" + k}
        type={k === "url" ? "url" : "text"}
        required={k === "name"}
        defaultValue={value}
        maxLength={300}
      />
    </label>
  );
}
function DiscoveryPanel({ stats, refresh }: any) {
  const [nonce, setNonce] = useState(crypto.randomUUID());
  if (!stats) return null;
  return (
    <>
      {Object.entries({
        town: stats.towns,
        industry: stats.categories,
        province: stats.provinces,
      }).map(([k, values]) => (
        <datalist id={"options-" + k} key={k}>
          {values.map((v: string) => (
            <option key={v} value={v} />
          ))}
        </datalist>
      ))}
      <section>
        <div className="flex flex-wrap items-center justify-between">
          <h2>Discovery</h2>
          <button onClick={() => run(refresh)}>Refresh discovery</button>
        </div>
        <p>Import totals since tracking began</p>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
          {Object.entries(stats.totals).map(([name, v]) => (
            <div className="stat" key={name}>
              <strong>{String(v)}</strong>
              {name}
            </div>
          ))}
        </div>
        <details>
          <summary>Import history</summary>
          {!stats.history.length && <p>No saved imports yet.</p>}
          {stats.history.map((h: any) => (
            <p key={h.id}>
              {h.created} UTC · {h.origin} · {h.saved} saved · {h.duplicates}{" "}
              duplicates · {h.invalid} invalid · {h.merged} merged
            </p>
          ))}
        </details>
        <details>
          <summary>Permitted public feeds</summary>
          <p>
            Register a public HTTPS CSV or JSON endpoint only if the publisher
            permits automated access and business use. No personal data. One
            request per scheduled run. Review failed runs under Automations
            before rescheduling.
          </p>
          <Form
            label="Register source"
            submit={async (d) => {
              await api("/api/feeds", d);
              await refresh();
            }}
          >
            {field("url", "HTTPS feed URL", "url")}
            {field("permission", "Permission or licence reference")}
          </Form>
          {!!stats.feeds.length && (
            <Form
              key={nonce}
              label="Schedule discovery"
              submit={async (d) => {
                await api("/api/discover", { ...d, request: nonce });
                setNonce(crypto.randomUUID());
                alert("Scheduled. See Automations for progress.");
              }}
            >
              <label>
                Registered source
                <select name="feed">
                  {stats.feeds.map((f: any) => (
                    <option key={f.id} value={f.id}>
                      {f.url} · {f.permission}
                    </option>
                  ))}
                </select>
              </label>
              {field("due", "Run time (Johannesburg)", "datetime-local")}
            </Form>
          )}
        </details>
      </section>
    </>
  );
}
function Bulk({ ids, refresh }: any) {
  async function change(data: any) {
    await api("/api/bulk", { ids, ...data });
    await refresh();
  }
  async function download() {
    const r = await fetch("/api/export", {
      method: "POST",
      headers: { Authorization: token, "Content-Type": "application/json" },
      body: JSON.stringify({ ids }),
    });
    if (!r.ok) throw Error("Export failed. Refresh your selection.");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob());
    a.download = "businesses.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  return (
    <section>
      <h2>{ids.length} selected</h2>
      <button className="primary" onClick={() => run(download)}>
        Export CSV
      </button>
      <details>
        <summary>Category and retention</summary>
        <Form
          label="Apply category"
          submit={(d) => change({ ...d, action: "classify" })}
        >
          {businessField("industry", "", "New ")}
        </Form>
        <Form
          label="Set review date"
          submit={(d) => change({ ...d, action: "retain" })}
        >
          {field("until", "Review on", "date")}
        </Form>
        <p>
          Review dates never trigger automatic deletion. Erasure permanently
          removes selected businesses, their activities and jobs.
          Document-linked records are protected. Copies in backups and exports
          remain.
        </p>
        <button
          onClick={() =>
            confirm(
              "Permanently erase " +
                ids.length +
                " selected businesses and their history?",
            ) && run(() => change({ action: "erase", confirm: true }))
          }
        >
          Erase selected records
        </button>
      </details>
    </section>
  );
}

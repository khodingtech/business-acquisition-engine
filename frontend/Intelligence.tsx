import React, { useState, useEffect } from "react";
type Props = { api: (path: string, data?: any) => Promise<any>; token: string };
const value = (v: any) =>
  v == null
    ? "Unknown"
    : Array.isArray(v)
      ? v.join(" · ")
      : v === true
        ? "Yes"
        : v === false
          ? "No"
          : String(v);
const active = (s: string) => ["RUNNING", "PENDING"].includes(s);
const money = (c: number) =>
  new Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" }).format(
    c / 100,
  );
const root = "/api/intelligence";
export default function Intelligence({ api, token }: Props) {
  const [data, set] = useState<any>(),
    [audit, A] = useState<any>(),
    [q, Q] = useState(""),
    [ids, I] = useState<number[]>([]),
    [filter, F] = useState(""),
    [status, S] = useState(""),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [notice, N] = useState("");
  async function refresh(id = audit?.id, term = q) {
    const next = await api(root + "?q=" + encodeURIComponent(term));
    set(next);
    if (id) A(await api(root + "/audit/" + id));
  }
  async function run(fn: () => Promise<any>) {
    B(true);
    E("");
    N("");
    try {
      await fn();
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  useEffect(() => {
    run(() => refresh());
  }, []);
  useEffect(() => {
    if (
      busy ||
      !data ||
      (!active(audit?.state) && !data.audits.some((a: any) => active(a.state)))
    )
      return;
    let valid = true;
    const t = setTimeout(async () => {
      try {
        const d = await api(root + "?q=" + encodeURIComponent(q));
        const a = audit && (await api(root + "/audit/" + audit.id));
        if (valid) {
          set(d);
          if (a) A(a);
        }
      } catch (e) {
        if (valid) E(String(e));
      }
    }, 2500);
    return () => {
      valid = false;
      clearTimeout(t);
    };
  }, [busy, data, audit, q]);
  async function show(id: number) {
    A(await api(root + "/audit/" + id));
    F("");
    S("");
    window.scrollTo(0, 0);
  }
  async function stop(id: number) {
    if (confirm("Cancel this audit and discard unfinished results?")) {
      await api(root + "/cancel/" + id, {});
      await refresh();
    }
  }
  async function download(fmt: string) {
    const res = await fetch(root + "/export/" + audit.id + "/" + fmt, {
      headers: { Authorization: token },
    });
    if (!res.ok) throw Error("Report unavailable. Refresh the audit.");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await res.blob());
    link.download = "audit-" + audit.id + "." + fmt;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  function form(fn: (d: any) => Promise<any>) {
    return (e: React.FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      const d = Object.fromEntries(new FormData(e.currentTarget));
      run(() => fn(d));
    };
  }
  const findings = audit?.findings || [];
  const offered = findings.filter((f: any) => f.opportunity);
  const filtered = findings.filter(
    (f: any) =>
      (!status || f.state === status) &&
      [f.code, f.title, f.category, f.method, f.excerpt]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()),
  );
  const state = (a: any) => (
    <>
      <strong>
        {a.state} · {a.progress}%
      </strong>
      {active(a.state) && (
        <progress
          className="w-full"
          aria-label="Audit progress"
          value={a.progress}
          max={100}
        />
      )}
    </>
  );
  return (
    <fieldset disabled={busy} className="intel min-w-0">
      <div role="status">{busy ? "Loading…" : error || notice}</div>
      {data && !audit && (
        <>
          <section>
            <h2>Website audits</h2>
            <p>
              Up to 100 recent audits. Open a result for evidence, opportunities
              and comparisons.
            </p>
            <form
              onSubmit={form(async (d) => {
                Q(d.q);
                I([]);
                await refresh(null, d.q);
              })}
            >
              <label>
                Business name or location
                <input name="q" defaultValue={q} />
              </label>
              <button>Search businesses</button>
            </form>
            <details>
              <summary>New audit or batch</summary>
              <p>
                Select up to ten public sites. Each audit requests robots rules,
                one start page, same-host HTTPS, a sitemap and a small sample of
                internal links and images. Only audit sites whose terms and
                owner permit this.
              </p>
              <form
                onSubmit={form(async (d) => {
                  const result = await api(root + "/queue", {
                    ids,
                    permitted: true,
                    request: crypto.randomUUID(),
                    browser: !!d.browser,
                    due: d.due || null,
                  });
                  I([]);
                  await refresh(result[0]);
                  N("Queued " + result.length + " audit(s).");
                })}
              >
                <div className="max-h-60 overflow-auto">
                  {data.businesses
                    .filter((b: any) => b.url)
                    .map((b: any) => (
                      <label key={b.id}>
                        <input
                          type="checkbox"
                          checked={ids.includes(b.id)}
                          onChange={(e) =>
                            I(
                              e.target.checked
                                ? [...ids, b.id]
                                : ids.filter((id) => id !== b.id),
                            )
                          }
                        />{" "}
                        #{b.id} · {b.name} · {b.url}
                      </label>
                    ))}
                  {!data.businesses.some((b: any) => b.url) && (
                    <p>Register a business website or refine your search.</p>
                  )}
                </div>
                <label>
                  Start time in Johannesburg · blank for next available slot
                  <input type="datetime-local" name="due" />
                </label>
                <label>
                  <input name="browser" type="checkbox" /> Measure offline
                  mobile layout at 390 px with Chromium
                </label>
                <label>
                  <input type="checkbox" required /> I have permission for these
                  checks on every selected site.
                </label>
                <button
                  className="primary"
                  disabled={!ids.length || ids.length > 10}
                >
                  Queue audits ({ids.length})
                </button>
              </form>
            </details>
            <details>
              <summary>Limits, scoring and indicative prices</summary>
              <form
                onSubmit={form(async (d) => {
                  const weights = Object.fromEntries(
                    Object.keys(data.config.weights).map((k) => [
                      k,
                      Number(d["weight" + k]),
                    ]),
                  );
                  const prices = Object.fromEntries(
                    Object.keys(data.rules)
                      .filter((k) => d["price" + k] !== "")
                      .map((k) => [
                        k,
                        Math.round(Number(d["price" + k]) * 100),
                      ]),
                  );
                  await api(root + "/settings", {
                    weights,
                    prices,
                    samples: +d.samples,
                    delay: +d.delay,
                    retries: +d.retries,
                  });
                  await refresh();
                  N("Saved for future audits.");
                })}
              >
                <div className="grid md:grid-cols-3 gap-3">
                  {[
                    ["delay", "Seconds between requests", 1, 10],
                    ["samples", "Max links and images each", 0, 3],
                    ["retries", "Queued timeout retries", 0, 2],
                  ].map(([key, title, min, max]) => (
                    <label key={key}>
                      {title}
                      <input
                        required
                        type="number"
                        name={String(key)}
                        min={min}
                        max={max}
                        defaultValue={data.config[key]}
                      />
                    </label>
                  ))}
                </div>
                <p>Indicator weights · 1 to 10</p>
                <div className="grid grid-cols-3 lg:grid-cols-5 gap-3">
                  {Object.keys(data.config.weights).map((k) => (
                    <label key={k}>
                      {k}
                      <input
                        name={"weight" + k}
                        type="number"
                        min="1"
                        max="10"
                        required
                        defaultValue={data.config.weights[k]}
                      />
                    </label>
                  ))}
                </div>
                <p>Indicative ZAR per finding. Leave blank for unpriced.</p>
                <div className="grid md:grid-cols-2 gap-3">
                  {Object.keys(data.rules).map((k) => (
                    <label key={k}>
                      {data.rules[k]} · {k}
                      <input
                        name={"price" + k}
                        type="number"
                        min="0"
                        max="1000000"
                        step=".01"
                        defaultValue={
                          data.config.prices[k] == null
                            ? ""
                            : data.config.prices[k] / 100
                        }
                      />
                    </label>
                  ))}
                </div>
                <button className="primary">Save audit settings</button>
              </form>
            </details>
          </section>
          <button onClick={() => run(() => refresh())}>Refresh audits</button>
          {!data.audits.length && (
            <p>No matching audits yet. Open New audit or batch to begin.</p>
          )}
          {data.audits.map((a: any) => (
            <section key={a.id}>
              <button onClick={() => run(() => show(a.id))}>
                #{a.id} · {a.name}
              </button>
              <p>
                {a.created} UTC · {a.url}
              </p>
              {state(a)}
              {active(a.state) && (
                <button onClick={() => run(() => stop(a.id))}>
                  Cancel audit
                </button>
              )}
            </section>
          ))}
        </>
      )}
      {audit && (
        <>
          <button
            onClick={() =>
              run(async () => {
                await refresh(null);
                A(null);
              })
            }
          >
            ← All audits
          </button>
          <section>
            <h2>
              {audit.name} · #{audit.id}
            </h2>
            <p>
              {audit.url} · {audit.created} UTC
            </p>
            {state(audit)}
            {audit.state === "FAILED" && (
              <p>
                The request failed or was blocked. Check the URL, published
                rules and permission before retrying.
              </p>
            )}
            {audit.state === "PARTIAL" && (
              <p>
                Some checks failed. Review the evidence before proposing work.
              </p>
            )}
            {audit.state === "CANCELLED" && (
              <p>The unfinished results were discarded.</p>
            )}
            {active(audit.state) && (
              <button onClick={() => run(() => stop(audit.id))}>
                Cancel audit
              </button>
            )}
            <p>
              Basic samples only. Scores describe observed markup and responses.
              They do not certify compliance or predict sales.
            </p>
            <details>
              <summary>Execution log and audit history</summary>
              {audit.events.map((e: any, i: number) => (
                <p key={i}>
                  {e.created} UTC · {e.message}
                </p>
              ))}
              {audit.history.map((a: any) => (
                <button key={a.id} onClick={() => run(() => show(a.id))}>
                  #{a.id} · {a.created} · {a.state}
                </button>
              ))}
            </details>
            {!!findings.length && (
              <div className="flex gap-2">
                {["pdf", "csv"].map((fmt) => (
                  <button key={fmt} onClick={() => run(() => download(fmt))}>
                    Download {fmt.toUpperCase()}
                  </button>
                ))}
              </div>
            )}
          </section>
          {!!findings.length && (
            <>
              <div className="grid gap-3 md:grid-cols-2">
                {Object.entries(audit.scores).map(([name, m]: any) => (
                  <section key={name}>
                    <strong>{name}</strong>
                    <h2>{m.score == null ? "Unknown" : m.score + " / 100"}</h2>
                    <p>
                      Coverage {m.coverage ?? "—"}% · Confidence{" "}
                      {m.confidence ?? "—"}%
                    </p>
                    <details>
                      <summary>Weighted checks</summary>
                      {Object.entries(m.factors).map(([key, pair]: any) => (
                        <p key={key}>
                          {key} · {value(pair[0])} · weight {pair[1]}
                        </p>
                      ))}
                    </details>
                  </section>
                ))}
              </div>
              <h2>Service opportunities</h2>
              {!offered.length && (
                <p>No verified findings triggered a service rule.</p>
              )}
              {offered.map((f: any) => {
                const o = f.opportunity;
                return (
                  <section key={f.id}>
                    <h2>{o.service}</h2>
                    <p>
                      Finding #{f.id} · {f.title} · {o.priority} priority ·{" "}
                      {o.confidence}% confidence
                    </p>
                    {o.relevance}
                    <p>
                      {o.deliverables} · Estimated {o.effort} ·{" "}
                      {o.cents == null
                        ? "Unpriced"
                        : "Indicative " + money(o.cents)}
                    </p>
                    <button
                      onClick={() =>
                        run(async () => {
                          await api(root + "/approve/" + o.id, {
                            approved: !o.approved,
                          });
                          await refresh();
                        })
                      }
                    >
                      {o.approved
                        ? "Approved · return to review"
                        : "Approve recommendation"}
                    </button>
                  </section>
                );
              })}
              <section>
                <h2>Compare businesses</h2>
                <p>
                  Latest audit per peer. Compare prices only for equivalent
                  items, currencies and terms. Missing evidence stays unknown.
                </p>
                <form
                  onSubmit={form(async (d) => {
                    await api(root + "/peer/" + audit.bid, d);
                    await refresh();
                  })}
                >
                  <label>
                    Comparable business ID
                    <input
                      type="number"
                      min="1"
                      name="other"
                      list="peers"
                      required
                    />
                  </label>
                  <datalist id="peers">
                    {data.businesses
                      .filter((b: any) => b.id !== audit.bid)
                      .map((b: any) => (
                        <option key={b.id} value={b.id}>
                          {b.name}
                        </option>
                      ))}
                  </datalist>
                  <button>Associate business</button>
                </form>
                {audit.peers.map((p: any) => (
                  <details key={p.id}>
                    <summary>{p.name}</summary>
                    <p>
                      {p.latest
                        ? p.url + " · " + p.created + " UTC"
                        : "No current audit"}
                    </p>
                    {p.latest && (
                      <div className="overflow-auto">
                        <table>
                          <thead>
                            <tr>
                              <th>Indicator</th>
                              <th>{audit.name}</th>
                              <th>{p.name}</th>
                            </tr>
                          </thead>
                          <tbody>
                            {[
                              "status",
                              "available",
                              "links",
                              "images",
                              "overflow",
                              "viewport",
                              "title",
                              "description",
                              "headings",
                              "telephone",
                              "email",
                              "whatsapp",
                              "social",
                              "catalogue",
                              "enquiry",
                              "booking",
                              "services",
                              "prices",
                            ].map((k) => (
                              <tr key={k}>
                                <th>{k}</th>
                                {[findings, p.findings].map((fs, i) => {
                                  const f = fs.find((x: any) => x.code === k);
                                  return (
                                    <td key={i}>
                                      {f
                                        ? value(f.value) + " · " + f.state
                                        : "Unknown"}
                                      {f && (
                                        <small>
                                          {f.source} · {f.observed}
                                        </small>
                                      )}
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    <button
                      onClick={() =>
                        run(async () => {
                          await api(root + "/peer/" + audit.bid, {
                            other: p.id,
                            remove: true,
                          });
                          await refresh();
                        })
                      }
                    >
                      Remove association
                    </button>
                  </details>
                ))}
              </section>
              <section>
                <h2>Evidence · {filtered.length}</h2>
                <label>
                  Filter findings
                  <input value={filter} onChange={(e) => F(e.target.value)} />
                </label>
                <label>
                  Verification state
                  <select value={status} onChange={(e) => S(e.target.value)}>
                    <option value="">All states</option>
                    {[
                      "Verified",
                      "Estimated",
                      "Unknown",
                      "Not applicable",
                      "Check failed",
                    ].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
                {filtered.map((f: any) => (
                  <details key={f.id}>
                    <summary>
                      #{f.id} · {f.title} · {f.state} · {value(f.value)}
                    </summary>
                    <p>
                      {f.category} · {f.method} · {f.severity} · confidence{" "}
                      {f.confidence}%
                    </p>
                    {f.description}
                    <p>{f.excerpt}</p>
                    {f.expected != null && <p>Expected {value(f.expected)}</p>}
                    <p>
                      {f.source} · {f.observed}
                    </p>
                    {f.action}
                  </details>
                ))}
              </section>
            </>
          )}
        </>
      )}
    </fieldset>
  );
}

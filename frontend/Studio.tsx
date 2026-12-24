import { useState, useEffect } from "react";
type R = Record<string, any>;
const rand = (n: number) =>
  (n / 100).toLocaleString("en-ZA", { style: "currency", currency: "ZAR" });
function field(
  name: string,
  title: string,
  d: R = {},
  type = "text",
  required = false,
) {
  return (
    <label key={name}>
      {title}
      {type === "area" ? (
        <textarea
          aria-label={title}
          required={required}
          name={name}
          defaultValue={d[name] || ""}
        />
      ) : (
        <input
          name={name}
          type={type}
          required={required}
          defaultValue={d[name] ?? ""}
          step={type === "number" ? ".01" : undefined}
        />
      )}
    </label>
  );
}
function choice(name: string, title: string, list: any[], d: R = {}) {
  return (
    <label>
      {title}
      <select name={name} aria-label={title} defaultValue={d[name] ?? ""}>
        {list.map((x) => (
          <option key={x.id ?? x} value={x.id ?? x}>
            {x.label ?? x.login ?? x}
          </option>
        ))}
      </select>
    </label>
  );
}
function form(
  label: string,
  submit: (v: R, f: FormData) => void,
  fields: React.ReactNode,
) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget),
          v: R = Object.fromEntries(f);
        for (const k of [
          "expiry",
          "due",
          "package",
          "contact",
          "capacity",
          "retain",
        ])
          if (v[k] === "") v[k] = null;
        submit(v, f);
      }}
    >
      {fields}
      <button className="primary">{label}</button>
    </form>
  );
}
function Lines({ items = [] }: { items?: R[] }) {
  const [lines, set] = useState<R[]>(items);
  return (
    <div>
      <h3>Term pricing · ZAR</h3>
      <p>
        Discount is an absolute amount per line. Monthly discounts repeat.
        Optional lines are excluded. Leave lines empty to import a selected
        package.
      </p>
      {lines.map((x, i) => (
        <div className="leadgrid" key={x.key ?? i}>
          {field("line", "Item", { line: x.label }, "text", true)}
          {choice(
            "category",
            "Charge",
            ["Setup", "Monthly", "Third party", "Advertising"],
            { category: x.kind },
          )}
          {field("qty", "Quantity", { qty: x.quantity ?? 1 }, "number", true)}
          {field("unit", "Unit price", x, "number", true)}
          {field("discount", "Discount", { discount: 0, ...x }, "number", true)}
          <label>
            <input
              type="checkbox"
              name={"optional" + i}
              defaultChecked={x.optional}
            />
            Optional
          </label>
          <button
            type="button"
            onClick={(e) => {
              const f = new FormData(e.currentTarget.form!);
              set(
                readLines(f)
                  .filter((_, j) => i !== j)
                  .map((a) => ({ ...a, key: crypto.randomUUID() })),
              );
            }}
          >
            Remove line
          </button>
        </div>
      ))}
      <button
        type="button"
        onClick={() => set([...lines, { key: crypto.randomUUID() }])}
      >
        Add line
      </button>
    </div>
  );
}
function readLines(f: FormData) {
  return f.getAll("line").map((label, i) => ({
    label,
    quantity: Number(f.getAll("qty")[i]),
    unit: f.getAll("unit")[i],
    kind: f.getAll("category")[i],
    discount: f.getAll("discount")[i],
    optional: f.has("optional" + i),
  }));
}
function Mark({ value }: { value: string }) {
  const bytes = Uint8Array.from(atob(value), (x) => x.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const w = view.getInt32(18, true),
    h = view.getInt32(22, true);
  if (w < 1 || w > 96 || h < 1 || h > 64) return null;
  return (
    <svg width={w} height={h} aria-label="Company logo" role="img">
      {Array.from({ length: w * h }, (_, n) => {
        const x = n % w,
          y = Math.floor(n / w),
          i = 54 + (h - 1 - y) * Math.ceil((w * 3) / 4) * 4 + x * 3;
        return (
          <rect
            key={n}
            x={x}
            y={y}
            width="1"
            height="1"
            fill={
              "rgb(" + [bytes[i + 2], bytes[i + 1], bytes[i]].join(",") + ")"
            }
          />
        );
      })}
    </svg>
  );
}
function sheet(r: R) {
  const b = r.brand,
    t = r.totals;
  return (
    <article className="paper">
      <svg width="100%" height="6" aria-hidden="true">
        <rect width="100%" height="6" fill={b.colour} />
      </svg>
      {b.logo && <Mark value={b.logo} />}
      <h2>{b.name}</h2>
      <p>
        {[
          b.trading,
          b.registration,
          b.address,
          b.telephone,
          b.email,
          b.website,
          b.representative,
        ]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <h1>{r.kind}</h1>
      <strong>
        {r.customer} · {r.number} · {r.state}
      </strong>
      <p>
        {r.created} UTC{" "}
        {r.content.expiry && " · Valid through " + r.content.expiry}
      </p>
      {r.kind === "Draft agreement" && (
        <b>Draft only · independent legal review required</b>
      )}
      {r.content.body
        .split("\n")
        .map((x: string, i: number) =>
          x.startsWith("## ") ? (
            <h3 key={i}>{x.slice(3)}</h3>
          ) : (
            <p key={i}>{x}</p>
          ),
        )}
      {t && (
        <>
          <h3>Quotation · ZAR</h3>
          {t.lines.map((l: string, i: number) => (
            <p key={i}>{l}</p>
          ))}
          {[
            "Setup",
            "Monthly",
            "Third party",
            "Advertising",
            "agency",
            "tax",
            "total",
          ].map((k) => (
            <div className="leadrow" key={k}>
              <span>
                {k === "agency"
                  ? "Agency fees · " + r.content.months + " months"
                  : k === "tax"
                    ? "VAT on fees · " + b.vat + "%"
                    : k === "total"
                      ? "Total payable over term"
                      : k}
              </span>
              <b>{rand(t[k])}</b>
            </div>
          ))}
        </>
      )}
      <p>{b.footer}</p>
    </article>
  );
}
export default function Studio({
  api,
  me,
  token,
}: {
  api: (p: string, v?: R) => Promise<any>;
  me: R;
  token: string;
}) {
  const can = (s: string) => me.rights.includes(s),
    sell = can("sell") && can("prices"),
    approve = can("approve") && can("prices"),
    owner = me.id === 1;
  const [cfg, config] = useState<R>(),
    [tab, set] = useState(sell || approve ? "Vault" : "Playbook"),
    [busy, wait] = useState(false),
    [msg, say] = useState(""),
    [data, put] = useState<any[]>([]),
    [ctx, context] = useState<R>(),
    [kind, type] = useState("Proposal"),
    [r, show] = useState<R>(),
    [filters, filter] = useState<R>({}),
    [offset, page] = useState(0),
    [key, reset] = useState(0);
  const call = (p: string, v?: R) => api("/studio/" + p, v);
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
  async function load(t: string, f: R = {}, o = 0) {
    const c = await call("config");
    if (["Vault", "Approvals"].includes(t))
      put(
        await call(
          "vault?" +
            new URLSearchParams({
              ...f,
              pending: String(t === "Approvals"),
              offset: String(o),
            }),
        ),
      );
    if (t === "New document")
      put(
        (
          await api(
            "/sales/board?" + new URLSearchParams({ ...f, offset: String(o) }),
          )
        ).rows,
      );
    config(c);
    filter(f);
    page(o);
    context(undefined);
    set(t);
    reset((i) => i + 1);
  }
  useEffect(() => {
    run(() => load(tab));
  }, []);
  async function open(doc: number, v?: number) {
    const x = await call("read?doc=" + doc + (v ? "&version=" + v : ""));
    context({ ...(await call("context?bid=" + x.bid)), bid: x.bid });
    show(x);
    type(x.kind);
    set("Preview");
    reset((i) => i + 1);
  }
  function download(fmt: string) {
    run(async () => {
      const res = await fetch(
        "/studio/export?doc=" +
          r!.doc +
          "&version=" +
          r!.edition +
          "&fmt=" +
          fmt,
        { headers: { Authorization: token } },
      );
      if (!res.ok)
        throw Error(
          "Export blocked. Check access, restrictions and document length.",
        );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = r!.number + "." + fmt;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    });
  }
  const editable = tab === "Edit",
    d = editable ? r?.content : {},
    message = cfg?.channels.includes(kind);
  const transitions: R = {
    DRAFT: ["PENDING_APPROVAL"],
    PENDING_APPROVAL: ["APPROVED", "REVISION", "REJECTED"],
    APPROVED: ["ISSUED"],
    ISSUED: ["ACCEPTED", "DECLINED"],
  };
  const actions = r
    ? [
        ...(r.state === "DRAFT"
          ? sell
            ? transitions.DRAFT
            : []
          : approve && me.id === r.reviewer
            ? transitions[r.state] || []
            : []),
        ...(approve && transitions[r.state] ? ["CANCELLED"] : []),
      ]
    : [];
  return (
    <fieldset className="leads studio" disabled={busy}>
      <nav className="flex flex-wrap gap-2">
        {[
          ...(sell || approve ? ["Vault"] : []),
          ...(sell ? ["New document"] : []),
          ...(approve ? ["Approvals"] : []),
          "Playbook",
          ...(owner ? ["Branding"] : []),
        ].map((t) => (
          <button
            key={t}
            onClick={() => run(() => load(t))}
            className={tab === t ? "primary" : ""}
          >
            {t}
          </button>
        ))}
      </nav>
      <div role="status" className="notice">
        {busy ? "Loading…" : msg}
      </div>
      {cfg && (
        <div key={key}>
          {tab === "Branding" && (
            <section>
              <h2>Company branding</h2>
              <p>
                Use public company information. Keep bank credentials and
                private account details outside this database. Leave VAT at zero
                unless verified.
              </p>
              {form(
                "Save branding",
                (v) =>
                  run(async () => {
                    let logo = cfg.brand.logo;
                    const file = v.file as File;
                    if (file.size) {
                      if (
                        file.size > 25000 ||
                        !file.name.toLowerCase().endsWith(".bmp")
                      )
                        throw Error("Use a small BMP file");
                      logo = btoa(
                        String.fromCharCode(
                          ...new Uint8Array(await file.arrayBuffer()),
                        ),
                      );
                    }
                    delete v.file;
                    if (v.clear) logo = "";
                    delete v.clear;
                    await call("brand", { ...v, logo });
                    await load("Branding");
                    say("Branding saved");
                  }),
                <>
                  <div className="leadgrid">
                    {Object.entries({
                      name: "Company name",
                      trading: "Trading name",
                      registration: "Registration number",
                      address: "Address",
                      email: "Email",
                      telephone: "Telephone",
                      website: "Website",
                      representative: "Authorised representatives",
                      footer: "Footer",
                      tax_reference: "Verified VAT reference",
                    }).map(([k, v]) =>
                      field(k, v, cfg.brand, "text", k === "name"),
                    )}
                    {field("colour", "Brand colour", cfg.brand, "color")}
                    {field(
                      "vat",
                      "VAT % on agency fees",
                      cfg.brand,
                      "number",
                      true,
                    )}
                    {field(
                      "capacity",
                      "Available delivery hours",
                      cfg.brand,
                      "number",
                    )}
                  </div>
                  <label>
                    Logo · plain 24-bit BMP up to 96 × 64 pixels
                    <input name="file" type="file" accept=".bmp" />
                  </label>
                  <label>
                    <input name="clear" type="checkbox" /> Remove existing logo
                  </label>
                  {field("terms", "Standard terms", cfg.brand, "area")}
                  {field(
                    "payment",
                    "Public payment instructions",
                    cfg.brand,
                    "area",
                  )}
                </>,
              )}
            </section>
          )}
          {tab === "Playbook" && (
            <section>
              <h2>Sales playbook</h2>
              {Object.entries(cfg.guide).map(([k, v]: any) => (
                <details key={k}>
                  <summary>{k}</summary>
                  <pre>{v}</pre>
                  {can("tasks") &&
                    form(
                      "Create internal task",
                      (d) =>
                        run(async () => {
                          await api("/sales/task", {
                            title: k + " · " + v.slice(0, 700),
                            employee: me.id,
                            due: d.due,
                          });
                          say("Added to Sales CRM tasks");
                        }),
                      field("due", "Due SAST", {}, "datetime-local", true),
                    )}
                </details>
              ))}
              {owner && (
                <details>
                  <summary>Edit guidance</summary>
                  {form(
                    "Save guidance",
                    (entries) =>
                      run(async () => {
                        await call("guide", { entries });
                        await load(tab);
                        say("Guidance saved");
                      }),
                    Object.keys(cfg.guide).map((k) =>
                      field(k, k, cfg.guide, "area", true),
                    ),
                  )}
                </details>
              )}
            </section>
          )}
          {["Vault", "Approvals", "New document"].includes(tab) && !ctx && (
            <section>
              <h2>
                {tab === "Vault"
                  ? "Document vault"
                  : tab === "Approvals"
                    ? "My approval queue"
                    : "Choose a business"}
              </h2>
              {form(
                "Search records",
                (v) => run(() => load(tab, { q: v.q, archived: !!v.archived })),
                <>
                  {field(
                    "q",
                    tab === "New document"
                      ? "Business name"
                      : "Business, format, number or state",
                    filters,
                    "search",
                  )}
                  {tab === "Vault" && (
                    <label>
                      <input
                        name="archived"
                        type="checkbox"
                        defaultChecked={filters.archived}
                      />{" "}
                      Archived
                    </label>
                  )}
                </>,
              )}
              {!data.length && (
                <p>No matching records. Check assignments and filters.</p>
              )}
              {data.map((x) => (
                <div className="leadrow" key={x.doc || x.id}>
                  <button
                    onClick={() =>
                      run(async () => {
                        if (x.doc) await open(x.doc);
                        else {
                          context({
                            ...(await call("context?bid=" + x.id)),
                            bid: x.id,
                          });
                          type("Proposal");
                        }
                      })
                    }
                  >
                    {x.name} · #{x.doc || x.id}
                  </button>
                  <span>{x.doc ? x.kind + " · v" + x.version : x.stage}</span>
                  <span>
                    {x.state || x.location}{" "}
                    {x.retain && " · Review " + x.retain}
                  </span>
                </div>
              ))}
              {offset > 0 && (
                <button
                  onClick={() => run(() => load(tab, filters, offset - 50))}
                >
                  Previous 50
                </button>
              )}
              {data.length === 50 && (
                <button
                  onClick={() => run(() => load(tab, filters, offset + 50))}
                >
                  Next 50
                </button>
              )}
            </section>
          )}
          {ctx && (tab === "New document" || editable) && (
            <section>
              <h2>
                {ctx.name} · {editable ? "New version" : "Builder"}
              </h2>
              {!editable && (
                <label>
                  Document type
                  <select
                    aria-label="Document type"
                    value={kind}
                    onChange={(e) => type(e.target.value)}
                  >
                    {cfg.kinds.map((k: string) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
              )}
              <div key={kind}>
                {form(
                  editable ? "Save new version" : "Generate draft",
                  (v, f) =>
                    run(async () => {
                      let content: R = {
                        body: v.body || "",
                        expiry: v.expiry,
                        package: v.package,
                        months: v.months || 1,
                        items: readLines(f),
                        purpose: v.purpose,
                        tone: v.tone,
                        basis: v.basis,
                        contact: v.contact,
                        reviewed: !!v.reviewed,
                      };
                      if (editable) {
                        await call("edit", {
                          ...content,
                          doc: r!.doc,
                          version: r!.version,
                        });
                        await open(r!.doc);
                      } else {
                        let x = await call("create", {
                          ...content,
                          bid: ctx.bid,
                          kind,
                          key: crypto.randomUUID(),
                          due: v.due,
                        });
                        if (x.job) {
                          await load("Vault");
                          say("Queued job #" + x.job);
                        } else await open(x.doc);
                      }
                    }),
                  <>
                    {message ? (
                      <>
                        <p>
                          Never send automatically. Verify channel-specific
                          consent for this purpose, customer status and prior
                          objections. If uncertain, stop for compliance review.
                        </p>
                        {choice(
                          "contact",
                          "Verified business channel",
                          ctx.contacts.map((x: R) => ({
                            id: x.id,
                            label:
                              x.label +
                              " · " +
                              x.preference +
                              " · " +
                              x.permission,
                          })),
                          d,
                        )}
                        {choice("purpose", "Purpose", cfg.purposes, d)}
                        {choice("tone", "Tone", cfg.tones, d)}
                        {field(
                          "basis",
                          "Consent and purpose review reference",
                          d,
                          "text",
                          true,
                        )}
                        <label>
                          <input type="checkbox" name="reviewed" required />I
                          checked the lawful basis and channel restrictions
                        </label>
                      </>
                    ) : (
                      <>
                        {choice(
                          "package",
                          "Package version",
                          [
                            { id: "", label: "No package" },
                            ...ctx.packages.map((x: R) => ({
                              id: x.version,
                              label: x.name + " v" + x.version,
                            })),
                          ],
                          d,
                        )}
                        {field("expiry", "Valid through", d, "date")}
                        {kind === "Quotation" && (
                          <>
                            {field(
                              "months",
                              "Contract months",
                              { months: 1, ...d },
                              "number",
                              true,
                            )}
                            <Lines items={d.items} />
                          </>
                        )}
                        {!editable &&
                          ["Proposal", "Quotation", "Onboarding"].includes(
                            kind,
                          ) &&
                          field(
                            "due",
                            "Optional schedule SAST · blank runs now",
                            {},
                            "datetime-local",
                          )}
                      </>
                    )}
                    {editable && (
                      <>
                        <p>
                          Start a heading with ##. Saving creates a fresh draft
                          using current branding. Verify all text and prices
                          again.
                        </p>
                        {field("body", "Document content", d, "area", true)}
                      </>
                    )}
                  </>,
                )}
              </div>
            </section>
          )}
          {r && ctx && tab === "Preview" && (
            <>
              <section>
                <h2>
                  {r.number} · {r.state}
                </h2>
                <p>
                  Author #{r.writer} · Integrity verified · {r.created} UTC
                </p>
                {r.warnings.map((w: string) => (
                  <p key={w}>{w}</p>
                ))}
                <div className="flex flex-wrap gap-2">
                  {!r.archived &&
                    ["pdf", "html", "txt"].map((fmt) => (
                      <button key={fmt} onClick={() => download(fmt)}>
                        Export {fmt.toUpperCase()}
                      </button>
                    ))}
                  {sell &&
                    !r.archived &&
                    ![
                      "ISSUED",
                      "ACCEPTED",
                      "DECLINED",
                      "CANCELLED",
                      "SUPERSEDED",
                    ].includes(r.state) && (
                      <button onClick={() => set("Edit")}>Edit content</button>
                    )}
                  {sell && !message && (
                    <button
                      onClick={() =>
                        run(async () => {
                          const x = await call("create", {
                            ...r.content,
                            expiry: null,
                            bid: r.bid,
                            kind: r.kind,
                            key: crypto.randomUUID(),
                          });
                          await open(x.doc);
                        })
                      }
                    >
                      Duplicate as draft
                    </button>
                  )}
                  {kind === "Presentation" && (
                    <button
                      onClick={() =>
                        document
                          .querySelector<HTMLDialogElement>("#present")
                          ?.showModal()
                      }
                    >
                      Present
                    </button>
                  )}
                </div>
                {!r.archived && actions.length > 0 && (
                  <details>
                    <summary>Approval and delivery</summary>
                    <p>
                      Record actual decisions only. ISSUED requires evidence of
                      authorised manual delivery. ACCEPTED requires customer
                      evidence. No automatic sending or signing.
                    </p>
                    {form(
                      "Record document decision",
                      (v) => {
                        if (
                          confirm("Confirm the recorded action and reference?")
                        )
                          run(async () => {
                            await call("decision", {
                              ...v,
                              doc: r.doc,
                              version: r.version,
                            });
                            await open(r.doc);
                          });
                      },
                      <>
                        {choice("state", "Action", actions)}
                        {r.state === "DRAFT" &&
                          choice(
                            "reviewer",
                            "Reviewer",
                            ctx.reviewers.filter(
                              (x: R) => !message || x.communications,
                            ),
                          )}
                        {field(
                          "comment",
                          "Review comments or reference",
                          {},
                          "text",
                          true,
                        )}
                      </>,
                    )}
                  </details>
                )}
                {approve && (
                  <details>
                    <summary>Retention and archive</summary>
                    {form(
                      r.archived ? "Restore document" : "Archive document",
                      (v) => {
                        if (confirm("Change archive state?"))
                          run(async () => {
                            await call("archive", {
                              doc: r.doc,
                              archived: !r.archived,
                              retain: v.retain,
                            });
                            await load("Vault");
                          });
                      },
                      field("retain", "Review date", r, "date"),
                    )}
                  </details>
                )}
                <details>
                  <summary>Version and approval history</summary>
                  {r.history.map((h: R, i: number) => (
                    <button
                      key={i}
                      onClick={() => run(() => open(r.doc, h.version))}
                    >
                      v{h.version} · {h.state} · #{h.actor ?? "system"} ·{" "}
                      {h.created} · {h.comment}
                    </button>
                  ))}
                </details>
              </section>
              {sheet(r)}
              <dialog id="present">
                <button
                  onClick={() =>
                    document
                      .querySelector<HTMLDialogElement>("#present")
                      ?.close()
                  }
                >
                  Close presentation
                </button>
                {sheet(r)}
              </dialog>
            </>
          )}
        </div>
      )}
    </fieldset>
  );
}

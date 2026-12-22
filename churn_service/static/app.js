{
  // Real customers from the held-out test set, so the model never trained on them.
  const PRESETS = [
    { name: "Fiber, monthly", truth: "This customer really left.",
      values: { tenure_in_months: 32, number_of_referrals: 1, number_of_dependents: 0, contract: "Month-to-Month", internet_type: "Fiber Optic", payment_method: "Bank Withdrawal", paperless_billing: "Yes", multiple_lines: "Yes", online_security: "No", online_backup: "No", premium_tech_support: "No" } },
    { name: "Four years in", truth: "This customer really stayed.",
      values: { tenure_in_months: 51, number_of_referrals: 2, number_of_dependents: 0, contract: "One Year", internet_type: "DSL", payment_method: "Credit Card", paperless_billing: "Yes", multiple_lines: "No", online_security: "Yes", online_backup: "Yes", premium_tech_support: "Yes" } },
    { name: "Brand new", truth: "This customer had just joined, and was still there at the end of the quarter.",
      values: { tenure_in_months: 2, number_of_referrals: 0, number_of_dependents: 0, contract: "Month-to-Month", internet_type: "None", payment_method: "Credit Card", paperless_billing: "No", multiple_lines: "No", online_security: "No", online_backup: "No", premium_tech_support: "No" } },
    { name: "One it gets wrong", truth: "This customer really left. The model missed it.",
      values: { tenure_in_months: 28, number_of_referrals: 0, number_of_dependents: 3, contract: "Month-to-Month", internet_type: "Fiber Optic", payment_method: "Bank Withdrawal", paperless_billing: "Yes", multiple_lines: "Yes", online_security: "No", online_backup: "No", premium_tech_support: "Yes" } },
  ];
  const NEEDS_INTERNET = ["online_security", "online_backup", "premium_tech_support"];
  const VERDICTS = { Churned: "Likely to leave", Stayed: "Likely to stay", Joined: "New, and likely to stay" };
  const $ = id => document.getElementById(id);
  const percent = p => p > 0 && p < 0.01 ? "<1%" : Math.round(p * 100) + "%";
  const store = {
    get() { try { return JSON.parse(localStorage.getItem("churn-customer")); } catch { return null; } },
    set(v) { try { localStorage.setItem("churn-customer", JSON.stringify(v)); } catch { /* private window */ } },
  };
  let model, latest = 0;

  // With the service running, ask it. In the standalone page the model is embedded.
  async function predict(customers) {
    if (window.CHURN_MODEL) return customers.map(c => scoreCustomer(model, c));
    const response = await fetch("/predict", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(customers),
    });
    const body = await response.json();
    if (!response.ok) throw Object.assign(new Error(body.error), { fields: body.fields });
    return body;
  }

  function buildForm() {
    $("form").innerHTML = model.features.map(f => `<label for="${f.name}">${f.label}${f.bins
      ? `<input id="${f.name}" type="number" inputmode="numeric" min="${f.min}" step="1">`
      : `<select id="${f.name}">${Object.keys(f.effects).map(o => `<option>${o}</option>`).join("")}</select>`}</label>`).join("");
    $("presets").innerHTML = PRESETS.map((p, i) => `<button type="button" data-i="${i}">${p.name}</button>`).join("");
  }

  function readForm() {
    return Object.fromEntries(model.features.map(f => {
      const value = $(f.name).value;
      return [f.name, f.bins ? (value === "" ? null : Number(value)) : value];
    }));
  }

  function fillForm(values) {
    for (const f of model.features) if (values[f.name] != null) $(f.name).value = values[f.name];
  }

  function showResult(r) {
    const p = r.churn_probability;
    $("result").className = r.will_churn ? "leaves" : "";
    $("chance").textContent = percent(p);
    $("verdict").textContent = VERDICTS[r.status];
    $("scale").firstElementChild.style.width = p * 100 + "%";
    $("scale").lastElementChild.style.left = r.threshold * 100 + "%";
    $("cutoff").textContent = `Chance of leaving. ${percent(r.threshold)} or more counts as likely to leave.`;
    const widest = Math.max(...model.features.flatMap(f => Object.values(f.effects).map(Math.abs)));
    $("factors").innerHTML = r.factors.map(f => `<li class="${f.effect > 0 ? "up" : "down"}">
      <span>${f.label}<small>${f.value}</small></span>
      <span class="track"><i style="width:${Math.abs(f.effect) / widest * 50}%"></i></span>
      <b>×${Math.exp(f.effect).toFixed(1)}</b></li>`).join("");
  }

  const bar = (label, value, classes = "") =>
    `<li class="${classes}"><span>${label}</span><span class="track"><i style="width:${value * 100}%"></i></span><b>${percent(value)}</b></li>`;

  async function update() {
    const turn = ++latest, customer = readForm();
    for (const name of NEEDS_INTERNET) {
      $(name).disabled = customer.internet_type === "None";
      if ($(name).disabled) $(name).value = customer[name] = "No";
    }
    const same = PRESETS.findIndex(p => Object.entries(p.values).every(([k, v]) => customer[k] === v));
    for (const b of $("presets").children) b.setAttribute("aria-pressed", Number(b.dataset.i) === same);
    $("truth").textContent = same < 0 ? "" : PRESETS[same].truth;

    const contracts = Object.keys(model.features.find(f => f.name === "contract").effects);
    let results, problem = null;
    try {
      results = await predict([customer, ...contracts.map(contract => ({ ...customer, contract }))]);
    } catch (error) { problem = error; }
    if (turn !== latest) return; // A newer change is already being scored.

    const fields = problem?.fields ?? {};
    for (const f of model.features) $(f.name).setAttribute("aria-invalid", f.name in fields);
    $("error").textContent = !problem ? "" : problem.fields
      ? Object.entries(fields).map(([k, why]) => `${model.features.find(f => f.name === k)?.label ?? k} ${why}.`).join(" ")
      : "Could not reach the service. Check that it is running, then change a field to try again.";
    $("result").classList.toggle("stale", !!problem);
    for (const id of ["drivers", "contracts"]) $(id).classList.toggle("stale", !!problem);
    if (problem) return;
    showResult(results[0]);
    $("contract-bars").innerHTML = contracts.map((c, i) => bar(c, results[i + 1].churn_probability,
      `${c === customer.contract ? "on" : ""} ${results[i + 1].will_churn ? "leaves" : ""}`)).join("");
    store.set(customer);
  }

  function showQuality() {
    const m = model.metrics, n = x => Math.round(x * 100);
    $("quality-text").textContent = `Tested on ${m.customers.toLocaleString("en-US")} customers it never saw. It caught ${n(m.recall)} of every 100 who left, and of every 100 it flagged, ${n(m.precision)} did leave. Its ranking score (ROC AUC) is ${m.roc_auc.toFixed(2)}, where 0.5 is guessing and 1 is perfect.`;
    $("tenths").innerHTML = m.churn_by_risk_tenth.map((v, i) =>
      bar(i === 0 ? "Lowest tenth" : i === 9 ? "Highest tenth" : "", v)).reverse().join("");
  }

  async function start() {
    model = window.CHURN_MODEL ?? await (await fetch("/model")).json();
    buildForm();
    showQuality();
    fillForm({ ...PRESETS[0].values, ...store.get() });
    $("form").addEventListener("input", update);
    $("form").addEventListener("submit", e => e.preventDefault());
    $("presets").addEventListener("click", e => {
      const button = e.target.closest("button");
      if (button) { fillForm(PRESETS[button.dataset.i].values); update(); }
    });
    await update();
  }
  start();
}

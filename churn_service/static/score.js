// The same calculation as model.py, for the copy of the demo that runs without a server.
// tests/test_demo.py checks that both give the same answers.
function scoreCustomer(model, customer) {
  const c = { ...customer }, fields = {}, factors = [];
  if (c.internet_type === "None") c.online_security = c.online_backup = c.premium_tech_support = "No";
  for (const f of model.features) {
    let group = c[f.name];
    if (group == null) { fields[f.name] = "is required"; continue; }
    if (f.bins) {
      if (!Number.isInteger(group)) { fields[f.name] = "must be a whole number"; continue; }
      if (group < f.min) { fields[f.name] = `must be ${f.min} or more`; continue; }
      group = f.bins.find(([top]) => top === null || group <= top)[1];
    } else if (!(group in f.effects)) { fields[f.name] = `must be one of: ${Object.keys(f.effects).join(", ")}`; continue; }
    factors.push({ feature: f.name, label: f.label, value: group, effect: f.effects[group] });
  }
  if (Object.keys(fields).length) throw Object.assign(new Error("Invalid customer"), { fields });
  const sum = factors.reduce((total, f) => total + f.effect, model.base);
  const p = 1 / (1 + Math.exp(-sum)), leaves = p >= model.threshold;
  return {
    status: leaves ? "Churned" : c.tenure_in_months <= 3 ? "Joined" : "Stayed",
    will_churn: leaves,
    churn_probability: Math.round(p * 1e4) / 1e4,
    threshold: model.threshold,
    factors: factors.sort((a, b) => Math.abs(b.effect) - Math.abs(a.effect)),
  };
}
if (typeof module !== "undefined") module.exports = { scoreCustomer };

// Saves a family-alert sign-up to the project's Vercel Blob store. No dependencies.
const ok = (res, code, body) => { res.statusCode = code; res.setHeader("Content-Type", "application/json"); res.end(JSON.stringify(body)); };
const readBody = req => new Promise(r => { let d = ""; req.on("data", c => { d += c; if (d.length > 5000) req.destroy(); }); req.on("end", () => { try { r(JSON.parse(d || "{}")); } catch { r({}); } }); });
module.exports = async (req, res) => {
  if (req.method !== "POST") return ok(res, 405, { error: "POST only" });
  const b = req.body && typeof req.body === "object" ? req.body : await readBody(req);
  const names = (Array.isArray(b.names) ? b.names : String(b.names || "").split(/\n|,/)).map(s => String(s).replace(/[^\p{L} .'-]/gu, "").trim().slice(0, 60)).filter(s => s.length >= 3).slice(0, 5);
  const contact = String(b.contact || "").trim().slice(0, 80);
  const isEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(contact), isPhone = /^\+?[0-9 ]{10,15}$/.test(contact);
  if (!names.length) return ok(res, 400, { error: "Add at least one full name." });
  if (!isEmail && !isPhone) return ok(res, 400, { error: "Add an email or a WhatsApp number." });
  if (!b.consent) return ok(res, 400, { error: "Please tick the box so we can contact you." });
  const token = process.env.BLOB_READ_WRITE_TOKEN;
  if (!token) return ok(res, 500, { error: "Alerts aren't switched on yet." });
  const record = JSON.stringify({ names, contact, channel: isEmail ? "email" : "whatsapp", at: new Date().toISOString() });
  const pathname = `alerts/${Date.now()}.json`;
  const headers = { authorization: `Bearer ${token}`, "x-api-version": "7", "x-add-random-suffix": "1", "x-content-type": "application/json" };
  let r = await fetch(`https://vercel.com/api/blob/?pathname=${encodeURIComponent(pathname)}`, { method: "PUT", headers, body: record });
  if (!r.ok) r = await fetch(`https://blob.vercel-storage.com/${pathname}`, { method: "PUT", headers, body: record });
  if (!r.ok) return ok(res, 502, { error: "Couldn't save that. Please try again." });
  return ok(res, 200, { ok: true, names });
};

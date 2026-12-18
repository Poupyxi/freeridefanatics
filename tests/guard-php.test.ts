import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";

const hasPhp = spawnSync("php", ["-v"]).status === 0;

const BROWSER = { HTTP_USER_AGENT: "Mozilla/5.0 Chrome/131", HTTP_ACCEPT: "text/html", HTTP_ACCEPT_LANGUAGE: "fr", HTTP_SEC_FETCH_MODE: "navigate" };
const SCRIPT = { HTTP_USER_AGENT: "curl/8.5" };

/** Site minimal : guard.php + _guard.php + _rf.php, une fiche JSON et une page équipement. */
function site() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-guard-"));
  fs.mkdirSync(path.join(dir, "www/data/riders"), { recursive: true });
  fs.mkdirSync(path.join(dir, "www/equipment/chain"), { recursive: true });
  for (const f of ["guard.php", "_guard.php", "_rf.php"]) fs.copyFileSync(path.resolve(__dirname, "../public", f), path.join(dir, "www", f));
  fs.writeFileSync(path.join(dir, "www/data/riders/a.json"), '{"slug":"a"}');
  fs.writeFileSync(path.join(dir, "www/data/riders/index.json"), "{}");
  fs.writeFileSync(path.join(dir, "www/equipment/chain.html"), "<h1>Chains</h1>");
  fs.writeFileSync(path.join(dir, "www/equipment/chain/__next.!KHNpdGUp.equipment.$d$cat.__PAGE__.txt"), "1:rsc");
  fs.writeFileSync(path.join(dir, "secret.json"), "{}");
  return dir;
}

function request(dir: string, get: Record<string, string>, server: Record<string, string>, ip = "203.0.113.7") {
  const code = [
    `$_GET=${phpArray(get)};`,
    `$_SERVER=array_merge($_SERVER, ${phpArray({ REMOTE_ADDR: ip, HTTP_HOST: "x.test", ...server })});`,
    `register_shutdown_function(function(){ fwrite(STDERR, (string) (http_response_code() ?: 200)); });`,
    `require ${JSON.stringify(path.join(dir, "www/guard.php"))};`,
  ].join("");
  const r = spawnSync("php", ["-r", code], { cwd: dir, env: { ...process.env, RF_GUARD_DIR: path.join(dir, "state") } });
  return { status: Number(r.stderr.toString().trim().slice(-3)), body: r.stdout.toString() };
}
// Chaînes PHP entre apostrophes : pas d'interpolation des « $ » (noms de fragments Next : …$d$cat…).
const phpString = (v: string) => `'${v.replace(/[\\']/g, (c) => `\\${c}`)}'`;
const phpArray = (o: Record<string, string>) => `[${Object.entries(o).map(([k, v]) => `${phpString(k)}=>${phpString(v)}`).join(",")}]`;

// Chaque requête lance un processus PHP : plusieurs dizaines par test dépassent les 5 s par défaut sur les runners CI.
describe.skipIf(!hasPhp)("guard.php", { timeout: 30000 }, () => {
  it("sert la fiche JSON et les pages équipement, refuse le reste", () => {
    const dir = site();
    const json = request(dir, { f: "data/riders/a.json" }, BROWSER);
    expect(json).toEqual({ status: 200, body: '{"slug":"a"}' });
    expect(request(dir, { f: "equipment/chain" }, BROWSER).body).toBe("<h1>Chains</h1>");
    expect(request(dir, { f: "equipment/chain/__next.!KHNpdGUp.equipment.$d$cat.__PAGE__.txt" }, BROWSER).body).toBe("1:rsc");
    for (const f of ["data/riders/index.json", "data/riders/../../secret.json", "_guard.php", "equipment/../guard.php", "equipment/missing"]) {
      expect(request(dir, { f }, BROWSER).status, f).toBe(404);
    }
  });

  it("limite un navigateur à 40 pages par minute, puis répond 429 avec Retry-After", () => {
    const dir = site();
    for (let i = 0; i < 40; i++) expect(request(dir, { f: "equipment/chain" }, BROWSER).status).toBe(200);
    const blocked = request(dir, { f: "equipment/chain" }, BROWSER);
    expect(blocked.status).toBe(429);
    expect(blocked.body).toContain("Slow down");
    // Une autre IP n'est pas concernée.
    expect(request(dir, { f: "equipment/chain" }, BROWSER, "198.51.100.1").status).toBe(200);
  });

  it("compte 4 points pour un script sans en-têtes de navigateur, 0,1 pour un préchargement Next", () => {
    const dir = site();
    for (let i = 0; i < 10; i++) expect(request(dir, { f: "data/riders/a.json" }, SCRIPT).status).toBe(200);
    expect(request(dir, { f: "data/riders/a.json" }, SCRIPT).status).toBe(429);
    const other = site();
    const frag = "equipment/chain/__next.!KHNpdGUp.equipment.$d$cat.__PAGE__.txt";
    const prefetch = { ...BROWSER, HTTP_ACCEPT: "*/*", HTTP_SEC_FETCH_MODE: "cors" };
    // 60 requêtes : à 1 point chacune, la limite de 40 par minute aurait bloqué.
    for (let i = 0; i < 60; i++) expect(request(other, { f: i % 2 ? frag : "equipment/chain" }, prefetch).status).toBe(200);
  });

  it("regroupe une plage IPv6 /64", () => {
    const dir = site();
    for (let i = 0; i < 10; i++) expect(request(dir, { f: "equipment/chain" }, SCRIPT, `2001:db8:1:2::${i + 1}`).status).toBe(200);
    expect(request(dir, { f: "equipment/chain" }, SCRIPT, "2001:db8:1:2:ffff::9").status).toBe(429);
  });

  it("bannit 24 h l'IP qui ouvre le lien piège", () => {
    const dir = site();
    expect(request(dir, { trap: "1" }, BROWSER).status).toBe(404);
    expect(request(dir, { f: "equipment/chain" }, BROWSER).status).toBe(403);
    expect(request(dir, { f: "equipment/chain" }, BROWSER, "198.51.100.1").status).toBe(200);
  });

  it("ne croit pas un user-agent Googlebot sans DNS inverse Google", () => {
    const dir = site();
    const fake = { HTTP_USER_AGENT: "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" };
    for (let i = 0; i < 10; i++) request(dir, { f: "equipment/chain" }, fake, "127.0.0.1");
    expect(request(dir, { f: "equipment/chain" }, fake, "127.0.0.1").status).toBe(429);
  });
});

#!/usr/bin/env node
// Copie les sorties du pipeline Python (données Notion, images Drive) vers le projet Next.
//   pipeline/data/notion/*.json            -> data/notion/
//   pipeline/assets/img/<dossier>/         -> public/img/<dossier>/
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const pipe = path.join(root, "pipeline");
// drive-library (bibliothèque brute du Drive) n'est pas lue par le site : on ne la copie pas.
const FOLDERS = ["riders", "riders-action", "equipment", "brands", "competitions", "teams", "team-bikes", "winter-equipment"];

function copyDir(from, to) {
  if (!fs.existsSync(from)) return 0;
  fs.mkdirSync(to, { recursive: true });
  let n = 0;
  for (const e of fs.readdirSync(from, { withFileTypes: true })) {
    const a = path.join(from, e.name), b = path.join(to, e.name);
    if (e.isDirectory()) n += copyDir(a, b);
    else { fs.copyFileSync(a, b); n++; }
  }
  return n;
}

const notion = path.join(pipe, "data/notion");
if (fs.existsSync(notion)) {
  console.log(`data/notion: ${copyDir(notion, path.join(root, "data/notion"))} fichiers`);
} else {
  console.warn("pipeline/data/notion absent : le site utilisera data/riders.json (format legacy).");
}
for (const f of FOLDERS) {
  const n = copyDir(path.join(pipe, "assets/img", f), path.join(root, "public/img", f));
  if (n) console.log(`public/img/${f}: ${n} fichiers`);
}

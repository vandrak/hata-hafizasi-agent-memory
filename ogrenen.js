#!/usr/bin/env node
'use strict';
// ogrenen.js: Claude Code oturum gunluklerinden (~/.claude/projects) skill olcumu ve tekrar eden hatalar. Yalniz Claude Code
// gunluklerini okur: Codex ve Gemini CLI gunluk dosyasi bicimi resmi belgede garanti edilmedigi icin desteklenmez.
// Gunluk icerigi depoya yazilmaz; ozet ~/.claude/ogrenen altina gider. Yalniz Node stdlib; ag ve model cagrisi yok.
// Komutlar: surum | tara | rapor [gun] | dersler [skill] | oneri [n] | kayit-adayi [gun]
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { StringDecoder } = require('node:string_decoder');
const { DatabaseSync } = require('node:sqlite');

const SURUM = '2'; // veritabani şeması
const SURUM_NO = '1.0.0';
const CLAUDE = path.join(os.homedir(), '.claude');
const PROJELER = path.join(CLAUDE, 'projects');
const OGRENEN = path.join(CLAUDE, 'ogrenen');
const DERSLER = path.join(OGRENEN, 'dersler');

// ---------- metin ----------
const SIR_DESENLERI = [
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)/g, '***REDACTED***'],
  [/\b(sk|rk|pk)[-_][A-Za-z0-9_-]{16,}/g, '***REDACTED***'],
  [/\b(gh[pousr]_|github_pat_|glpat-|hf_|nvapi-|gsk_|npm_)[A-Za-z0-9_-]{16,}/g, '***REDACTED***'],
  [/\bAIza[0-9A-Za-z_-]{20,}/g, '***REDACTED***'],
  [/\bAKIA[0-9A-Z]{16}\b/g, '***REDACTED***'],
  [/\bxox[abprs]-[A-Za-z0-9-]{10,}/g, '***REDACTED***'],
  [/\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*/g, '***REDACTED***'],
  [/\b\d{8,10}:[A-Za-z0-9_-]{30,}/g, '***REDACTED***'],
  [/\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{12,}/gi, '$1 ***REDACTED***'],
  [/(:\/\/[^\s/:@]+):[^\s/@]+@/g, '$1:***REDACTED***@'],
  [/((?:password|passwd|parola(?:sı|si)?|şifre(?:si)?|sifre(?:si)?|token|api[_ -]?key|apikey|secret|anahtar(?:ı|i)?|pwd|pass)["']?\s*[:=]\s*["']?)(?!\*\*\*)[^\s"',;}]+/gi, '$1***REDACTED***'],
  [/((?:password|parola(?:m|sı|si)?|şifre(?:m|si)?|sifre(?:m|si)?)\s+)(?=\S*\d)\S{6,}/gi, '$1***REDACTED***'],
  [/\b(?:[A-Za-z0-9]{4} ){5}[A-Za-z0-9]{4}\b/g, '***REDACTED***'],
  // uzun, harf+rakam karisik dizge (UUID tireli oldugu icin eslesmez)
  [/\b(?=[A-Za-z0-9+_]*\d)(?=[A-Za-z0-9+_]*[A-Za-z])[A-Za-z0-9+_]{32,}={0,2}/g, '***REDACTED***'],
];
function gizle(s) {
  let t = String(s);
  for (const [re, yeni] of SIR_DESENLERI) t = t.replace(re, yeni);
  return t;
}
// Once sirlari sakla, sonra kes: sinirda ortadan bolunen anahtar kalmasin.
const kirp = (s, n) => gizle(String(s).slice(0, 100000)).replace(/\s+/g, ' ').trim().slice(0, n);

// Kullanici disi metin (ajan/sistem mesaji) ve alinti suzgeci.
const KULLANICI_DISI = /<agent-message|\[subagent hand-?back\]|<task-notification|\[system notification|<tool_result|<local-command|<subagent/i;
const SISTEM_BLOK = /<system-reminder[^>]*>[\s\S]*?(<\/system-reminder>|$)/gi;
function kullaniciMetni(ham) {
  const t = String(ham || '').replace(SISTEM_BLOK, ' ').trim();
  return !t || KULLANICI_DISI.test(t) ? '' : t;
}
// Kod blogu, > alinti, yapistirilan icerik, tirnak ici ve uzun basliklı talimat kullanicinin kendi sozu sayilmaz.
function alintisiz(p) {
  p = String(p || '');
  if (p.length > 1500 && (p.match(/^#{1,4} /gm) || []).length >= 3) return '';
  return p.replace(/```[\s\S]*?(```|$)/g, ' ').replace(/<pasted_content[^>]*>[\s\S]*?(<\/pasted_content>|$)/gi, ' ')
    .replace(/^\s*>.*$/gm, ' ').replace(/"[^"\n]*"|“[^”\n]*”|«[^»\n]*»/g, ' ');
}

const sade = (s) => s.toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD').replace(/\p{M}/gu, '');
const DUZELTME = /\b(olmadi|olmamis|yanlis|duzelt)/;
const OTOMATIK = /^(\[T3 Code:|\[Request interrupted|Caveat:|This session is being continued|<(?!pasted_content)[a-z][\w-]*[ >])/;

// ---------- dosya okuma ----------
function* satirlar(dosya) {
  const fd = fs.openSync(dosya, 'r');
  try {
    const buf = Buffer.alloc(1 << 22);
    const coz = new StringDecoder('utf8');
    let artik = '';
    let n;
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      const parca = (artik + coz.write(buf.subarray(0, n))).split('\n');
      artik = parca.pop();
      yield* parca;
    }
    artik += coz.end();
    if (artik) yield artik;
  } finally {
    fs.closeSync(fd);
  }
}

function jsonlBul(kok, liste = []) {
  let girdiler;
  try { girdiler = fs.readdirSync(kok, { withFileTypes: true }); } catch { return liste; }
  for (const g of girdiler) {
    const tam = path.join(kok, g.name);
    if (g.isDirectory()) { if (!g.name.includes('t3-caches')) jsonlBul(tam, liste); }
    else if (g.name.endsWith('.jsonl')) liste.push(tam);
  }
  return liste;
}

function kuruluSkiller() {
  const kok = path.join(CLAUDE, 'skills');
  try {
    return fs.readdirSync(kok).filter((a) => fs.existsSync(path.join(kok, a, 'SKILL.md')));
  } catch { return []; }
}

// ---------- ayristirma ----------
const ATLA = new Set(['cd', 'set', 'export', 'rtk', 'proxy', 'sudo', 'time', 'timeout', 'env', 'call', '&', '{', '(']);
function komutAdi(komut) {
  for (const parca of String(komut).split(/\n|&&|;|\|\|?/)) {
    for (let s of parca.trim().split(/\s+/)) {
      s = s.replace(/^["'(]+|["')]+$/g, '');
      if (/^\$?[\w:]+=/.test(s) || ATLA.has(s.toLowerCase()) || /^-|^\d+[smh]?$/.test(s)) {
        if (s.toLowerCase() === 'cd') break;
        continue;
      }
      const ad = s.split(/[\\/]/).pop().toLowerCase().replace(/\.(exe|cmd)$/, '');
      if (/^[a-z][\w.-]{1,30}$/.test(ad) && !/^(if|for|while|foreach|try|do|then|else|fi|done)$/.test(ad)) return ad;
      break;
    }
  }
  return null;
}

function icerikMetni(icerik) {
  if (typeof icerik === 'string') return icerik;
  if (!Array.isArray(icerik)) return '';
  return icerik.filter((b) => b && b.type === 'text').map((b) => b.text).join('\n');
}

function ayristir(dosya, skiller) {
  const oturum = path.basename(dosya, '.jsonl');
  const altAjan = dosya.split(path.sep).includes('subagents');
  const olaylar = [];
  const istemler = [];
  const imzalar = new Map();
  let proje = '';
  let acik = null;
  let satirNo = 0;
  let otomatikOturum = false;

  const kapat = () => {
    if (!acik) return;
    acik.sonuc = acik.hata >= 2 || acik.duzeltme || acik.kesinti ? 'sorunlu' : 'basarili';
    olaylar.push(acik);
    acik = null;
  };
  const ac = (skill, kaynak, ts) => {
    if (acik && acik.skill === skill) return;
    kapat();
    acik = { oturum, satir: satirNo, ts, proje, skill, kaynak, hata: 0, duzeltme: 0, kesinti: 0, kanit: '' };
  };
  const imza = (oge, ts) => { if (!imzalar.has(oge)) imzalar.set(oge, ts); };

  for (const satir of satirlar(dosya)) {
    satirNo++;
    if (!satir.includes('"type"')) continue;
    let j;
    try { j = JSON.parse(satir); } catch { continue; } // yazilmakta olan son satir
    if (!j || (j.type !== 'user' && j.type !== 'assistant') || !j.message) continue;
    const ts = j.timestamp || '';
    if (!proje && j.cwd) proje = String(j.cwd).split(/[\\/]/).filter(Boolean).pop() || '';
    const icerik = j.message.content;

    if (j.type === 'assistant') {
      if (!Array.isArray(icerik)) continue;
      for (const b of icerik) {
        if (!b || b.type !== 'tool_use') continue;
        const girdi = b.input || {};
        if (b.name === 'Skill' && girdi.skill) ac(String(girdi.skill), 'Skill', ts);
        else if (b.name === 'Read') {
          const m = /[\\/]skills(?:-archive)?[\\/](?:[^\\/]+[\\/])*?([^\\/]+)[\\/]SKILL\.md$/i.exec(girdi.file_path || '');
          if (m) ac(m[1], 'Read', ts);
        } else if (b.name === 'Bash' || b.name === 'PowerShell') {
          const ad = komutAdi(girdi.command || '');
          if (ad) imza('bash:' + ad, ts);
        } else if (b.name === 'Agent' || b.name === 'Task') {
          if (girdi.subagent_type) imza('ajan:' + girdi.subagent_type, ts);
        } else if (String(b.name).startsWith('mcp__')) {
          imza('mcp:' + b.name.split('__')[1], ts);
        }
      }
      continue;
    }

    if (Array.isArray(icerik)) {
      for (const b of icerik) {
        if (!b || b.type !== 'tool_result' || !b.is_error || !acik) continue;
        const m = icerikMetni(b.content);
        if (/user doesn't want to (proceed|take this action)|Request interrupted/i.test(m)) acik.kesinti++;
        else {
          acik.hata++;
          if (!acik.kanit) acik.kanit = 'hata: ' + kirp(m, 180);
        }
      }
    }
    const ham = icerikMetni(icerik).trim();
    if (!ham) continue;
    if (ham.startsWith('[Request interrupted')) {
      if (acik) acik.kesinti++;
      continue;
    }
    if (j.isMeta || j.isSidechain || altAjan || j.isCompactSummary) continue;

    const komut = /<command-name>\/?([^<]+)<\/command-name>/.exec(ham);
    if (komut) {
      const ad = komut[1].trim();
      if (skiller.has(ad)) ac(ad, 'slash', ts);
      continue;
    }
    if (ham.startsWith('[T3 Code:')) otomatikOturum = true;
    if (OTOMATIK.test(ham)) continue;

    const kul = kullaniciMetni(ham);
    if (!kul) continue; // ajan/sistem mesaji: acik olayi kapatmaz, istem sayilmaz
    const metin = alintisiz(kul).replace(/\s+/g, ' ').trim();
    if (acik) {
      if (metin && DUZELTME.test(sade(metin.slice(0, 200)))) {
        acik.duzeltme++;
        acik.kanit = 'kullanici: ' + kirp(metin, 180);
      }
      kapat();
    }
    if (!otomatikOturum && metin && istemler.length < 3) {
      istemler.push({ oturum, ts, proje, sira: istemler.length, metin: kirp(metin, 300) });
    }
  }
  kapat();
  return { oturum, olaylar, istemler, imzalar };
}

// ---------- veritabani ----------
function dbAc() {
  fs.mkdirSync(OGRENEN, { recursive: true });
  const db = new DatabaseSync(path.join(OGRENEN, 'ogrenen.db'));
  db.exec(`PRAGMA busy_timeout=15000;
    CREATE TABLE IF NOT EXISTS dosya(path TEXT PRIMARY KEY, size INTEGER, mtime REAL);
    CREATE TABLE IF NOT EXISTS olay(path TEXT, oturum TEXT, satir INTEGER, ts TEXT, proje TEXT, skill TEXT, kaynak TEXT, hata INTEGER, duzeltme INTEGER, kesinti INTEGER, sonuc TEXT, kanit TEXT);
    CREATE INDEX IF NOT EXISTS olay_path ON olay(path);
    CREATE INDEX IF NOT EXISTS olay_skill ON olay(skill);
    CREATE TABLE IF NOT EXISTS istem(path TEXT, oturum TEXT, ts TEXT, proje TEXT, sira INTEGER, metin TEXT);
    CREATE INDEX IF NOT EXISTS istem_path ON istem(path);
    CREATE TABLE IF NOT EXISTS imza(path TEXT, oturum TEXT, ts TEXT, oge TEXT);
    CREATE INDEX IF NOT EXISTS imza_path ON imza(path);
    CREATE TABLE IF NOT EXISTS aday_yazildi(anahtar TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);`);
  return db;
}
const metaOku = (db, k) => db.prepare('SELECT v FROM meta WHERE k=?').get(k)?.v;
const metaYaz = (db, k, v) => db.prepare('INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v').run(k, v);

// ---------- ders adaylari ----------
const dersDosyasi = (skill) => path.join(DERSLER, skill.replace(/:/g, '__').replace(/[<>"/\\|?*]/g, '_') + '.md');
const anahtarSozcukler = (kanit) => [...new Set(sade(kanit.replace(/^(hata|kullanici):/, ''))
  .match(/[a-z]{3,}/g) || [])].filter((s) => !['exit', 'code', 'error', 'the', 'users'].includes(s)).slice(0, 8);

function adayYaz(db, olay, dosya) {
  const anahtar = `${olay.skill}|${olay.oturum}|${olay.satir}`;
  if (!db.prepare('INSERT OR IGNORE INTO aday_yazildi VALUES(?)').run(anahtar).changes) return 0;
  fs.mkdirSync(DERSLER, { recursive: true });
  const hedef = dersDosyasi(olay.skill);
  let metin;
  try { metin = fs.readFileSync(hedef, 'utf8'); } catch {
    metin = `# DERSLER: ${olay.skill}\n<!-- ogrenen.js yazar. SKILL.md degismez. "Onayli" satirlar skill kullanilinca baglama eklenir; adaylar kural-isle akisiyla onaylanir. Satir: - [etiket] D-id | ders | h:basarili z:sorunlu | tarih:onay | kanit -->\n\n## Onaylı\n\n## Adaylar\n`;
  }
  const sozcuk = anahtarSozcukler(olay.kanit);
  const satirListesi = metin.split('\n');
  for (let i = 0; i < satirListesi.length; i++) {
    const m = /^- A-.*\| x(\d+) \{([^}]*)\}/.exec(satirListesi[i]);
    if (!m) continue;
    const eski = new Set(m[2].split(' '));
    const ortak = sozcuk.filter((s) => eski.has(s)).length;
    if (ortak && ortak / new Set([...eski, ...sozcuk]).size >= 0.6) {
      satirListesi[i] = satirListesi[i].replace(/\| x\d+ \{/, `| x${Number(m[1]) + 1} {`);
      fs.writeFileSync(hedef, satirListesi.join('\n'));
      return 0;
    }
  }
  const id = 'A-' + crypto.createHash('sha1').update(anahtar).digest('hex').slice(0, 6);
  const tur = olay.duzeltme ? 'duzeltme' : olay.kesinti ? 'kesinti' : 'hata x' + olay.hata;
  const satir = `- ${id} | ${olay.ts.slice(0, 10)} | ${tur} | ${olay.kanit.replace(/\|/g, '/') || 'kesinti'} | x1 {${sozcuk.join(' ')}} | kanit: ${dosya}:${olay.satir}`;
  if (!/^## Adaylar/m.test(metin)) metin = metin.trimEnd() + '\n\n## Adaylar\n';
  fs.writeFileSync(hedef, metin.trimEnd() + '\n' + satir + '\n');
  return 1;
}

// ---------- tara ----------
function tara() {
  const basla = Date.now();
  const db = dbAc();
  const goc = metaOku(db, 'surum') !== SURUM;
  // ilk gecis: eski kayitlardan onceki olaylar icin aday uretme
  const esik = goc ? (db.prepare('SELECT max(ts) m FROM olay').get().m || '') : '';
  const bilinen = new Map(db.prepare('SELECT path,size,mtime FROM dosya').all().map((r) => [r.path, r]));
  const skiller = new Set(kuruluSkiller());
  const sil = ['olay', 'istem', 'imza'].map((t) => db.prepare(`DELETE FROM ${t} WHERE path=?`));
  const olayEkle = db.prepare('INSERT INTO olay VALUES(?,?,?,?,?,?,?,?,?,?,?,?)');
  const istemEkle = db.prepare('INSERT INTO istem VALUES(?,?,?,?,?,?)');
  const imzaEkle = db.prepare('INSERT INTO imza VALUES(?,?,?,?)');
  const dosyaYaz = db.prepare('INSERT INTO dosya VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET size=excluded.size, mtime=excluded.mtime');
  const dosyalar = jsonlBul(PROJELER);
  let okunan = 0, aday = 0, hatali = 0;

  for (const f of dosyalar) {
    try {
      const st = fs.statSync(f);
      const e = bilinen.get(f);
      if (!goc && e && e.size === st.size && e.mtime === st.mtimeMs) continue;
      const r = ayristir(f, skiller);
      db.exec('BEGIN IMMEDIATE');
      try {
        for (const s of sil) s.run(f);
        for (const o of r.olaylar) {
          olayEkle.run(f, o.oturum, o.satir, o.ts, o.proje, o.skill, o.kaynak, o.hata, o.duzeltme, o.kesinti, o.sonuc, o.kanit);
        }
        for (const i of r.istemler) istemEkle.run(f, i.oturum, i.ts, i.proje, i.sira, i.metin);
        for (const [oge, ts] of r.imzalar) imzaEkle.run(f, r.oturum, ts, oge);
        dosyaYaz.run(f, st.size, st.mtimeMs);
        for (const o of r.olaylar) {
          if (o.sonuc !== 'sorunlu') continue;
          if (esik && o.ts <= esik) db.prepare('INSERT OR IGNORE INTO aday_yazildi VALUES(?)').run(`${o.skill}|${o.oturum}|${o.satir}`);
          else aday += adayYaz(db, o, f);
        }
        db.exec('COMMIT');
      } catch (err) {
        db.exec('ROLLBACK');
        throw err;
      }
      okunan++;
    } catch (err) {
      hatali++;
      process.stderr.write(`atlandi: ${f}: ${err.message}\n`);
    }
  }
  if (!hatali) metaYaz(db, 'surum', SURUM);
  const n = db.prepare('SELECT count(*) c FROM olay').get().c;
  db.close();
  console.log(`tara: ${dosyalar.length} dosya, ${okunan} okundu, ${hatali} hatali, ${n} skill olayi, ${aday} yeni ders adayi, ${((Date.now() - basla) / 1000).toFixed(1)} sn`);
  if (hatali) process.exitCode = 1;
}

// ---------- rapor / dersler ----------
function rapor(gun) {
  const db = dbAc();
  const sinir = new Date(Date.now() - gun * 864e5).toISOString();
  // devam ettirilen oturumlar satirlari kopyalar; (ts, skill) tek sayilir
  const satir = db.prepare(`SELECT skill, count(*) n, sum(sonuc='basarili') b, sum(hata>=2) h, sum(duzeltme>0) d, sum(kesinti>0) k, max(ts) son
    FROM (SELECT * FROM olay WHERE ts>=? GROUP BY ts, skill) GROUP BY skill ORDER BY n DESC, skill`).all(sinir);
  db.close();
  console.log(`# Skill raporu: son ${gun} gün (sezgisel ölçüm)`);
  if (!satir.length) console.log('Kayıt yok. Önce `tara` çalıştır.');
  else {
    console.log('skill | kullanım | başarı | hata≥2 | düzeltme | kesinti | son');
    for (const r of satir) console.log(`${r.skill} | ${r.n} | %${Math.round((100 * r.b) / r.n)} | ${r.h} | ${r.d} | ${r.k} | ${r.son.slice(0, 10)}`);
  }
  const zayif = satir.filter((r) => r.n >= 2 && r.b / r.n < 0.6).map((r) => r.skill);
  const kullanilan = new Set(satir.map((r) => r.skill));
  const bos = kuruluSkiller().filter((s) => !kullanilan.has(s));
  console.log(`\nBaşarı <%60 (≥2 kullanım): ${zayif.join(', ') || '-'}`);
  console.log(`Kurulu, kullanılmayan (${bos.length}): ${bos.join(', ') || '-'}`);
}

function dersler(skill) {
  if (skill) {
    try { console.log(gizle(fs.readFileSync(dersDosyasi(skill), 'utf8')).trimEnd()); }
    catch { console.log(`Ders yok: ${skill}`); }
    return;
  }
  let dosyalar = [];
  try { dosyalar = fs.readdirSync(DERSLER).filter((f) => f.endsWith('.md')).sort(); } catch { /* klasor yok */ }
  if (!dosyalar.length) return console.log('Ders yok.');
  console.log('skill | onaylı | aday');
  for (const f of dosyalar) {
    const t = fs.readFileSync(path.join(DERSLER, f), 'utf8');
    console.log(`${f.slice(0, -3).replace(/__/g, ':')} | ${(t.match(/^- \[/gm) || []).length} | ${(t.match(/^- A-/gm) || []).length}`);
  }
}

// ---------- oneri ----------
const DURAK = new Set(`ama amac artik aynen ayni bana bazi belki ben beni benim bile bir biraz isimize yarayacak yarayan yarayanlari birde birsey biz bize bizim boyle bu buna bunda bunlar bunlari bunu bunun burada butun cok cunku
da daha dahil de dedigim defa degil devam diger diye dogru en et eder edelim etsin evet gerek gerekiyorsa gerekli gibi gore halde hangi hani hem henuz hep hepsi hepsini her hic icin icinde iken ile ilgili ise ister
kadar kendi kez ki kim lazim mi mu nasil ne neden nedir nerede neler niye olabilir olacak olan olarak oldu oldugu olsun olur once onu onun orada oyle
sadece sana sanki sen seni senin simdi sey seyler sonra sonrasi su sunu tamam tane tum uzere var ve veya ya yada yani yap yapalim yaparak yapiyor yapildi yapsin yapti yaz yeni yer yine yok zaten
bak bakalim baktim bakar kontrol ekle olmus misin musun miyiz lutfen the and for with this that from you are not can all
http https www com net org tr users documents appdata local claude`.split(/\s+/));
const GENEL_ARAC = new Set(`ls cat grep rg find echo head tail sed awk sort wc cp mv rm mkdir pwd which sleep printf test true diff xargs touch chmod
git node python python3 py npm npx pip curl wc jq tee date du df stat file tr cut uniq basename dirname type
get-childitem get-content select-string select-object where-object foreach-object get-item test-path set-content out-file write-output write-host new-item remove-item copy-item get-command format-table measure-object set-location join-path convertfrom-json convertto-json start-sleep resolve-path get-date sort-object powershell pwsh bash sh cmd for if while foreach timeout`.split(/\s+/));

const kok = (s) => s.slice(0, 6);
function sozcukler(metin) {
  const m = new Map();
  const duz = sade(metin).replace(/https?:\/\/(?:www\.)?([a-z0-9-]+)\S*/g, ' $1 ').replace(/\*\*\*redacted\*\*\*|[a-z]:\\\S+/g, ' ');
  for (const s of duz.match(/[a-z][a-z0-9]{2,}/g) || []) {
    if (!DURAK.has(s) && !m.has(kok(s))) m.set(kok(s), s);
  }
  return m;
}

const ortusme = (a, b) => { let n = 0; for (const x of a) if (b.has(x)) n++; return n / Math.min(a.size, b.size); };

function istemKaliplari(satirlarDb) {
  const oturumlar = new Map();
  const gorulen = new Set();
  for (let r of satirlarDb) {
    // eski surumun kayitlarinda yapistirma etiketi kalmis olabilir
    r = { ...r, metin: r.metin.replace(/<\/?pasted_content[^>]*>?/g, ' ').trim() };
    if (OTOMATIK.test(r.metin)) continue;
    // ayni metin (otomasyon, kopyalanan oturum) tek sayilir
    const imza = sade(r.metin).slice(0, 120);
    if (gorulen.has(imza)) continue;
    gorulen.add(imza);
    let o = oturumlar.get(r.oturum);
    if (!o) oturumlar.set(r.oturum, (o = { soz: new Map(), ornek: [] }));
    for (const [k, v] of sozcukler(r.metin)) if (!o.soz.has(k)) o.soz.set(k, v);
    o.ornek.push(r);
  }
  const df = new Map();
  for (const o of oturumlar.values()) for (const k of o.soz.keys()) df.set(k, (df.get(k) || 0) + 1);
  const tavan = Math.max(5, oturumlar.size * 0.12);
  const ciftler = new Map();
  for (const [id, o] of oturumlar) {
    // cift ayni istemde gecmeli
    for (const r of o.ornek) {
      const k = [...sozcukler(r.metin).keys()].filter((x) => df.get(x) >= 3 && df.get(x) <= tavan).sort().slice(0, 40);
      for (let i = 0; i < k.length; i++) for (let j = i + 1; j < k.length; j++) {
        const c = k[i] + ' ' + k[j];
        if (!ciftler.has(c)) ciftler.set(c, new Set());
        ciftler.get(c).add(id);
      }
    }
  }
  const N = oturumlar.size;
  const sirali = [...ciftler].filter(([, s]) => s.size >= 3).map(([c, s]) => {
    const [a, b] = c.split(' ');
    const lift = Math.log((s.size * N) / (df.get(a) * df.get(b)));
    return { c, s, puan: s.size * lift };
  }).sort((x, y) => y.puan - x.puan || x.c.localeCompare(y.c));
  const secilen = [];
  for (const { c, s } of sirali) {
    if (secilen.some((p) => ortusme(p.s, s) > 0.4)) continue;
    const ids = [...s];
    const [a, b] = c.split(' ');
    const say = new Map();
    for (const id of ids) for (const k of oturumlar.get(id).soz.keys()) say.set(k, (say.get(k) || 0) + 1);
    const ek = [...say].filter(([k, n]) => k !== a && k !== b && n >= ids.length * 0.6 && df.get(k) <= tavan)
      .sort((x, y) => y[1] - x[1]).slice(0, 2).map(([k]) => k);
    const ad = [a, b, ...ek].map((k) => oturumlar.get(ids.find((id) => oturumlar.get(id).soz.has(k))).soz.get(k)).join(' ');
    const ornek = ids.map((id) => oturumlar.get(id).ornek.find((r) => { const m = sozcukler(r.metin); return m.has(a) && m.has(b); }))
      .filter(Boolean).sort((x, y) => y.ts.localeCompare(x.ts)).slice(0, 3);
    secilen.push({ tur: 'istem', ad, s, ornek });
  }
  return secilen.sort((x, y) => y.s.size - x.s.size);
}

function aracKaliplari(satirlarDb) {
  const oturumlar = new Map();
  for (const r of satirlarDb) {
    const ad = r.oge.slice(r.oge.indexOf(':') + 1);
    if (r.oge.startsWith('bash:') && (GENEL_ARAC.has(ad) || !/^[a-z][\w.-]+$/.test(ad))) continue;
    if (r.oge === 'ajan:general-purpose' || r.oge === 'mcp:t3-code' || r.oge.includes('context-mode')) continue;
    if (!oturumlar.has(r.oturum)) oturumlar.set(r.oturum, new Set());
    oturumlar.get(r.oturum).add(r.oge);
  }
  const df = new Map();
  const ciftler = new Map();
  for (const [id, o] of oturumlar) {
    const k = [...o].sort();
    for (let i = 0; i < k.length; i++) {
      df.set(k[i], (df.get(k[i]) || 0) + 1);
      for (let j = i + 1; j < k.length; j++) {
        const c = k[i] + ' + ' + k[j];
        if (!ciftler.has(c)) ciftler.set(c, new Set());
        ciftler.get(c).add(id);
      }
    }
  }
  const N = oturumlar.size;
  const sirali = [...ciftler].filter(([, s]) => s.size >= 3).map(([c, s]) => {
    const [a, b] = c.split(' + ');
    return { c, s, puan: s.size * Math.log((s.size * N) / (df.get(a) * df.get(b))) };
  }).sort((x, y) => y.puan - x.puan || x.c.localeCompare(y.c));
  const secilen = [];
  for (const { c, s } of sirali) {
    if (secilen.some((p) => ortusme(p.s, s) > 0.4)) continue;
    secilen.push({ tur: 'araç', ad: c, s, ornek: [] });
  }
  return secilen;
}

function oneri(n) {
  const db = dbAc();
  const istem = istemKaliplari(db.prepare('SELECT oturum,ts,proje,metin FROM istem ORDER BY ts, oturum, sira').all());
  const arac = aracKaliplari(db.prepare('SELECT oturum,oge FROM imza').all());
  // istem kaliplari isi anlatir; arac ciftleri listenin en fazla ucte biri
  const aracPayi = Math.min(arac.length, Math.floor(n / 3));
  const istemSecim = istem.slice(0, n - aracPayi);
  const adaylar = [...istemSecim, ...arac.slice(0, n - istemSecim.length)];
  const govde = ['# Skill adayları (ogrenen.js oneri, ' + new Date().toLocaleDateString('sv-SE') + ')', '',
    'Model çağrısız ön süzgeç: aynı tür istem ya da ayırt edici araç çifti ≥3 oturumda. Taslağı model yazar; kurulumdan önce kullanıcı onayı.'];
  for (const a of adaylar) {
    govde.push('', `## [${a.tur}] ${gizle(a.ad)} — ${a.s.size} oturum`);
    for (const r of a.ornek) govde.push(`- [${r.ts.slice(0, 10)} ${r.proje}] ${kirp(r.metin, 120)}`);
  }
  if (!adaylar.length) govde.push('', 'Aday yok. Önce `tara` çalıştır.');
  const metin = govde.join('\n') + '\n';
  fs.writeFileSync(path.join(OGRENEN, 'skill-adaylari.md'), metin);
  metaYaz(db, 'oneri', new Date().toISOString());
  db.close();
  console.log(metin.trimEnd());
}

// ---------- cozum agi kayit adaylari ----------
const HATA_SATIRI = /error|hata|failed|cannot|can't|not found|denied|exception|traceback|refused|timeout|stalled|exit code/i;
const YOK_SAY = /user doesn't want to (proceed|take this action)|Request interrupted/i;

// Degisken parcalari (yol, sayi, hex) atip hata metnini karsilastirilabilir anahtara indirger.
function hataAnahtari(satir) {
  return sade(satir)
    .replace(/[a-z]:[\/][^\s"']*|(?:\/[\w.@-]+){2,}/g, '<yol>')
    .replace(/0x[0-9a-f]+|\b[0-9a-f]{8,}\b/g, '<hex>')
    .replace(/\d+/g, '<n>')
    .replace(/\s+/g, ' ').trim().slice(0, 140);
}

// Imza: degisken parcalar disinda kalan en uzun duz metin parcasi (>= 8 karakter), yoksa bos.
function imzaOnerisi(satir) {
  const parcalar = gizle(satir).split(/\d+|[A-Za-z]:[\/]\S*|(?:\/[\w.@-]+){2,}|[|"`]/)
    .map((p) => p.replace(/\s+/g, ' ').trim()).filter((p) => p.length >= 8 && !p.includes('***'));
  return parcalar.sort((a, b) => b.length - a.length)[0] || '';
}

function hataSatiri(metin) {
  const satirlar = String(metin).split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !/^exit code \d+$/i.test(l));
  return satirlar.find((l) => HATA_SATIRI.test(l)) || satirlar[0] || '';
}

// Yazdirilan komut yapistirilip calistirilabilir: $ ` \ " ! gibi kabuk karakterleri hata metninden temizlenir.
const kabukGuvenli = (t) => String(t).replace(/["`]/g, "'").replace(/[$\\!]/g, ' ').replace(/\s+/g, ' ').trim();

function kayitAdayi(gun) {
  const sinir = Date.now() - gun * 86400000;
  const gruplar = new Map();
  for (const dosya of jsonlBul(PROJELER)) {
    let st;
    try { st = fs.statSync(dosya); } catch { continue; }
    if (st.mtimeMs < sinir) continue;
    const oturum = path.basename(dosya, '.jsonl');
    for (const satir of satirlar(dosya)) {
      if (!satir.includes('"is_error"')) continue;
      let j;
      try { j = JSON.parse(satir); } catch { continue; }
      const icerik = j && j.message && j.message.content;
      if (!Array.isArray(icerik)) continue;
      for (const b of icerik) {
        if (!b || b.type !== 'tool_result' || !b.is_error) continue;
        const metin = icerikMetni(b.content);
        if (!metin || YOK_SAY.test(metin)) continue;
        const ilk = hataSatiri(metin);
        const anahtar = hataAnahtari(ilk);
        if (anahtar.length < 8) continue;
        const g = gruplar.get(anahtar) || { sayi: 0, oturumlar: new Set(), ornek: ilk };
        g.sayi++;
        g.oturumlar.add(oturum);
        gruplar.set(anahtar, g);
      }
    }
  }
  const adaylar = [...gruplar.values()].filter((g) => g.sayi >= 2)
    .sort((a, b) => b.sayi - a.sayi || b.oturumlar.size - a.oturumlar.size).slice(0, 10);
  if (!adaylar.length) {
    console.log(`Son ${gun} günde tekrar eden hata metni yok.`);
    return;
  }
  console.log(`Son ${gun} günde tekrar eden hatalar (yalnız öneri, hiçbir şey yazılmadı; cozum.py ara ile önce kontrol et):
`);
  for (const g of adaylar) {
    const ornek = kabukGuvenli(kirp(g.ornek, 160));
    const imza = kabukGuvenli(imzaOnerisi(g.ornek));
    console.log(`# ${g.sayi} kez, ${g.oturumlar.size} oturum`);
    console.log(`cozum.py ekle --belirti "${ornek}" --imza "${imza}" --kok "" --cozum "" --alan genel
`);
  }
}

// ---------- giris ----------
function sayi(deger, varsayilan) {
  if (deger === undefined) return varsayilan;
  const n = Number(deger);
  if (!Number.isInteger(n) || n < 1) throw new Error(`geçersiz sayı: ${deger}`);
  return n;
}

function ana([komut, arg]) {
  if (komut === 'surum') return console.log(SURUM_NO);
  if (komut === 'tara') return tara();
  if (komut === 'rapor') return rapor(sayi(arg, 30));
  if (komut === 'dersler') return dersler(arg);
  if (komut === 'oneri') return oneri(sayi(arg, 6));
  if (komut === 'kayit-adayi') return kayitAdayi(sayi(arg, 14));
  console.error('kullanım: node ogrenen.js tara | rapor [gün] | dersler [skill] | oneri [n] | kayit-adayi [gün]');
  process.exitCode = 2;
}

if (require.main === module) {
  try { ana(process.argv.slice(2)); }
  catch (err) { console.error('ogrenen: ' + err.message); process.exitCode = 1; }
}
module.exports = { gizle, kirp, kullaniciMetni, alintisiz, kabukGuvenli, hataAnahtari, imzaOnerisi };

'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const BETIK = path.join(__dirname, 'ogrenen.js');
const SIR = 'ghp_' + 'a1B2c3D4e5'.repeat(3);
const ts = new Date().toISOString();

const kullanici = (content, ek = {}) => ({ type: 'user', timestamp: ts, cwd: 'C:\\x\\proje', message: { role: 'user', content }, ...ek });
const arac = (name, input) => ({ type: 'assistant', timestamp: ts, message: { role: 'assistant', content: [{ type: 'tool_use', id: 't', name, input }] } });
const hata = (m) => kullanici([{ type: 'tool_result', tool_use_id: 't', is_error: true, content: m }]);

function kur(t) {
  const ev = fs.mkdtempSync(path.join(os.tmpdir(), 'ogrenen-'));
  t.after(() => fs.rmSync(ev, { recursive: true, force: true }));
  const proje = path.join(ev, '.claude', 'projects', 'p');
  fs.mkdirSync(proje, { recursive: true });
  const yaz = (ad, kayitlar) => fs.writeFileSync(path.join(proje, ad + '.jsonl'), kayitlar.map((k) => JSON.stringify(k)).join('\n') + '\n{"type":"yarim');
  const kos = (...a) => {
    const r = spawnSync(process.execPath, [BETIK, ...a], { env: { ...process.env, HOME: ev, USERPROFILE: ev }, encoding: 'utf8' });
    assert.strictEqual(r.status, 0, r.stderr);
    return r.stdout;
  };
  return { ev, yaz, kos, oku: (...p) => fs.readFileSync(path.join(ev, '.claude', 'ogrenen', ...p), 'utf8') };
}

test('hata>=2, düzeltme ve kesinti sorunlu sayılır; sır yazılmaz; tara artımlıdır', (t) => {
  const { yaz, kos, oku, ev } = kur(t);
  yaz('s1', [kullanici('başla'), arac('Skill', { skill: 'a-skill' }), hata(`Exit 1 token=${SIR}`), hata('Exit 1'), kullanici('devam')]);
  yaz('s2', [arac('Skill', { skill: 'b-skill' }), kullanici('olmadı bu, tekrar bak')]);
  yaz('s3', [arac('Skill', { skill: 'c-skill' }), kullanici('[Request interrupted by user]')]);
  yaz('s4', [arac('Read', { file_path: 'C:\\u\\.claude\\skills\\d-skill\\SKILL.md' }), hata('tek hata'), kullanici('güzel')]);

  assert.match(kos('tara'), /4 dosya, 4 okundu, 0 hatali, 4 skill olayi, 3 yeni ders adayi/);
  const rapor = kos('rapor', '30');
  for (const ad of ['a-skill', 'b-skill', 'c-skill']) assert.match(rapor, new RegExp(`${ad} \\| 1 \\| %0 `));
  assert.match(rapor, /d-skill \| 1 \| %100 /);

  const ders = kos('dersler', 'a-skill');
  assert.match(ders, /## Adaylar\n- A-[0-9a-f]{6} \|/);
  assert.ok(ders.includes('***REDACTED***') && !ders.includes(SIR));
  assert.ok(!fs.readFileSync(path.join(ev, '.claude', 'ogrenen', 'ogrenen.db')).includes(SIR));

  assert.match(kos('tara'), /0 okundu, 0 hatali, 4 skill olayi, 0 yeni/);
  assert.strictEqual(oku('dersler', 'a-skill.md').match(/^- A-/gm).length, 1);
});

test('oneri tekrarlayan istemi bulur, örneği 120 karakterde keser, parolayı gizler', (t) => {
  const { yaz, kos, oku } = kur(t);
  const uzun = ' ayrıntı'.repeat(40);
  ['ocak', 'mart', 'nisan'].forEach((ay, i) => yaz('o' + i, [kullanici(`bülten duyurusu hazırla ${ay} parola=gizli123${uzun}`)]));
  for (let i = 0; i < 6; i++) yaz('x' + i, [kullanici(`farklı konu numara${i} kelime${i}`)]);
  yaz('t3', [kullanici('[T3 Code: the agent] bülten duyurusu hazırla')]);
  kos('tara');
  const cikti = kos('oneri', '6');
  assert.match(cikti, /\[istem\] .*(bulten|duyuru).* — 3 oturum/);
  assert.ok(!cikti.includes('gizli123'));
  for (const s of cikti.split('\n').filter((l) => l.startsWith('- ['))) assert.ok(s.replace(/^- \[[^\]]*\] /, '').length <= 120);
  assert.strictEqual(oku('skill-adaylari.md').trim(), cikti.trim());
});

test('var olan onaylı dersler korunur', (t) => {
  const { ev, yaz, kos, oku } = kur(t);
  const dizin = path.join(ev, '.claude', 'ogrenen', 'dersler');
  fs.mkdirSync(dizin, { recursive: true });
  fs.writeFileSync(path.join(dizin, 'a-skill.md'), '# DERSLER: a-skill\n\n## Onaylı\n- [kanıtlı] D-1 | korunur\n\n## Adaylar\n');
  yaz('s1', [arac('Skill', { skill: 'a-skill' }), hata('x yok'), hata('y yok')]);
  kos('tara');
  const t2 = oku('dersler', 'a-skill.md');
  assert.ok(t2.includes('- [kanıtlı] D-1 | korunur') && /^- A-/m.test(t2));
});

test('kayit-adayi: tekrar eden hatayı cozum.py ekle önerisine çevirir, tek seferlikleri ve sırları yazmaz', (t) => {
  const { yaz, kos, ev } = kur(t);
  yaz('k1', [arac('Bash', { command: 'x' }), hata('Exit code 1\ncontext.db schema is version 3, expected 4'), hata(`token=${SIR} Error: tek seferlik 77`)]);
  yaz('k2', [arac('Bash', { command: 'x' }), hata('Exit code 1\ncontext.db schema is version 5, expected 4'),
    hata("The user doesn't want to proceed with this tool use.")]);
  const cikti = kos('kayit-adayi', '7');
  assert.match(cikti, /# 2 kez, 2 oturum/);
  assert.match(cikti, /cozum\.py ekle --belirti "context\.db schema is version 3, expected 4" --imza "context\.db schema is version"/);
  assert.ok(!cikti.includes('tek seferlik') && !cikti.includes(SIR));
  assert.ok(!cikti.includes("doesn't want"));
  assert.ok(!fs.existsSync(path.join(ev, '.claude', 'ogrenen')), 'hiçbir şey yazılmamalı');
});

test('kayit-adayi: tekrar yoksa bunu söyler, geçersiz gün sayısı reddedilir', (t) => {
  const { yaz, kos, ev } = kur(t);
  yaz('k1', [arac('Bash', { command: 'x' }), hata('Exit code 1\nbirinci benzersiz hata metni')]);
  assert.match(kos('kayit-adayi'), /tekrar eden hata metni yok/);
  const r = spawnSync(process.execPath, [BETIK, 'kayit-adayi', '0'], { env: { ...process.env, HOME: ev, USERPROFILE: ev }, encoding: 'utf8' });
  assert.notStrictEqual(r.status, 0);
});

test('kullanıcı süzgeci: sistem hatırlatması ve ajan mesajı istem sayılmaz, alıntı düzeltme tetiklemez', () => {
  const m = require('./ogrenen.js');
  assert.strictEqual(m.kullaniciMetni('<task-notification>bitti</task-notification>'), '');
  assert.strictEqual(m.kullaniciMetni('<system-reminder>kural</system-reminder>'), '');
  assert.strictEqual(m.kullaniciMetni('merhaba <system-reminder>x</system-reminder>'), 'merhaba');
  assert.strictEqual(m.alintisiz('bak "yanlış yazmış" ve sonra\n> alıntı\n```\nkod\n```').replace(/\s+/g, ' ').trim(), 'bak ve sonra');
  assert.strictEqual(m.alintisiz('<pasted_content>uzun yapıştırma</pasted_content> yap'), '  yap'.replace(/^ /, ' '));
});

test('kabukGuvenli: yapıştırılan komutta kabuk genişlemesi olmaz; kirp sınırda bölünen anahtarı saklar', () => {
  const m = require('./ogrenen.js');
  const t = m.kabukGuvenli('hata $(rm -rf x) `id` "a" \ !');
  assert.ok(!/[$`\!"]/.test(t));
  const sinir = 'x'.repeat(3990) + ' ghp_' + 'a1B2c3D4e5'.repeat(3);
  assert.ok(!m.kirp(sinir, 5000).includes('ghp_a1B2'));
});

test('tara: düzeltme sözü alıntı içindeyse sorunlu sayılmaz', (t) => {
  const { yaz, kos } = kur(t);
  yaz('q1', [arac('Skill', { skill: 'q-skill' }), kullanici('hata mesajı: "olmadı yanlış" diye geldi, devam et')]);
  kos('tara');
  assert.match(kos('rapor', '30'), /q-skill \| 1 \| %100 /);
});

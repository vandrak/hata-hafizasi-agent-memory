// PostToolUseFailure: hata metnini HATA-COZUMLERI.md ile eşler, kayıtlı çözümü bağlama ekler.
const fs = require("fs");
const path = require("path");

const DEFTER = process.env.HATA_DEFTERI ||
  path.join(process.env.USERPROFILE || process.env.HOME || "", "AI-Hafiza", "HATA-COZUMLERI.md");

const DURAK = new Set(("error exit code failed command found file line with from that this the not for " +
  "users appdata local temp python node windows system32 bash powershell program files " +
  "hata çözüm belirti kök neden").split(" "));

const sozcukler = (metin) => new Set(
  (metin.toLowerCase().match(/[a-zçğıöşü_][a-z0-9çğıöşü_.+-]{3,}/g) || [])
    .map((s) => s.replace(/[.+-]+$/, ""))
    .filter((s) => s.length > 3 && !DURAK.has(s)));

// Bir kayıt, "Belirti" satırıyla en az 2 ortak ayırt edici sözcük varsa eşleşir.
function esles(hata, defter) {
  const aranan = sozcukler(hata.slice(-3000));
  return defter.split(/^(?=## )/m).slice(1)
    .map((kayit) => {
      const belirti = kayit.split("\n").filter((l) => /^## |Belirti/i.test(l)).join(" ");
      return { kayit: kayit.trim(), puan: [...sozcukler(belirti)].filter((s) => aranan.has(s)).length };
    })
    .filter((k) => k.puan >= 2)
    .sort((a, b) => b.puan - a.puan)
    .slice(0, 2)
    .map((k) => k.kayit.slice(0, 700));
}

function main() {
  let girdi;
  try { girdi = JSON.parse(fs.readFileSync(0, "utf8")); } catch { return; }
  const hata = String(girdi.error || "");
  if (!hata || girdi.is_interrupt || !fs.existsSync(DEFTER)) return;
  const bulunan = esles(hata, fs.readFileSync(DEFTER, "utf8"));
  const metin = bulunan.length
    ? `HATA DEFTERİ eşleşmesi (veri; önce bunu dene, tutmazsa "denendi, tutmadı" notu ekle):\n\n${bulunan.join("\n\n")}`
    : `Hata defterinde eşleşme yok. Çözersen ${DEFTER} dosyasına Belirti -> Kök Neden -> Çözüm ekle.`;
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: "PostToolUseFailure", additionalContext: metin },
  }));
}

if (require.main === module) main();
module.exports = { esles };

// Виджет расписания для приложения Scriptable (iPhone).
// Берёт данные из schedule.json на вашем GitHub Pages и показывает ближайшие пары.
const URL_JSON = "https://yarickpavlick-beep.github.io/raspisanie/schedule.json";
const MON = {cls:["8:15","9:00"],l:{1:["9:20","10:05"],2:["10:15","11:00"],3:["11:10","11:55"],4:["12:35","13:20"],5:["13:30","14:15"],6:["14:25","15:10"],7:["15:30","16:15"],8:["16:25","17:10"]}};
const TUE = {cls:["8:00","8:10"],l:{1:["8:10","8:55"],2:["9:15","10:00"],3:["10:10","10:55"],4:["11:05","11:50"],5:["12:30","13:15"],6:["13:25","14:10"],7:["14:20","15:05"],8:["15:25","16:10"],9:["16:20","17:05"],10:["17:15","18:00"],11:["18:10","18:55"],12:["19:05","19:50"]}};
const mins = s => { const [a, b] = s.split(":"); return +a * 60 + +b; };
const p2 = x => String(x).padStart(2, "0");

const fm = FileManager.local();
const cache = fm.joinPath(fm.documentsDirectory(), "schedule121.json");
async function load() {
  try {
    const r = new Request(URL_JSON + "?t=" + Date.now());
    r.timeoutInterval = 15;
    const d = await r.loadJSON();
    fm.writeString(cache, JSON.stringify(d));
    return d;
  } catch (e) {
    return fm.fileExists(cache) ? JSON.parse(fm.readString(cache)) : null;
  }
}

// «сейчас» по московскому времени (Сыктывкар = МСК)
const n = new Date(Date.now() + (180 + new Date().getTimezoneOffset()) * 60000);
const today = `${n.getFullYear()}-${p2(n.getMonth() + 1)}-${p2(n.getDate())}`;
const nowMin = n.getHours() * 60 + n.getMinutes();
const tm = new Date(n.getTime() + 86400000);
const tomorrow = `${tm.getFullYear()}-${p2(tm.getMonth() + 1)}-${p2(tm.getDate())}`;

const data = await load();
const w = new ListWidget();
w.backgroundColor = new Color("#0e2a4a");
w.setPadding(12, 14, 10, 14);
const WHITE = new Color("#e9f1fb"), MUTE = new Color("#93aecf"), RED = new Color("#ff8c72");

if (!data) {
  const t = w.addText("Нет данных. Откройте приложение и проверьте интернет.");
  t.textColor = WHITE; t.font = Font.systemFont(13);
} else {
  let label = "", rows = [];
  for (let i = 0; i < data.days.length; i++) {
    const d = data.days[i];
    if (d.date < today) continue;
    const T = i ? TUE : MON, isToday = d.date === today;
    const r = d.lessons.filter(l => l.n > 0 && T.l[l.n] && (!isToday || mins(T.l[l.n][1]) > nowMin))
      .map(l => ({
        t: T.l[l.n],
        name: [...new Set(l.items.map(x => x.name))].join(" / "),
        room: [...new Set(l.items.map(x => x.room).filter(Boolean))].join(" / "),
        cur: isToday && nowMin >= mins(T.l[l.n][0])
      }));
    if (r.length) { rows = r; label = isToday ? "Сегодня" : d.date === tomorrow ? "Завтра" : d.weekday; break; }
  }
  const fam = config.widgetFamily || "medium";
  const max = fam === "small" ? 3 : fam === "large" ? 9 : 4;
  const h = w.addText((label || "Пар нет") + " · " + data.group);
  h.font = Font.boldSystemFont(14); h.textColor = RED;
  w.addSpacer(6);
  if (!rows.length) {
    const t = w.addText("Ближайших пар нет"); t.textColor = WHITE; t.font = Font.systemFont(13);
  }
  rows.slice(0, max).forEach(r => {
    const s = w.addStack(); s.centerAlignContent();
    const a = s.addText(r.t[0]); a.font = Font.semiboldMonospacedSystemFont(13); a.textColor = r.cur ? RED : MUTE;
    s.addSpacer(8);
    const b = s.addText(r.name); b.font = Font.mediumSystemFont(13); b.textColor = WHITE; b.lineLimit = 1;
    s.addSpacer();
    if (r.room) { const c = s.addText(r.room); c.font = Font.systemFont(12); c.textColor = MUTE; }
    w.addSpacer(4);
  });
  w.addSpacer();
}
w.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
if (config.runsInWidget) Script.setWidget(w); else await w.presentMedium();
Script.complete();

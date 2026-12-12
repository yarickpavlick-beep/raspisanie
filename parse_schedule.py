#!/usr/bin/env python3
"""Скачивает расписание техникума, вырезает колонку нужной группы и пишет schedule.json.
Запуск:  python parse_schedule.py            (скачать с сайта)
         python parse_schedule.py --pdf f.pdf (разобрать локальный файл)"""
import argparse, datetime as dt, json, os, re, sys, urllib.request
from urllib.parse import urljoin
import pdfplumber

PAGE = "https://spt-11.gosuslugi.ru/svedeniya-ob-obrazovatelnoy-organizatsii/dokumenty/raspisanie-zanyatiy-s-01092026-po-04092026.html"
UA = {"User-Agent": "Mozilla/5.0 (compatible; schedule-bot)"}
ROOM = re.compile(r"^'?[\d/\-]+$|^с/р$")
TEACHER = re.compile(r"^[А-ЯЁ][а-яё\-]+ [А-ЯЁ]\.\s?[А-ЯЁ]?\.?")
WD = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница"]

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()

def strings(page):
    """Склеивает символы в строки в порядке потока PDF: длинный текст ячейки
    физически вылезает в соседние колонки, поэтому группируем по потоку, а не по позиции."""
    out, cur = [], []
    for c in page.chars:
        if cur:
            p = cur[-1]
            if abs(c["top"] - p["top"]) > 1 or c["x0"] < p["x0"] - 0.5 or c["x0"] > p["x1"] + 4:
                out.append(cur); cur = []
        cur.append(c)
    if cur: out.append(cur)
    res = []
    for s in out:
        t = "".join(ch["text"] for ch in s)
        k = 0
        m = re.match(r"^'?[\d/\-]+(?=[А-ЯЁа-яё])", t) or re.match(r"^.*\)\s?(?='?\d[\d/\-]*$)", t)
        if m: k = m.end()
        for part in ([s[:k], s[k:]] if k else [s]):
            txt = "".join(ch["text"] for ch in part).strip()
            if txt: res.append({"t": txt, "x": part[0]["x0"], "y": part[0]["top"]})
    return res

def parse_page(page, group):
    words = page.extract_words()
    heads = sorted((w["x0"], w["text"]) for w in words if w["top"] < 80 and re.fullmatch(r"\d{3}", w["text"]))
    idx = [i for i, h in enumerate(heads) if h[1] == group]
    if not idx: return None
    i = idx[0]; x0 = heads[i][0] - 2
    x1 = heads[i + 1][0] - 2 if i + 1 < len(heads) else x0 + (heads[i][0] - heads[i - 1][0] if i else 67)
    nums = sorted((w["top"], int(w["text"])) for w in words if 58 < w["x0"] < 69 and w["text"].isdigit())
    bands, day = [], -1
    for k, (y, n) in enumerate(nums):
        if n == 1: day += 1
        end = nums[k + 1][0] - 3 if k + 1 < len(nums) and nums[k + 1][1] != 1 else y + 11
        if k + 1 < len(nums) and nums[k + 1][1] == 1: end = y + 11
        bands.append((day, n, y - 3, end))
    top_y = nums[0][0] - 3
    bands.insert(0, (0, 0, top_y - 8, top_y))  # строка «Классный час» (понедельник)
    ss = [s for s in strings(page) if x0 <= s["x"] < x1]
    res = {}
    for d, n, ya, yb in bands:
        row = [s for s in ss if ya <= s["y"] < yb]
        discs = sorted((s for s in row if s["t"] and not ROOM.match(s["t"]) and not (TEACHER.match(s["t"]) and s["y"] > ya + 4)), key=lambda s: s["x"])
        rooms = [s for s in row if ROOM.match(s["t"])]
        items = []
        for ds in discs:
            if n and ds["y"] > ya + 6: continue  # вторая строка ячейки — это преподаватель
            nxt = [e["x"] for e in discs if e["x"] > ds["x"] + 1 and abs(e["y"] - ds["y"]) < 2]
            lim = min(nxt) if nxt else 1e9
            teacher = " ".join(t["t"] for t in sorted(row, key=lambda s: s["x"]) if abs(t["x"] - ds["x"]) < 2 and t["y"] > ds["y"] + 3 and TEACHER.match(t["t"]))
            room = next((r["t"].lstrip("'") for r in sorted(rooms, key=lambda s: s["x"]) if ds["x"] < r["x"] < lim), "")
            name, sr = re.sub(r"\s*с/р$", "", ds["t"]), ds["t"].endswith("с/р") or room == "с/р"
            pg = re.search(r"\((\d) ?п/г\)", name)
            items.append({"name": re.sub(r"\s*\(\d ?п/г\)", "", name).strip(), "pg": int(pg[1]) if pg else 0,
                          "teacher": teacher, "room": "" if room == "с/р" else room, "selfstudy": sr})
        if items: res.setdefault(d, {})[n] = items
    return res

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pdf"); ap.add_argument("--group", default=os.environ.get("GROUP", "121"))
    ap.add_argument("--out", default="schedule.json"); a = ap.parse_args()
    repl, src = [], None
    if a.pdf: pdf_path = a.pdf
    else:
        html = get(PAGE).decode("utf-8", "ignore")
        links = re.findall(r'href="([^"]+\.pdf)"', html)
        main_pdf = next((l for l in links if "Raspisanie" in l), None)
        if not main_pdf: sys.exit("PDF с расписанием не найден на странице")
        src = urljoin(PAGE, main_pdf); pdf_path = "/tmp/week.pdf"; open(pdf_path, "wb").write(get(src))
        for l in dict.fromkeys(links):
            m = re.search(r"Zamena_zanyatiy_na_(\d\d)\.(\d\d)\.(\d{4})", l)
            if m: repl.append({"date": f"{m[3]}-{m[2]}-{m[1]}", "url": urljoin(PAGE, l), "extra": "dopolnitel" in l})
    with pdfplumber.open(pdf_path) as pdf:
        m = re.search(r"(\d\d)\.(\d\d)\.(\d{4})-(\d\d)\.(\d\d)\.(\d{4})", pdf.pages[0].extract_text() or "")
        start = dt.date(int(m[3]), int(m[2]), int(m[1]))
        found = next((r for r in (parse_page(p, a.group) for p in pdf.pages) if r), None)
    if found is None: sys.exit(f"Группа {a.group} не найдена в PDF")
    days = []
    for i in range(5):
        lessons = [{"n": n, "items": it} for n, it in sorted(found.get(i, {}).items())]
        days.append({"date": (start + dt.timedelta(days=i)).isoformat(), "weekday": WD[i], "lessons": lessons})
    out = {"group": a.group, "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "source": src, "days": days, "replacements": repl}
    try:  # если ничего не изменилось, не трогаем файл (чтобы не плодить коммиты)
        old = json.load(open(a.out))
        if {**old, "updated": ""} == {**out, "updated": ""}: out["updated"] = old["updated"]
    except Exception: pass
    json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
    print("ok:", a.out, sum(len(d["lessons"]) for d in days), "пар")

if __name__ == "__main__":
    main()

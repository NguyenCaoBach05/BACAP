"""
Theo doi ETA/ETD/ATA/ATD cua HJNC (Busan New Port).

Chay:  python collect.py          lay lich moi roi tao lai file Excel
       python collect.py --excel  chi tao lai file Excel tu du lieu da luu

data/history.csv        du lieu goc, CHI GHI THEM: moi khi mot tau co gi doi thi them mot dong
data/runs.csv           moi lan chay mot dong
HJNC_ETA_ATA.xlsx       ket qua, tao lai sau moi lan chay (dung sua tay trong file nay)

Cach hieu so lieu tren trang HJNC (cot ten ATA/ATD nhung nghia doi theo trang thai):
  status plan : cot ATA = gio cap ben du kien  -> ETA ;  cot ATD = gio roi du kien -> ETD
  status work : cot ATA = gio cap ben that     -> ATA ;  cot ATD van la du kien    -> ETD
  status done : cot ATD                        -> ATD (thuong tron gio)
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
HISTORY = os.path.join(HERE, "data", "history.csv")
RUNS = os.path.join(HERE, "data", "runs.csv")
EXCEL = os.path.join(HERE, "HJNC_ETA_ATA.xlsx")

# ============================ CAU HINH ============================
INITIAL_DAYS = 5     # Initial ETA/ETD = lan dau thay tau khi ETA con cach toi da 5 ngay
DAYS_BACK = 5        # lay ca tau da xong trong 5 ngay gan nhat, de kip ghi ATD
END_DATE = "2027-03-05"   # ngay thu thap cuoi cung
DAYS_AHEAD = 14      # lay xa hon 5 ngay de van theo duoc tau bi doi lich ra xa
# ==================================================================

BASE = "https://www.hjnc.co.kr/esvc/vessel/"
HEADERS = {"User-Agent": "Mozilla/5.0 (student research; BACAP project)"}
KST = timezone(timedelta(hours=9))
FMT = "%Y-%m-%d %H:%M"

# cot luu -> ten truong cua HJNC
FIELDS = {"status": "STATUS", "ata_col": "ATA", "atd_col": "ATD", "work_start": "ATW", "work_end": "ATC",
          "berth": "BERTH_NO", "dis": "DIS_QTY", "load": "LOAD_QTY", "shift": "SHIFT_QTY",
          "name": "VSL_NM", "operator": "PTNR_CODE", "service": "OUT_LANE"}
# chart_from/chart_to: vi tri tren truc cau cang cua Chart, tinh bang pixel (doi ra met bang M_PER_PX)
CHART = ["loa_m", "cranes", "bollards", "chart_from", "chart_to"]
M_PER_PX = 1.5       # do tu 99 luot tau: (chart_to - chart_from) / LOA = 2/3 pixel moi met
QUAY_M = 1100        # e-service.hjnc.co.kr/terminal/facility: 1.1 km
TRACKED = list(FIELDS) + CHART
COLS = ["seen_at", "event", "voy_no"] + TRACKED      # event: new / change / window / gone
RUN_COLS = ["run_at", "voyages", "new", "changed", "gone", "chart"]


def dt(s):
    return datetime.strptime(s[:16], FMT) if s else None


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def append_csv(path, cols, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8-sig" if is_new else "utf-8", newline="") as f:
        w = csv.DictWriter(f, cols)
        if is_new:
            w.writeheader()
        w.writerows(rows)


# ------------------------------- lay du lieu -------------------------------
def parse_list(payload):
    rows = payload.get("stringContent") or payload.get("content") or []
    rows = json.loads(rows) if isinstance(rows, str) else rows
    total = int(payload.get("total") or 0)
    if not rows or len(rows) < total:
        raise RuntimeError(f"trang List tra ve {len(rows)}/{total} chuyen, khong du")
    out = {}
    for r in rows:
        if r.get("STATUS") not in ("plan", "work", "done"):
            raise RuntimeError(f"trang thai la: {r.get('STATUS')!r} ({r.get('VOY_NO')})")
        out[r["VOY_NO"]] = {c: str(r.get(k) if r.get(k) is not None else "").strip() for c, k in FIELDS.items()}
    return out


def parse_chart(html):
    """Tra ve {ma ngan nhu 'OEDW-0001': {'name', 'loa_m', 'cranes'}}."""
    out = {}
    for code, body in re.findall(r'<tr class="testTr" data-voy-no="([A-Z0-9]+-\d+)-?"\s*>(.*?)</tr>', html, re.S):
        cells = [re.sub(r"<[^>]+>|\s+", " ", c).strip() for c in re.findall(r"<td.*?>(.*?)</td>", body, re.S)]
        m = re.match(r"([\d.]+)/", cells[4]) if len(cells) > 4 else None
        out[code] = {"name": cells[2] if len(cells) > 2 else "", "loa_m": m.group(1) if m else "",
                     "bollards": cells[5].strip("() ") if len(cells) > 5 else ""}
    for code, body in re.findall(r'<div class="berth-chart[^>]*?data-voy-no="([A-Z0-9]+-\d+)-?"(.*?)</table>', html, re.S):
        m = re.search(r">\s*\d*\s*\((\d+)G\)", body)
        pos = [re.search(rf'\b{k}="(\d+)"', body) for k in ("frompos", "topos")]
        if code in out:
            out[code]["cranes"] = m.group(1) if m else ""
            if all(pos):
                out[code]["chart_from"], out[code]["chart_to"] = (x.group(1) for x in pos)
    return out


def add_chart(voyages, chart, day):
    """Ghep LOA va so cau. Ma ngan khong co nam, nen neu trung thi lay chuyen gan ngay cua bieu do nhat."""
    for code, info in chart.items():
        cand = [v for v, r in voyages.items()
                if v.split("-")[0] + "-" + v.split("-")[-1] == code and r["name"] == info["name"] and r["ata_col"]]
        if cand:
            v = min(cand, key=lambda v: abs(dt(voyages[v]["ata_col"]) - day))
            for c in CHART:
                voyages[v][c] = info.get(c) or voyages[v].get(c, "")


def fetch(now):
    import requests
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(BASE + "berthScheduleT?lang=en", timeout=40)
    # dateType de trong thi HJNC moi dung dung startDate/endDate; de "week" thi no chi tra 7 ngay
    r = s.get(BASE + "berthScheduleT/data", timeout=40, params={
        "startDate": (now - timedelta(days=DAYS_BACK)).strftime("%Y-%m-%d"),
        "endDate": (now + timedelta(days=DAYS_AHEAD)).strftime("%Y-%m-%d"),
        "sort": "ETB", "dateType": "", "route": "", "oper": "", "amount": 1000, "page": 1})
    r.raise_for_status()
    voyages = parse_list(r.json())
    ok = 0
    for add in (0, 6):                       # moi trang Chart hien 7 ngay, bat dau tu hom truoc
        try:
            time.sleep(2)
            day = now + timedelta(days=add)
            r = s.post(BASE + "berthScheduleG", timeout=40, data={
                "searchDate": day.strftime("%Y-%m-%d"), "mstOpr": "", "chkShape": "rectangle"})
            r.raise_for_status()
            chart = parse_chart(r.text)
            if not chart:
                raise RuntimeError("khong doc duoc tau nao")
            add_chart(voyages, chart, day)
            ok += 1
        except Exception as e:               # thieu Chart thi van giu duoc ETA/ATA
            print(f"[Chart +{add} ngay] LOI: {e}")
    return voyages, f"{ok}/2"


# ------------------------------- so voi lan truoc -------------------------------
def in_window(r):
    """Dong nay la luc tau con Planned va ETA con cach toi da INITIAL_DAYS ngay."""
    return r["status"] == "plan" and (dt(r["ata_col"]).date() - dt(r["seen_at"]).date()).days <= INITIAL_DAYS


def diff(history, voyages, now):
    last = {r["voy_no"]: r for r in history}
    marked = {r["voy_no"] for r in history if in_window(r)}
    seen, rows = now.strftime(FMT), []
    for v, r in voyages.items():
        old = last.get(v)
        new = {c: r.get(c, "") for c in TRACKED}
        if old:
            for c in CHART:                  # Chart khong hien tau nay thi giu so cu
                new[c] = new[c] or old[c]
        if old is None or old["event"] == "gone" or any(new[c] != old[c] for c in TRACKED):
            rows.append({"seen_at": seen, "event": "change" if old else "new", "voy_no": v, **new})
        elif v not in marked and in_window({"seen_at": seen, **new}):
            # lich khong doi nhung tau vua buoc vao moc 5 ngay: van ghi mot dong de lam Initial
            rows.append({"seen_at": seen, "event": "window", "voy_no": v, **new})
    # tau dang Planned ma bien mat khoi trang, trong khi gio cu van nam trong khoang ngay da hoi
    lo = datetime.combine((now - timedelta(days=DAYS_BACK)).date(), datetime.min.time())
    hi = datetime.combine((now + timedelta(days=DAYS_AHEAD)).date(), datetime.min.time())
    for v, old in last.items():
        if v not in voyages and old["event"] != "gone" and old["status"] == "plan" and lo <= dt(old["ata_col"]) < hi:
            rows.append({**old, "seen_at": seen, "event": "gone"})
    return rows


# ------------------------------- tom tat tung tau -------------------------------
def steps(obs, col):
    """Cac gia tri khac nhau lien tiep: [(gio thay, gia tri), ...]."""
    out = []
    for r in obs:
        if r[col] and (not out or out[-1][1] != r[col]):
            out.append((r["seen_at"], r[col]))
    return out


def summarize(history):
    if not history:
        return []
    first_run = min(r["seen_at"] for r in history)
    by = {}
    for r in history:
        by.setdefault(r["voy_no"], []).append(r)
    out = []
    for v, obs in by.items():
        if obs[0]["seen_at"] == first_run and obs[0]["status"] != "plan":
            continue                         # da cap ben truoc khi bat dau theo doi
        live = [r for r in obs if r["event"] != "gone"]
        cur, notes = obs[-1], []
        plan = [r for r in live if r["status"] == "plan"]
        work = [r for r in live if r["status"] == "work"]
        done = [r for r in live if r["status"] == "done"]
        # moc Initial: lan dau thay tau khi ETA con cach <= INITIAL_DAYS ngay
        start = next((r for r in plan if in_window(r)), None)
        # truong hop hiem: tau con xa hon 5 ngay o lan cuoi cung con Planned, roi da cap ben
        if start is None and plan and (work or done):
            start = plan[-1]
        if start is None and not (work or done):
            continue                         # con xa hon 5 ngay, chua dua vao bang
        before_work = plan[plan.index(start):] if start else []
        eta = steps(before_work, "ata_col")
        etd = steps(before_work + work, "atd_col")          # ETD con doi ca khi dang lam hang
        if not eta:
            notes.append("Không kịp thấy lúc Planned, nên không có ETA")

        ata = atd = ""
        w, d = steps(work, "ata_col"), steps(done, "ata_col")
        if w:
            ata = w[-1][1]
            if len(w) > 1:
                notes.append("ATA lúc Working có đổi: " + " → ".join(x for _, x in w))
            if d and d[-1][1] != ata:
                notes.append(f"ATA khác nhau: Completion hiện {d[-1][1]}")
        elif d:
            ata = d[-1][1]
            notes.append("Không kịp thấy lúc Working, ATA lấy từ Completion")
        x = steps(done, "atd_col")
        if x:
            atd = x[-1][1]
            if len(x) > 1:
                notes.append("ATD lúc Completion có đổi: " + " → ".join(t for _, t in x))
        if cur["event"] == "gone":
            notes.append(f"Không còn trên lịch HJNC từ {cur['seen_at']}")
        out.append({"voy": v, "cur": cur, "start": start, "eta": eta, "etd": etd, "ata": ata, "atd": atd,
                    "notes": "\n".join(notes)})
    return sorted(out, key=lambda r: r["ata"] or r["eta"][-1][1])


def metres(px):
    return round(float(px) * M_PER_PX, 1) if px else None


# ------------------------------- Excel -------------------------------
def write_excel(history, runs):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L

    ships = summarize(history)
    wb = Workbook()
    head, wrap = PatternFill("solid", fgColor="1F4E78"), Alignment(vertical="top", wrap_text=True)
    colour = {"Planned": "DDEBF7", "Working": "FCE4B6", "Completion": "D5E8D0", "Not listed": "D9D9D9"}

    def sheet(ws, heads, widths, freeze):
        ws.append(heads)
        for i, w in enumerate(widths, 1):
            c = ws.cell(1, i)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws.column_dimensions[L(i)].width = w
        ws.row_dimensions[1].height = 32
        ws.freeze_panes = freeze

    def num(s):
        try:
            x = float(s)
            return int(x) if x == int(x) else x
        except ValueError:
            return None

    def chain(st):                           # cac lan doi sau Initial, moi lan mot dong
        return "\n".join(f"{x} (seen {t[5:]})" for t, x in st[1:]) or None

    ws = wb.active
    ws.title = "Vessels"
    H = ["Voyage", "Vessel", "Operator", "Service", "Status", "Berth", "LOA (m)", "Position from (m)", "Position to (m)", "Cranes",
         "Discharge", "Load", "Shift", "Total moves", "First recorded",
         "Initial ETA", "Adjusted ETA", "ETA changes", "Final ETA", "ATA", "ATA − Initial ETA (h)", "ATA − Final ETA (h)",
         "Initial ETD", "Adjusted ETD", "ETD changes", "Final ETD", "ATD", "ATD − Initial ETD (h)", "ATD − Final ETD (h)",
         "Work start", "Work end", "Note"]
    sheet(ws, H, [17, 22, 9, 9, 12, 7, 8, 10, 10, 8, 10, 8, 7, 9, 16, 16, 32, 9, 16, 16, 12, 12,
                  16, 32, 9, 16, 16, 12, 12, 16, 16, 48], "C2")
    at = {h: i for i, h in enumerate(H, 1)}
    for n, s in enumerate(ships, 2):
        c = s["cur"]
        status = "Not listed" if c["event"] == "gone" else {"plan": "Planned", "work": "Working", "done": "Completion"}[c["status"]]
        row = {"Voyage": s["voy"], "Vessel": c["name"], "Operator": c["operator"], "Service": c["service"],
               "Status": status, "Berth": c["berth"], "LOA (m)": num(c["loa_m"]), "Cranes": num(c["cranes"]),
               "Position from (m)": metres(c["chart_from"]), "Position to (m)": metres(c["chart_to"]),
               "Discharge": num(c["dis"]), "Load": num(c["load"]), "Shift": num(c["shift"]),
               "Total moves": f"=SUM({L(at['Discharge'])}{n}:{L(at['Shift'])}{n})", "First recorded": dt(s["start"]["seen_at"]) if s["start"] else None,
               "ATA": dt(s["ata"]), "ATD": dt(s["atd"]), "Work start": dt(c["work_start"]), "Work end": dt(c["work_end"]),
               "Note": s["notes"] or None}
        for k, key in (("ETA", "eta"), ("ETD", "etd")):
            st = s[key]
            if st:
                row.update({f"Initial {k}": dt(st[0][1]), f"Adjusted {k}": chain(st),
                            f"{k} changes": len(st) - 1, f"Final {k}": dt(st[-1][1])})
        for a, e in (("ATA", "ETA"), ("ATD", "ETD")):
            for w in ("Initial", "Final"):
                A, B = f"{L(at[a])}{n}", f"{L(at[f'{w} {e}'])}{n}"
                row[f"{a} − {w} {e} (h)"] = f'=IF(OR({A}="",{B}=""),"",ROUND(({A}-{B})*24,1))'
        for h, x in row.items():
            cell = ws.cell(n, at[h], x)
            if isinstance(x, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm"
        for i in range(1, len(H) + 1):
            ws.cell(n, i).alignment = wrap
        ws.cell(n, at["Status"]).fill = PatternFill("solid", fgColor=colour[status])
    ws.auto_filter.ref = f"A1:{L(len(H))}{max(len(ships) + 1, 2)}"

    wc = wb.create_sheet("Changes")          # moi lan doi ETA/ETD mot dong, dung de ve bieu do va tinh phan bo
    sheet(wc, ["Voyage", "Vessel", "Type", "Seen at", "Old time", "New time", "Shift (h)", "Hours before old time"],
          [17, 22, 8, 17, 17, 17, 10, 14], "A2")
    n = 2
    for s in ships:
        for k, key in (("ETA", "eta"), ("ETD", "etd")):
            for (_, old), (t, new) in zip(s[key], s[key][1:]):
                wc.append([s["voy"], s["cur"]["name"], k, dt(t), dt(old), dt(new),
                           f"=ROUND((F{n}-E{n})*24,1)", f"=ROUND((E{n}-D{n})*24,1)"])
                for i in (4, 5, 6):
                    wc.cell(n, i).number_format = "yyyy-mm-dd hh:mm"
                n += 1
    wc.auto_filter.ref = f"A1:H{max(n - 1, 2)}"

    wr = wb.create_sheet("Runs")
    sheet(wr, ["Run at (KST)", "Voyages read", "New", "Changed", "Gone", "Chart pages read"], [18, 14, 8, 10, 8, 16], "A2")
    for r in runs:
        wr.append([dt(r["run_at"])] + [int(r[c]) for c in RUN_COLS[1:5]] + [r["chart"]])
        wr.cell(wr.max_row, 1).number_format = "yyyy-mm-dd hh:mm"

    wn = wb.create_sheet("Notes")
    for line in [
        "Nguồn: HJNC, Berth Schedule List và Berth Schedule Chart (www.hjnc.co.kr). Mọi giờ là giờ Hàn Quốc.",
        "File này được tạo lại sau mỗi lần chạy, đừng sửa tay. Dữ liệu gốc: BACAP_27/hjnc_eta/data/history.csv.",
        f"Initial ETA/ETD: giờ dự kiến ở lần đầu ghi nhận tàu khi ETA còn cách tối đa {INITIAL_DAYS} ngày. Cột First recorded cho biết lần ghi nhận đó là lúc nào.",
        "Adjusted ETA/ETD: mọi lần giờ dự kiến đổi sau Initial, kèm lúc phát hiện (seen). Lấy 6 giờ một lần, nên lúc đổi thật có thể sớm hơn tới khoảng 6 giờ.",
        "Final ETA: giờ dự kiến cuối cùng khi tàu còn Planned. Final ETD: giờ rời dự kiến cuối cùng trước khi Completion.",
        "ATA: giờ hiển thị lúc Working. Nếu Completion hiện giờ khác thì ghi ở cột Note.",
        "ATD: giờ hiển thị lúc Completion. HJNC thường để tròn giờ, nên giờ rời thật có thể lệch. Work end là giờ xong làm hàng, chính xác tới phút.",
        "LƯU Ý: giờ Planned của HJNC là giờ CẬP BẾN dự kiến (trùng với ETB trong dữ liệu của trang), không phải giờ tàu tới khu neo.",
        f"Position: vị trí đọc từ trang Chart rồi đổi ra mét (1 pixel = {M_PER_PX} m, suy ra bằng cách so độ dài hình với LOA). Mốc 0 là mép trên của Chart, phía bến #04. Vị trí lớn hơn {QUAY_M} m là tàu nằm ở hàng OT (cảng khác).",
        "Cranes: số đứng trước chữ G trên trang Chart, hiểu là số cẩu bờ (trang không giải thích ký hiệu này).",
    ]:
        wn.append([line])
        wn.cell(wn.max_row, 1).alignment = wrap
    wn.column_dimensions["A"].width = 120
    wb.save(EXCEL)
    return len(ships)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", action="store_true", help="chi tao lai Excel")
    a = ap.parse_args()
    history = read_csv(HISTORY)
    if not a.excel:
        now = datetime.now(KST).replace(tzinfo=None, second=0, microsecond=0)
        if now.strftime("%Y-%m-%d") > END_DATE:
            print(f"Da qua ngay {END_DATE}, dung thu thap.")
            return
        voyages, chart = fetch(now)
        rows = diff(history, voyages, now)
        append_csv(HISTORY, COLS, rows)
        k = {e: sum(r["event"] == e for r in rows) for e in ("new", "change", "gone")}
        append_csv(RUNS, RUN_COLS, [{"run_at": now.strftime(FMT), "voyages": len(voyages), "new": k["new"],
                                    "changed": k["change"], "gone": k["gone"], "chart": chart}])
        history = read_csv(HISTORY)
        print(f"{now:%Y-%m-%d %H:%M} KST: doc {len(voyages)} chuyen, moi {k['new']}, doi {k['change']}, mat {k['gone']}, Chart {chart}")
    n = write_excel(history, read_csv(RUNS))
    print(f"Excel: {n} tau -> {os.path.basename(EXCEL)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

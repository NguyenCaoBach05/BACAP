"""
Lay lich cua HJNC trong mot giai doan de so voi mo hinh.

    python extract.py --from 2027-01-13 --to 2027-01-20

Giai doan tinh tu 00:00 ngay --from toi 00:00 ngay --to. Ket qua: HJNC_<from>_<to>.xlsx
  Plan at start   lich HJNC du dinh, dung theo nhung gi ho biet luc bat dau giai doan
  Actual          lich da xay ra that
  ETA by day      moi tau mot dong, moi ngay mot cot: ETA doi the nao theo thoi gian
  ETD by day      nhu tren, cho ETD
  Daily schedule  toan bo lich nhu ho thay vao 00:00 moi ngay
Tau duoc lay: ETA (hoac ATA) nam trong giai doan, cong voi tau dang do luc bat dau.
Chi doc du lieu da luu, khong len mang.
"""
import argparse
import os
import sys
from datetime import datetime, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

import collect as C

DAYS_BEFORE = 6      # xem lich tu truoc giai doan may ngay
DAYS_AFTER = 6       # ... va toi sau giai doan may ngay
NAMES = {"plan": "Planned", "work": "Working", "done": "Completion"}


def as_of(history, t):
    """Lich nhu HJNC hien tai thoi diem t: dong moi nhat cua moi tau tinh toi t (bo tau da mat khoi lich)."""
    last = {}
    for r in history:
        if C.dt(r["seen_at"]) <= t:
            last[r["voy_no"]] = r
    return {v: r for v, r in last.items() if r["event"] != "gone"}


def in_port(r, t):
    return r["status"] != "plan" and C.dt(r["ata_col"]) < t < C.dt(r["atd_col"])


def pick(schedule, a, b):
    """{ma chuyen: 'In period' hoac 'At berth at start'}"""
    out = {}
    for v, r in schedule.items():
        if a <= C.dt(r["ata_col"]) < b:
            out[v] = "In period"
        elif in_port(r, a):
            out[v] = "At berth at start"
    return out


def build(history, runs, a, b, path):
    times = [C.dt(r["run_at"]) for r in runs]
    before = [t for t in times if t <= a]
    if not before:
        raise SystemExit(f"Chua co du lieu truoc {a:%Y-%m-%d}: lan thu thap dau tien la {min(times):%Y-%m-%d %H:%M}" if times
                         else "Chua co du lieu nao, can git pull truoc")
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(name, heads, widths, freeze):
        ws = wb.create_sheet(name)
        ws.append(heads)
        for i, w in enumerate(widths, 1):
            c = ws.cell(1, i)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws.column_dimensions[L(i)].width = w
        ws.row_dimensions[1].height = 32
        ws.freeze_panes = freeze
        return ws

    def put(ws, row):
        ws.append(row)
        for c in ws[ws.max_row]:
            if isinstance(c.value, datetime):
                c.number_format = "yyyy-mm-dd hh:mm"

    def num(s):
        return float(s) if s else None

    def info(v, r):
        return [v, r["name"], num(r["loa_m"]), num(r["dis"]), num(r["load"]), num(r["shift"]), num(r["cranes"]),
                C.metres(r["chart_from"]), C.metres(r["chart_to"])]

    H = ["Voyage", "Vessel", "LOA (m)", "Discharge", "Load", "Shift", "Cranes", "Position from (m)", "Position to (m)"]
    W = [17, 22, 8, 10, 8, 7, 8, 11, 11]

    def period_sheet(name, sched, group, start, end, blank_end):
        ws = sheet(name, H + ["Group", "Status", start, end, "Time at berth (h)"], W + [18, 12, 17, 17, 12], "C2")
        for v in sorted(group, key=lambda v: sched[v]["ata_col"]):
            r, n = sched[v], ws.max_row + 1
            put(ws, info(v, r) + [group[v], NAMES[r["status"]], C.dt(r["ata_col"]),
                                  None if blank_end(r) else C.dt(r["atd_col"]),
                                  f'=IF(M{n}="","",ROUND((M{n}-L{n})*24,1))'])
        n = ws.max_row
        ws.append([])
        ws.append(["Total, In period only"] + [None] * 12 + [f'=SUMIF(J2:J{n},"In period",N2:N{n})'])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)

    plan = as_of(history, a)
    gp = pick(plan, a, b)
    period_sheet("Plan at start", plan, gp, "ETA (or ATA)", "ETD", lambda r: False)
    now = as_of(history, max(times))
    real = {v: r for v, r in now.items() if r["status"] != "plan"}
    ga = pick(real, a, b)
    period_sheet("Actual", real, ga, "ATA", "ATD", lambda r: r["status"] != "done")

    days = [a + timedelta(days=i) for i in range(-DAYS_BEFORE, (b - a).days + DAYS_AFTER + 1)]
    days = [d for d in days if min(times) <= d <= max(times)]
    daily = {d: as_of(history, d) for d in days}
    ships = set(gp) | set(ga)
    for d in days:                       # ca tau tung duoc xep vao giai doan roi bi doi ra ngoai
        ships |= {v for v, r in daily[d].items() if a <= C.dt(r["ata_col"]) < b}
    name = {v: next(r["name"] for r in history if r["voy_no"] == v) for v in ships}
    order = sorted(ships, key=lambda v: next(r["ata_col"] for r in reversed(history) if r["voy_no"] == v))

    red = PatternFill("solid", fgColor="FCE4B6")
    for k, col, real_from in (("ETA", "ata_col", ("work", "done")), ("ETD", "atd_col", ("done",))):
        ws = sheet(f"{k} by day", ["Voyage", "Vessel"] + [f"{d:%m-%d} 00:00" for d in days], [17, 22] + [17] * len(days), "C2")
        for v in order:
            vals = [daily[d].get(v) for d in days]
            put(ws, [v, name[v]] + [C.dt(r[col]) if r else None for r in vals])
            prev = None
            for i, r in enumerate(vals, 3):
                if r:
                    c = ws.cell(ws.max_row, i)
                    if r["status"] in real_from:
                        c.font = Font(bold=True)
                    if prev and prev != r[col]:
                        c.fill = red
                    prev = r[col]

    ws = sheet("Daily schedule", ["Schedule as of"] + H + ["Status", "ETA (or ATA)", "ETD (or ATD)"], [17] + W + [12, 17, 17], "D2")
    for d in days:
        for v in order:
            r = daily[d].get(v)
            if r:
                put(ws, [d] + info(v, r) + [NAMES[r["status"]], C.dt(r["ata_col"]), C.dt(r["atd_col"])])
    ws.auto_filter.ref = f"A1:{L(ws.max_column)}{ws.max_row}"

    wn = wb.create_sheet("Notes")
    miss = sum(1 for v in gp if not plan[v]["chart_from"])
    for t in [f"Giai đoạn: {a:%Y-%m-%d} 00:00 tới {b:%Y-%m-%d} 00:00 ({(b - a).days} ngày). Nguồn: HJNC, Berth Schedule List và Chart. Giờ Hàn Quốc.",
              f"Plan at start dùng lần thu thập gần nhất trước giai đoạn: {max(before):%Y-%m-%d %H:%M}.",
              f"Dữ liệu mới nhất: {max(times):%Y-%m-%d %H:%M}. " + ("CHÚ Ý: giai đoạn chưa kết thúc, sheet Actual chưa đủ." if max(times) < b else ""),
              f"Số tàu ở Plan at start chưa có vị trí đỗ trên Chart: {miss}.",
              "ETA by day / ETD by day: ô cam là giờ khác với ngày trước đó. Chữ đậm là giờ thật (ATA, ATD).",
              "Giờ Planned của HJNC là giờ cập bến dự kiến, không phải giờ tới khu neo."]:
        wn.append([t])
    wn.column_dimensions["A"].width = 120
    wb.save(path)
    return len(gp), len(ga), len(days)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="a", required=True)
    ap.add_argument("--to", dest="b", required=True)
    x = ap.parse_args()
    a, b = (datetime.strptime(t, "%Y-%m-%d") for t in (x.a, x.b))
    if b <= a:
        raise SystemExit("--to phai sau --from")
    path = os.path.join(C.HERE, f"HJNC_{x.a}_{x.b}.xlsx")
    p, r, d = build(C.read_csv(C.HISTORY), C.read_csv(C.RUNS), a, b, path)
    print(f"Lich du dinh: {p} tau. Lich that: {r} tau. Theo doi {d} ngay -> {os.path.basename(path)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

"""
run.py: chạy mô hình. Sửa khối CẤU HÌNH bên dưới rồi bấm Run, hoặc gõ: python run.py
"""
import sys
import time
from pathlib import Path

from check import check
from data import UNIT_M, load_instance
from model import solve

# ============================ CẤU HÌNH: sửa ở đây ============================
# Ba giá trị dưới đây là SỐ TỰ ĐẶT để kiểm code, KHÔNG dùng trong bài báo.
DATA_FILE     = "data/test_3_vessels.csv"
QUAY_LENGTH_M = 500      # chiều dài cầu cảng (m)
N_CRANES      = 5        # tổng số cẩu của cảng

TIME_LIMIT_S  = 120      # giới hạn thời gian giải (giây)
SHOW_LOG      = False    # True = hiện nhật ký của solver
SHOW_CHART    = True     # True = mở biểu đồ
SAVE_CHART    = True     # True = lưu biểu đồ vào output/
# =============================================================================


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")      # để Windows in được tiếng Việt
    here = Path(__file__).resolve().parent
    ins = load_instance(here / DATA_FILE, QUAY_LENGTH_M, N_CRANES)

    print(f"Dữ liệu: {DATA_FILE}, {len(ins.V)} tàu, cầu cảng {QUAY_LENGTH_M} m, {N_CRANES} cẩu")
    t0 = time.time()
    status, schedule = solve(ins, TIME_LIMIT_S, SHOW_LOG)
    print(f"Kết quả: {status}, giải trong {time.time() - t0:.1f} giây\n")
    if schedule is None:
        return

    print(f"{'Tàu':<8}{'Vị trí (m)':<14}{'Đến':>5}{'Bắt đầu':>9}{'Xong':>6}{'Chờ':>5}  Cẩu")
    for v in schedule:
        pos = f"{v['b'] * UNIT_M}-{v['b'] * UNIT_M + ins.LOA[v['vessel']]:g}"
        print(f"{v['vessel']:<8}{pos:<14}{v['a']:>5}{v['s']:>9}{v['e']:>6}{v['s'] - v['a']:>5}"
              f"  {', '.join(map(str, v['cranes']))}")
    total = sum(v["e"] - v["a"] for v in schedule)
    print(f"\nTổng thời gian tàu ở cảng: {total} giờ")

    errors = check(ins, schedule)
    print("Kiểm lịch: hợp lệ" if not errors else "Kiểm lịch: CÓ LỖI\n- " + "\n- ".join(errors))

    if SHOW_CHART or SAVE_CHART:
        from plot import plot_schedule
        path = None
        if SAVE_CHART:
            (here / "output").mkdir(exist_ok=True)
            path = here / "output" / f"{Path(DATA_FILE).stem}.png"
        plot_schedule(ins, schedule, f"Berth schedule, total port time = {total} h", path, SHOW_CHART)
        if path:
            print(f"Đã lưu biểu đồ: {path}")


if __name__ == "__main__":
    main()

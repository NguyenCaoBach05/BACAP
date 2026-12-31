"""
data.py: đọc file tàu (CSV) và tính các tham số của mô hình.
Ký hiệu giống Google Doc "Lab", tab "Assumption and Notation".
"""
import csv
import math
from dataclasses import dataclass

# ===== Giá trị đã chốt (nguồn: tab "Parameter values") =====
UNIT_M = 10     # độ dài một ô cầu cảng (m)
P = 30          # năng suất một cẩu (moves/giờ): Amirifar et al. (2025); Li and Li (2026)
D_QC_M = 35     # khoảng cách tối thiểu hai cẩu, tâm đến tâm (m): Rodriguez-Molins et al. (2014)

# Số cẩu ít nhất, nhiều nhất theo loại tàu: Wang et al. (2024), Table 1
CRANE_LIMITS = {"Feeder": (1, 2), "Medium": (2, 4), "Jumbo": (4, 6)}


def clearance_m(loa_m):
    """Khoảng cách an toàn mỗi đầu tàu (m): Hong Kong Marine Department (2026), PDF p. 10."""
    if loa_m <= 200:
        return 15
    if loa_m <= 300:
        return 20
    if loa_m <= 370:
        return 25
    return 35


@dataclass
class Instance:
    V: list        # tập tàu
    K: list        # tập cẩu, đánh số từ 1 theo thứ tự dọc cầu cảng
    L: int         # chiều dài cầu cảng (ô 10 m)
    type: dict     # loại tàu
    LOA: dict      # chiều dài tàu (m)
    W: dict        # khối lượng hàng (moves)
    a: dict        # giờ tàu đến (ETA)
    l: dict        # số ô tàu chiếm, l_i = ⌈LOA_i / 10⌉
    Q: dict        # Q[i] = các số cẩu được phép dùng cho tàu i
    h: dict        # h[i, q] = số giờ làm hàng, ⌈W_i / (P·q)⌉
    d_ves: dict    # d_ves[i, j] = khoảng cách an toàn giữa hai tàu (ô 10 m)


def load_instance(path, quay_length_m, n_cranes):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"File {path} không có tàu nào.")

    V = [r["vessel"].strip() for r in rows]
    if len(set(V)) != len(V):
        raise ValueError("Tên tàu bị trùng trong file dữ liệu.")
    K = list(range(1, n_cranes + 1))
    L = math.floor(quay_length_m / UNIT_M)

    kind = {i: r["type"].strip() for i, r in zip(V, rows)}
    LOA = {i: float(r["LOA_m"]) for i, r in zip(V, rows)}
    W = {i: float(r["W_moves"]) for i, r in zip(V, rows)}
    a = {}
    for i, r in zip(V, rows):
        hour = float(r["a_hour"])
        if hour < 0 or hour != int(hour):
            raise ValueError(f"Tàu {i}: a_hour phải là giờ tròn và không âm (đang là {hour}).")
        a[i] = int(hour)

    l, Q, h = {}, {}, {}
    for i in V:
        if W[i] <= 0:
            raise ValueError(f"Tàu {i}: W_moves phải lớn hơn 0.")
        if kind[i] not in CRANE_LIMITS:
            raise ValueError(f"Tàu {i}: type phải là một trong {list(CRANE_LIMITS)}.")
        l[i] = math.ceil(LOA[i] / UNIT_M)
        if l[i] > L:
            raise ValueError(f"Tàu {i} dài hơn cầu cảng.")
        q_min, q_max = CRANE_LIMITS[kind[i]]
        q_max = min(q_max, math.floor(LOA[i] / D_QC_M), n_cranes)   # q ≤ LOA_i / d_QC
        Q[i] = list(range(q_min, q_max + 1))
        if not Q[i]:
            raise ValueError(f"Tàu {i}: không có số cẩu nào hợp lệ, xem lại LOA hoặc số cẩu của cảng.")
        for q in Q[i]:
            h[i, q] = math.ceil(W[i] / (P * q))

    # Lấy số lớn hơn của hai tàu rồi làm tròn lên ô 10 m
    d_ves = {(i, j): math.ceil(max(clearance_m(LOA[i]), clearance_m(LOA[j])) / UNIT_M)
             for i in V for j in V if i != j}
    return Instance(V, K, L, kind, LOA, W, a, l, Q, h, d_ves)

"""
check.py: kiểm lịch từ kết quả cuối, KHÔNG dùng lại code của model.py.
Nếu mô hình viết sai một ràng buộc thì lỗi sẽ hiện ra ở đây.
"""
from data import D_QC_M, UNIT_M


def crane_centers_m(v, loa_m):
    """Vị trí tâm cẩu (m): chia tàu thành các đoạn bằng nhau, mỗi cẩu đứng giữa một đoạn."""
    part = loa_m / len(v["cranes"])
    return {k: v["b"] * UNIT_M + (n + 0.5) * part for n, k in enumerate(v["cranes"])}


def check(ins, schedule):
    """Trả về danh sách lỗi. Danh sách rỗng nghĩa là lịch hợp lệ."""
    err = []
    if sorted(v["vessel"] for v in schedule) != sorted(ins.V):
        err.append("Có tàu bị thiếu hoặc bị xếp hai lần.")

    for v in schedule:
        i, c = v["vessel"], v["cranes"]
        if v["s"] < ins.a[i]:
            err.append(f"Tàu {i} làm hàng trước khi đến.")
        if v["b"] < 0 or v["b"] + ins.l[i] > ins.L:
            err.append(f"Tàu {i} nằm ngoài cầu cảng.")
        if len(c) not in ins.Q[i]:
            err.append(f"Tàu {i} dùng {len(c)} cẩu, không nằm trong {ins.Q[i]}.")
        elif v["e"] - v["s"] != ins.h[i, len(c)]:
            err.append(f"Tàu {i} sai số giờ làm hàng.")
        if c and c != list(range(c[0], c[0] + len(c))):
            err.append(f"Tàu {i} có cẩu không liền số nhau: {c}.")
        if any(k not in ins.K for k in c):
            err.append(f"Tàu {i} dùng cẩu không có thật: {c}.")

    for n, v in enumerate(schedule):
        for w in schedule[n + 1:]:
            if v["e"] <= w["s"] or w["e"] <= v["s"]:
                continue                                  # không cùng giờ thì không đụng nhau
            left, right = (v, w) if v["b"] <= w["b"] else (w, v)
            i, j = left["vessel"], right["vessel"]
            gap = right["b"] - (left["b"] + ins.l[i])
            if gap < ins.d_ves[i, j]:
                err.append(f"Tàu {i} và {j} cách nhau {gap} ô, cần ít nhất {ins.d_ves[i, j]} ô.")
            if set(left["cranes"]) & set(right["cranes"]):
                err.append(f"Tàu {i} và {j} dùng chung cẩu cùng lúc.")
            elif left["cranes"] and right["cranes"] and max(left["cranes"]) > min(right["cranes"]):
                err.append(f"Cẩu của tàu {i} và {j} vượt nhau.")

    # Khoảng cách tâm đến tâm giữa các cẩu đang làm cùng lúc
    for t in sorted({v["s"] for v in schedule}):
        pos = []
        for v in schedule:
            if v["s"] <= t < v["e"] and v["cranes"]:
                pos += crane_centers_m(v, ins.LOA[v["vessel"]]).values()
        pos.sort()
        if any(q - p < D_QC_M - 1e-6 for p, q in zip(pos, pos[1:])):
            err.append(f"Giờ {t}: có hai cẩu gần nhau hơn {D_QC_M} m.")
    return err

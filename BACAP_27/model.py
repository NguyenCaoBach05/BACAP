"""
model.py: mô hình deterministic, time-invariant.
Số công thức (1)-(17) trùng với Google Doc "Lab", tab "Model Formulation".
"""
import pulp
from pulp import lpSum


def build_model(ins):
    V, K, L = ins.V, ins.K, ins.L
    a, l, Q, h, d_ves = ins.a, ins.l, ins.Q, ins.h, ins.d_ves
    pairs = [(i, j) for i in V for j in V if i != j]    # mọi cặp i ≠ j

    # Số M trong Doc. Code dùng ba giá trị, mỗi loại vừa đủ lớn, để solver chạy nhanh hơn.
    M_quay = L + max(d_ves.values(), default=0)         # cho (6), đơn vị ô
    M_time = max(a.values()) + sum(max(h[i, q] for q in Q[i]) for i in V)   # cho (7), đơn vị giờ
    M_crane = len(K)                                    # cho (11), (12), (14)

    m = pulp.LpProblem("BACAP", pulp.LpMinimize)
    no = {i: n for n, i in enumerate(V, 1)}             # đặt tên biến theo số thứ tự tàu

    def integer(name, i, low, up):
        return m.add_variable(f"{name}_{no[i]}", low, up, "Integer")

    def binary(name, *idx):
        return m.add_variable(name + "_" + "_".join(map(str, idx)), 0, 1, "Binary")

    # (15) b_i, s_i, e_i nguyên và không âm
    b = {i: integer("b", i, 0, L) for i in V}
    s = {i: integer("s", i, 0, M_time) for i in V}
    e = {i: integer("e", i, 0, M_time) for i in V}
    # (16) biến 0/1
    x = {(i, j): binary("x", no[i], no[j]) for i, j in pairs}
    y = {(i, j): binary("y", no[i], no[j]) for i, j in pairs}
    r = {(i, q): binary("r", no[i], q) for i in V for q in Q[i]}
    p = {(i, k): binary("p", no[i], k) for i in V for k in K}
    # (17) 1 ≤ f_i ≤ g_i ≤ |K|. Vế f_i ≤ g_i tự có nhờ (13), vì mỗi tàu có ít nhất 1 cẩu
    f = {i: integer("f", i, 1, len(K)) for i in V}
    g = {i: integer("g", i, 1, len(K)) for i in V}

    # (1) tổng thời gian tàu ở cảng nhỏ nhất
    m += lpSum(e[i] - a[i] for i in V)

    for i in V:
        m += s[i] >= a[i]                                               # (2)
        m += lpSum(r[i, q] for q in Q[i]) == 1                          # (3)
        m += e[i] == s[i] + lpSum(h[i, q] * r[i, q] for q in Q[i])      # (4)
        m += b[i] + l[i] <= L                                           # (5)

    for i, j in pairs:
        m += b[i] + l[i] + d_ves[i, j] <= b[j] + M_quay * (1 - x[i, j])     # (6)
        m += e[i] <= s[j] + M_time * (1 - y[i, j])                          # (7)
        if no[i] < no[j]:   # (8) đối xứng theo i, j nên mỗi cặp chỉ cần viết một lần
            m += x[i, j] + x[j, i] + y[i, j] + y[j, i] >= 1                 # (8)

    for i in V:
        m += lpSum(p[i, k] for k in K) == lpSum(q * r[i, q] for q in Q[i])  # (9)

    for i, j in pairs:
        if no[i] < no[j]:   # (10) cũng đối xứng
            for k in K:
                m += p[i, k] + p[j, k] <= 1 + y[i, j] + y[j, i]             # (10)

    for i in V:
        for k in K:
            m += f[i] <= k + M_crane * (1 - p[i, k])                        # (11)
            m += g[i] >= k - M_crane * (1 - p[i, k])                        # (12)
        m += g[i] - f[i] + 1 == lpSum(p[i, k] for k in K)                   # (13)

    for i, j in pairs:
        m += g[i] + 1 <= f[j] + M_crane * (1 - x[i, j] + y[i, j] + y[j, i])  # (14)

    return m, dict(b=b, s=s, e=e, r=r, p=p)


def solve(ins, time_limit_s=120, show_log=False):
    """Giải bằng HiGHS. Trả về (trạng thái, lịch); lịch là None nếu không có lời giải."""
    m, var = build_model(ins)
    result = m.solve(pulp.HiGHS(msg=show_log, timeLimit=time_limit_s))

    if not result.has_solution:
        return f"không có lời giải ({result.status_str})", None
    if result.status == pulp.LpSolveStatus.Optimal:
        status = "tối ưu"
    else:
        status = (f"hợp lệ, chưa chứng minh tối ưu (tổng giờ {result.objective:.0f}, "
                  f"không thể thấp hơn {result.best_bound:.1f})")

    val = lambda v: round(v.value())
    schedule = []
    for i in ins.V:
        schedule.append({
            "vessel": i, "b": val(var["b"][i]), "l": ins.l[i], "a": ins.a[i],
            "s": val(var["s"][i]), "e": val(var["e"][i]),
            "cranes": [k for k in ins.K if val(var["p"][i, k]) == 1],
        })
    return status, schedule

# BACAP_27: mô hình deterministic trên ô 10 m

Mô hình time-invariant, công thức (1)–(17) trong Google Doc "Lab", tab "Model Formulation".
Code tháng 11 nằm ở `../BACAP_11/bacap_pnc`, giữ nguyên để làm baseline.

## Cài đặt (một lần trên mỗi máy, gõ trong Terminal của VS Code)

```
cd BACAP_27
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Chạy

```
.venv\Scripts\python run.py
```

Đổi dữ liệu, chiều dài cầu cảng, số cẩu: sửa khối CẤU HÌNH ở đầu `run.py`.

| File | Việc |
|---|---|
| `data.py` | giá trị đã chốt (P, d_QC, d_ves, số cẩu theo loại tàu), đọc file CSV, tính l_i, Q_i, h_iq |
| `model.py` | công thức (1)–(17), số công thức ghi cạnh từng dòng |
| `check.py` | kiểm lịch, không dùng lại code của `model.py` |
| `plot.py` | vẽ lịch cập bến |
| `run.py` | chạy tất cả |

## File dữ liệu

Mỗi dòng một tàu: `vessel, type, LOA_m, W_moves, a_hour`.
`type` là Feeder, Medium hoặc Jumbo. `a_hour` là giờ tròn, tính từ lúc bắt đầu kế hoạch.

`data/test_3_vessels.csv` là **số tự đặt để kiểm code, không dùng trong bài báo**.
Kết quả đúng phải là 12 giờ.

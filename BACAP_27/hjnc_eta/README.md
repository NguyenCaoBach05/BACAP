# hjnc_eta: theo dõi ETA/ETD của HJNC

GitHub tự chạy 6 giờ một lần (01:17, 07:17, 13:17, 19:17 giờ Hàn Quốc) và commit kết quả.
Giờ chạy có thể trễ vì GitHub không bảo đảm đúng phút.

- `HJNC_ETA_ATA.xlsx`: kết quả, xem file này. Sheet `Vessels` mỗi tàu một dòng, `Changes` mỗi lần đổi ETA/ETD một dòng, `Runs` nhật ký chạy, `Notes` định nghĩa các cột. File được tạo lại sau mỗi lần chạy, đừng sửa tay.
- `data/history.csv`: dữ liệu gốc, chỉ ghi thêm. Mất Excel thì chạy `python collect.py --excel` để tạo lại.

Xem số mới: đóng Excel, `git pull`, rồi mở lại file. Không chạy `collect.py` trên máy mình, để khỏi xung đột với bản GitHub ghi.

## Lấy lịch HJNC của một giai đoạn để so với mô hình

    python BACAP_27/hjnc_eta/extract.py --from 2027-01-13 --to 2027-01-20

Ra file `HJNC_2027-01-13_2027-01-20.xlsx`: lịch dự định lúc đầu giai đoạn, lịch thật, và ETA/ETD đổi thế nào qua từng ngày. Chỉ đọc dữ liệu đã lưu nên chạy trên máy được.

Dữ liệu dùng để benchmark: từ 5/1/2027. Thu thập tới hết 5/3/2027 (2 tháng) (`END_DATE` trong `collect.py`).

## Xem lịch bằng biểu đồ

https://nguyencaobach05.github.io/BACAP/BACAP_27/hjnc_eta/

Chọn giai đoạn, bấm qua từng ngày hoặc từng lần lấy để xem HJNC đổi lịch thế nào. Trang (`index.html`) tự đọc `data/history.csv` trên GitHub nên luôn có số mới.

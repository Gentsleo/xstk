# Vận hành XSTK tại gốc repo

## Dữ liệu và tác dụng phụ

- `./xstk.sh status` đọc trạng thái SQLite và cron. `vietlott_535.db` → `auto_update.py:sync_exports` → `vietlott_535.csv` / `vietlott_535.json` theo `draw_id` tăng, không hổng kỳ. Không dùng số kỳ ghi ở tài liệu cũ. `getAllDraws()` trên web trả mới nhất trước, có thể bao gồm dữ liệu cục bộ.
- `./xstk.sh update` và `watch` có thể **commit và push lên origin/main ngay cả khi không có kỳ mới**. Không dùng làm kiểm thử. Chỉ đồng bộ, cào lại hay đổi cron khi được yêu cầu. Kiểm thử luồng cập nhật trong thư mục tạm không có `.git`, với dữ liệu giả lập và không gọi mạng thật.
- `python3 generate_web_app.py` ghi `index.html`, `docs/index.html` và khi chấm thành công ghi `reports/top10_duel_1084.json`. Node đọc trang đang dựng qua stdin. Workflow `.github/workflows/auto-update.yml` có bước dựng riêng. Python thoát thành công không chứng minh báo cáo hợp lệ: nếu thiếu Node hoặc lệch khóa, trang có thể chỉ hiện cảnh báo.
- `./xstk.sh plot` tạo lại số liệu và biểu đồ. MCP toán dùng để đối chiếu độc lập; runtime chọn vé không cần API. Không đọc khóa cá nhân. `predict`, `lab`, neural và các chỉ số độ phủ không thay cho thí nghiệm Top 10.

## Chọn kiểm tra sau lần sửa cuối

| Phạm vi | Bằng chứng cần lấy |
|---|---|
| QR, lấy mẫu Python | `python3 -m unittest test_uniform_generation.py` và đầu vào biên bị ảnh hưởng. |
| Bể, phân hoạch, W0, tổng | `node test_top10_z.js` sau khi dựng trang. |
| Posterior, utility, cực đại | `node test_top10_adaptive.js`. |
| Mốc khóa, chấm tiến cứu | `node test_top10_duel.js` và `./xstk.sh top10-qa --duel`. Không chuyển fixture vào dữ liệu thật. |
| Nguồn dữ liệu | `python3 -m unittest test_auto_update.py`. |
| Web | `cmp index.html docs/index.html`; phục vụ `python3 -m http.server 8765 --bind 127.0.0.1 --directory docs`. Mở Chromium, kiểm tra badge, `#btn-top10-z`, `#top10zMode`, `#top10zWindowSelect`, `#top10Duel`. Thử 375 px, đổi chế độ và sinh lại: 10 bóng, học và bằng chứng không đổi. |

Nếu thất bại, xác định nguồn dữ liệu, khóa hay thuật toán trước khi sửa. Không cập nhật hash để lách lỗi. Khi commit code/UI/tính năng theo quy định dự án: tăng `APP_VERSION` trong generator, dựng lại và đưa cả generator cùng hai HTML vào commit chọn lọc. Không sửa tay HTML. Push chỉ khi được yêu cầu. Nếu remote có cập nhật tự động, đối chiếu CSV, JSON và nội dung bảng SQLite trước khi đồng bộ; không force-push.

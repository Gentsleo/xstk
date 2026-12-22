---
name: vietlott-535-analysis
description: "Phân tích Vietlott Lotto 5/35 trong XSTK. Use when checking QR75, Z-score, SQS/H, hai vé Top 10 Z, W10/W20, Adaptive Bias, dữ liệu kỳ quay hoặc phát hành web."
---

# XSTK · Chọn vé và vận hành

Mục tiêu: đánh bại v2.9 W20 trên những kỳ chưa từng nhìn thấy, không tối ưu để thắng lại lịch sử. Trả lời bằng tiếng Việt.

| Yêu cầu | Chỉ đọc phần này |
|---|---|
| Kiểm tra bộ số, QR75, G−/G+, lồng chim, khác biệt CLI/web | [Cổng và hai vé](references/tickets.md) |
| Chỉnh trọng số, Top 10, W0–50, bảy chuyên gia, soft/hard | [Cách chọn và học](references/adaptive.md) |
| Đồng bộ dữ liệu, chạy QA, kiểm tra web, commit hoặc push | [Vận hành XSTK](references/operations.md) |
| So sánh hiệu quả, mốc khóa, kiểm định kỳ mới, phản biện Neon | Chuyển sang skill `xstk-duel`, truyền câu hỏi, mốc dữ liệu và phương án cần so sánh. |

## Trước khi hành động

1. Xác định đúng bề mặt: `qr_filter.py` (CLI), `generate_web_app.py` (web), `top10_adaptive.js` (học). Đọc nhánh thực thi và kiểm thử liên quan trước khi sửa. Lệnh chạy từ gốc repo.
2. Ưu tiên mã và giao thức hiện hành hơn skill cá nhân cũ, help hoặc tóm tắt lịch sử. Không coi SQS ≥ 80 và H ≥ 1,50 là cổng QR75. Không ghi cứng kỳ mới nhất.
3. Nếu thay đổi có thể ảnh hưởng mã đã khóa, dừng sửa trực tiếp và dùng `xstk-duel` để thiết kế thử nghiệm tách biệt. Không đổi mặc định bằng kết quả hồi cứu.
4. Sau thay đổi, kiểm tra đúng bề mặt, sửa nguyên nhân rồi chạy lại nếu lỗi. Báo phạm vi đã kiểm tra, điều kiện bảo đảm và điều chưa chứng minh. Không hứa trúng.

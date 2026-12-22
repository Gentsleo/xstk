---
name: xstk-duel
description: "Kiểm định tiến cứu Vietlott 5/35, so sánh v2.9 W20 với bốn đối thủ. Use when scoring new draws, auditing leakage, deciding whether to change defaults, or coordinating AGY Neon for XSTK."
---

# XSTK · Kiểm định trên kỳ chưa thấy

**Mục tiêu:** đánh bại mô hình cũ trên những kỳ chưa từng nhìn thấy, thay vì tiếp tục tối ưu để thắng lịch sử đã biết.

| Câu hỏi | Việc cần làm từ gốc repo |
|---|---|
| Kỳ mới được chấm tới đâu? | Chạy `python3 .omp/skills/xstk-duel/scripts/duel_status.py` (thêm `--format json` khi cần). Chỉ đọc, chấm lại từ `index.html`, không đồng bộ hay xuất bản. |
| Vì sao giữ v2.9? Có được thay mặc định? Mốc nào hỏng? | Đọc [Giao thức và chẩn đoán](references/protocol.md). |
| Thử thuật toán mới, phản biện độc lập, giao AGY Neon | Đọc [Thiết kế thử nghiệm và phản biện](references/neon.md). |
| Kiểm tra cổng vé, cách sinh, cập nhật, phát hành | Chuyển sang `vietlott-535-analysis`, kèm bề mặt CLI/web và kỳ đang xét. |

1. Đọc `reports/top10_protocol_1084.json`, đối chiếu `top10_duel.js` và nhánh gọi trong `top10_qa.js` trước khi đề xuất thay đổi. Không chỉnh bộ chấm đã đăng ký, chọn lại seed hay ghi đè mốc khóa.
2. Phân biệt kết quả thật, hồi cứu và giả lập. Không lấy số mẫu mô phỏng làm số kỳ. Nếu kiểm tra khóa lỗi, dừng kết luận; tìm sai khác rồi chạy lại, không hạ chuẩn.
3. Báo bằng tiếng Việt: kỳ đầu/cuối, số kỳ thật, mốc so sánh, chênh lệch **điểm phần trăm**, bằng chứng và điều kiện còn thiếu. `pending` là chưa có kỳ, `keep` là giữ nguyên, `review` chỉ để xem xét. Không tự chuyển mặc định.

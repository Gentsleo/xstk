# Kiểm toán phép so sánh đã đăng ký

## Mốc và nguồn dữ liệu

| Khoảng / tệp | Ý nghĩa |
|---|---|
| #1–954 | Hiệu chuẩn SQS. |
| #955–1084 | 130 kỳ đã xem, **hồi cứu**. `reports/top10_qa_1084.json` là lưới W; `reports/top10_adaptive_1084.json` chứa so sánh và `lock`. Không tạo lại hai tệp này. |
| #1085 trở đi | Các kỳ thật sau khóa. `lock.nextHard` là đúng một ví dụ cho #1085; `referenceHits` không phải hiệu quả của chính sách. |
| `reports/top10_protocol_1084.json` | Cam kết quy tắc, định danh khóa, mã chấm, ngân sách. Không cập nhật khi thấy kết quả. |
| `reports/top10_duel_1084.json` | Báo cáo khi dựng trang; `duel.trials` lưu kết quả và chênh lệch từng kỳ. Không phải mốc đầu vào để cộng tiếp điểm. |

`./xstk.sh top10-qa --duel` là phép chấm chính thức trên trang đã dựng. Kiểm tra kỳ mới nhất của `vietlott_535.json` trước khi gọi đó là dữ liệu hiện tại. Không tính dữ liệu nhập trong trình duyệt. `--adaptive`, lưới W và `--prospective FILE` với mốc tự chọn không tự cấp quyền thay mặc định.

## Một kỳ tính một lần

1. `top10_engine.js` kiểm tra thứ tự nguồn, `before(t)` chỉ giữ `draw_id < t`, xóa cache. `replayTop10` chấm bằng posterior **trước** cập nhật. Không lọc bỏ kỳ quay ngoài QR75.
2. `top10_qa.js:measure` dùng W20, seed `535 + draw_id`, 24 mẫu Vé 2 cho mỗi tổng. Tích phân trên toàn bộ Vé 1 khả thi có cùng tổng và cùng Vé 2; không so hai lần bấm ngẫu nhiên. Hai vé rời nên `pair3 = ticket3 + fixed3`. Chênh lệch của cặp bằng chênh lệch Vé 1: `Dₜ = mode3 − base3`.
3. `top10_duel.js:lossBounds` cộng phần dương của khối lượng vé bị mất theo bộ ba. Mỗi kết quả 5 bóng có 10 bộ ba; lấy 10 lần ô lớn nhất, có biên số học và chặn trên 1, làm cận Bₜ cho mức giảm. Cận không dùng kết quả kỳ t. Nếu `Dₜ/Bₜ < −1`, điều tra lỗi thay vì cắt giá trị.
4. Với giả thuyết `E[Dₜ | quá khứ] ≤ 0` mỗi kỳ, từng tích `∏ₜ(1 + f·Dₜ/Bₜ)` là siêu martingale không âm. `logEvidence` lấy log của **trung bình các tích** theo lưới f đã khóa, không chọn f tốt nhất. Có thể xem sau từng kỳ, không đặt lại phép thử. [Phương pháp betting](https://arxiv.org/abs/2010.09686).

## Đọc quyết định

Đọc cờ của `duel.cases`, không phán theo số đã làm tròn trên UI. Tất cả điều kiện áp dụng đồng thời ở lần xem hiện tại:

- `enough`: ≥100 kỳ mới. `enoughLift`: `delta3 ≥ 0.0001`, tức **+0,01 điểm phần trăm**. Không phải 1%.
- `positive`: cận dưới `simultaneous95 > 0` (bootstrap khối 10, 4.000 lần, hiệu chỉnh bốn so sánh; chưa có khoảng khi n < 20). Khoảng này không tự bảo vệ trước việc xem lặp lại.
- `evidencePassed`: `logE ≥ ln(80)` vì 4 đối thủ, mức chung 5%. Đây không phải xác suất thắng.
- Riêng `adaptive`, `hard` cần `lawPassed`: `logGainVsUniform ≥ ln(20)` trên **toàn bộ** kỳ sau khóa. Không thay bằng `recentLogGain` 100 kỳ, không áp cho `bias` hoặc `blend`. Dự báo phân phối tốt không tự đồng nghĩa chọn vé tốt.
- Liệt kê mọi phương án `eligible`. Kể cả khi đạt, không suy ra bảo đảm lợi thế tương lai hay khả năng thắng giải đặc biệt.

## Nếu kết quả bị từ chối

- Lệch dữ liệu: so `draw_id`, `draw_code`, năm bóng, đặc biệt 1–12, thứ tự JSON và kỳ cuối giữa nguồn, HTML và báo cáo. Khóa gốc băm JSON tiền tố nên định dạng trường có thể ảnh hưởng. Không xóa `duel.trials` để chấm lại kết quả đã sửa.
- Lệch mã: `engine` băm toàn bộ script web trừ dòng `BASE_DRAWS`, kể cả JS giao diện. `evaluator` băm `top10_engine.js`, `top10_qa.js`, `top10_tracking.js`, `top10_duel.js`. Phục hồi đúng phiên bản hoặc thiết kế thí nghiệm mới độc lập. Không sửa hash cho qua.
- `node test_top10_duel.js` dùng lịch sử cô lập: pending, thêm kỳ, chạy lại, sửa/rút kỳ, cận và ngưỡng. `node test_top10_adaptive.js` kiểm tra dự báo nhân quả, posterior và nghiệm tối ưu. Kết quả giả lập không nhập vào báo cáo thật.

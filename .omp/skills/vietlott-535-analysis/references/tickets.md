# Kiểm tra vé 5/35

## Xác định chế độ trước khi kết luận

| Bề mặt | Ràng buộc thêm ngoài cổng QR75 |
|---|---|
| `./xstk.sh qr 6 15 21 30 34 6` | Đánh giá, không loại dữ liệu đầu vào chỉ vì ngoài cổng. Số thứ sáu là đặc biệt. |
| `./xstk.sh qr --gen N` | 1–20 bộ chính không lặp. `--uniform N` là đối chứng đều **bỏ qua cổng**. |
| `./xstk.sh wheel 10` | Hai bộ chính rời nhau. Không ép Top 10 hay hai phía. Hai số đặc biệt rút độc lập, có thể bằng nhau. |
| Web **Top 10 Z** | Hai bộ chính rời nhau, tổng Top 10, hai phía nếu khả thi; hai số đặc biệt khác nhau. |

Kiểm tra `qr_filter.py` → `score_main`, `suggest_model`, `generate_covering_wheel` và `generate_web_app.py` → `scoreMain`, `handleGenerateTop10ZWheel`. Không suy diễn từ thông báo trợ giúp cũ. Đặc biệt 1–12 thuộc bể riêng, được trùng giá trị một bóng chính.

## Cổng chung

- Mỗi bộ gồm 5 số nguyên **khác nhau** 1–35, sắp tăng trước khi chấm. Vector hình thái: tổng, số lẻ, số ≥18, độ rộng, số cặp kề nhau. Không cấm cứng `(N,N+1)`.
- Dùng `MU`, `INV_COV` lý thuyết của `qr_filter.py` cho `D² = (x−μ)ᵀΣ⁻¹(x−μ)`. Cần **đồng thời** `D² ≤ QR75_THRESHOLD` (6,346795204081634), `|(tổng−90)/21,2132| ≤ 1` và 2 hoặc 3 số lẻ. So giá trị chưa làm tròn. Tổng biên 69 và 111 có thể qua; 68 và 112 không thể.
- QR75 chứa 243.479/324.632 bộ **trước** các lọc bổ sung. QR80 chỉ đối chứng. Không áp thêm giới hạn cứng cho độ rộng, số cao, entropy hay cặp kề.
- SQS dùng hệ số **thực nghiệm** khóa #1–954. H là entropy tự nhiên của 6 khoảng trống từ 0 tới 36, chuẩn hóa từng khoảng bằng 36. SQS/H đo hình thái, không phải xác suất trúng; không đưa bóng đặc biệt vào cổng chính.

## Kiểm tra riêng Top 10 Z

1. `computeTop10ZStats`: đếm tổng nguyên của mọi kỳ trước, kể cả kết quả ngoài cổng. Xếp theo `(-count, |sum−90|, sum)`, lấy 10 **rồi** lọc Z. Không lấy hạng 11 bù vào.
2. `sampleElasticBipolarTop10ZPair`: bể 10 không hoàn lại; xét 126 cách chia không phân biệt thứ tự. Khi cả hai phía có tổng hợp lệ phải có một vé G− (<90) và một G+ (≥90). Chỉ cho phép cùng phía khi còn một phía. Không có cặp thì báo lỗi, không nới cổng.
3. `fixedTop10Ticket`: giữ nguyên bộ gốc đối diện tổng đích làm Vé 2. Vé 1 thay được cả 5 bóng, nhưng phải rời Vé 2. Kiểm tra hợp **cuối cùng** đủ 10 bóng. ĐB web chọn riêng trong `top10_special.js`: mặc định bias mềm theo nhóm W20 và tần suất W45, hoặc `chooseDisjointSpecialPair` khi rút đều. Cả 132 cặp có thứ tự đều hợp lệ. `node test_top10_special.js` kiểm tra riêng; `--duel` không đo lợi thế của luật ĐB này.
4. Lồng chim: nếu cả 5 số chính kết quả thuộc hợp cuối cùng, `k₁+k₂=5` nên `max(k₁,k₂)≥3`. Không bảo đảm cả 5 lọt bể. Với quay đều độc lập, hai vé rời không cùng khớp ≥3; xác suất ít nhất một vé khớp ≥3 là `2×4501/324632 ≈ 2,773%`. Xác suất 5+1 một vé cố định là `1/3895584`.

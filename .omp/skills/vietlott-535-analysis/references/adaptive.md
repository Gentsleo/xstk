# Luật sinh vé và mô hình dự báo

Phân biệt **chọn vé có trọng số** và **dự báo kết quả thực**. Tối ưu theo luật dự báo không chứng minh luật đó đúng.

## Lần theo một cặp trên web

`handleGenerateTop10ZWheel` → `computeElasticWindowModel` → `sampleElasticBipolarTop10ZPair` → `prioritizeTop10Pair` (trừ `original`) → `chooseDisjointSpecialPair` trong `generate_web_app.py`.

- Bể gốc lấy Gumbel top-10 với logit `0,22 zW + 0,14 zAll + 0,16 neighZ + 0,14 skipZ`. Cặp liền nhau và đồng xuất hiện là ưu tiên mềm khi chia. W0 lấy bể đều **trước lọc**, không biến mọi vé đầu ra thành đều.
- Rút tổng trước theo `count_all + count_W`, không thử nhiều tổng rồi chọn hậu nghiệm. W0 bỏ phần cộng W. W5–50 bước 5. Các chế độ `blend`, `adaptive`, `hard` cố định W20 cho tổng và cặp gốc.
- `base = 0,25 + 0,75/(1+dSQS²+dH²)`. Chuẩn hóa từng độ lệch so với trung vị nhóm cùng tổng bằng khoảng P75−P25; khoảng bằng 0 thì dùng độ lệch chuẩn hóa 0.

| Mã chế độ | Quy tắc Vé 1 trong nhóm khả thi cùng tổng, rời Vé 2 |
|---|---|
| `original` | Không thay vé nào; giữ cặp gốc v2.8. |
| `mixed` | v2.9 mặc định W20; trọng số `base`. |
| `bias` | `base × ∏wᵢ(W)`; W0 tương đương `mixed`. |
| `blend` | `base × ∏√(wᵢ(10)wᵢ(20))`; không dùng posterior. |
| `adaptive` | `base × (U/(4501/324632))⁴`. |
| `hard` | Cực đại U; hòa ưu tiên `base`, rồi thứ tự liệt kê tăng. Không tối ưu qua mọi tổng hay giải đặc biệt. |

`weightedSumSampler` dùng quy hoạch động cho tập 5 số có tổng cố định, khối lượng tỷ lệ tích trọng số. Không thay bằng rút tuần tự có trọng số, vốn cho luật khác.

## Học trực tuyến (`top10_adaptive.js`)

`replayTop10` nhận lịch sử mới nhất trước, liên tục, tối thiểu 20 kỳ; duyệt từ cũ tới mới. Bảy chuyên gia: đều, nóng/lạnh 10, nóng/lạnh 20, tăng tốc/đảo chiều. Prior 1/2 cho đều, 1/12 cho mỗi chuyên gia còn lại.

- Trước kỳ t, chỉ dùng `< t`. Xác suất chuyên gia của tập thực S là `∏wᵢ/e₅(1..35)` với `eₖ` là tổng tích của mọi tập k phần tử. Hỗn hợp P lấy trung bình theo tỷ trọng trước kỳ. Không lọc kết quả thực theo QR hay Top 10.
- Chấm `ln(P(S)×324632)` rồi mới cập nhật `0,98 posterior + 0,02 prior` và cửa sổ. Không học từ vé sinh, nút tạo lại hay kết quả mô phỏng.
- `top10HitUtility(T)` tính U bằng trung bình theo tỷ trọng của `[e₃(T)e₂(C)+e₄(T)e₁(C)+e₅(T)]/e₅(1..35)`; C là 35 bóng trừ T, **vẫn chứa Vé 2**. Liệt kê đủ 324.632 kết quả để đối chứng khi sửa công thức.
- `#top10zLearning` là tối đa 100 kỳ gần nhất trên giao diện. Không lấy điểm này thay bằng chứng tiến cứu sau khóa.

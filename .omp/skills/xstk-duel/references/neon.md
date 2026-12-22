# Nghiên cứu đối thủ và điều phối AGY Neon

## Khi nào tách thí nghiệm

Nếu thay đổi luật sinh vé, cửa sổ, seed, số mẫu, cổng, mục tiêu, chuyên gia hoặc mã đã băm, đừng sửa cuộc thi đang chạy. Ghi riêng giả thuyết có thể bị bác bỏ, đối chứng, chi phí hai vé, đại lượng chính, điều kiện thất bại và quy tắc dừng. Dữ liệu đã xem chỉ dùng để thiết kế. Khóa trước khi nhìn thấy kỳ đầu của thử nghiệm mới; không mượn lại #1085 nếu kỳ đó đã biết.

- Khi chỉ thay Vé 1, giữ chung tổng và Vé 2; nếu thay cả hai thì phải đánh giá trực tiếp sự kiện trên **cặp**. Không tiếp tục dùng lập luận triệt tiêu `fixed3` khi Vé 2 đã thay đổi.
- Nếu thêm đối thủ, xác định lại họ giả thuyết và phân bổ mức sai lầm trước khi thử. Không thêm đối thủ thứ năm rồi dùng nguyên ngưỡng bốn đối thủ. Không loại đối thủ thua, đổi seed, chọn cửa sổ tốt nhất hoặc reset sau khi xem.
- Tách kiểm tra khả năng phát hiện tín hiệu giả lập khỏi bằng chứng kỳ thật. Dùng quay đều, bias mạnh cố định, rồi bias đảo chiều. Phân tích cả hai nửa: cùng dấu không chứng minh ổn định; đảo chiều mạnh là cảnh báo.

## Hai góc phản biện độc lập

Chỉ điều phối khi có quyết định nghiên cứu cần phản biện. Đưa câu hỏi hẹp, thuật toán, mốc, đơn vị quan sát và giả thuyết; không đưa kết luận mong muốn. Nếu chính AGY đang nhận việc, trả kết quả trực tiếp, không tự gọi thêm AGY.

**Toán:** kiểm tra null có điều kiện, cận có phụ thuộc kết quả không, xem nhiều lần, so sánh nhiều đối thủ, khác biệt giữa log dự báo và hiệu quả cặp. Ví dụ đã giới hạn quyền:

```bash
agy --model gemini-4-neon-high --mode plan --print-timeout 165s -p 'Không chạy shell, không ghi tệp. Chỉ đọc top10_duel.js và top10_qa.js bằng công cụ đọc. Hãy tìm phản ví dụ cho cận D_t >= -B_t hoặc bằng chứng cận đúng trước kết quả. Trả tối đa 200 từ: giả định, bằng chứng, kiểm thử có thể bác bỏ.'
```

**Tái lập:** giao lượt riêng đọc `top10_engine.js`, `top10_tracking.js`, `top10_qa.js`. Yêu cầu tìm rò rỉ tương lai, sai thứ tự, thay seed/ngân sách, mất tính bất biến khi thêm kỳ. Tránh gửi dữ liệu bí mật hoặc cấp quyền shell rộng. Nếu lệnh không chạy được, báo rõ, không gán kết luận cho Neon.

**Nhận lại:** mỗi nhận xét phải có nguồn hoặc công thức, phản ví dụ và kiểm tra độc lập. Đối chiếu bằng mã hoặc phép tính riêng. MCP toán chỉ phục vụ kiểm chứng, không thay dữ liệu. Khi hai nhận xét mâu thuẫn, giữ baseline, nêu giả định nào khác và phép thử nào phân biệt được chúng.

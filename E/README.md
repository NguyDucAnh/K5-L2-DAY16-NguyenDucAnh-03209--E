# Track E — Chuyển đổi nhãn COCO sang quy tắc kiểu KITTI

## Tóm tắt

Bài làm đánh giá việc chuyển nhãn hộp giới hạn COCO sang một lược đồ đích tối giản gồm `Pedestrian`, `Car` và vùng bỏ qua `DontCare`. Phạm vi dữ liệu là 100 ảnh trong COCO 2017 val, với 1.558 annotation. Chúng tôi so sánh cách baseline chỉ ánh xạ tên lớp với cách proposed áp dụng mapping có trạng thái, xử lý crowd/nhãn chưa rõ và biểu diễn box theo `xyxy` pixel.

Kết quả được ghi trong [`evidence/metrics_summary.json`](evidence/metrics_summary.json): baseline khớp 915/1.558 ca (58,73%); proposed khớp 1.558/1.558 ca (100%) với các dòng `expected` trong CSV. Đây là độ khớp với quy tắc kỳ vọng trong bộ PoC, không phải độ chính xác của mô hình phát hiện vật thể hay đánh giá độc lập của chuyên gia.

## Câu hỏi và phương pháp

**Câu hỏi:** mapping tường minh cùng xử lý vùng crowd và hộp giới hạn có làm giảm lỗi chuyển đổi so với chỉ đổi tên lớp không?

Lược đồ đích kiểu KITTI được giới hạn ở `Pedestrian`, `Car`, `DontCare`. Quy tắc nguồn–đích và lý do được ghi trong [`evidence/mapping.csv`](evidence/mapping.csv): `person` → `Pedestrian`, `car` → `Car`; crowd được đưa vào trạng thái review/ignore; `truck` cần người xem xét; các lớp ngoài phạm vi bị chặn. Baseline giữ cách xử lý đơn giản, còn proposed áp dụng quyết định mapping và xử lý tọa độ `xywh` sang `xyxy` pixel.

## Dữ liệu và quyền sử dụng

- Nguồn: COCO 2017 validation, tập con xác định trước gồm 100 ảnh và 1.558 annotation. Danh sách mẫu, URL ảnh, giấy phép theo ảnh, checksum và mục đích sử dụng nằm trong [`data_manifest.csv`](data_manifest.csv).
- Tệp nhãn rút gọn: [`coco2017/instances_val2017_subset100.json`](coco2017/instances_val2017_subset100.json); mô tả nguồn và cách tải ảnh: [`coco2017/README.md`](coco2017/README.md).
- COCO annotation được phân phối theo điều khoản COCO/CC BY 4.0; giấy phép ảnh Flickr có thể khác nhau theo từng ảnh. Kiểm tra trường `license_ref` trong manifest trước khi tái phân phối ảnh. Ảnh gốc không được commit vào repo.
- Đây là tập validation dùng cho PoC, không đại diện cho toàn bộ COCO hoặc dữ liệu triển khai thực tế.

## Cài đặt và chạy lại

Script dùng Python 3 và thư viện chuẩn. Lệnh dưới đây chạy dữ liệu subset và ghi lại CSV/metrics:

```powershell
python E/src/run_poc.py --coco-json E/coco2017/instances_val2017_subset100.json
```

Lưu ý: script hiện ghi đè `E/evidence/annotations.csv` và `metrics_summary.json`. Nếu muốn giữ kết quả đã commit, hãy sao lưu các file này trước khi chạy. Chế độ `--demo` cũng ghi đè các file đó bằng ba ca minh họa.

**Khả năng tái lập còn thiếu:** file metrics đã commit báo cáo 1.558 ca, nhưng phiên bản hiện tại của `src/run_poc.py` chưa đưa cờ COCO `iscrowd` vào khóa mapping và có đường chạy mặc định là demo. Vì vậy không nên xem lệnh trên là tái tạo chính xác kết quả đã báo cáo cho tới khi pipeline được đồng bộ và chạy lại trên subset. Các số ở phần kết quả được trích nguyên từ metrics đã commit.

Script có thể tạo ảnh overlay khi Pillow và ảnh tương ứng có sẵn tại đường dẫn `file_name`; nếu không, số overlay ghi nhận là 0. Với kết quả hiện tại, `overlays_written` bằng 0. Vì vậy repo chưa cung cấp ảnh overlay từ lần chạy này.

## Kết quả

| Cách làm | Khớp kỳ vọng | Tổng ca | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Baseline | 915 | 1.558 | 58,73% |
| Proposed | 1.558 | 1.558 | 100% |

Đơn vị tính là annotation. Chi tiết từng ca gồm ba dòng `baseline`, `proposed`, `expected` trong [`evidence/annotations.csv`](evidence/annotations.csv). Metrics lưu `tolerance_px: 0`; trường `submission.json` hiện khai báo `tolerance_px: 1`, vì vậy cần đồng bộ metadata này trước khi coi cấu hình báo cáo là hoàn tất.

## Giới hạn và bước tiếp theo

- Dòng `expected` được tạo từ cùng quy tắc mapping của PoC; phép so khớp đo tính nhất quán với quy tắc đã mã hóa, không chứng minh quy tắc luôn đúng về mặt ngữ nghĩa.
- Cần rà soát thủ công các lớp `truck`, crowd và các box sát biên/nhỏ; mapping hiện đánh dấu truck để review thay vì tự suy diễn thành `Car`.
- Chưa có ảnh overlay được ghi ra. Để bổ sung, tải ảnh được phép sử dụng, chạy pipeline với đường dẫn ảnh có thể tìm thấy bởi script, rồi kiểm tra ảnh kết quả trước khi commit.
- Chưa có export CVAT thực tế trong repo. Chỉ thêm export XML/JSON sau khi xuất từ task CVAT thật và kiểm tra quyền chia sẻ dữ liệu tương ứng.

## CVAT và báo cáo

Thư mục `exports/` được dành cho tệp export CVAT sau khi nhóm tạo và kiểm tra export thật. Không đưa ảnh hoặc dữ liệu nguồn có hạn chế chia sẻ vào Git. README và hồ sơ giao nộp hiện ở trạng thái `partial` trong [`submission.json`](submission.json); cập nhật `group_id`, trạng thái, cấu hình dung sai và danh sách thành viên sau khi nhóm xác nhận thông tin còn thiếu.

## Đóng góp

| Thành viên | Phần việc |
| --- | --- |
| Thành viên 1 | Manifest dữ liệu, kiểm tra giấy phép và mapping lớp. |
| Thành viên 2 | Pipeline baseline/proposed, xử lý ca biên và metrics. |
| Thành viên 3 | Tổ chức CVAT exports và hoàn thiện README/báo cáo. |

> Thay các vai trò trên bằng tên thành viên và mô tả đóng góp đã được cả nhóm xác nhận trước khi nộp.

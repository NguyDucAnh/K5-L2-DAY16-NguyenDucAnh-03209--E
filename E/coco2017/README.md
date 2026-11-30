# COCO 2017 (rút gọn 100 ảnh)

- `instances_val2017_subset100.json`: nhãn COCO val2017 của đúng 100 ảnh trong `E/data_manifest.csv` (1.558 box, giữ nguyên định dạng COCO, bbox `xywh`).
- Nguồn: https://cocodataset.org — annotations_trainval2017.zip, tệp `instances_val2017.json`.
- Giấy phép nhãn: CC BY 4.0 (© COCO Consortium, https://cocodataset.org/#termsofuse). Giấy phép từng ảnh nằm trong trường `license` / `flickr_url`.
- Ảnh **không** đưa lên git. Tải ảnh bằng `coco_url` trong JSON hoặc chạy:

```bash
python3 E/src/download_coco.py --data-dir data/coco --out E/data_manifest.csv
```

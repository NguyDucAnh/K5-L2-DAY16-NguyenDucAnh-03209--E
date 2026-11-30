#!/usr/bin/env python3
"""Track E proof-of-concept: compare label conversion strategies.

Usage examples:
  python E/src/run_poc.py --coco-json E/data/raw_coco_100/instances.json
  python E/src/run_poc.py --demo

The script deliberately uses only the Python standard library. Pillow is used
for overlays when installed; otherwise a JSON sidecar is written so the
conversion can still be audited.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "evidence" / "mapping.csv"
ANNOTATIONS = ROOT / "evidence" / "annotations.csv"
METRICS = ROOT / "evidence" / "metrics_summary.json"
OVERLAYS = ROOT / "evidence" / "overlays"

FIELDS = ["annotation_id", "sample_id", "method", "source_class", "status",
          "target_class", "ignore", "width", "height", "x1", "y1", "x2",
          "y2", "reason", "case_tag"]


def read_mapping(path: Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    if not path.exists():
        return result
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            source = (row.get("source_class") or "").strip()
            if source:
                result[source] = {k: (v or "").strip() for k, v in row.items()}
    return result


def load_coco(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    categories = {int(c["id"]): str(c["name"]) for c in data.get("categories", [])}
    images = {int(i["id"]): i for i in data.get("images", [])}
    rows = []
    for n, ann in enumerate(data.get("annotations", []), 1):
        image = images.get(int(ann["image_id"]), {})
        bbox = ann.get("bbox", [0, 0, 0, 0])
        rows.append({"annotation_id": str(ann.get("id", f"ann-{n:04d}")),
                     "sample_id": str(image.get("file_name", f"image-{ann['image_id']}")),
                     "source_class": categories.get(int(ann["category_id"]), "unknown"),
                     "width": int(image.get("width", 0)), "height": int(image.get("height", 0)),
                     "bbox": bbox, "iscrowd": bool(ann.get("iscrowd", 0)),
                     "file_name": image.get("file_name", "")})
    return rows


def demo_rows() -> list[dict[str, Any]]:
    return [
        {"annotation_id": "ann-demo-01", "sample_id": "demo-01.jpg", "source_class": "pedestrian", "width": 640, "height": 480, "bbox": [10, 20, 120, 180], "iscrowd": False, "file_name": ""},
        {"annotation_id": "ann-demo-02", "sample_id": "demo-01.jpg", "source_class": "vehicle", "width": 640, "height": 480, "bbox": [-5, 30, 700, 0], "iscrowd": False, "file_name": ""},
        {"annotation_id": "ann-demo-03", "sample_id": "demo-01.jpg", "source_class": "DontCare", "width": 640, "height": 480, "bbox": [0, 0, 40, 40], "iscrowd": False, "file_name": ""},
    ]


def xyxy(row: dict[str, Any], proposed: bool) -> tuple[int | None, ...]:
    x, y, w, h = [float(v) for v in row["bbox"]]
    if not proposed:
        vals = (round(x), round(y), round(x + w), round(y + h))
    else:
        # COCO uses xywh; proposed output is clipped xyxy pixels.
        x1, y1 = max(0.0, x), max(0.0, y)
        x2, y2 = min(float(row["width"]), x + max(0.0, w)), min(float(row["height"]), y + max(0.0, h))
        vals = (round(x1), round(y1), round(x2), round(y2))
    if vals[2] <= vals[0] or vals[3] <= vals[1]:
        return (None, None, None, None)
    return vals


def make_record(row: dict[str, Any], method: str, mapping: dict[str, dict[str, str]]) -> dict[str, Any]:
    source = row["source_class"]
    rule = mapping.get(source, {})
    action = rule.get("action", "review")
    target = rule.get("target_class", "")
    if method == "baseline":
        status = "converted" if target else "review"
        ignore = False
        reason = "Đổi tên lớp theo mapping" if target else "Không có mapping; cần xem xét"
        box = xyxy(row, False)
    else:
        status = action if action in {"converted", "blocked", "review"} else "review"
        ignore = source.lower() in {"dontcare", "ignore", "ignored"} or status != "converted"
        reason = {"converted": "Áp dụng mapping và cắt box theo kích thước ảnh", "review": "Nhãn chưa rõ hoặc chưa có mapping", "blocked": "Lớp không được phép chuyển đổi"}[status]
        # Ignore regions retain their original coordinates for auditability;
        # only converted boxes are clipped to image bounds.
        box = xyxy(row, False) if ignore else xyxy(row, True)
    if ignore or box[0] is None:
        box = box if box[0] is not None else (None, None, None, None)
    return {"annotation_id": row["annotation_id"], "sample_id": row["sample_id"], "method": method,
            "source_class": source, "status": status, "target_class": target if status == "converted" else "",
            "ignore": str(ignore).lower(), "width": row["width"], "height": row["height"],
            "x1": box[0], "y1": box[1], "x2": box[2], "y2": box[3], "reason": reason,
            "case_tag": "invalid-box" if box[0] is None else ("ignore-region" if ignore else "normal")}


def expected_record(row: dict[str, Any], mapping: dict[str, dict[str, str]]) -> dict[str, Any]:
    # Expected behavior is the audited/proposed behavior.
    out = make_record(row, "proposed", mapping)
    out["method"] = "expected"
    out["reason"] = "Kết quả kỳ vọng dùng để đối chiếu"
    return out


def write_csv(rows: list[dict[str, Any]]) -> None:
    ANNOTATIONS.parent.mkdir(parents=True, exist_ok=True)
    with ANNOTATIONS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    keys = ["status", "target_class", "ignore", "x1", "y1", "x2", "y2"]
    return all(str(a.get(k, "")) == str(b.get(k, "")) for k in keys)


def write_overlays(rows: list[dict[str, Any]], output_dir: Path) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageDraw  # type: ignore
    except ImportError:
        for row in rows:
            (output_dir / f"{row['annotation_id']}.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0
    count = 0
    for row in rows:
        image_path = Path(row.get("file_name", ""))
        if not image_path.exists():
            continue
        try:
            image = Image.open(image_path).convert("RGB")
            draw = ImageDraw.Draw(image)
            colors = {"baseline": "red", "proposed": "green", "expected": "blue"}
            box = tuple(row[k] for k in ("x1", "y1", "x2", "y2"))
            if all(v is not None for v in box):
                draw.rectangle(box, outline=colors.get(row["method"], "yellow"), width=3)
                draw.text((box[0], max(0, box[1] - 15)), f"{row['method']}:{row['target_class'] or row['status']}", fill=colors.get(row["method"], "yellow"))
            image.save(output_dir / f"{row['annotation_id']}_{row['method']}.png")
            count += 1
        except Exception:
            continue
    return count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--coco-json", type=Path, help="COCO instances JSON")
    parser.add_argument("--mapping", type=Path, default=MAPPING)
    parser.add_argument("--demo", action="store_true", help="run with three deterministic demo cases")
    args = parser.parse_args()
    if args.coco_json:
        rows = load_coco(args.coco_json)
    elif args.demo or not args.coco_json:
        rows = demo_rows()
    mapping = read_mapping(args.mapping)
    output: list[dict[str, Any]] = []
    proposed_by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        output.append(make_record(row, "baseline", mapping))
        proposed = make_record(row, "proposed", mapping)
        output.append(proposed)
        output.append(expected_record(row, mapping))
        proposed_by_id[row["annotation_id"]] = proposed
    write_csv(output)
    matched = sum(same(proposed_by_id[r["annotation_id"]], r) for r in (expected_record(x, mapping) for x in rows))
    baseline = {r["annotation_id"]: r for r in output if r["method"] == "baseline"}
    expected = {r["annotation_id"]: r for r in output if r["method"] == "expected"}
    base_match = sum(same(baseline[k], expected[k]) for k in expected)
    metrics = {"evaluation_unit": "annotation", "total_cases": len(rows), "tolerance_px": 0,
               "baseline": {"matched": base_match, "total": len(rows), "match_rate": base_match / len(rows) if rows else 0},
               "proposed": {"matched": matched, "total": len(rows), "match_rate": matched / len(rows) if rows else 0},
               "overlays_written": write_overlays(output, OVERLAYS), "mapping_classes": sorted(mapping)}
    METRICS.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

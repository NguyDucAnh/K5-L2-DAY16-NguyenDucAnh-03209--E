"""Day 16 - De E - Thanh vien 1: tai du lieu COCO val2017, kiem quyen va sinh data_manifest.csv.

Chay lai (tat dinh, khong dung seed):
    python3 E/src/download_coco.py --data-dir data/coco --out E/data_manifest.csv

Cac buoc:
  1. Tai annotations_trainval2017.zip (CC BY 4.0) va giai nen instances_val2017.json.
  2. Chi giu anh co giay phep cho phep chia se lai (CC BY, CC BY-SA, No known copyright,
     US Government Work). Loai anh NC/ND vi bai nop can chia se anh chong box.
  3. Chon anh co lop person/car, uu tien anh co ca hai lop va co ca bien
     (crowd, box cham mep, box < 4px, lop ngoai tap dich). Sap xep tat dinh.
  4. Tai tung anh, tinh SHA-256, ghi manifest.
  5. Ghi nhan COCO 2017 rut gon cua 100 anh vao E/coco2017/ (dua len git; anh thi khong).
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import urllib.request
import zipfile

ANN_URL = "http://images.cocodataset.org/annotations/annotations_trainval2017.zip"
ANN_MEMBER = "annotations/instances_val2017.json"
COCO_TERMS = "https://cocodataset.org/#termsofuse"

# license id trong COCO -> (ten ngan, duoc phep chia se lai)
SHAREABLE = {
    4: "CC-BY-2.0",
    5: "CC-BY-SA-2.0",
    7: "No-known-copyright-restrictions",
    8: "US-Government-Work",
}
TARGET_SOURCE = {"person", "car"}
TINY_PX = 4
EDGE_EPS = 0.5

FIELDS = [
    "sample_id", "source_name", "source_url", "source_version", "source_item_id",
    "access_date", "license_ref", "rights_status", "approved_use", "rights_checked_on",
    "rights_checked_by", "share_allowed", "transformations", "checksum", "role", "group_id",
]


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    tmp = path + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, path)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_annotations(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    json_path = os.path.join(data_dir, ANN_MEMBER)
    if not os.path.exists(json_path):
        zip_path = os.path.join(data_dir, "annotations_trainval2017.zip")
        download(ANN_URL, zip_path)
        with zipfile.ZipFile(zip_path) as z:
            z.extract(ANN_MEMBER, data_dir)
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def score_images(coco):
    cats = {c["id"]: c["name"] for c in coco["categories"]}
    imgs = {i["id"]: i for i in coco["images"]}
    by_img = {}
    for a in coco["annotations"]:
        by_img.setdefault(a["image_id"], []).append(a)

    ranked = []
    for iid, anns in by_img.items():
        im = imgs[iid]
        if im["license"] not in SHAREABLE:
            continue
        names = {cats[a["category_id"]] for a in anns}
        if not names & TARGET_SOURCE:
            continue
        w, h = im["width"], im["height"]
        both = TARGET_SOURCE <= names
        crowd = any(a["iscrowd"] for a in anns)
        edge = any(
            x <= EDGE_EPS or y <= EDGE_EPS or x + bw >= w - EDGE_EPS or y + bh >= h - EDGE_EPS
            for a in anns if not a["iscrowd"]
            for x, y, bw, bh in [a["bbox"]]
        )
        tiny = any(a["bbox"][2] < TINY_PX or a["bbox"][3] < TINY_PX for a in anns)
        other = bool(names - TARGET_SOURCE)
        ranked.append((both * 10 + crowd * 2 + edge + tiny + other, -len(anns), iid))
    ranked.sort(reverse=True)
    return [iid for _, _, iid in ranked], imgs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default="data/coco")
    p.add_argument("--out", default="E/data_manifest.csv")
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--checked-by", default="NguyenDucAnh")
    p.add_argument("--date", default=datetime.date.today().isoformat())
    p.add_argument("--subset-out", default="E/coco2017/instances_val2017_subset100.json",
                   help="Ghi nhan COCO 2017 rut gon (chi cac anh da chon) de dua len git")
    args = p.parse_args()

    coco = load_annotations(args.data_dir)
    version = "val2017-instances-v%s" % coco["info"]["version"]
    ids, imgs = score_images(coco)
    ids = ids[: args.n]

    if args.subset_out:
        keep = set(ids)
        subset = {
            "info": coco["info"],
            "licenses": coco["licenses"],
            "categories": coco["categories"],
            "images": [imgs[i] for i in ids],
            "annotations": [a for a in coco["annotations"] if a["image_id"] in keep],
        }
        os.makedirs(os.path.dirname(args.subset_out) or ".", exist_ok=True)
        with open(args.subset_out, "w", encoding="utf-8") as f:
            json.dump(subset, f, ensure_ascii=False)
        print("wrote subset: %d images, %d annotations to %s"
              % (len(subset["images"]), len(subset["annotations"]), args.subset_out))

    img_dir = os.path.join(args.data_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    rows = []
    for iid in ids:
        im = imgs[iid]
        path = os.path.join(img_dir, im["file_name"])
        download(im["coco_url"], path)
        rows.append({
            "sample_id": "coco-%d" % iid,
            "source_name": "COCO-2017",
            "source_url": im["coco_url"],
            "source_version": version,
            "source_item_id": im["file_name"],
            "access_date": args.date,
            "license_ref": "img:%s (Flickr %s); ann:CC-BY-4.0 (%s)"
                           % (SHAREABLE[im["license"]], im["flickr_url"], COCO_TERMS),
            "rights_status": "allowed",
            "approved_use": "lab-education",
            "rights_checked_on": args.date,
            "rights_checked_by": args.checked_by,
            "share_allowed": "yes",
            "transformations": "none",
            "checksum": "sha256:" + sha256(path),
            "role": "pool",
            # COCO khong co ma canh/chuyen; moi anh la mot nhom doc lap
            "group_id": "coco-img-%d" % iid,
        })

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("wrote %d rows to %s" % (len(rows), args.out))


if __name__ == "__main__":
    main()

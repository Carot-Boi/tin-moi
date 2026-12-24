"""Đọc mọi file loi-doc/**/*.txt thành giong/**/*.mp3 (giọng Hải Đăng). Chạy trên GitHub Actions, xem doc-giong.yml.

Chỉ đọc file mới hoặc đã sửa. giong/index.json ghi file nào đã có giọng: {"bai-1": {"mp3": "giong/bai-1.mp3", "hash": "..."}}
"""
import hashlib
import json
import os
import sys
from pathlib import Path

from giong_hai_dang import GIONG_MAC_DINH, doc

LOI, RA = Path("loi-doc"), Path("giong")
GIONG = os.environ.get("GIONG") or GIONG_MAC_DINH


def main() -> None:
    muc_luc = RA / "index.json"
    cu = json.loads(muc_luc.read_text(encoding="utf-8")) if muc_luc.exists() else {}
    moi, loi = {}, []
    for f in sorted(LOI.rglob("*.txt")):
        ma = f.relative_to(LOI).with_suffix("").as_posix()
        chu = f.read_text(encoding="utf-8-sig").strip()
        if not chu:
            continue
        mp3 = RA / f"{ma}.mp3"
        h = hashlib.sha1(f"{GIONG}|{chu}".encode("utf-8")).hexdigest()[:12]
        if cu.get(ma, {}).get("hash") == h and mp3.exists():
            moi[ma] = cu[ma]
            continue
        try:
            doc(chu, mp3, GIONG)
            moi[ma] = {"mp3": mp3.as_posix(), "hash": h}
            print(f"Đã đọc {ma}", flush=True)
        except Exception as e:   # một file lỗi không làm mất các file khác, giữ giọng cũ nếu có
            print(f"LỖI {ma}: {e}", flush=True)
            loi.append(ma)
            if ma in cu and mp3.exists():
                moi[ma] = cu[ma]
    for ma in set(cu) - set(moi) - set(loi):   # lời đọc đã xoá thì bỏ giọng
        (RA / f"{ma}.mp3").unlink(missing_ok=True)
    RA.mkdir(exist_ok=True)
    muc_luc.write_text(json.dumps(moi, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Xong: {len(moi)} file có giọng, {len(loi)} lỗi")
    if loi:
        sys.exit(1)   # báo đỏ để GitHub gửi email


if __name__ == "__main__":
    main()

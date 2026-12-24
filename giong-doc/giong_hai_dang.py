"""Giọng đọc tiếng Việt "Hải Đăng" (VieNeu-TTS, mã nguồn mở Apache 2.0, chạy trên CPU).

Một file duy nhất, chép vào dự án nào cũng dùng được. Lần đầu chạy sẽ tự cài thư viện
và tự tải mô hình (vài trăm MB, chỉ tải một lần).

Dùng trong Python:
    from giong_hai_dang import doc
    doc("Xin chào, đây là bản tin sáng.", "chao.mp3")
    doc(van_ban_dai, "ban-tin.mp3", giong="Ngọc Huyền")

Dùng ở dòng lệnh:
    python giong_hai_dang.py "Xin chào" -o chao.mp3
    python giong_hai_dang.py --file van-ban.txt -o ban-tin.mp3
    python giong_hai_dang.py "Xin chào" -o chao.wav          # đuôi .wav -> file WAV
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

GIONG_MAC_DINH = "Hải Đăng"     # khác: Ngọc Huyền, Mai Anh, Thùy Dung...
# Ghim phiên bản để không vỡ bất ngờ. tokenizers từ 1.0.0 (15/12/2026) bỏ hàm encode mà vieneu 3.8.7 cần.
THU_VIEN = ["vieneu==3.8.7", "lameenc==1.9.0", "tokenizers==0.23.3", "sea-g2p==0.11.0",
            "onnxruntime==1.32.0", "huggingface_hub==2.7.0", "soxr==1.2.0", "numpy>=2,<3"]
MODEL_SR = 48_000               # VieNeu v3 xuất âm thanh 48 kHz
MP3_SR = 24_000                 # MP3 24 kHz mono: đủ rõ cho giọng nói, file nhỏ
MP3_KBPS = 48

_engine = None


def cai_thu_vien() -> None:
    """Tự cài VieNeu-TTS và bộ mã hoá MP3 nếu máy chưa có."""
    try:
        import lameenc  # noqa: F401
        import vieneu  # noqa: F401
    except ImportError:
        print("Đang cài thư viện giọng đọc (chỉ lần đầu)...", file=sys.stderr)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *THU_VIEN], check=True)


VC_REDIST_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"


def _phien_ban_dll(ten: str) -> tuple[int, ...] | None:
    """Windows: số phiên bản của một DLL hệ thống (vd msvcp140.dll), None nếu không đọc được."""
    import ctypes
    from ctypes import wintypes

    import os

    duong_dan = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / ten
    if not duong_dan.exists():
        return None
    ver = ctypes.WinDLL("version")
    co = ver.GetFileVersionInfoSizeW(str(duong_dan), None)
    if not co:
        return None
    buf = ctypes.create_string_buffer(co)
    if not ver.GetFileVersionInfoW(str(duong_dan), 0, co, buf):
        return None
    ptr, n = ctypes.c_void_p(), wintypes.UINT()
    if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)):
        return None
    ms, ls = ctypes.cast(ptr, ctypes.POINTER(wintypes.DWORD * 4)).contents[2:4]
    return (ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)


def kiem_tra_windows() -> None:
    """onnxruntime mới (VieNeu dùng) sập ngay khi nạp nếu bộ Visual C++ Redistributable của Windows
    cũ hơn 14.40. Sập kiểu này không bắt lỗi được, nên kiểm tra trước và báo cách sửa."""
    if sys.platform != "win32":
        return
    try:
        v = _phien_ban_dll("msvcp140.dll")
    except Exception:
        return
    if v is not None and v < (14, 40):
        sys.exit(
            f"Máy đang có Microsoft Visual C++ Redistributable {'.'.join(map(str, v))}, cần 14.40 trở lên.\n"
            f"Tải và cài bản mới của Microsoft (miễn phí): {VC_REDIST_URL}\n"
            "hoặc chạy trong PowerShell: winget install Microsoft.VCRedist.2015+.x64\n"
            "Cài xong chạy lại là được."
        )


def _mo_hinh():
    global _engine
    if _engine is None:
        kiem_tra_windows()
        cai_thu_vien()
        from vieneu import Vieneu

        _engine = Vieneu()   # lần đầu tự tải mô hình từ Hugging Face
    return _engine


def chia_doan(van_ban: str, toi_da: int = 400) -> list[str]:
    """Chia văn bản dài thành đoạn ngắn (theo dòng, rồi theo câu) để đọc tự nhiên."""
    doan = []
    for dong in re.split(r"\n\s*\n|\n", van_ban):
        dong = " ".join(dong.split())
        if not dong:
            continue
        if len(dong) <= toi_da:
            doan.append(dong)
            continue
        cum = ""
        for cau in re.split(r"(?<=[.!?…;])\s+", dong):
            if cum and len(cum) + len(cau) + 1 > toi_da:
                doan.append(cum)
                cum = cau
            else:
                cum = f"{cum} {cau}".strip()
        if cum:
            doan.append(cum)
    return doan


def doc_am_thanh(van_ban: str, giong: str = GIONG_MAC_DINH, nghi_giay: float = 0.5):
    """Đọc văn bản -> mảng âm thanh float32 48 kHz (numpy)."""
    tts = _mo_hinh()   # tự cài thư viện trước khi import numpy
    import numpy as np

    phan = []
    for i, doan in enumerate(chia_doan(van_ban)):
        if i:
            phan.append(np.zeros(int(MODEL_SR * nghi_giay), dtype=np.float32))
        phan.append(np.asarray(tts.infer(doan, voice=giong), dtype=np.float32))
    if not phan:
        raise ValueError("Văn bản trống, không có gì để đọc.")
    return np.concatenate(phan)


def _ra_mp3(wav) -> bytes:
    import lameenc
    import numpy as np
    import soxr

    pcm = soxr.resample(wav, MODEL_SR, MP3_SR)
    pcm = (np.clip(pcm, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    enc = lameenc.Encoder()
    enc.set_bit_rate(MP3_KBPS)
    enc.set_in_sample_rate(MP3_SR)
    enc.set_channels(1)
    enc.set_quality(2)
    return bytes(enc.encode(pcm)) + bytes(enc.flush())


def _ra_wav(wav) -> bytes:
    import io
    import wave

    import numpy as np

    pcm = (np.clip(wav, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(MODEL_SR)
        w.writeframes(pcm)
    return buf.getvalue()


def doc(van_ban: str, file_ra: str | Path, giong: str = GIONG_MAC_DINH, nghi_giay: float = 0.5) -> Path:
    """Đọc văn bản và lưu ra file (.mp3 hoặc .wav theo đuôi file). Trả về đường dẫn file."""
    file_ra = Path(file_ra)
    wav = doc_am_thanh(van_ban, giong, nghi_giay)
    du_lieu = _ra_wav(wav) if file_ra.suffix.lower() == ".wav" else _ra_mp3(wav)
    file_ra.parent.mkdir(parents=True, exist_ok=True)
    file_ra.write_bytes(du_lieu)
    return file_ra


def main() -> None:
    for s in (sys.stdout, sys.stderr):   # Windows: in được tiếng Việt
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    p = argparse.ArgumentParser(description="Đọc tiếng Việt bằng giọng Hải Đăng (VieNeu-TTS).")
    p.add_argument("van_ban", nargs="?", help="văn bản cần đọc (hoặc dùng --file)")
    p.add_argument("--file", help="đọc văn bản từ file .txt (UTF-8)")
    p.add_argument("-o", "--ra", default="giong-doc.mp3", help="file kết quả .mp3 hoặc .wav")
    p.add_argument("--giong", default=GIONG_MAC_DINH, help=f"tên giọng (mặc định {GIONG_MAC_DINH})")
    p.add_argument("--nghi", type=float, default=0.5, help="số giây nghỉ giữa các đoạn")
    a = p.parse_args()
    van_ban = Path(a.file).read_text(encoding="utf-8") if a.file else a.van_ban
    if not van_ban:
        p.error("cần văn bản hoặc --file")
    ra = doc(van_ban, a.ra, a.giong, a.nghi)
    print(f"Đã lưu: {ra} ({ra.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

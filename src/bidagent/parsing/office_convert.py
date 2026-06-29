import os
import shutil
import subprocess
from pathlib import Path

_WIN_PATHS = [
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
]


def find_soffice() -> str | None:
    """Locate the LibreOffice executable: $BIDAGENT_SOFFICE, then PATH, then common Windows paths."""
    env = os.getenv("BIDAGENT_SOFFICE")
    if env and Path(env).exists():
        return env
    found = shutil.which("soffice") or shutil.which("soffice.exe")
    if found:
        return found
    for cand in _WIN_PATHS:
        if Path(cand).exists():
            return cand
    return None


def convert_to(path: str, target_suffix: str, outdir: str) -> str:
    """用 LibreOffice 把 .doc/.xls/.ppt 转成 .docx/.xlsx/.pptx。返回输出文件路径。

    需要本机装好 LibreOffice(或设 BIDAGENT_SOFFICE 指向 soffice.exe)。
    用独立的 UserInstallation profile 避免并发实例的锁冲突。
    """
    soffice = find_soffice()
    if not soffice:
        raise RuntimeError(
            "LibreOffice (soffice) 未找到 —— 请安装 LibreOffice,"
            "或设置环境变量 BIDAGENT_SOFFICE 指向 soffice.exe 路径"
        )
    Path(outdir).mkdir(parents=True, exist_ok=True)
    profile = Path(outdir) / f"_lo_profile_{os.getpid()}"
    cmd = [
        soffice, "--headless", "--norestore", "--nologo", "--nofirststartwizard",
        f"-env:UserInstallation={profile.as_uri()}",  # 正确的 file:/// URI(Windows 下 file://C:\.. 会失败)
        "--convert-to", target_suffix,
        "--outdir", str(outdir),
        str(path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    except subprocess.CalledProcessError as e:
        detail = (e.stderr or b"").decode("utf-8", "ignore") + " | " + (e.stdout or b"").decode("utf-8", "ignore")
        raise RuntimeError(
            f"LibreOffice 转换失败 ({target_suffix}): {detail[:500]}"
        ) from e
    out = Path(outdir) / f"{Path(path).stem}.{target_suffix}"
    if not out.exists():
        raise RuntimeError(f"LibreOffice 转换未产出预期文件: {out}")
    return str(out)

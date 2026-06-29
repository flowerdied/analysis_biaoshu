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


def convert_to(path: str, target_suffix: str, outdir: str, *, retries: int = 3) -> str:
    """用 LibreOffice 把 .doc/.xls/.ppt 转成 .docx/.xlsx/.pptx。返回输出文件路径。

    需要本机装好 LibreOffice(或设 BIDAGENT_SOFFICE 指向 soffice.exe)。
    soffice --headless 对 profile 锁敏感、背靠背调用偶发失败,故带重试 + 每次新 profile。
    """
    import time

    soffice = find_soffice()
    if not soffice:
        raise RuntimeError(
            "LibreOffice (soffice) 未找到 —— 请安装 LibreOffice,"
            "或设置环境变量 BIDAGENT_SOFFICE 指向 soffice.exe 路径"
        )
    Path(outdir).mkdir(parents=True, exist_ok=True)
    out = Path(outdir) / f"{Path(path).stem}.{target_suffix}"

    last_err = "未知错误"
    for attempt in range(retries):
        profile = Path(outdir) / f"_lo_profile_{os.getpid()}_{attempt}"  # 每次新 profile,避开残留锁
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
            last_err = "rc=" + str(e.returncode) + " | " + (
                (e.stderr or b"").decode("utf-8", "ignore") + " | " + (e.stdout or b"").decode("utf-8", "ignore")
            )[:300]
            time.sleep(1 + attempt)  # 退避:1s, 2s
            continue
        except subprocess.TimeoutExpired:
            last_err = "soffice 超时(>180s)"
            time.sleep(1 + attempt)
            continue
        if out.exists():
            return str(out)
        last_err = f"未产出预期文件 {out}"
        time.sleep(1 + attempt)
    raise RuntimeError(f"LibreOffice 转换失败 ({target_suffix}),重试 {retries} 次仍失败: {last_err}")

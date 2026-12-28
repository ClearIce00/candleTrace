"""打开已运行的复盘台，未启动时在本窗口提供服务。"""
from pathlib import Path
from urllib.request import urlopen
import os
import sys
import runpy
import webbrowser

if __name__=="__main__":
    port=int(os.environ.get("CANDLETRACE_PORT", "8766"))
    url=f"http://127.0.0.1:{port}/"
    try:
        with urlopen(url,timeout=2) as r:
            if "A股量化研究台" not in r.read(2048).decode("utf8",errors="ignore"):
                raise SystemExit(f"端口 {port} 被其他应用占用。")
    except OSError:
        runpy.run_path(str(Path(__file__).with_name("dashboard.py")),run_name="__main__")
    else:
        if "--quiet" not in sys.argv:
            webbrowser.open(url)

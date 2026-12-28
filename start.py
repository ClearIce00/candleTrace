"""烛迹统一入口。基础功能不需要安装第三方包。"""
import argparse
import os
import subprocess
import sys
import venv
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / '选股研究'
ENV = ROOT / '.venv'
PYTHON = ENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
sys.path.insert(0, str(APP))
from daily_cache import DEFAULT, cutoff, market, sync


def main():
    parser = argparse.ArgumentParser(description='烛迹 · A股量化研究台')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true', help='跳过日线下载')
    mode.add_argument('--update', action='store_true', help='只更新日线，失败返回非零状态')
    mode.add_argument('--market', action='store_true', help='只更新沪深京整包')
    mode.add_argument('--increment', action='store_true', help='更新沪深京收盘分区')
    mode.add_argument('--reproduce', action='store_true', help='自动准备真实五分钟数据并复现固定季度')
    mode.add_argument('--install', action='store_true', help='安装高级研究可选依赖')
    parser.add_argument('--codes', nargs='+', help='空格分隔的沪深代码')
    parser.add_argument('--start', type=date.fromisoformat, help='起始日，默认近一年')
    parser.add_argument('--quiet', action='store_true', help='不自动打开浏览器')
    parser.add_argument('--port', type=int, default=8766, help='本地端口')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('端口应在 1 至 65535 之间')
    if args.increment:
        from increments import update
        update()
        return 0
    if args.reproduce:
        if not PYTHON.exists() or subprocess.call([PYTHON, '-c', 'import duckdb,numpy,pandas']):
            subprocess.run([sys.executable, ROOT/'start.py','--install'],check=True)
        code = subprocess.call([PYTHON,'-u',APP/'reproduce.py'],cwd=APP)
        return code or subprocess.call([PYTHON,APP/'check_replica.py'],cwd=APP)
    if args.install:
        if not PYTHON.exists():
            venv.create(ENV, with_pip=True)
        subprocess.run([PYTHON, '-m', 'pip', 'install', '-r', ROOT/'requirements.txt'], check=True)
        return subprocess.call([PYTHON, '-m', 'pip', 'check'])
    if args.market:
        market()
        return 0
    if not args.offline:
        last = cutoff()
        first = args.start or last - timedelta(days=365)
        if first > last:
            parser.error('起始日不能晚于 '+str(last))
        failures = 0
        watch = ROOT / '自选股.txt'
        codes = args.codes or (watch.read_text(encoding='utf-8-sig').split() if watch.exists() else DEFAULT)
        if not codes:
            parser.error('自选股.txt 为空')
        for code in dict.fromkeys(codes):
            try:
                sync(code, first, last)
            except Exception as exc:
                print(f'{code} 更新失败，保留已写入缓存。{exc}', file=sys.stderr)
                failures += 1
        if args.update:
            return int(bool(failures))
    os.environ['CANDLETRACE_PORT'] = str(args.port)
    if args.offline:
        os.environ['CANDLETRACE_NO_MONITOR'] = '1'
    options = ['--quiet'] if args.quiet else []
    return subprocess.call([PYTHON if PYTHON.exists() else sys.executable, APP/'launch.py', *options], cwd=APP)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        sys.exit(f'操作失败，请检查网络、磁盘空间和写入权限。{exc}')

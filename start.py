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
    mode.add_argument('--transfer',action='store_true',help='复验 S78 迁移因子')
    mode.add_argument('--timing',action='store_true',help='加仓和退出研究，先运行 --edge')
    mode.add_argument('--edge',action='store_true',help='回放入场交叉实验并更新生命周期诊断')
    mode.add_argument('--life',action='store_true',help='独立回放 S78 并导出全生命周期诊断')
    mode.add_argument('--catalog',action='store_true',help='导出本地策略中心与历史五分钟成交图')
    mode.add_argument('--zd',action='store_true',help='ZD 统一策略，先运行 --core')
    mode.add_argument('--runner',action='store_true',help='高开组合、首仓与续持实验，先运行 --core')
    mode.add_argument('--core',action='store_true',help='核心独立实验，先运行 --cross')
    mode.add_argument('--cross',action='store_true',help='早退交叉实验，先运行 --duo')
    mode.add_argument('--advance',action='store_true',help='三席进阶实验，先运行 --duo')
    mode.add_argument('--duo',action='store_true',help='复算三席 S7、S8 及组合，先运行 --cap')
    mode.add_argument('--cap',action='store_true',help='79 个策略原规则与三股上限双向复算')
    mode.add_argument('--quality',action='store_true',help='策略有效性与滚动验证')
    mode.add_argument('--audit',action='store_true',help='全期审计、独立年度和跨年连续账户')
    mode.add_argument('--years',action='store_true',help='按年度回测真实行情和滚动验证')
    mode.add_argument('--daily',action='store_true',help='同步自选和全市场收盘分区')
    parser.add_argument('--end',type=date.fromisoformat,help='区间截止日')
    parser.add_argument('--refresh',action='store_true',help='重新计算区间档案')
    mode.add_argument('--install', action='store_true', help='安装高级研究可选依赖')
    parser.add_argument('--codes', nargs='+', help='空格分隔的沪深代码')
    parser.add_argument('--start', type=date.fromisoformat, help='起始日，默认近一年')
    parser.add_argument('--quiet', action='store_true', help='不自动打开浏览器')
    parser.add_argument('--port', type=int, default=8766, help='本地端口')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('端口应在 1 至 65535 之间')
    if args.daily:
        update_code=subprocess.call([sys.executable,ROOT/'start.py','--update'])
        market_code=subprocess.call([sys.executable,ROOT/'start.py','--increment'])
        return market_code or update_code
    if args.increment:
        from increments import update
        update()
        return 0
    if args.reproduce or args.years or args.audit or args.quality or args.cap or args.duo or args.advance or args.cross or args.core or args.runner or args.zd or args.transfer or args.timing or args.edge or args.life or args.catalog:
        if not PYTHON.exists() or subprocess.call([PYTHON, '-c', 'import duckdb,numpy,pandas']):
            subprocess.run([sys.executable, ROOT/'start.py','--install'],check=True)
        if args.advance or args.cross or args.core or args.runner or args.zd or args.transfer or args.timing or args.edge or args.life or args.catalog:
            if args.start or args.end:parser.error('进阶实验使用固定五年区间')
            return subprocess.call([PYTHON,'-u',APP/('timing.py' if args.timing else 'edge.py' if args.edge else 'life.py' if args.life else 'catalog.py' if args.catalog else 'transfer.py' if args.transfer else 'zd_report.py' if args.zd else 'runner.py' if args.runner else 'core_run.py' if args.core else 'cross.py' if args.cross else 'advance.py')],cwd=APP)
        if args.duo:
            if args.start or args.end:parser.error('三席组合使用固定五年区间')
            return subprocess.call([PYTHON,'-u',APP/'duo.py'],cwd=APP)
        if args.cap:
            if args.start or args.end:parser.error('限仓实验使用固定历史区间')
            return subprocess.call([PYTHON,'-u',APP/'cap_run.py']+(['--refresh'] if args.refresh else []),cwd=APP)
        if args.quality:
            if args.start or args.end:parser.error('策略验证使用固定五年区间')
            return subprocess.call([PYTHON,'-u',APP/'quality.py']+(['--refresh'] if args.refresh else []),cwd=APP)
        if args.audit:
            if args.start or args.end:parser.error('审计使用完整五年，不能指定起止日')
            return subprocess.call([PYTHON,'-u',APP/'audit_run.py','all']+(['--refresh'] if args.refresh else []),cwd=APP)
        if args.years:
            from windows_run import FIRST,LAST
            parameters=[str(args.start or FIRST),str(args.end or LAST)]
            if args.refresh:
                parameters.append('--refresh')
            return subprocess.call([PYTHON,'-u',APP/'windows_run.py',*parameters],cwd=APP)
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

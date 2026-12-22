#!/usr/bin/env python3
"""Read-only summary of the registered XSTK duel, not another decision engine."""
import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]


def summarize(report):
    duel = report['duel']
    deltas = {item['mode']: 100 * item['delta3'] for item in report.get('comparisons', [])}
    cases = []
    for case in duel['cases']:
        missing = [key for key in ('enoughLift', 'positive', 'evidencePassed') if not case[key]]
        if case['requiresForecast'] and not duel['lawPassed']:
            missing.append('lawPassed')
        cases.append({'mode': case['mode'], 'deltaPP': deltas.get(case['mode']),
                      'logE': case['logE'], 'eligible': case['eligible'], 'missing': missing})
    return {'baseline': duel['baseline'], 'cutoff': report['lock']['last'],
            'n': report['n'], 'minimum': duel['minimum'], 'first': report['first'],
            'last': report['last'], 'decision': duel['decision'], 'enough': duel['enough'],
            'logGainVsUniform': report.get('logGainVsUniform'), 'cases': cases if report['n'] else []}


def main():
    parser = argparse.ArgumentParser(description='Chấm lại --duel từ index.html, không ghi tệp hay tải dữ liệu.')
    parser.add_argument('--format', choices=['text', 'json'], default='text')
    args = parser.parse_args()
    try:
        run = subprocess.run(['node', 'top10_qa.js', '--duel'], cwd=ROOT, stdout=subprocess.PIPE, check=True)
        summary = summarize(json.loads(run.stdout))
        latest = json.loads((ROOT / 'vietlott_535.json').read_bytes())[-1]['draw_id']
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, IndexError) as exc:
        parser.exit(1, f'Không thể xác minh báo cáo: {exc}\n')
    page_last = summary['last'] or summary['cutoff']
    if latest != page_last:
        parser.exit(1, f'Lệch kỳ: index.html #{page_last}, JSON #{latest}. Kiểm tra bản dựng.\n')
    if args.format == 'json':
        print(json.dumps(summary, ensure_ascii=False))
        return
    print(f"{summary['decision']} | {summary['baseline']} | sau #{summary['cutoff']} | "
          f"{summary['n']} kỳ mới (tối thiểu {summary['minimum']})")
    if not summary['n']:
        print(f"Chờ #{page_last + 1}; chưa có bằng chứng tiến cứu.")
        return
    print(f"#{summary['first']}–#{page_last} | logGainVsUniform={summary['logGainVsUniform']:+.4f}")
    for case in summary['cases']:
        missing = ([] if summary['enough'] else ['enough']) + case['missing']
        state = 'xem xét' if case['eligible'] else 'thiếu ' + ', '.join(missing)
        print(f"{case['mode']}: Δ={case['deltaPP']:+.4f} điểm % | logE={case['logE']:+.4f} | {state}")


if __name__ == '__main__':
    main()

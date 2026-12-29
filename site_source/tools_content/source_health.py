"""Record podcast source checks and report repeated failures.

Exit with code 1 after two consecutive failing checks and each seven further failures. GitHub handles
failed-workflow notifications. A completed check with nothing new resets the failure count.
"""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

ALERT_AFTER = 2
REMIND_EVERY = 7
BENIGN = ('waits until next scheduled check', 'No filing or excess filings')  # normal, not a failure


def outcome(entry):
    status = entry.get('status')
    if status in ('not_due', 'paused'):  # not looked at: neither a success nor a failure
        return 'not_due'
    if entry.get('degraded') or entry.get('companies_failed'):
        return 'failed'  # some of it could not be checked, whatever else was added
    if status != 'skipped':
        return 'added' if status == 'added' else 'ok'
    return 'ok' if any(text in str(entry.get('reason')) for text in BENIGN) else 'failed'


def why(entry):
    failed, tally = entry.get('companies_failed'), entry.get('tally') or {}
    said = str(entry.get('reason') or entry.get('degraded') or ('companies not read: %s' % failed if failed else ''))
    if tally.get('candidates'):
        said = '待核%d/已判%d/打不开%d/没读到%d %s' % (tally['candidates'], tally['judged'], tally['failed'], tally['unread'], said)
    return said.strip()


def word(entry):
    result, status = outcome(entry), entry.get('status')
    if status == 'paused':
        return '暂停新增'
    if result == 'failed':
        return {'added': '有新增，部分失败', 'unchanged': '部分失败'}.get(status, '失败')
    return {'added': '有新增', 'ok': '无更新', 'not_due': '本次不查'}[status if status == 'added' else result]


def update(sources, state, run_id):
    """Return updated counts and alerts. Retrying a workflow run does not count twice."""
    state, alerts = dict(state), []
    for name, entry in sorted(sources.items()):
        if not isinstance(entry, dict) or 'status' not in entry:
            continue
        result = outcome(entry)
        row = dict(state.get(name) or {'failures': 0})
        if result == 'failed':
            if row.get('last_failed_run') == run_id:
                continue
            row.pop('failed_day', None)
            row['last_failed_run'] = run_id
            count = row['failures'] = row.get('failures', 0) + 1
            row['error'] = why(entry)[:200]
            last_alert = row.get('last_alert_count')
            if count >= ALERT_AFTER and (last_alert is None or count - last_alert >= REMIND_EVERY):
                alerts.append('%s 已连续 %d 次失败：%s' % (name, count, row['error']))
                row['last_alert_count'] = count
        elif result != 'not_due':
            row = {'failures': 0, 'last_ok_run': run_id}
        state[name] = row
    return state, alerts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--result', required=True, type=Path)
    parser.add_argument('--state', required=True, type=Path)
    parser.add_argument('--run-id', default=datetime.now(timezone.utc).isoformat())
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    sources = json.loads(args.result.read_text(encoding='utf-8-sig'))['sources']
    try:
        state = json.loads(args.state.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        state = {}  # first run, or the cached file was lost: counting starts again
    state, alerts = update(sources, state, args.run_id)
    args.state.parent.mkdir(parents=True, exist_ok=True)
    args.state.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding='utf-8')
    lines = ['| 来源 | 结果 | 连续失败（次） | 说明 |', '|---|---|---|---|']
    for name, entry in sorted(sources.items()):
        if isinstance(entry, dict) and 'status' in entry:
            lines.append('| %s | %s | %d | %s |' % (name, word(entry), state.get(name, {}).get('failures', 0),
                                                    why(entry)[:120].replace('|', '/')))
    table = '\n'.join(lines)
    print(table)
    if args.summary:
        with args.summary.open('a', encoding='utf-8') as out:
            out.write('\n' + table + '\n')
    for line in alerts:
        print('::error::' + line)
    return 1 if alerts else 0


if __name__ == '__main__':
    sys.exit(main())

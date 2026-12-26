#!/usr/bin/env python3
"""Fail-closed SATWE Markdown gates. Python 3 standard library only.
Exit: 0 all PASS; 1 any FAIL; 2 UNVERIFIED/configuration/input error.
No raw OUT text, project fields, or absolute paths are emitted.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from parse_satwe_out import parse_all


def read(path):
    if not path.is_file():
        return ''
    data = path.read_bytes()
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return data.decode(encoding).replace('\x00', '').replace('\r', '')
        except UnicodeDecodeError:
            pass
    return ''


def evaluate(root, spec):
    limits, params, scope = (spec.get(k, {}) for k in ('limits', 'params', 'scope'))
    rows = []
    def gate(name, values, expected, predicate, source, complete=True):
        if not values or expected is None or not complete:
            state = 'UNVERIFIED'
        elif not all(isinstance(v, (int, float, str)) and (not isinstance(v, float) or math.isfinite(v)) for v in values):
            state = 'UNVERIFIED'
        else:
            state = 'PASS' if all(predicate(v, expected) for v in values) else 'FAIL'
        rows.append((name, state, ', '.join(str(v) for v in values) or '缺失', str(expected) if expected is not None else '未配置', source))
    wm, wz, wd, ck, wg = [read(root / n) for n in ('WMASS.OUT', 'WZQ.OUT', 'WDISP.OUT', 'CHECK.OUT', 'WGCPJ.OUT')]
    # Reuse numeric table parser, but never its zero fallbacks as evidence.
    d = parse_all(root)
    floors = scope.get('floors', [])
    base = scope.get('base_floor')
    err = [int(v) for v in re.findall(r'数检结果共有错误[:：]\s*(\d+)', ck)]
    gate('CHECK错误数', err, 0, lambda v,t:v == t, 'CHECK.OUT')
    warnings = [int(v) for v in re.findall(r'数检结果共有警告[:：]\s*(\d+)', ck)]
    gate('CHECK警告数', warnings, 0, lambda v,t:v == t, 'CHECK.OUT')
    # Only a fully recognized empty per-floor report can prove zero overlimits.
    seen = set()
    unknown = []
    for line in wg.splitlines():
        s = line.strip()
        if not s or re.fullmatch(r'[-|\s]+', s):
            continue
        m = re.fullmatch(r'\|\s*第\s*(\d+)\s*层配筋、验算\s*\|', s)
        if m:
            seen.add(int(m[1])); continue
        if s.startswith('|') and s.endswith('|') and any(k in s for k in ('SATWE 超限信息输出文件', 'WGCPJ.OUT', '工程项目：', '项目编号：')):
            continue
        if re.fullmatch(r'\|\s*\d+年\d+月\d+日\d+时\d+分\s*\|', s):
            continue
        unknown.append(s)
    explicit = any(re.search(r'超限|不足|N\s*=', s) for s in unknown)
    gate('WGCPJ超限', [1 if explicit else 0] if wg else [], 0, lambda v,t:v == t,
         'WGCPJ.OUT', explicit or (bool(floors) and seen == set(floors) and not unknown))
    modes = d['modes'] if wz else []
    trans = [m['T'] for m in modes if m['trans'] > .5]
    tors = [m['T'] for m in modes if m['rot'] > .5]
    gate('扭转/平动周期比', [round(max(tors)/max(trans), 5)] if tors and trans else [], limits.get('period_ratio_max'), lambda v,t:v <= t, 'WZQ.OUT 按振型系数>0.5识别')
    eff_pairs = re.findall(r'([XY]) 方向的有效质量系数:\s*([\d.]+)%', wz)
    eff = [float(v) for _, v in eff_pairs]
    gate('有效质量系数 X/Y (%)', eff, limits.get('eff_mass_min_pct'), lambda v,t:v >= t, 'WZQ.OUT', len(eff) == 2 and {axis for axis, _ in eff_pairs} == {'X','Y'})
    cases = d['disp_cases'] if wd else {}
    for label, key, field, limit, is_min in [('地震层间位移角分母', 'eq_cases', 'drift_den', 'drift_eq_denom_min', True), ('规定水平力位移比', 'prescribed_cases', 'ratio_u', 'disp_ratio_max', False)]:
        ids = scope.get(key, [])
        complete = bool(ids and floors) and all(str(i) in cases and {r['fl'] for r in cases[str(i)]['rows']} == set(floors) and len(cases[str(i)]['rows']) == len(floors) for i in ids)
        values = [r[field] for i in ids for r in cases.get(str(i), {}).get('rows', [])]
        gate(label, [min(values) if is_min else max(values)] if values else [], limits.get(limit), (lambda v,t:v >= t) if is_min else (lambda v,t:v <= t), 'WDISP.OUT 指定工况/逐层包络', complete)
    shear = [r['rsw'] for k in ('x_cqc', 'y_cqc') for r in d[k] if r['fl'] == base] if wz else []
    gate('底层剪重比 X/Y (%)', shear, limits.get('min_shear_ratio_pct'), lambda v,t:v >= t, 'WZQ.OUT CQC 指定自然层', len(shear) == 2)
    gw_pairs = re.findall(r'([XY])向刚重比\s+EJd/GH(?:\*\*2|²)\s*=\s*([\d.]+)', wm)
    gw = [float(v) for _, v in gw_pairs]
    gw_complete = len(gw) == 2 and {axis for axis, _ in gw_pairs} == {'X','Y'}
    gate('刚重比 EJd/GH² X/Y', gw, limits.get('gw_ejd_min'), lambda v,t:v >= t, 'WMASS.OUT 原文；不使用gw回退值', gw_complete)
    gate('免重力二阶效应刚重比', gw, limits.get('gw_ejd_no_pdelta'), lambda v,t:v >= t, 'WMASS.OUT', gw_complete)
    towers = [int(v) for v in re.findall(r'^\s*\d+\(\s*\d+\)\s+(\d+)\s+\d+\(', wm, re.M)]
    gate('材料表单塔适用范围', towers, 1, lambda v,t:v == t, 'WMASS.OUT；多塔需扩展解析')
    material = {}
    for line in wm.splitlines():
        m = re.match(r'^\s*(\d+)\(\s*\d+\)\s+1\s+(.*)', line)
        if m:
            cells = re.findall(r'(\d+)\(\s*([\d.]+)\s*/[^)]*\)', m[2])
            if len(cells) == 3:
                material[int(m[1])] = cells
    wanted = spec.get('concrete_by_floor', {})
    matched = []
    complete = bool(floors) and set(material) == set(floors) and set(map(int, wanted)) == set(floors)
    for fl in floors:
        for idx, kind in [(1, 'column'), (2, 'wall')]:
            if fl in material and kind in wanted.get(str(fl), {}):
                count, grade = material[fl][idx]
                if int(count): matched.append(float(grade) == float(wanted[str(fl)][kind]))
            else: complete = False
    gate('墙柱混凝土等级逐层匹配', matched, True, lambda v,t:v == t, 'WMASS.OUT 材料表', complete)
    for key in ('JB', 'JC'):
        values = [int(v) for v in re.findall(r'\b'+key+r'\s*=\s*(\d+)', wm)]
        expected = float(params[key]) if key in params else None
        gate('箍筋 '+key, values, expected, lambda v,t:v == t, 'WMASS.OUT N/mm²')
    for name, pattern, expected in [('屋面活雪风同时组合', r'屋面活荷载是否与雪荷载和风荷载同时组合[：:]\s*(是|否)', '否' if params.get('check_snow_no_combo') is True else ('是' if params.get('check_snow_no_combo') is False else None)), ('自动计算现浇板自重', r'是否自动计算现浇楼板自重[：:]\s*(是|否)', params.get('slab_self_weight'))]:
        gate(name, re.findall(pattern, wm), expected, lambda v,t:v == t, 'WMASS.OUT')
    ucs, counts, files = [], {}, []
    for fl in floors:
        path = root / ('WPJ%d.OUT' % fl)
        s = read(path); files.append(path)
        blocks = re.split(r'(?=\bN-C\s*=)', s)[1:]
        counts[fl] = 0
        for block in blocks:
            # Stop at the next member section; do not include wall Uc.
            block = re.split(r'墙配筋和验算输出|梁配筋和验算输出|\bN-[BW]\s*=', block)[0]
            found = re.findall(r'\bUc\s*=\s*([\d.]+)', block)
            if found:
                counts[fl] += 1; ucs.extend(map(float, found))
    complete = bool(floors) and all(fl in material and counts[fl] == int(material[fl][1][0]) for fl in floors)
    gate('全楼柱最大轴压比 Uc', [max(ucs)] if ucs else [], limits.get('col_uc_max'), lambda v,t:v <= t, 'WPJ逐层 N-C 柱段；计数对照材料表', complete)
    required = [root/n for n in ('CHECK.OUT','WGCPJ.OUT','WMASS.OUT','WZQ.OUT','WDISP.OUT')] + files
    existing = [p for p in required if p.is_file() and p.stat().st_size]
    span = round(max(p.stat().st_mtime for p in existing)-min(p.stat().st_mtime for p in existing), 2) if existing else None
    gate('批次文件时间跨度 (s)', [span] if span is not None else [], scope.get('max_mtime_span_seconds'), lambda v,t:v <= t, '仅为混批筛查；同批次仍须人工确认', len(existing) == len(required))
    manifest = [(p.name, hashlib.sha256(p.read_bytes()).hexdigest()) for p in existing]
    return rows, manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('satwe_out_dir', type=Path)
    ap.add_argument('--spec', type=Path, required=True)
    args = ap.parse_args()
    try:
        if not args.satwe_out_dir.is_dir(): raise ValueError('input')
        spec = json.loads(args.spec.read_text(encoding='utf-8'))
        rows, manifest = evaluate(args.satwe_out_dir, spec)
    except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError):
        print('# SATWE 硬门禁\n\nUNVERIFIED：输入目录、配置或格式无法验证。')
        return 2
    overall = 'FAIL' if any(r[1] == 'FAIL' for r in rows) else ('UNVERIFIED' if any(r[1] == 'UNVERIFIED' for r in rows) else 'PASS')
    print('# SATWE 硬门禁体检报告\n\n总状态：**'+overall+'**\n')
    print('| 必检项 | 状态 | 实测 | 门槛/期望 | 证据口径 |\n| --- | --- | --- | --- | --- |')
    for row in rows: print('| '+' | '.join(row)+' |')
    print('\n缺失字段、覆盖不足或未配置门槛均为 UNVERIFIED。PASS 仅代表所列模板核查；不替代结构设计审查。\n\n## 输入指纹\n\n文件名与 SHA-256（不输出原件内容或项目字段）。\n')
    for name, digest in manifest: print('- `'+name+'`：`'+digest+'`')
    return {'PASS':0, 'FAIL':1, 'UNVERIFIED':2}[overall]


if __name__ == '__main__':
    sys.exit(main())

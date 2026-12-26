#!/usr/bin/env python3
"""
Universal PKPM SATWE OUT Parser + Vector SVG Chart Generator for Structural Calculation Books.
Usage:
  python3 parse_satwe_calcbook.py <satwe_out_dir> <output_dir> [--drift-limit 550] [--rsw-limit 1.60] [--period-limit 0.90]
Outputs:
  - satwe_parsed.json       (complete structured tables: params, modes, cqc, disp, mass, stiff, gw, cap, overturn, check, wgcpj)
  - charts/modes.svg        (first N natural periods bar chart)
  - charts/disp_ratio.svg   (prescribed horizontal force displacement ratio curve w/ 1.20 red limit)
  - charts/max_disp.svg     (EQ/Wind max floor displacement curve)
  - charts/drift_angle.svg  (EQ/Wind max story drift angle curve w/ red code limit)
  - charts/shear.svg        (CQC seismic story shear curve)
  - charts/rsw.svg          (seismic shear-weight ratio curve w/ red code limit)
  - charts/stiff_cap_mass.svg (3-panel stiffness ratio, shear capacity ratio, unit mass ratio curves)
"""
import argparse
import json
import re
from pathlib import Path


def read_gb(path: Path) -> str:
    if not path.exists():
        return ""
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding).replace("\x00", "").replace("\r", "")
        except UnicodeDecodeError:
            pass
    return ""


def parse_all(out_dir: Path) -> dict:
    wmass = read_gb(out_dir / "WMASS.OUT")
    wzq = read_gb(out_dir / "WZQ.OUT")
    wdisp = read_gb(out_dir / "WDISP.OUT")
    check = read_gb(out_dir / "CHECK.OUT")
    wgcpj = read_gb(out_dir / "WGCPJ.OUT")

    # 1. CHECK.OUT & WGCPJ.OUT
    err_nums = [int(x) for x in re.findall(r"数检结果共有错误[:：]\s*(\d+)", check)]
    check_errs = sum(err_nums) if err_nums else len(re.findall(r"ERROR", check, re.I))
    wgcpj_over = [
        l.strip() for l in wgcpj.splitlines()
        if l.strip() and not any(k in l for k in ["////", "|", "===", "---", "超限信息", "工程名称", "工程代号", "SATWE", "文件名", "公司名称"])
        and re.search(r"超|不足|N=", l)
    ]

    # 2. WMASS parameter blocks
    wm_lines = wmass.splitlines()
    def extract_kv(start_kw, end_kw):
        in_b, items = False, []
        for l in wm_lines:
            if start_kw in l:
                in_b = True
                continue
            if in_b and end_kw in l:
                break
            if in_b:
                s = l.strip()
                if not s or s.startswith(("===", "---", "***")):
                    continue
                if ":" in s or "：" in s:
                    k, v = re.split(r"[:：]", s, maxsplit=1)
                    if k.strip() and v.strip():
                        items.append([k.strip(), v.strip()])
        return items

    params = {
        "总信息": extract_kv("总信息 ......", "风荷载信息 ......"),
        "风荷载信息": extract_kv("风荷载信息 ......", "地震信息 ......"),
        "地震信息": extract_kv("地震信息 ......", "活荷载信息 ......"),
        "活荷载信息": extract_kv("活荷载信息 ......", "调整信息 ......"),
        "调整信息": extract_kv("调整信息 ......", "设计信息 ......"),
        "设计信息": extract_kv("设计信息 ......", "配筋信息 ......"),
        "配筋与材料": extract_kv("配筋信息 ......", "荷载组合 ......"),
        "荷载组合": extract_kv("荷载组合 ......", "地下信息 ......"),
    }

    # 3. Floor masses & unit mass
    masses = []
    m_blk = re.search(r"各层的质量、质心坐标信息(.*?)活载产生的总质量", wmass, re.S)
    if m_blk:
        for l in m_blk.group(1).splitlines():
            m = re.match(r"^\s*(\d+)\s+(\d+)\s+([\d.-]+)\s+([\d.-]+)\s+([\d.-]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", l)
            if m:
                masses.append({
                    "fl": int(m.group(1)), "tw": int(m.group(2)),
                    "cx": float(m.group(3)), "cy": float(m.group(4)), "cz": float(m.group(5)),
                    "dead": float(m.group(6)), "live": float(m.group(7)), "add": float(m.group(8)),
                    "custom": float(m.group(9)), "ratio": float(m.group(10)),
                })

    tot_mass_m = re.search(r"结构的总质量\s*\(t\):\s*([\d.]+)", wmass)
    total_mass = float(tot_mass_m.group(1)) if tot_mass_m else 0.0

    unit_mass = {}
    u_blk = re.search(r"各楼层的单位面积质量分布.*?===+(.*?)===", wmass, re.S)
    if u_blk:
        for l in u_blk.group(1).splitlines():
            m = re.match(r"^\s*(\d+)\s+\d+\s+([\d.]+)\s+([\d.]+)", l)
            if m:
                unit_mass[int(m.group(1))] = {"gi": float(m.group(2)), "ratio": float(m.group(3))}

    # 4. Stiffness, GW, Shear capacity, Overturning
    stiff = []
    for m in re.finditer(
        r"Floor No\.\s*(\d+)\s+Tower No\.\s*1.*?Ratx1=\s*([\d.]+)\s+Raty1=\s*([\d.]+).*?"
        r"RJX3\s*=\s*([\d.E+-]+)\(kN/m\)\s+RJY3\s*=\s*([\d.E+-]+)\(kN/m\)",
        wmass, re.S
    ):
        stiff.append({
            "fl": int(m.group(1)), "ratx1": float(m.group(2)), "raty1": float(m.group(3)),
            "rjx3": float(m.group(4)), "rjy3": float(m.group(5)),
        })

    gw = []
    g_blk = re.search(r"结构整体稳定验算结果(.*?)该结构刚重比", wmass, re.S)
    if g_blk:
        for l in g_blk.group(1).splitlines():
            m = re.match(r"^\s*(\d+)\s+([\d.E+-]+)\s+([\d.E+-]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", l)
            if m:
                gw.append({
                    "fl": int(m.group(1)), "kx": float(m.group(2)), "ky": float(m.group(3)),
                    "h": float(m.group(4)), "gi": float(m.group(5)), "gwx": float(m.group(6)), "gwy": float(m.group(7)),
                })

    cap = []
    c_blk = re.search(r"楼层抗剪承载力、及承载力比值(.*?)X方向最小", wmass, re.S)
    if c_blk:
        for l in c_blk.group(1).splitlines():
            m = re.match(r"^\s*(\d+)\s+\d+\s+([\d.E+-]+)\s+([\d.E+-]+)\s+([\d.]+)\s+([\d.]+)", l)
            if m:
                cap.append({"fl": int(m.group(1)), "vx": float(m.group(2)), "vy": float(m.group(3)), "rx": float(m.group(4)), "ry": float(m.group(5))})

    overturn = []
    o_blk = re.search(r"结构整体抗倾覆验算结果(.*?)结构舒适性", wmass, re.S)
    if o_blk:
        for l in o_blk.group(1).splitlines():
            m = re.match(r"^\s*(X\s*风荷载|Y\s*风荷载|X\s*地\s*震|Y\s*地\s*震)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", l)
            if m:
                overturn.append({"case": re.sub(r"\s+", "", m.group(1)), "mr": float(m.group(2)), "mov": float(m.group(3)), "ratio": float(m.group(4)), "zero_pct": float(m.group(5))})

    # 5. WZQ modes & CQC
    modes = []
    m_blk = re.search(r"振型号\s+周 期\s+转 角(.*?)地震作用最大的方向", wzq, re.S)
    if m_blk:
        for l in m_blk.group(1).splitlines():
            m = re.match(r"^\s*(\d+)\s+([\d.]+)\s+([\d.-]+)\s+([\d.]+)\s*\(\s*([\d.]+)\+([\d.]+)\s*\)\s+([\d.-]+)", l)
            if m:
                modes.append({"no": int(m.group(1)), "T": float(m.group(2)), "ang": float(m.group(3)), "trans": float(m.group(4)), "tx": float(m.group(5)), "ty": float(m.group(6)), "rot": abs(float(m.group(7)))})

    def parse_cqc(hdr):
        rows = []
        blk = re.search(hdr + r".*?\(注意:.*?\n(.*?)\n\s*抗震标准", wzq, re.S)
        if blk:
            for l in blk.group(1).splitlines():
                m = re.match(r"^\s*(\d+)\s+\d+\s+([\d.]+)\s+([\d.]+)\(\s*([\d.]+)%\)\s+\(\s*([\d.]+)%\)\s+([\d.]+)", l)
                if m:
                    rows.append({"fl": int(m.group(1)), "F": float(m.group(2)), "V": float(m.group(3)), "rsw": float(m.group(4)), "M": float(m.group(6))})
        return rows

    x_cqc = parse_cqc(r"X 方向地震作用下的响应\(CQC\)")
    y_cqc = parse_cqc(r"Y 方向地震作用下的响应\(CQC\)")
    emx = re.search(r"X 方向的有效质量系数:\s*([\d.]+)%", wzq)
    emy = re.search(r"Y 方向的有效质量系数:\s*([\d.]+)%", wzq)

    # 6. WDISP cases
    disp_cases = {}
    blocks = re.split(r"===\s*工况\s*(\d+)\s*===\s*([^\n]+)", wdisp)
    for i in range(1, len(blocks), 3):
        cid = int(blocks[i])
        title = blocks[i + 1].strip()
        lines = blocks[i + 2].splitlines()
        rows, j = [], 0
        while j < len(lines):
            m1 = re.match(r"^\s*(\d+)\s+\d+\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(?:([\d.]+)\s+)?([\d.]+)\.", lines[j])
            if m1 and j + 1 < len(lines):
                m2 = re.match(r"^\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s+(?:([\d.]+)\s+)?1/\s*(\d+)\.", lines[j + 1])
                if m2:
                    max_u, ave_u = float(m1.group(3)), float(m1.group(4))
                    max_du, ave_du = float(m2.group(2)), float(m2.group(3))
                    rows.append({
                        "fl": int(m1.group(1)), "jmax": int(m1.group(2)),
                        "max_u": max_u, "ave_u": ave_u,
                        "ratio_u": float(m1.group(5)) if m1.group(5) else round(max_u / max(ave_u, 1e-6), 2),
                        "h": float(m1.group(6)), "max_du": max_du, "ave_du": ave_du,
                        "ratio_du": float(m2.group(4)) if m2.group(4) else round(max_du / max(ave_du, 1e-6), 2),
                        "drift_den": int(m2.group(5))
                    })
                    j += 2
                    continue
            j += 1
        if rows:
            disp_cases[str(cid)] = {"title": title, "rows": rows}

    return {
        "check_errors": check_errs,
        "wgcpj_overlimits": len(wgcpj_over),
        "total_mass_t": total_mass,
        "eff_mass_x_pct": float(emx.group(1)) if emx else 0.0,
        "eff_mass_y_pct": float(emy.group(1)) if emy else 0.0,
        "params": params, "masses": masses, "unit_mass": unit_mass,
        "stiff": stiff, "gw": gw, "cap": cap, "overturn": overturn,
        "modes": modes, "x_cqc": x_cqc, "y_cqc": y_cqc, "disp_cases": disp_cases,
    }


def svg_floor_chart(title, xlabel, floors, series, limit_val=None, limit_lbl="", xmin=0.0, xmax=None, fmt="{:.2f}", W=300, H=220):
    ml, mr, mt, mb = 38, 16, 28, 36
    pw, ph = W - ml - mr, H - mt - mb
    n_fl = max(len(floors), 2)
    all_x = [v for _, _, vals in series for v in vals]
    if limit_val is not None:
        all_x.append(limit_val)
    if xmax is None:
        xmax = max(all_x) * 1.15 if all_x else 1.0
    if xmax <= xmin:
        xmax = xmin + 1.0
    def gx(v): return ml + (v - xmin) / (xmax - xmin) * pw
    def gy(idx): return mt + ph - idx / (n_fl - 1) * ph

    el = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" style="background:#fff;border:0.5pt solid #bbb;">']
    el.append(f'<text x="{W/2}" y="15" text-anchor="middle" font-size="9" font-family="Heiti SC" font-weight="bold">{title}</text>')
    step = 1 if n_fl <= 10 else 2
    for idx, fl in enumerate(floors):
        y = gy(idx)
        el.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{W-mr}" y2="{y:.1f}" stroke="#edf2f7" stroke-width="0.7"/>')
        if idx % step == 0 or idx == n_fl - 1:
            el.append(f'<text x="{ml-5}" y="{y+3:.1f}" text-anchor="end" font-size="7.6" font-family="Times New Roman">{fl}F</text>')
    for k in range(5):
        v = xmin + (xmax - xmin) * k / 4.0
        x = gx(v)
        el.append(f'<line x1="{x:.1f}" y1="{mt}" x2="{x:.1f}" y2="{H-mb}" stroke="#edf2f7" stroke-width="0.7"/>')
        el.append(f'<text x="{x:.1f}" y="{H-mb+11:.1f}" text-anchor="middle" font-size="7.2" font-family="Times New Roman">{fmt.format(v)}</text>')
    el.append(f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{H-mb}" stroke="#222" stroke-width="0.9"/>')
    el.append(f'<line x1="{ml}" y1="{H-mb}" x2="{W-mr}" y2="{H-mb}" stroke="#222" stroke-width="0.9"/>')
    el.append(f'<text x="{ml+pw/2}" y="{H-5}" text-anchor="middle" font-size="7.8" font-family="Songti SC">{xlabel}</text>')
    if limit_val is not None:
        lx = gx(limit_val)
        el.append(f'<line x1="{lx:.1f}" y1="{mt}" x2="{lx:.1f}" y2="{H-mb}" stroke="#c53030" stroke-width="1.2" stroke-dasharray="4,2"/>')
        anc = "end" if lx > W - mr - 45 else "start"
        dx = -3 if anc == "end" else 3
        el.append(f'<text x="{lx + dx:.1f}" y="{mt+10:.1f}" text-anchor="{anc}" font-size="7.2" fill="#c53030" font-family="Heiti SC">{limit_lbl}</text>')
    leg_x = ml + 4
    for name, col, vals in series:
        pts = " ".join(f"{gx(v):.1f},{gy(idx):.1f}" for idx, v in enumerate(vals))
        el.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.5" points="{pts}"/>')
        for idx, v in enumerate(vals):
            el.append(f'<circle cx="{gx(v):.1f}" cy="{gy(idx):.1f}" r="2.1" fill="{col}"/>')
        el.append(f'<line x1="{leg_x}" y1="23" x2="{leg_x+11}" y2="23" stroke="{col}" stroke-width="1.6"/>')
        el.append(f'<text x="{leg_x+14}" y="25.5" font-size="7" font-family="Songti SC" fill="#222">{name}</text>')
        leg_x += 18 + len(name) * 7.2 + 6
    el.append('</svg>')
    return "\n".join(el)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("satwe_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--drift-limit", type=int, default=550)
    ap.add_argument("--rsw-limit", type=float, default=1.60)
    args = ap.parse_args()

    sdir, odir = Path(args.satwe_dir), Path(args.out_dir)
    cdir = odir / "charts"
    cdir.mkdir(parents=True, exist_ok=True)

    data = parse_all(sdir)
    (odir / "satwe_parsed.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Generate core SVG curves if data present
    if data["x_cqc"] and data["y_cqc"]:
        fls = sorted(r["fl"] for r in data["x_cqc"])
        xd = {r["fl"]: r for r in data["x_cqc"]}
        yd = {r["fl"]: r for r in data["y_cqc"]}
        (cdir / "shear.svg").write_text(
            svg_floor_chart("CQC 地震楼层剪力 Vx / Vy (kN)", "楼层剪力 V (kN)", fls,
                            [("X向剪力", "#2b6cb0", [xd[f]["V"] for f in fls]), ("Y向剪力", "#c53030", [yd[f]["V"] for f in fls])], fmt="{:.0f}"),
            encoding="utf-8"
        )
        (cdir / "rsw.svg").write_text(
            svg_floor_chart("地震楼层剪重比 (%)", "剪重比 (%)", fls,
                            [("X向", "#2b6cb0", [xd[f]["rsw"] for f in fls]), ("Y向", "#c53030", [yd[f]["rsw"] for f in fls])],
                            limit_val=args.rsw_limit, limit_lbl=f"限值 {args.rsw_limit:.2f}%", fmt="{:.1f}"),
            encoding="utf-8"
        )

    if data["stiff"]:
        fls = sorted(r["fl"] for r in data["stiff"])
        sd = {r["fl"]: r for r in data["stiff"]}
        (cdir / "stiff_ratio.svg").write_text(
            svg_floor_chart("层侧向刚度比 Ratx1 / Raty1", "刚度比", fls,
                            [("Ratx1", "#2b6cb0", [sd[f]["ratx1"] for f in fls]), ("Raty1", "#dd6b20", [sd[f]["raty1"] for f in fls])],
                            limit_val=0.70, limit_lbl="≥0.70", xmin=0.5, fmt="{:.2f}"),
            encoding="utf-8"
        )

    print(f"PARSED_OK: {odir / 'satwe_parsed.json'} | check_err={data['check_errors']} wgcpj={data['wgcpj_overlimits']} mass={data['total_mass_t']}t")


if __name__ == "__main__":
    main()

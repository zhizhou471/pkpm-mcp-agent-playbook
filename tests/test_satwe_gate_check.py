"""Synthetic fixtures only; no project OUT files are distributed."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from satwe_gate_check import evaluate

SPEC = {'limits': {'col_uc_max': .85, 'gw_ejd_min': 1.4, 'gw_ejd_no_pdelta':2.7},
        'scope': {'floors':[1], 'base_floor':1, 'max_mtime_span_seconds':300},
        'params': {'JB':'360','JC':'360','slab_self_weight':'是','check_snow_no_combo':True},
        'concrete_by_floor':{'1': {'column':40,'wall':40}}}
WM = '''1( 1) 1 2(30/360/360) 1(40/360/360) 1(40/360/270/270) 4.5 4.5
X向刚重比 EJd/GH**2=5.73
Y向刚重比 EJd/GH**2=4.84
JB=360
JC=360
是否自动计算现浇楼板自重: 是
屋面活荷载是否与雪荷载和风荷载同时组合：否
'''

class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def write(self, name, text, encoding='gb18030'):
        (self.root/name).write_bytes(text.encode(encoding))
    def rows(self, spec=SPEC):
        return {r[0]:r for r in evaluate(self.root,spec)[0]}
    def fixture(self):
        self.write('WMASS.OUT', WM)
        self.write('WPJ1.OUT', 'N-C=1\n混凝土柱\nUc=0.874\n墙配筋和验算输出\nUc=9.999')
    def test_missing_never_green(self):
        rows=self.rows()
        self.assertTrue(all(r[1]=='UNVERIFIED' for r in rows.values()))
    def test_column_only_and_threshold(self):
        self.fixture()
        row=self.rows()['全楼柱最大轴压比 Uc']
        self.assertEqual(row[1:3], ('FAIL','0.874'))
    def test_incomplete_columns_unverified(self):
        self.fixture()
        self.write('WMASS.OUT',WM.replace('1(40/360/360)','2(40/360/360)'))
        self.assertEqual(self.rows()['全楼柱最大轴压比 Uc'][1],'UNVERIFIED')
    def test_no_gw_fallback_and_zero_switch(self):
        self.fixture()
        self.write('WMASS.OUT', WM.replace('EJd/GH**2','unrecognized').replace('自重: 是','自重: 否'))
        rows=self.rows()
        self.assertEqual(rows['刚重比 EJd/GH² X/Y'][1],'UNVERIFIED')
        self.assertEqual(rows['自动计算现浇板自重'][1],'FAIL')
    def test_check_and_empty_wg_are_not_zero(self):
        self.write('CHECK.OUT','数检结果共有错误: 0\n数检结果共有错误: 2')
        self.write('WGCPJ.OUT','')
        rows=self.rows()
        self.assertEqual(rows['CHECK错误数'][1],'FAIL')
        self.assertEqual(rows['WGCPJ超限'][1],'UNVERIFIED')
    def test_utf8_and_exact_material(self):
        self.write('WMASS.OUT',WM,'utf-8')
        self.assertEqual(self.rows()['墙柱混凝土等级逐层匹配'][1],'PASS')
        self.assertEqual(self.rows()['刚重比 EJd/GH² X/Y'][1],'PASS')
        self.write('WMASS.OUT',WM.replace('1(40/360/360)','1(30/360/360)'))
        self.assertEqual(self.rows()['墙柱混凝土等级逐层匹配'][1],'FAIL')
    def test_multi_tower_is_rejected(self):
        self.write('WMASS.OUT',WM+'2( 2) 2 2(30/360/360) 1(40/360/360) 1(40/360/270/270)\n')
        self.assertEqual(self.rows()['材料表单塔适用范围'][1],'FAIL')
    def test_wg_strict_coverage(self):
        self.write('WGCPJ.OUT','| 第 1 层配筋、验算 |')
        self.assertEqual(self.rows()['WGCPJ超限'][1],'PASS')
        self.write('WGCPJ.OUT','| 第 1 层配筋、验算 |\nUNKNOWN RECORD')
        self.assertEqual(self.rows()['WGCPJ超限'][1],'UNVERIFIED')
        self.write('WGCPJ.OUT','| 第 1 层配筋、验算 |\n柱超限')
        self.assertEqual(self.rows()['WGCPJ超限'][1],'FAIL')
    def test_repeated_x_is_not_xy(self):
        self.write('WMASS.OUT',WM.replace('Y向刚重比','X向刚重比'))
        self.write('WZQ.OUT','X 方向的有效质量系数: 95.0%\nX 方向的有效质量系数: 96.0%')
        spec=copy.deepcopy(SPEC);spec['limits']['eff_mass_min_pct']=90
        rows=self.rows(spec)
        self.assertEqual(rows['刚重比 EJd/GH² X/Y'][1],'UNVERIFIED')
        self.assertEqual(rows['有效质量系数 X/Y (%)'][1],'UNVERIFIED')
    def test_drift_and_prescribed_cases_remain_separate(self):
        text=''
        for cid,ratio,den in [(1,1.22,1000),(14,1.16,1200)]:
            text+=f'=== 工况 {cid} === test\n 1 1 101 2.000 1.000 {ratio} 4500.\n 101 0.001 0.001 1.10 1/ {den}.\n'
        self.write('WDISP.OUT',text)
        spec=copy.deepcopy(SPEC);spec['scope'].update(eq_cases=[1],prescribed_cases=[14])
        spec['limits'].update(drift_eq_denom_min=800,disp_ratio_max=1.20)
        rows=self.rows(spec)
        self.assertEqual(rows['规定水平力位移比'][1:3],('PASS','1.16'))
        self.assertEqual(rows['地震层间位移角分母'][1:3],('PASS','1000'))
        spec['scope']['floors']=[1,2]
        self.assertEqual(self.rows(spec)['规定水平力位移比'][1],'UNVERIFIED')
    def test_cli_does_not_echo_private_input(self):
        self.write('CHECK.OUT','工程路径: PRIVATE_PROJECT\n数检结果共有错误: 0')
        spec=self.root/'spec.json';spec.write_text(json.dumps(SPEC))
        script=Path(__file__).resolve().parents[1]/'scripts/satwe_gate_check.py'
        proc=subprocess.run([sys.executable,str(script),str(self.root),'--spec',str(spec)],text=True,capture_output=True)
        self.assertEqual(proc.returncode,2)
        self.assertNotIn('PRIVATE_PROJECT',proc.stdout)
        self.assertNotIn(str(self.root),proc.stdout)
        self.assertEqual(proc.stderr,'')

if __name__=='__main__': unittest.main()

// Deterministic macOS AppKit renderer. Usage: swift render_report_visuals.swift metrics.json assets-dir cards-dir
import AppKit
import Foundation
let args = CommandLine.arguments
if args.count != 4 { fatalError("Expected metrics JSON, assets directory, cards directory") }
let d = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath:args[1]))) as! [String:Any]
func vals(_ key:String)->[Double] { d[key] as! [Double] }
let ink=NSColor(calibratedRed:0.08,green:0.14,blue:0.24,alpha:1), blue=NSColor(calibratedRed:0.12,green:0.35,blue:0.78,alpha:1), teal=NSColor(calibratedRed:0,green:0.52,blue:0.48,alpha:1), red=NSColor(calibratedRed:0.80,green:0.16,blue:0.20,alpha:1), muted=NSColor(calibratedWhite:0.43,alpha:1), grid=NSColor(calibratedWhite:0.91,alpha:1)
var transcript=[String:[String]](); var words=[String](); var canvasH:CGFloat=0
func text(_ s:String,_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ size:CGFloat=30,_ color:NSColor=ink,_ bold:Bool=false) {
 words.append(s)
 let p=NSMutableParagraphStyle(); p.lineSpacing=size*0.20
 let a:[NSAttributedString.Key:Any] = [.font:NSFont(name:bold ? "PingFangSC-Semibold":"PingFangSC-Regular",size:size) ?? NSFont.systemFont(ofSize:size),.foregroundColor:color,.paragraphStyle:p]
 let bounds=(s as NSString).boundingRect(with:NSSize(width:w,height:10000),options:[.usesLineFragmentOrigin,.usesFontLeading],attributes:a)
 let height=ceil(bounds.height)+8
 NSGraphicsContext.saveGraphicsState()
 let local=NSAffineTransform();local.translateX(by:x,yBy:y+height);local.scaleX(by:1,yBy:-1);local.concat()
 (s as NSString).draw(in:NSRect(x:0,y:0,width:w,height:height),withAttributes:a)
 NSGraphicsContext.restoreGraphicsState()
}
func line(_ x:CGFloat,_ y:CGFloat,_ xx:CGFloat,_ yy:CGFloat,_ c:NSColor=grid,_ width:CGFloat=2,_ dash:Bool=false) {
 let p=NSBezierPath(); p.move(to:NSPoint(x:x,y:y));p.line(to:NSPoint(x:xx,y:yy));p.lineWidth=width
 if dash {p.setLineDash([12,8],count:2,phase:0)};c.setStroke();p.stroke()
}
func rect(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ c:NSColor) {c.setFill();NSBezierPath(rect:NSRect(x:x,y:y,width:w,height:h)).fill()}
func render(_ file:String,_ w:Int,_ h:Int,_ body:()->Void) throws {
 words=[];canvasH=CGFloat(h)
 let bm=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:w,pixelsHigh:h,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
 let gc=NSGraphicsContext(bitmapImageRep:bm)!;NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=gc
 let t=AffineTransform(translationByX:0,byY:CGFloat(h)); var flip=t;flip.scale(x:1,y:-1);(flip as NSAffineTransform).concat()
 NSColor.white.setFill();NSBezierPath(rect:NSRect(x:0,y:0,width:w,height:h)).fill()
 body();gc.flushGraphics();NSGraphicsContext.restoreGraphicsState()
 let encoded=bm.representation(using:.png,properties:[:])!
 var clean=Data(encoded.prefix(8));var pos=8
 while pos<encoded.count {
  let n=encoded[pos..<pos+4].reduce(0){($0<<8)|Int($1)}
  let tag=String(data:encoded[pos+4..<pos+8],encoding:.ascii)!
  if !["tEXt","zTXt","iTXt","eXIf"].contains(tag) {clean.append(encoded[pos..<pos+12+n])}
  pos += 12+n
 }
 try clean.write(to:URL(fileURLWithPath:file));transcript[URL(fileURLWithPath:file).lastPathComponent]=words
}
func floorChart(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ a:[Double],_ b:[Double],_ maxV:Double,_ limit:Double,_ title:String,_ unit:String,_ limitText:String) {
 text(title,x,y,w,32,ink,true);text("X 向",x+100,y+62,120,25,blue);text("Y 向",x+250,y+62,120,25,teal)
 let l=x+72,r=x+w-30,top=y+125,bot=y+h-90
 func gx(_ v:Double)->CGFloat {l+CGFloat(v/maxV)*(r-l)}
 func gy(_ i:Int)->CGFloat {bot-CGFloat(i)/16*(bot-top)}
 for i in 0...4 {let v=maxV*Double(i)/4;let xx=gx(v);line(xx,top,xx,bot);text(String(format:"%.2f",v),xx-35,bot+16,100,22,muted)}
 for i in 0...16 {let yy=gy(i);line(l,yy,r,yy);if i%2==0 {text("\(i+1)",x+10,yy-15,60,23,muted)}}
 text("自然层序号",x,top-40,160,22,muted)
 for (series,col) in [(a,blue),(b,teal)] {for i in 0..<series.count {if i>0 {line(gx(series[i-1]),gy(i-1),gx(series[i]),gy(i),col,5)};col.setFill();NSBezierPath(ovalIn:NSRect(x:gx(series[i])-5,y:gy(i)-5,width:10,height:10)).fill()}}
 line(gx(limit),top,gx(limit),bot,red,4,true);text(limitText,gx(limit)-170,top+30,180,24,red,true)
 line(l,bot,r,bot,muted);text(unit,l+30,bot+55,w-100,26,muted)
}
let asset=args[2],card=args[3]
try render(asset+"/01_modal_periods.png",2400,1500) {
 text("前 9 阶振型周期与扭转周期比",100,70,2200,64,ink,true)
 text("SATWE 指定快照 · 16 层阶梯退台框剪 · 周期单位 s",100,168,2200,32,muted)
 let periods=vals("periods"),rot=vals("rotations");let left:CGFloat=140,bot:CGFloat=1060,top:CGFloat=300,step:CGFloat=238
 for i in 0...4 {let v=Double(i)*0.4;let yy=bot-CGFloat(v/1.6)*(bot-top);line(left,yy,2300,yy);text(String(format:"%.1f",v),60,yy-22,80,28,muted)}
 for i in 0..<9 {let x=left+CGFloat(i)*step+35;let hh=CGFloat(periods[i]/1.6)*(bot-top);let c=rot[i]>0.5 ? teal:blue;rect(x,bot-hh,145,hh,c);text(String(format:"%.4f",periods[i]),x-10,bot-hh-48,200,29,c,true);text("第 \(i+1) 阶",x-8,bot+25,220,30)}
 text("蓝：平动为主　绿：扭转为主（按转动系数 > 0.5 分类）",120,1170,2100,29,muted)
 text("独立比值标尺  T3 / T1 = 0.7016",120,1260,1050,36,ink,true)
 let xx:CGFloat=1250,ww:CGFloat=1000;line(xx,1290,xx+ww,1290,grid,16);line(xx,1290,xx+ww*0.7016,1290,teal,16);line(xx+ww*0.85,1245,xx+ww*0.85,1320,red,5,true);text("0",xx,1330,100,25,muted);text("0.85 红线",xx+ww*0.85-60,1200,240,28,red,true);text("1.0",xx+ww-35,1330,100,25,muted)
 text("红线为本压测模板阈值；周期柱使用秒，比值使用独立无量纲标尺。",120,1410,2160,27,muted)
}
try render(asset+"/02_drift_shear.png",2400,1600) {
 text("地震变形与剪重比：逐层核查",100,70,2200,62,ink,true)
 text("指定 JSON 快照 · 地震位移角包络含双向与 ± 偶然偏心（工况 1—8）",100,165,2200,31,muted)
 floorChart(85,275,1080,1030,vals("drift_x_permille"),vals("drift_y_permille"),1.5,1.25,"地震层间位移角包络","位移角（‰）","≤ 1/800")
 floorChart(1250,275,1060,1030,vals("shear_x_pct"),vals("shear_y_pct"),12,1.6,"CQC 地震楼层剪重比","剪重比（%）","≥ 1.60%")
 text("最不利 X：1/1571　Y：1/1278  |  底层剪重比 X：3.08%　Y：2.85%",120,1370,2200,36,ink,true)
 text("层号采用 SATWE 自然层 1—17（1 为地下室），勿直接对应建筑楼层。",120,1450,2200,28,muted)
 text("红线为本压测模板阈值；剪重比是下限，位移角是上限。图示快照并非最终锁盘批次。",120,1510,2200,26,muted)
}
func head(_ n:String,_ title:String,_ sub:String) {text("THEO 的模型实验室  /  \(n)",100,82,1600,32,blue,true);text(title,100,190,1590,88,ink,true);text(sub,105,440,1580,34,muted);line(105,535,1695,535,grid,3)}
func foot(_ n:String) {line(105,2220,1695,2220);text("工程自动化实测笔记 · 指标阈值仅对应本次核查模板",105,2260,1560,29,muted);text(n,1580,2320,110,27,muted)}
try render(card+"/01_封面.png",1800,2400) {
 head("01","Mac 跑 PKPM 2027\nAI 建 16 层退台框剪","macOS 宿主机 + Win11 ARM 虚拟机实测")
 text("0 错误之后，\n我又查出了什么？",105,640,1600,104,ink,true)
 text("4 类隐蔽坑",105,1020,1550,145,red,true)
 text("材料被重置 / 箍筋牌号遗漏\n屋面组合开关 / 退台荷载串层",110,1270,1560,49)
 rect(105,1530,1590,470,NSColor(calibratedWhite:0.96,alpha:1))
 text("12 秒离线体检",155,1590,1470,75,blue,true)
 text("既有实测记录耗时；本轮内容制作未重新计时。\n先核输入，再读输出，最后逐项对表。",155,1735,1460,37,muted)
 text("7 层规则框架 → 16 层复杂框剪",110,2080,1560,42,teal,true);foot("01 / 04")
}
try render(card+"/02_4个0错误隐蔽坑.png",1800,2400) {
 head("02","4 个“0 错误”\n隐蔽坑","来自两轮压测的输入核查与修正记录")
 let boxes=[("01  混凝土等级被重置","建模设过 C40 / C35，计算仍读到 C30。","核查 WMASS 材料表 + WPJ 构件结果。"),("02  箍筋仍是默认牌号","主筋改完，不代表箍筋也已生效。","逐项核对 JB / JC，不只看界面。"),("03  屋面组合开关遗漏","活载与雪 / 风的组合逻辑需要确认。","回读组合参数，并复核适用条件。"),("04  退台荷载跨层误叠","共享标准层，把花园重荷载带到普通层。","拆分标准层，再对层号、荷载和质心。")]
 for (i,b) in boxes.enumerated() {let y:CGFloat=620+CGFloat(i)*370;rect(105,y,8,280,i%2==0 ? blue:teal);text(b.0,145,y,1500,54,ink,true);text(b.1,145,y+100,1480,38);text(b.2,145,y+180,1480,34,muted)}
 text("计算成功后，仍要逐项核对实际参与计算的输入。",110,2125,1580,37,red,true);foot("02 / 04")
}
try render(card+"/03_核心指标红线图.png",1800,2400) {
 head("03","核心指标\n把口径写在红线旁","以下为指定 JSON 快照；并非最终锁盘批次")
 let items:[(String,String,String,Double)]=[("扭转周期比 T3 / T1","0.7016","上限 0.85",0.7016/0.85),("地震层间位移角（含偏心）","1/1278","上限 1/800",800.0/1278.0),("底层剪重比（X / Y）","3.08% / 2.85%","下限 1.60%",1.6/2.85)]
 for (i,it) in items.enumerated() {let y:CGFloat=625+CGFloat(i)*460;text(it.0,110,y,1550,43,ink,true);text(it.1,110,y+85,1500,81,blue,true);text(it.2,112,y+205,1500,36,red);line(120,y+310,1640,y+310,grid,16);line(120,y+310,120+1520*CGFloat(it.3),y+310,teal,16)}
 text("前两条：实测 / 上限；第三条：下限 / Y 向实测。\n条长用于展示比较口径，不是统一安全评分。",110,2040,1560,35,muted);foot("03 / 04")
}
try render(card+"/04_双端闭环架构图.png",1800,2400) {
 head("04","双端闭环\n让每一步都有证据","Win11 负责建模求解；macOS 负责离线核查")
 let nodes=[("CP1—CP2  几何与荷载","标准层拆分 → 材料 / 荷载回读 → 备份"),("CP3  SATWE 求解","固定计算批次 → 导出 OUT 原件"),("macOS  确定性核查","解析 JSON → 阈值门禁 → 两版差异"),("人工复核 + 本地模型初审","解释异常 → 回到建模端修正 → 重新计算"),("CP4  定案锁盘与导出","同批次图纸 / 报告 → 人工审阅")]
 for (i,n) in nodes.enumerated() {let y:CGFloat=615+CGFloat(i)*292;rect(105,y,1590,215,NSColor(calibratedWhite:0.96,alpha:1));text(n.0,155,y+30,1460,48,i%2==0 ? blue:teal,true);text(n.1,155,y+113,1460,35);if i<4 {text("↓",850,y+220,100,45,blue,true)}}
 text("门禁未通过：返回修正，保留前后两版证据。\n本地模型辅助解释；阈值判定由脚本执行。",110,2095,1560,31,muted);foot("04 / 04")
}
let manifest=try JSONSerialization.data(withJSONObject:transcript,options:[.prettyPrinted,.sortedKeys,.withoutEscapingSlashes]);try manifest.write(to:URL(fileURLWithPath:card+"/配图文字清单.json"))
print("Rendered 6 PNG files; saved exact drawing text for privacy audit.")

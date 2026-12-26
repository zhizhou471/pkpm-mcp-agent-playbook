// Deterministic typography cards. Usage: swift render_v2_cards.swift <cards-dir>
import AppKit
import Foundation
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

let card=CommandLine.arguments[1]
func head(_ n:String,_ title:String,_ sub:String) {
 text("SATWE / 工程自动化实战",100,80,1500,31,blue,true)
 rect(100,150,90,8,red)
 text(title,100,220,1600,84,ink,true)
 text(sub,105,495,1570,34,muted)
 line(105,580,1695,580)
}
func foot(_ n:String) {
 line(105,2210,1695,2210)
 text("16 层阶梯退台框剪 · 双端 Agent 实测",105,2260,1450,30,muted)
 text(n+" / 04",1530,2320,180,28,muted)
}
let pale=NSColor(calibratedRed:0.96,green:0.97,blue:0.99,alpha:1)
try render(card+"/01_封面.png",1800,2400) {
 head("01","SATWE 报 0 错误\n却少算了 3567 吨","两次 SATWE 都是 0 错误、0 警告")
 text("一个楼板自重开关",110,650,1570,57,ink,true)
 text("地震剪力 +17.9%",105,800,1600,112,red,true)
 text("柱轴压比 +34.3%",105,1000,1600,112,red,true)
 rect(105,1240,1590,500,pale)
 text("Uc   0.651 → 0.87",160,1310,1480,88,ink,true)
 text("原本看着充裕，补齐自重后触及红线",160,1465,1450,45,red,true)
 text("本次模板 Uc ≤ 0.85：FAIL",160,1580,1450,46,red,true)
 text("5 个“0 错误”隐蔽坑\n116 份 OUT，12—17 秒核查",110,1870,1580,57,blue,true)
 text("剪力：地上首层 Y 向 CQC（自然层2）",110,2100,1580,32,muted)
 foot("01")
}
try render(card+"/02_少算3567吨内力暴涨实测.png",1800,2400) {
 head("02","补齐板自重\n内力到底涨了多少？","R2 开关关闭 → R3 开启 · 确定性复算对照")
 let items:[(String,String,String)]=[
 ("结构总质量 / t","12092.6 → 15659.6","+29.5%"),
 ("第一自振周期 T1 / s","1.5135 → 1.7243","+13.9%"),
 ("地上首层 CQC 剪力 X / Y","3714.4 → 4353.7 / 3435.3 → 4051.7 kN","+17.2% / +17.9%"),
 ("基底地震倾覆弯矩 X / Y","155157 → 178965 / 141543 → 163418 kN·m","+15.3% / +15.5%"),
 ("最大地震层间位移角 X / Y（含偏心）","1/1571 → 1/1362 / 1/1278 → 1/1110","角值 +15.3% / +15.1%"),
 ("全楼柱最大轴压比 Uc","0.651 → 0.87","+34.3%")]
 for (i,it) in items.enumerated() {
  let y:CGFloat=615+CGFloat(i)*248
  rect(105,y,1590,222,i%2==0 ? pale:NSColor.white)
  text(it.0,135,y+14,1500,34,ink,true)
  text(it.1,135,y+75,1500,34,ink)
  text(it.2,135,y+137,1500,48,red,true)
 }
 text("剪力为自然层2；角值增幅按分母倒数计算。",110,2140,1580,30,muted)
 foot("02")
}
try render(card+"/03_5个0错误隐蔽坑.png",1800,2400) {
 head("03","5 个“0 错误”\n隐蔽工程坑","设置过，不等于真正进入了计算")
 let items=[("01 / 少算 3567t 板自重","自重开关 + 附加恒载 + 总质量，三项闭合。"),
 ("02 / 墙柱被冲回 C30","回读逐层材料表，核对 C40 / C35 是否生效。"),
 ("03 / 箍筋停在 210","主筋改完还不够，JB / JC 必须分别核对。"),
 ("04 / 屋面活雪重复组合","按荷载性质回读组合开关，别照搬默认值。"),
 ("05 / 退台荷载串层","查标准层映射，别把花园重荷载带进普通层。")]
 for (i,it) in items.enumerated() {
  let y:CGFloat=640+CGFloat(i)*285
  rect(105,y,8,220,i==0 ? red:blue)
  text(it.0,145,y,1500,55,i==0 ? red:ink,true)
  text(it.1,145,y+105,1480,37,muted)
 }
 text("PASS 要有证据；缺数据就 UNVERIFIED。",110,2120,1580,40,red,true)
 foot("03")
}
try render(card+"/04_Agent双端提效对比.png",1800,2400) {
 head("04","双端 Agent\n把时间留给工程判断","Windows 建模求解 → Mac 离线核查与交付")
 let items=[("116 份 OUT 全量核查","人工 1—2 小时 → 12—17 秒","确定性解析 + 逐项对表"),
 ("3 套施工图 PDF 转 A3 带图框","2 秒","无损矢量 · 标准 GB/T 50001 A3"),
 ("24 页计算书 + 5 组红线图","10 秒编译","白底矢量曲线 + 目录同步")]
 for (i,it) in items.enumerated() {
  let y:CGFloat=625+CGFloat(i)*345
  text(it.0,110,y,1570,43,ink,true)
  text(it.1,110,y+82,1570,77,blue,true)
  text(it.2,110,y+207,1570,32,muted)
 }
 rect(105,1690,1590,355,pale)
 text("整套 16 层复杂高层",150,1730,1480,47,ink,true)
 text("通常 3—5 天 → 1 天内闭环",150,1830,1480,65,red,true)
 text("从零建模 · 3 轮试算 · 全套图 · 计算书",150,1950,1480,32,muted)
 text("耗时为该双端流程实测；人工耗时为经验参照。",110,2120,1580,30,muted)
 foot("04")
}
try JSONSerialization.data(withJSONObject:transcript,options:[.prettyPrinted,.sortedKeys]).write(to:URL(fileURLWithPath:card+"/配图文字清单.json"))

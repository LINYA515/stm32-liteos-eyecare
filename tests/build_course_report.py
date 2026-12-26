"""Build the comprehensive SWJTU embedded systems course design report (.docx) and planning sheet (.docx)."""
import csv
import json
import pathlib
import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / 'docs/工程插图'
RES_DIR = ROOT / 'tests/results'
OUT_DIR = ROOT / '交付物'
OUT_DIR.mkdir(parents=True, exist_ok=True)

REPORT_DOCX = OUT_DIR / '智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx'
PLAN_DOCX = OUT_DIR / '综合性实验设计规划表_智能护眼学习桌面伴侣.docx'


def parse_keil_build_log():
    log_path = ROOT / 'firmware/MDK-ARM/build.log'
    txt = log_path.read_text(encoding='utf-8', errors='ignore')
    m = re.search(r'Code=(\d+)\s+RO-data=(\d+)\s+RW-data=(\d+)\s+ZI-data=(\d+)', txt)
    if not m:
        raise ValueError('Keil log missing size data')
    code, ro, rw, zi = (int(x) for x in m.groups())
    return {'code': code, 'ro': ro, 'rw': rw, 'zi': zi}


def set_run_font(run, size_pt=10.5, east='宋体', latin='Times New Roman', bold=False, color=None):
    run.font.name = latin
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb=RGBColor(0,0,0)
    rPr = run._element.get_or_add_rPr()
    rPr.rFonts.set(qn('w:eastAsia'), east)


def set_cell_text(cell, text, size_pt=9.0, east='宋体', bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ''
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.line_spacing = Pt(14.8)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Pt(0)
    r = p.add_run(text)
    set_run_font(r, size_pt=size_pt, east=east, bold=bold)

def black_font(rp):
    for child in list(rp):
        if child.tag in [qn('w:'+x) for x in ('rFonts','color','highlight','shd','textFill','effect')]:
            rp.remove(child)
    fonts=OxmlElement('w:rFonts')
    for attr,val in [('ascii','Times New Roman'),('hAnsi','Times New Roman'),('eastAsia','宋体'),('cs','Times New Roman')]:
        fonts.set(qn('w:'+attr),val)
    rp.insert(0,fonts)
    color=OxmlElement('w:color');color.set(qn('w:val'),'000000');rp.append(color)

def three_line_table(tbl):
    tbl.alignment=WD_TABLE_ALIGNMENT.CENTER
    el=tbl._tbl; pr=el.tblPr
    for tag in ('tblStyle','tblLook','tblBorders','shd','tblCellSpacing'):
        for node in pr.findall(qn('w:'+tag)):pr.remove(node)
    borders=OxmlElement('w:tblBorders')
    for tag in ('top','left','bottom','right','insideH','insideV'):
        n=OxmlElement('w:'+tag)
        n.set(qn('w:val'),'single' if tag in ('top','bottom') else 'nil')
        n.set(qn('w:sz'),'12' if tag in ('top','bottom') else '0')
        n.set(qn('w:color'),'000000'); n.set(qn('w:space'),'0');borders.append(n)
    pr.append(borders)
    for node in el.findall('.//'+qn('w:shd'))+el.findall('.//'+qn('w:tcBorders')):
        node.getparent().remove(node)
    for cell in tbl.rows[0].cells:
        pr=cell._tc.get_or_add_tcPr()
        for node in pr.findall(qn('w:tcBorders')):pr.remove(node)
        pr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>'))
    for row in tbl.rows:
        pr=row._tr.get_or_add_trPr()
        if pr.find(qn('w:cantSplit')) is None:pr.append(OxmlElement('w:cantSplit'))

def finalize(doc):
    for tbl in doc.tables:
        three_line_table(tbl)
    for style in doc.styles.element.iter(qn('w:rPr')):black_font(style)
    for part in doc.part.package.parts:
        if not (part.partname.startswith(('/word/header','/word/footer')) or part is doc.part):continue
        root=part.element
        for r in root.iter(qn('w:r')):
            rp=r.find(qn('w:rPr'))
            if rp is None:rp=OxmlElement('w:rPr');r.insert(0,rp)
            black_font(rp)
        for rp in root.iter(qn('w:rPr')):
            if rp.getparent().tag!=qn('w:r'):black_font(rp)
        for p in root.iter(qn('w:p')):
            for old in p.findall('.//'+qn('w:shd')):old.getparent().remove(old)
    doc.core_properties.last_modified_by='课程设计小组'
    doc.core_properties.author='课程设计小组'

def add_styled_table(doc, headers, rows, col_widths_cm):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.autofit = False
    for col,width in zip(tbl.columns,col_widths_cm): col.width=Cm(width)
    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for ci, h in enumerate(headers):
        c = tbl.cell(0, ci)
        c.width = Cm(col_widths_cm[ci])
        set_cell_text(c, h, size_pt=9.2, east='宋体', bold=True,
                      align=WD_ALIGN_PARAGRAPH.CENTER)
    for ri, row in enumerate(rows):
        row_trPr = tbl.rows[ri + 1]._tr.get_or_add_trPr()
        row_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for ci, val in enumerate(row):
            c = tbl.cell(ri + 1, ci)
            c.width = Cm(col_widths_cm[ci])
            s_val = str(val)
            al = WD_ALIGN_PARAGRAPH.CENTER if (len(s_val) <= 9 and ci > 0) else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(c, s_val, size_pt=9.5, east='宋体', bold=False, align=al)
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(1)
    p_sp.paragraph_format.line_spacing = Pt(5)


def build_full_report():
    kb = parse_keil_build_log()
    code_b, ro_b, rw_b, zi_b = kb['code'], kb['ro'], kb['rw'], kb['zi']
    total_ro_b = code_b + ro_b
    total_flash_b = code_b + ro_b + rw_b
    total_sram_b = rw_b + zi_b

    sil = json.loads((RES_DIR / 'sil_verification_summary.json').read_text(encoding='utf-8'))
    csv_rows = list(csv.reader((RES_DIR / 'exported_history.csv').read_text(encoding='utf-8').splitlines()))


    m = sil['metrics']
    kern = sil['kernel']
    stk_list = [int(x) for x in str(kern['stack_pct']).split('/')]
    ne = m['near_eye']
    tmp_m = m['temperature']
    st_m = m['dimming_step']
    stby_m = m['standby']

    # Public edition: build the cover without proprietary course templates.
    doc = Document()
    cover = doc.sections[0]
    cover.page_width, cover.page_height = Cm(21), Cm(29.7)
    cover.left_margin = cover.right_margin = Cm(2.6)
    cover.top_margin = cover.bottom_margin = Cm(2.2)
    for title, size, before in [('智能嵌入式系统实践 S', 16, 60),
                                ('智能护眼学习桌面伴侣', 25, 69),
                                ('STM32F103ZCT6  /  OpenHarmony LiteOS-M', 16, 14),
                                ('综合设计报告', 16, 72),
                                ('固件设计、数字引脚仿真与软件在环验证', 12, 12)]:
        para_title = doc.add_paragraph()
        para_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para_title.paragraph_format.space_before = Pt(before)
        set_run_font(para_title.add_run(title), size, bold=size > 18)

    def mark_head(t):
        p=doc.add_paragraph()
        p.paragraph_format.page_break_before=True
        p.paragraph_format.space_after=Pt(20)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p.add_run(t),18,bold=True)
    def marks_note(t):
        p=doc.add_paragraph()
        p.paragraph_format.line_spacing=Pt(21)
        p.paragraph_format.space_after=Pt(7)
        set_run_font(p.add_run(t),10.5)
    mark_head('小组设计评分表')
    add_styled_table(doc,['评分项目','评分依据和可复核材料','分数'],[
     ['创新及难度\n（≤20 分）','将暂时遮挡与有效离座分开处理。利用相同的无回波输入，比较两版固件的亮度和待机状态。利用数字引脚模型复核防抖、定时器捕获和无效读数恢复。',''],
     ['片上外设\n（≤20 分）','GPIO、基本定时、PWM、输入捕获、外部中断、UART、SPI、I²C、RTC、DMA、ADC 共 11 类。使用 OpenHarmony LiteOS-M 内核，按课程要求由教师核定加分。',''],
     ['实验板资源\n（≤20 分）','A 类为 LED、按键、蜂鸣器和风扇。B 类为数码管、RGB、温度和光敏。C 类为 OLED、超声波测距和蓝牙。按实板演示与教师核验计分。',''],
     ['报告撰写\n（≤20 分）','核对封装与引脚、板级电路、软件结构、可重复试验、数据分析和复核记录。',''],
     ['合计','','']],[3.55,10.05,2.1])
    for row in doc.tables[0].rows[1:]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_before=Pt(10);p.paragraph_format.space_after=Pt(10)
                p.paragraph_format.line_spacing=Pt(20)
                for r in p.runs:set_run_font(r,10.5)
    marks_note('片上外设与板载资源按实际使用情况填写。引脚仿真和串口回传用于说明程序行为，实板验收时另附测试记录。')
    mark_head('成绩单')
    add_styled_table(doc,['小组成员','小组设计分','设计贡献分','总分（≤100 分）'],[
      [f'成员 {r} __________','','',''] for r in 'ABCD'],[4.0,3.65,3.75,4.3])
    for r in doc.tables[1].rows[1:]:r.height=Cm(1.8)
    marks_note('设计贡献分按课程模板分配。')
    add_styled_table(doc,['小组人数','贡献分合计','每人上限'],[['1 人','10 分','10 分'],['2 人','30 分','20 分'],['3 人','40 分','20 分'],['4 人','40 分','20 分']],[5.1,5.5,5.1])
    marks_note('本表由项目组学生按实际成员和分工填写。')

    # 5. Add New Section for Main Report Body with Page Number Footer "— 1 —"
    sec = doc.add_section(WD_SECTION_START.NEW_PAGE)
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.1)
    sec.left_margin, sec.right_margin = Cm(2.6), Cm(2.6)
    sec.footer_distance = Cm(1.15)

    pgNum = OxmlElement('w:pgNumType')
    pgNum.set(qn('w:start'), '1')
    pgNum.set(qn('w:fmt'), 'decimal')
    old_pg = sec._sectPr.find(qn('w:pgNumType'))
    if old_pg is not None:
        sec._sectPr.remove(old_pg)
    sec._sectPr.append(pgNum)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(fp.add_run('— '), 10.0)
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    fp._p.append(fld)
    set_run_font(fp.add_run(' —'), 10.0)

    def h1(title, new_page=False):
        p = doc.add_paragraph()
        p.paragraph_format.page_break_before = new_page
        p._p.get_or_add_pPr().append(parse_xml(f'<w:outlineLvl {nsdecls("w")} w:val="0"/>'))
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(9)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = Pt(19)
        p.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p.add_run(title), 13.5, '宋体', bold=True)

    def h2(title):
        p = doc.add_paragraph()
        p._p.get_or_add_pPr().append(parse_xml(f'<w:outlineLvl {nsdecls("w")} w:val="1"/>'))
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6.5)
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = Pt(17.5)
        p.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p.add_run(title), 11.5, '宋体', bold=True)

    def para(text, indent=True, bold_prefix=None, size_pt=10.5, space_after=4.0):
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = Pt(18.5)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.first_line_indent = Pt(21) if indent else Pt(0)
        p.paragraph_format.widow_control = True
        if bold_prefix:
            set_run_font(p.add_run(bold_prefix), size_pt, '宋体', bold=True)
        set_run_font(p.add_run(text), size_pt, '宋体', bold=False)
        return p

    def formula_line(eq_text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = Pt(16.0)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p.add_run(eq_text), 10.0, east='宋体', latin='Times New Roman', bold=True)


    def fig(img_path, caption_text, width_cm=15.2, source_note=None):
        if not img_path.exists():
            raise FileNotFoundError(img_path)
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.keep_with_next = True
        p_img.paragraph_format.space_before = Pt(4)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.first_line_indent = Pt(0)
        p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.keep_with_next = bool(source_note)
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(2 if source_note else 5)
        p_cap.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p_cap.add_run(caption_text), 9.5, '宋体', bold=False)

        if source_note:
            p_note = doc.add_paragraph()
            p_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_note.paragraph_format.line_spacing = Pt(12.0)
            p_note.paragraph_format.space_before = Pt(0)
            p_note.paragraph_format.space_after = Pt(5)
            p_note.paragraph_format.first_line_indent = Pt(0)
            set_run_font(p_note.add_run(source_note), 8.0, '宋体', bold=False)

    def tbl_cap(caption_text):
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.keep_with_next = True
        p_cap.paragraph_format.space_before = Pt(5)
        p_cap.paragraph_format.space_after = Pt(2.5)
        p_cap.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p_cap.add_run(caption_text), 9.5, '宋体', bold=True)


    from image_check import matches_image
    image = ROOT/'firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf'
    def checked(sha):
        return matches_image(image.read_bytes(), sha, image.relative_to(ROOT).as_posix())
    assert checked(sil['axf_sha256'])
    summary = {t['id']:t for t in sil['tests']}
    n_pass = sum(t['pass'] for t in sil['tests'])
    total = len(sil['tests'])
    old, new = [json.loads((RES_DIR / f'echo_{lab}.json').read_text()) for lab in ['before','after']]
    assert checked(new['axf_sha256'])
    def snap(r,when):
        return next(t for t in r['trace'] if t['tick']==r[when])
    pre, post = snap(old,'restore_tick'),snap(new,'restore_tick')
    def section(name):
        h1(name,True)
    def tab(title,heads,rows,widths):
        tbl_cap(title)
        add_styled_table(doc,heads,rows,widths)
    def picture(fn,cap,w=15.2):
        fig(FIG_DIR/fn,cap,w)
    def line(s):
        para(s,False,size_pt=9.5)
    def task_link(url, label):
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        p=doc.add_paragraph()
        p.paragraph_format.first_line_indent=Pt(0)
        p.paragraph_format.line_spacing=Pt(17)
        p.paragraph_format.space_after=Pt(5)
        link=OxmlElement('w:hyperlink')
        link.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=p.add_run(label)
        set_run_font(r,10,'宋体')
        link.append(r._r)
        p._p.append(link)
    h1('一、摘要')
    para('晚自习时，窗外光线逐渐变暗，学生俯身查阅资料，随后离开座位接水。这三个动作对桌面设备提出了不同要求。光线变暗需要平滑补光，短时俯身不宜立即报警，离开座位后则可以降低亮度。如果探头恰好被书挡住，程序还必须区分“没有回波”和“人已离开”。')
    para('本项目以 STM32F103ZCT6 为目标主控，移植 OpenHarmony LiteOS-M 内核，通过 CMSIS-RTOS2 接口组织调光、温控、距离判断、专注计时、显示和通信六项任务。设计复用实验板的按键、RGB、数码管、进度灯、蜂鸣器和电机接口。光敏、温度、测距、OLED 和无线模块按实物库存分步接入。')
    para('本次迭代把测距有效性独立编码。收到有效远距回波才开始累计离座时间。测距中断时保留已累计的在座时长，将连续近距和离座计时归零。静音键确认提示，不能代替一次有效休息。网页显示固件回传的关键事件，串口历史与本次浏览器遥测可以分别导出。')
    para(f'在配置 48 KiB SRAM 的 Renode 平台上，使用 Keil 编译的 ARM 固件完成 {total} 项回归，{n_pass} 项通过，共记录 {sil["telemetry_frames"]:,} 帧遥测。无回波对照中，旧版亮度降至 {pre["bright"]}%，新版保持 {post["bright"]}%。五次持续近距试验触发 {ne["detected"]} 次，五次短时靠近触发 {ne["false_alarms"]} 次。另用数字外设模型直接驱动 GPIO，完成 10 项检查，记录 63 对回波捕获中断。实物照度、测距误差和功耗留待上板测量。')
    para('关键词　嵌入式系统　LiteOS-M　距离有效性　前馈调光　固件仿真',False)
    h2('1.1 主要成果与复核入口')
    tab('表 1-1　从实验现象追溯到代码和数据',['要复核的问题','实现位置','直接证据'],[
      ['遮挡为何不再误判离座','app_posture.c','echo_before.json、echo_after.json'],
      ['温度在阈值附近如何变化','app_temp.c、bsp_ds18b20.c','温度序列与告警时延，见图 5-5 和表 5-4'],
      ['仿真是否运行了本次编译件','MDK-ARM / Objects','AXF 摘要与测试记录中的散列值'],
      ['实物还需做什么','板级驱动与引脚配置','实板接线与标定记录、附录 A']], [5.3,5.0,5.4])

    section('二、设计方案与场景选择')
    h2('2.1 先确定桌面设备能看见什么')
    para('实验板放在书桌边缘，距离探头朝向使用者上身。它只能得到波束内反射面的距离。翻书的手、抬高的书本和偏离波束的身体都会改变回波。即使得到 29 cm 的稳定读数，也不能直接算出眼睛与书页之间的距离。因此，本项目把提醒定义为“距探头过近”，将是否需要调整坐姿的决定留给使用者。')
    para('国家卫生健康委发布的学生近视防控手册提到近距离学习后安排休息的做法[1]。本设计借用这种时间节律，将 40 分钟在座提醒和连续离座 10 分钟清零设为演示规则。红外、摄像头等额外识别设备未列入主方案，程序不能判定一个人是否在阅读，或者离开座位后是否真的进行了远眺。')
    h2('2.2 对照其他实现，限定课程范围')
    para('Fu 等人的桌灯系统采用视觉跟踪、灯臂调节与距离补偿[2]。对固定书桌而言，灯高变化影响补光增益，但课程板没有现成的跟踪机构。本组把灯高与朝向作为标定时保持不变的条件，把工作量放在输入失效、计时连续性和故障恢复上。')
    tab('表 2-1　备选方案的功能、代价与取舍',['路线','能直接复用的内容','为本课题所作的取舍'],[
      ['环境记录器 [3]','FreeRTOS 任务、本地告警、历史导出','可作记录功能参考。完整复刻还需外部 Flash 和显示器。'],
      ['跟踪式桌灯 [2]','灯高补偿、独立感知与执行分工','不增加摄像头和机械臂。改用固定几何和一组标定记录。'],
      ['本项目','现有板载声光输出、按键与电机驱动','把光、温度、距离按需接入，无线通道可用有线串口先验证协议。']], [3.5,5.2,7.0])
    h2('2.3 一段可重复的晚自习过程')
    para('先将虚拟环境设为 450 lx、55 cm、25.4 ℃。调暗环境后观察亮度逐步上升。先短时靠近，再持续靠近，比较两次提醒。接着让回波消失，观察计时冻结。最后输入 155 cm 的有效远距回波并开启 60 倍速，查看待机与休息清零。每次变更都能在遥测记录中找到对应的输入和输出。')

    section('三、硬件与软件总体设计')
    h2('3.1 板级接口与模拟输入的边界')
    para('固件分成应用、内核接口和板级驱动三部分。实物模式从 ADC 缓冲、温度总线和输入捕获得到数据。仿真模式在驱动层注入光照、回波宽度及温度暂存器内容，之后沿用相同的判断与输出代码。Renode 执行同一份 ARM 映像，网页负责发送激励和显示返回值。')
    picture('03_01_path.png','图 3-1　引脚激励、串口注入与实板输入的验证范围',15.5)
    h2('3.2 主板复用与分阶段接入')
    tab('表 3-1　按最低可用功能安排接线',['阶段','接入与操作','可验收结果'],[
      ['基础板','先接 USB 调试与串口，按键切页，试运行番茄钟。','核对按键、数码管、LED 和蜂鸣器。'],
      ['距离与调光','核对光敏分压、旋钮、超声波接口和 RGB 极性。','测量距离偏差，记录照度随占空比的变化。'],
      ['温度与扩展','接温度探头并核实电机驱动。最后接 OLED、EEPROM 和蓝牙。','先测温控与故障，再做掉电恢复和无线收发。']], [3.0,6.8,5.9])
    para('板载 RGB 在本设计中用于展示调光规律和告警。若希望作为实际阅读光源，还需独立灯具及驱动，并复测工作面的照度分布。没有接入的模块只保留在设计清单中。')

    section('3.3　引脚分配与资源核对')
    para('依据目标器件资料[4]和工程中的 board_pins.h 分配接口。PB8 留给蜂鸣器，I²C1 使用默认的 PB6、PB7。数码管的 PA8 用于锁存，RGB 走 TIM1 的互补输出。引脚分配需与具体实验板版本、跳线和外接模块逐一核对。')
    tab('表 3-2　接线位置、固件用途及实物检查点',['对象','端口与引脚','固件用途','上板先查'],[
      ['进度 LED','PF0～PF7','专注进度与报警','灯序与有效电平'],
      ['按键 KB1～4','PE0、PE1、PD6、PD7','下降沿 EXTI，低电平按下','单次按压只触发一次'],
      ['RGB','PB13～PB15','TIM1 三路互补 PWM','共阳极性与限流'],
      ['蜂鸣器','PB8','TIM4_CH3 变频提示','静音时无持续音'],
      ['风扇驱动','PD12、PD13','经 L9110S 开关电机','电源、共地与停机状态'],
      ['数码管','PA5、PA7、PA8，PF8～15','SPI1 移位、锁存，TIM2 扫描','段码、位序和重影'],
      ['光敏与旋钮','PA2、PA3','ADC1 双通道，DMA1 通道 1','分压方向及满量程'],
      ['温度探头','PG11','单总线读取 DS18B20','上拉、供电与引脚方向'],
      ['超声波','PC0、PC6','触发脉冲与 TIM8_CH1 回捕','回波电平、盲区和安装角度'],
      ['显示与参数','PB6、PB7','I²C1 总线共用，地址 0x3C、0x50','先确认地址与上拉电压'],
      ['日志串口','PA9、PA10','USART1，DMA1 通道 4 发送','实际传输与轮询回退'],
      ['控制串口','PB10、PB11','USART3 指令接收','模块速率和收发交叉'],
      ['仿真桥','PC10、PC11','UART4 传输状态与显存','实物启动默认低速遥测']], [2.75,4.0,5.0,3.95])
    h2('3.3.1　资源评分与验收范围')
    para('按类别计算，固件涉及 GPIO、基本定时、PWM、输入捕获、EXTI、UART、SPI、I²C、RTC、DMA、ADC 共 11 类。三个串口按一类申报。运行的是 OpenHarmony LiteOS-M 内核[5]，能否按课程的“华为基座”加分由教师确认。')
    para('完整方案设计了 A 类 4 项、B 类 4 项、C 类 3 项。以 A 类 4 分加数码管和 RGB 各 2 分计算，这六项对应 8 分的设计覆盖。其余分值应由已安装、实际工作的模块支持。USART3 的字符串收发只证明协议，蓝牙还需展示无线端连接。')

    section('3.4　核对 STM32F103ZCT6 的 144 个管脚')
    para('在 STM32CubeMX 6.3.0 中加载 EyeCare_ZC.ioc，导出物理管脚清单。按脚号、端口名和信号三项与器件库逐行对照，144 个位置全部匹配。图中左上角的圆点对应 1 脚，沿左边向下编号。每侧 36 脚，四角依次为 1、37、73、109 脚。')
    picture('03_02_pinout.png','图 3-2　LQFP144 封装顶视图。引脚位置取自 STM32CubeMX，颜色按项目用途分组',15.6)
    para('42 个业务引脚外，另留 2 个 SWD 引脚和 4 个振荡器引脚。PB2 兼作 BOOT1，需连同 BOOT0 核对启动电平。106 脚标为 NC。图中省略部分复用后缀，完整名称以管脚清单为准。')
    para('CubeMX 的时钟和引脚检查均未报错。针对导入时出现的 DMA 可选参数提示，另在独立目录生成 HAL 源码，核实 ADC1 使用 DMA1 通道 1 循环采样，USART1 发送使用通道 4 普通模式。应用固件通过独立的 Keil 工程编译。')
    section('3.4.1　器件分区与安装方向')
    para('课程资料给出了引脚与实验功能，未提供可量取位置的实验板机械图。为核对探头朝向、屏幕视线和开关操作空间，按 192 mm × 120 mm 假定板框绘制布置方案。图中不含铜箔走线，模块尺寸和插座间隙待实物复测。')
    picture('layout_view.png','图 3-3　桌面伴侣装配方案。前侧双探头朝向使用者，显示内容仅作占位',14.3)
    picture('03_04_placement.png','图 3-4　器件分布顶视图。左侧布置输入与显示，主控居中，右侧布置风扇及其驱动',13.3)
    section('3.4.2　装配坐标与传感器接口')
    para('以图 3-4 左上板角为原点，向右为 X 正向，向前缘为 Y 正向，以下均为建议中心坐标。模块采用矩形包络，预留安装柱位置。原实验板上已有的器件保持原位，新增探头可以固定在独立支架上。')
    positions=json.loads((ROOT/'hardware/layout/placements.json').read_text(encoding='utf8'))
    use={'U1','OLED1','DS1','U4','R1','RV1','M1','US1'}
    tab('表 3-3　主要器件的中心与占位外廓，单位为 mm',['位号','器件','X','Y','宽 × 深','接入点或封装'],[
      [r['id'],r['n'],r['x'],r['z'],f"{r['w']} × {r['h']}",r['pins']] for r in positions if r['id'] in use],[1.75,3.6,1.35,1.35,2.2,5.45])
    para('温度探头靠近左侧边缘，避免风扇直接吹向探头。光敏电阻与 RGB 分置两侧，安装时还需避开灯的直射。主控塑封本体宽 20 mm，含外伸引脚的标称外廓宽 22 mm，两者对应不同的尺寸基准[4]。')
    picture('03_05_circuits.png','图 3-5　两路传感器与主控的建议接法。电阻标称值用于设计核算',15.4)
    para('超声波模块采用 5 V 供电[9]。若 Echo 输出为 5.0 V，RE1 与 RE2 构成分压，PC6 端标称电压为 5.0 × 3.3 / (2.2 + 3.3) = 3.0 V。此数值忽略负载和电阻误差。接入前检查模块输入门限、回波电压和脉冲边沿，必要时使用电平转换器。')
    para('DS18B20 采用独立 3.3 V 供电，数据线通过 4.7 kΩ 上拉[6]。OLED 和 EEPROM 共用的 I²C 上拉也应核实电源电压，避免模块自带上拉并联后阻值过低。')

    section('3.5　任务调度与存储预算')
    para('启动代码先配置时钟和外设，之后依次初始化内核、创建共享状态锁、登记六个线程并启动调度。保留 STM32 的中断向量表，PendSV 负责上下文切换，SysTick 进入调度后驱动内核节拍。TIM6 单独产生毫秒计数并支持短延时。')
    task_data=[('调光','高于普通',1536,'80 ms','读光敏和旋钮，限幅后写入 PWM'),('温控','普通',1536,'400 / 800 ms','向探头下发转换命令，随后读取'),('距离','高于普通',1536,'200 ms','回波有效性、滤波、近距与在座计时'),('专注','普通',1536,'50 ms','按键、倒计时、周期记录'),('显示','低于普通',2048,'100 ms','组织显存、进度灯与声光输出'),('通信','普通',2560,'50 ms','处理指令、历史及遥测输出')]
    tab('表 3-4　线程配置与本轮仿真末次读取的栈峰值',['线程','优先级','栈 / B','峰值','循环安排','主要工作'],[[a,b,c,f'{stk_list[i]}%',e,f] for i,(a,b,c,e,f) in enumerate(task_data)], [1.65,2.2,1.6,1.5,2.8,5.95])
    para('调光与距离线程优先级稍高，便于按期更新亮度和采样窗口。显示线程优先级较低。表中的时间是代码中设置的周期或等待量，实际两次执行之间还包含总线等待和调度开销。分配原则是交互响应需求，未作严格的可调度性证明。')
    h2('3.6 怎样阅读内存数字')
    para(f'目标 SRAM 为 49,152 B，链接结果占用 {total_sram_b:,} B，静态地址空间尚余 {49152-total_sram_b:,} B。内核在其中预留 24,576 B 堆，运行时六个线程申请的栈合计 {sum(t[2] for t in task_data):,} B，已从堆内分配。若再把线程栈和堆加到链接占用上，会把同一块内存重复计算。')
    para(f'本轮内核报告空闲堆 {kern["heap_free"]:,} B，峰值用量 {kern["heap_peak"]:,} B。占用比例最高的线程为{task_data[stk_list.index(max(stk_list))][0]}线程，峰值约 {max(stk_list)}%。这些值描述本轮负载。增加协议长度、图片缓冲或嵌套调用后，应在新负载下再次读取。')
    h2('3.7 关键接口的并发关系')
    para('调光、温控、距离、计时任务各自维护局部变量，发布结果时通过互斥锁更新共享状态。通信任务先复制一份状态，再在锁外格式化遥测。OLED 和 EEPROM 共用 I²C1，显示线程在整帧刷新期间持有总线互斥锁，参数写入则在同一把锁下完成跨页传输。启动读取发生在调度器启动前。实物联调时需反复切页并保存参数，核对写入结果。')

    section('3.8　启动时钟与总线异常处理')
    para('外部晶振启动失败时，原工程仍按 72 MHz 配置定时器与波特率。若实际内核频率为 64 MHz，而计数器仍按 72 分频，目标 1 μs 计数步长会变为 1.125 μs，测距结果随之偏小。修改后的启动代码先核对时钟切换状态，再统一计算各外设的分频值[10]。')
    picture('layout_chip.png','图 3-6　U1 的封装与近端无源器件布置。左上角圆点标出 1 脚所在端',11.2)
    tab('表 3-5　不同启动路径下的寄存器检查结果',['内核时钟','时钟来源','TIM6 PSC','串口 BRR','I²C1 CCR','TRISE'],[
       ['72 MHz','HSE 经 PLL','71','625 / 313','32798','11'],
       ['64 MHz','HSI 经 PLL','63','556 / 278','32795','10'],
       ['8 MHz','HSI 直接供时','7','69 / 35','20','5']],[2.45,3.35,2.4,3.05,2.65,1.8])
    line('注　斜线前后分别为 APB2 和 APB1 串口的寄存器值。CCR 列出包含模式位的十进制原始值。')
    para('使用主机测试桩预置时钟和状态寄存器，四种启动条件覆盖三档工作频率，另测了三种 I²C 状态和五种温度输入。12 项检查通过。测试直接执行 C 驱动，仍需用实物波形判断外部晶振和总线是否稳定。')
    para('SSD1306 按页寻址写屏，I²C 最后一个字节也要检查发送结束标志。温度读数通过帧检查后还需判断是否在器件允许范围内，异常值不进入风扇回差控制。')

    section('四、控制算法与交互设计')
    h2('4.1 从环境光变化到 PWM 输出')
    para('光敏元件朝向环境光，尽量避开灯珠直射。ADC1 顺序读取 PA2 和 PA3，DMA1 的循环缓冲分别保存光敏与旋钮读数。当前驱动将 12 位光敏值反向线性映射到 0～1,200 的照度标度。实际光敏电阻的响应会随器件、分压方式及光源变化，显示的 lx 数字需要照度计标定。')
    formula_line('E = round[(4095 − ADC) × 1200 / 4095]')
    para('设目标值为 L，环境光标度为 E，灯具每增加一个亮度百分点的补光增益暂取 k = 6 lx。自动模式按下式计算需求，固件对正值使用整数除法。若环境光已经达到目标，先令需求为零，避免无符号减法下溢。')
    formula_line('D = min{100, floor[max(0, L − E) / 6]}')
    para('以 L = 500、E = 180 为例，差值为 320，整数除法得到 53%。若上次输出为 50%，两者只差 3 个百分点，位于死区内，程序保持 50%。若上次输出为 20%，偏差超出死区，下一次只升到 28%。因此，同一个输入在不同历史条件下可能出现 50% 或 53%，这是后文两组仿真数据略有差异的原因。')
    tab('表 4-1　控制优先顺序与可见结果',['顺序','决策','输出含义'],[
      ['1　确定来源','自动模式按模型计算，手动模式使用旋钮或远程设值。','旋钮变化超过 2 个百分点后取消远程覆盖。'],
      ['2　应用待机','确认连续离座后取原需求与 10% 中的较小值。','若本来只需 5%，待机不会反而调亮。'],
      ['3　限速与配色','每约 80 ms 最多改变 8 个百分点，再按三通道权重分配。','名义配比为 100/95/100、100/78/42、100/55/18。'],
      ['4　提示叠加','近距且未静音时，部分周期改用红色提示。','告警时三色输出与基础亮度可能不同。']], [3.0,6.6,6.1])
    para('TIM1 在 72 MHz 定时器时钟、预分频值 71、重装值 99 下，标称 PWM 频率为 10 kHz。它描述电信号载波。色温、总光通量与频闪仍需在具体光源和驱动电路上另测。')

    section('4.2　距离有效性与连续计时')
    para('超声波驱动通过 PC0 发出触发脉冲，经 PC6 捕获有效回波的上升沿和下降沿。应用等待约 20 ms 后读取结果，以 (脉宽微秒数 + 29) / 58 取整，再将可显示距离限制在 5～200 cm。回波缺失、捕获异常或超过等待窗口时，程序先处理有效性，不给缺失值编造一个距离。')
    tab('表 4-2　距离输入与状态转移',['输入条件','计时与提示','灯光和记录'],[
      ['有效且低于 30 cm','近距持续满 5 s 置位提醒，同时累计在座时间。','未静音时声光提示，历史标志置位 1。'],
      ['有效且为 30～120 cm','取消近距提醒，继续累计在座时间。','退出待机，按原来的亮度策略过渡。'],
      ['有效且高于 120 cm','暂停在座计时。离座满 180 s 待机，满 600 s 才重置久坐。','亮度上限降至 10%，保留原模式。'],
      ['没有有效回波','暂停在座累计，清除连续近距及离座计时，保留已发生的久坐提醒。','解除待机，显示 ERR，历史距离留空并置位 8。'],
      ['无效后首次恢复','用首个有效样本重建五点窗口，重新判断距离。','不沿用遮挡前的近距或离座时长。']], [3.45,6.4,5.85])
    h2('4.2.1 为什么同时使用中值和持续时间')
    para('在稳定的 55 cm 序列里插入一个 12 cm 样本，排序后第三个数仍为 55。若连续出现三个 21 cm 样本，中值才会切换到 21。按约 200 ms 的采样间隔，切换还需约两个采样间隔。进入近距状态以后，额外要求连续 5 秒，避免短时俯身取物触发告警。')
    h2('4.2.2 静音和休息是两件事')
    para('久坐计数只在前后两个样本均有效且在座时增加。KB4 在告警期间切换静音，保留告警标志和在座时间。将一段连续休息拆成两段，中间插入一次无效回波，不能把这两段相加。长时计数可使用 60 倍演示速度，近距 5 秒始终按内核毫秒差计算。')

    section('4.3　温度回差和故障恢复')
    para('实验板上的小风扇用于展示受温度驱动的开关控制。若只有一个 28.5 ℃ 开关点，读数在 28.4 ℃ 与 28.6 ℃ 间变化会导致风扇反复启停。这里把开启点定为 28.5 ℃，关闭点定为 26.5 ℃。回差区内部保持上一次状态。两个值为课堂实验参数，接入真实负载后需重新确定。')
    tab('表 4-3　同一温度为何会出现不同风扇状态',['前一状态','本次样本','决策与理由'],[
      ['关','27.5 ℃','保持关闭，尚未达到启动点。'],
      ['关','28.5 ℃','开启，比较包含等号。'],
      ['开','27.5 ℃','保持运行，未低于或等于关闭点。'],
      ['开','26.5 ℃','关闭，比较包含等号。'],
      ['开','连续三次无应答或校验失败','关闭演示电机并设置故障标记。显示端不把旧值当作新温度。'],
      ['故障','恢复到有效读数','清除错误计数，按停机后的新状态与门限重新计算。']], [3.1,4.4,8.2])
    h2('4.3.1 一次真实测温与一次仿真注入')
    para('DS18B20 支持 9～12 位分辨率[6]。实物路径使用单个器件，先发起转换并让出约 800 ms，再读回 9 字节暂存器，处理后等待约 400 ms。仿真路径直接构造暂存器内容并经过相同的数据校验和温度换算，跳过真实的热响应与转换等待。三次故障的仿真时间不能直接当作上板的最坏响应时间。')
    para('校验先排除全零与全 1 帧，再比较前八字节的 CRC-8 与第九字节。定点值按正负分别加减 8 后除以 16，换算为十分之一摄氏度。对原始值 426 而言，426 × 10 / 16 = 266.25，换算后为 26.6 ℃，处于保持区。显示步长与器件准确度是不同的量。')
    h2('4.3.2 故障时为什么关闭电机')
    para('本原型把无人确认时停止桌面电机作为默认动作。若改成必须连续冷却的设备，温度失效时停机可能加剧过热，控制策略需要单独的安全评估。这里的测试只确认故障标志、风扇指令以及恢复顺序。')

    section('4.4　专注计时、显示与历史记录')
    para('番茄钟默认专注 25 分钟、休息 5 分钟。空闲时按 KB2 开始，再按一次暂停，再按继续。完成专注时计次加一并切换到休息配色。休息结束后回到空闲。暂停且没有告警时，KB4 执行重置。有告警时 KB4 优先静音，避免为消音而丢失专注进度。')
    picture('04_01_oled.png','图 4-1　固件显存解码结果，依次为首页、近距告警、专注与内核状态',13.7)
    para('图中的栈峰值取自画面采集时刻，表 3-4 采用本轮试验结束时的数值。计时线程每轮按 50 ms 累计，60 倍模式下每轮减去 3 秒。显示时刻和日志时间由 RTC 驱动提供，如果硬件计数没有推进，就回退到毫秒时基。倒计时本身不依赖 RTC，因此调整时钟不会跳过专注阶段。长时精度仍受任务执行与调度开销影响。')
    h2('4.4.1 参数和历史分开保存')
    para('EEPROM 参数区共 10 字节。前 9 字节存标识、模式、配色、照度目标和两段时长，末字节使总和模 256 为零。跨越 8 字节页边界时拆分写入[7]。上电读取时还检查范围。历史记录只占用 RAM 中的 64 个环形槽，约每 10 秒或发生关键变化时写入，写满后覆盖最早记录。需要保存的实验应及时导出。')

    section('4.5　串口协议与仿真网页')
    para('USART1 服务于状态查询与历史导出，USART3 解析控制命令，UART4 接收仿真刺激并返回遥测与显存。网关将三路虚拟串口转换为网页事件流。点击场景后，网页逐步发送命令，等待匹配的固件状态再进入下一步。即便按钮已响应，也要以返回数据确认指令是否生效。')
    tab('表 4-4　课堂演示的最小指令集',['通道','指令示例','观察点'],[
      ['UART4','SIM LUX 180','注入环境光，观察 lux 与 bright 的变化。'],
      ['UART4','SIM DIST 0 / 55 / 155','分别注入无回波、在座和有效远距。每次只传一个数。'],
      ['UART4','SIM TEMP 295','温度单位为 0.1 ℃，对应 29.5 ℃。'],
      ['UART4','SIM TFAULT 2','注入校验失败。1 代表无应答，0 恢复。'],
      ['USART3','MODE AUTO / BRIGHT 60','自动调光或远程指定 60% 亮度。'],
      ['USART3','POMO SET 2 1','将专注和休息分别设为 2、1 分钟。'],
      ['USART3','SPEED 60 / SPEED 1','加速演示长时逻辑或恢复正常倍率。'],
      ['USART1','STATUS / EXPORT CSV','查询当前状态或导出环形历史。']], [2.5,5.0,8.2])
    h2('4.5.1 两种 CSV 如何选择')
    para('要复核几分钟内出现过哪些故障，使用固件历史。要分析故障发生前后几秒的亮度和状态，使用网页本次遥测。后者只收集打开页面后实时收到的帧，另记接收时间、数据段和场景标签。各段的 tick 从各自固件启动起计算，不应把重启前后的数值直接相减。')
    h2('4.5.2 为什么实板默认不持续发送显存')
    para('在 115200 bit/s、8N1 下，每字节至少占 10 位，理想吞吐量约为 11,520 B/s。若按 20 Hz 输出，每个周期只有 576 B。128 × 64 的单色显存原始大小就有 1,024 B，最坏情况下还要编码为十六进制文本。实板启动只低频报告状态，收到 SIM 命令后才启用仿真推送。网关拒绝长度不符的显存帧，等待下一帧刷新。')

    section('五、测试方法与结果分析')
    h2('5.1　构建、仿真和采样条件')
    para('以 Keil µVision 中的 EyeCare_LiteOSM 工程为构建入口，使用 ARM Compiler 6.16 编译和链接。编译日志报告 0 个错误、0 个警告。应用与内核放在同一个 AXF 文件中。测试开始前记录映像的 SHA-256，生成报告时再次比对，防止把旧测试结果放到新版本名下。')
    tab('表 5-1　Keil 构建结果与芯片预算',['项目','计算过程','本次结果','意义'],[
     ['代码与只读数据',f'{code_b:,} + {ro_b:,}',f'{total_ro_b:,} B','只读内容合计'],
     ['Flash 估算','上项加初始化数据 '+str(rw_b)+' B',f'{total_flash_b:,} B',f'约占 256 KiB 的 {100*total_flash_b/262144:.1f}%'],
     ['SRAM',f'{rw_b:,} + {zi_b:,}',f'{total_sram_b:,} B',f'约占 48 KiB 的 {100*total_sram_b/49152:.1f}%'],
     ['任务使用的堆','0x6000', '24 KiB','包含在静态内存中']], [3.75,4.65,3.05,4.25])
    para('仿真与链接配置均将 SRAM 长度设为 0xC000，即 48 KiB。两个版本的对照试验均沿用收紧后的配置。仿真器为 Cortex-M3 提供虚拟时间和外设模型[8]，其中 ADC 等部分寄存器采用标记值或数据注入。仿真通过能说明目标映像及其应用逻辑能够运行，不能替代总线波形和电气测量。')
    picture('05_01_kernel.png','图 5-1　一次完整仿真会话的输入输出与任务栈水位',15.6)
    para(f'基线阶段按最后 30 帧计算，遥测平均间隔 {m["telemetry"]["mean_period_ms"]} ms，约 {m["telemetry"]["rate_hz"]} Hz。仿真时钟源字段为 {kern["rtc_source"]}，当前采用毫秒时基回退。配置载入标志为 {kern["eeprom_cfg_loaded"]}，本轮没有取得 EEPROM 上电读回成功的证据。')
    line('测试原件 SHA-256　'+sil['axf_sha256'])

    section('5.2　相同遮挡条件下的两版固件对照')
    para('复现条件为自动调光、环境光标度 180 lx、有效距离 55 cm、温度 25.4 ℃，长时计数开启 60 倍演示。等待输出稳定后，在 UART4 发送 SIM DIST 0，使驱动收到无效回波。保持约 5.3 秒，再恢复 55 cm。两次试验都从同一份 48 KiB 平台描述加载，仅更换固件映像。')
    picture('05_02_compare.png','图 5-2　无回波期间的亮度与待机标志。灰色区间表示故障注入',15.4)
    tab('表 5-2　恢复有效距离之前的最后一帧',['观察项','原版','定稿版','判断'],[
        ['距离字段',f'{pre["dist"]} cm','distok = 0','新版保留最近一次读数但标为失效。'],
        ['待机标志',str(pre['stby']),str(post['stby']),'无有效回波不触发离座待机。'],
        ['亮度指令',f'{snap(old,"fault_tick")["bright"]}% → {pre["bright"]}%',f'{snap(new,"fault_tick")["bright"]}% → {post["bright"]}%','未因遮挡降低亮度。'],
        ['在座累计',f'{pre["seat_s"]} s',f'{post["seat_s"]} s','比较同一次试验内的变化，不横比两版初值。']], [3.0,3.0,3.1,6.6])
    para('原程序在捕获失败时写入 180 cm，滑动中值随后变成远距值，离座计时由此开始。新版在滤波前检查有效性，失效期间既不累计离座，也不认定发生过休息。只看末帧的距离数字会漏掉这个差异，因此界面和 CSV 必须同时呈现有效性。')
    para('这一改动有代价。人离开后如果背景过远，探头可能持续没有回波，设备就不会自动降亮度。部署时应实测空椅、后墙和反射板的位置，确保无人场景可以返回稳定的有效远距值。')

    section('5.3　从静音、失效到一次有效休息')
    loss=m['echo_loss']
    para(f'独立回归中，在座累计到 {m["sedentary_trigger_seated_s"]} s 时首次观测到久坐提醒。按下 KB4 后，告警仍置位，在座记录为 {loss["muted_seated_s"]} s。再将长时计数调至 60 倍并注入无回波，连续 {loss["invalid_window_ms"]} ms 内累计值保持在 {loss["held_seated_s"]} s，没有把故障折算为休息。')
    picture('05_03_rest.png','图 5-3　同一段遥测中的在座时间与灯光变化，横轴为固件时间',15.4)
    para(f'改为 155 cm 的有效回波后，离座计时从零开始。最先发生的是待机调暗，之后才是久坐清零。本次从首帧有效远距到清零的间隔为 {loss["rest_reset_ms_60x"]} ms。按 60 倍演示，600 秒对应 10 秒，剩余差异受采样与遥测时刻影响。最后切回 55 cm，调光平滑恢复。')
    h2('5.3.1 近距边界与中断')
    para(f'30 cm 恰好等于门限。保持超过 5 秒，近距标志未置位。随后注入 29 cm 约 3.5 秒，再中断回波约 1.1 秒。恢复 29 cm 后，前 3.4 秒内没有提前报警，直至约 {m["threshold"]["renewed_alarm_ms"]} ms 后才观察到新告警。这一试验能区分“暂停后续算”和“中断后重算”。')
    h2('5.3.2 和正常离座对比')
    para(f'在未发生故障的另一组离座试验中，起始亮度为 {stby_m["active_pct"]}%，待机后为 {stby_m["standby_pct"]}%。从发送远距指令到收到待机标志约 {stby_m["away_to_standby_ms_at_60x"]} ms，回座后达到原亮度附近约需 {stby_m["restore_ms"]} ms。亮度数字只能用来比较输出指令，不能据此推算设备节电比例。')

    section('5.4　调光、温控与近距试次')
    picture('05_04_light.png','图 5-4　八档环境光扫描及从 520 lx 降至 100 lx 的阶跃响应',15.5)
    curve=m['dimming_curve']
    header=['环境光标度 / lx']+[str(c['ambient_lux']) for c in curve]
    tab('表 5-3　模型与返回亮度逐点对照',header,[
      ['整数需求 / %']+[str(c['expected_pct']) for c in curve],
      ['亮度指令 / %']+[str(c['duty_pct']) for c in curve],
      ['模型合成值 / lx']+[str(int(c['desk_lux_model'])) for c in curve]], [3.3]+[1.55]*8)
    para(f'当环境输入为 20 lx 时，整数需求为 80%，实际指令停在 78%，差值落在死区内。按当前增益计算为 488 lx，与目标相差 12 lx。550 lx 这一点已经超过目标，即使完全关闭补光也无法把环境光降到 500 lx，故不计入可补偿区的相对误差。阶跃试验的 10%～90% 上升时间为 {st_m["rise_10_90_ms"]} ms。')
    picture('05_05_temp.png','图 5-5　风扇回差与近距触发延时。右图虚线为五次试验均值',15.5)
    para(f'从 29.2 ℃ 降到 26.6 ℃，风扇仍保持开启，再降到 26.4 ℃ 才关闭。五次 21 cm 持续输入的时延为 {ne["latency_min_ms"]}～{ne["latency_max_ms"]} ms，均值 {ne["latency_mean_ms"]:.0f} ms。计时从指令发送前一帧开始，包含输入生效、滤波和下一帧回传的时间。')

    section('5.5　十四项回归及判定条件')
    para('表 5-4 采用同一次自动测试采集的数据。测试程序在自动化运行前检查虚拟串口是否已占用，防止误连旧实例。每项判定都保留在 tests/verify_all.py，原始数据位于 tests/results。下表将通过条件与实际读数分列。')
    outcomes=[
      ('启动与内核','六栈均在 0～80% 之间，遥测 15～25 Hz',f'基线 {m["telemetry"]["rate_hz"]} Hz，空闲堆 {kern["heap_free"]} B'),
      ('前馈调光','模型指令偏差不超过 3 个百分点，阶跃可稳定',f'最大差 {max(abs(d["duty_pct"]-d["expected_pct"]) for d in curve)} 个百分点，末值 {st_m["duty_final"]}%'),
      ('按键与配色','旋钮约 80%，暖光满足 R > G > B','RGB 为 '+ ' / '.join(map(str,m['warm_rgb']))),
      ('过近判决','持续 5 次均报警，短时及毛刺均不报',f'持续 {ne["detected"]}/5，短时 {ne["false_alarms"]}/5，毛刺 {ne["spike_alarms"]}/10'),
      ('温控故障','九步开关状态匹配，两种故障均检出，恢复有效',f'校验 {tmp_m["crc_fault_detect_ms"]} ms，无应答 {tmp_m["presence_fault_detect_ms"]} ms'),
      ('离座与回座','离座进入待机，回座恢复原亮度附近',f'{stby_m["active_pct"]}% → {stby_m["standby_pct"]}%，恢复 {stby_m["restore_ms"]} ms'),
      ('久坐提醒','首次提醒的在座累计至少 2,400 s',str(m['sedentary_trigger_seated_s'])+' s'),
      ('专注计时','依次进入休息和空闲，休息配色生效','2 + 1 分钟，60 倍演示'),
      ('日志导出','响应 STATUS，CSV 有结束符且每行九列',f'{len(csv_rows)-1} 条历史记录'),
      ('静音动作','切换静音，久坐标志和累计保留',f'静音后仍有 {loss["muted_seated_s"]} s'),
      ('超时冻结','无回波超过加速待机时长，仍不进入待机',f'观察窗 {loss["invalid_window_ms"]} ms，累计未变'),
      ('休息重置','有效离座满十分钟清零，再确认回座',f'60 倍下 {loss["rest_reset_ms_60x"]} ms'),
      ('无效值处理','置位 8 的历史行距离字段为空',f'{sum(bool(int(r[-1]) & 8) for r in csv_rows[1:])} 行符合条件'),
      ('边界与复位','30 cm 不报，29 cm 在失效恢复后重新计时',f'重新触发 {m["threshold"]["renewed_alarm_ms"]} ms')]
    tab('表 5-4　固件级软件在环回归',['编号','项目','主要判据','本轮观察','结果'],[
        [f'{i:02}',a,b,c,'通过' if summary[f'TC-{i:02}']['pass'] else '失败'] for i,(a,b,c) in enumerate(outcomes,1)],[1.2,2.55,5.55,4.95,1.45])
    para('另用主机测试桩运行距离与按键任务的实际 C 源码，覆盖 12 个场景，包括计数器回绕、调度抖动和未加速的 180 秒待机边界。主机测试用可控时间推进，验证分支逻辑，与上述 14 项仿真分开统计。')
    para('本轮只有五次长时近距、五次短时近距和十次脉冲刺激。它们能说明这组输入下的判定结果，样本不足以估计不同身高、衣物材质和桌面环境中的误报率。')

    section('5.6　页面联调与可追溯记录')
    web=json.loads((RES_DIR/'web_verification.json').read_text(encoding='utf-8'))
    webrows=list(csv.DictReader((RES_DIR/'web_session.csv').read_text(encoding='utf-8-sig').splitlines()))
    picture('05_06_web.png','图 5-6　无回波时的浏览器界面。上位机显示测距失效，暂停绘制无效距离',15.25)
    para(f'本次网页联调在 1,600 与 390 像素两种视口检查了页面宽度。依次运行专注学习、无回波、过近提醒和温度故障场景，共 {len(web["scenes"])} 组场景收到了各步骤的匹配遥测。本次浏览器下载文件含 {len(webrows)} 帧。该文件与下表来自不同运行会话，不能把两者的时间戳拼接分析。')
    excerpt=[r for r in csv_rows[1:] if r[0] in {'21','22','23','30','31','33','34','35','36','37'}]
    tab('表 5-5　自动回归导出的固件历史节选，空白表示没有有效距离',['序号','时刻','光标度','亮度 %','距 cm','温度 ℃','风扇','计时状态','标志'],excerpt,[1.2,2.2,1.6,1.5,1.5,1.7,1.4,3.0,1.6])
    para('告警标志按位组合。1 表示近距，2 表示久坐，4 表示温度故障，8 表示距离无效。第 31 行的 10 等于 8 加 2，距离留空且久坐仍成立。第 33 行恢复为 155 cm，标志回到 2，直到连续休息满足要求才清零。温度故障行中的温度为最近有效值，不能视为故障时的新测量。')

    section('5.7　不发送 SIM 指令的数字引脚试验')
    para('为核实驱动是否接到正确的中断入口，另建独立的 Renode 平台。模型读取 PC0 的触发脉冲，接受宽度不少于 10 μs 的触发。经设定的 300 μs 响应延迟后，在 PC6 产生模拟回波。宽度按目标距离乘以 58 μs/cm 计算[9]。固件通过 TIM8_CH1 捕获两个边沿，UART4 只接收固件状态。')
    proof=json.loads((ROOT/'simulation/model/output/summary.json').read_text(encoding='utf8'))
    assert checked(proof['axf_sha256']) and all(proof['checks'].values())
    picture('05_07_capture.png','图 5-7　上图为捕获中断的入口时差，下图为固件遥测。两幅图的时间起点不同',15.45)
    tab('表 5-6　独立引脚激励与观察结果',['输入','观测位置','本次记录与解释'],[
      ['55 / 21 / 155 cm','PC6 与 TIM8','分别捕获 3190、1218、8990 μs，对应 25、32、6 对边沿。'],
      ['停止返回脉冲','UART4 遥测','连续三帧距离无效，在位时间保持 9 s。'],
      ['两次按下 KB1','PE0 和 EXTI0','入口间隔 13 ms，处于 30 ms 消抖窗内，模式切换一次。'],
      ['切换调光模式','TIM1 比较寄存器','0.8 s 时为 8 / 7 / 8，1.8 s 时为 50 / 47 / 50。数值为寄存器读数。'],
      ['依次按 KB2、KB3、KB4','PE1、PD6、PD7','分别记录到中断，遥测可见开始专注、翻页和静音。']], [4.0,3.65,8.05])
    para(f'在 {proof["virtual_ms"]/1000:.1f} s 的虚拟时间内，模型记录 {proof["triggers"]} 次触发，脉宽 {proof["trig_min_us"]}～{proof["trig_max_us"]} μs，捕获 {proof["pulse_pairs"]} 对边沿。其余 6 次处于预设无回波阶段。独立检查 {len(proof["checks"])} 项均通过。模型未连接温度器件，温度故障不用于判断距离告警。该试验不能复现实际声场、供电噪声或传感器电平。')

    section('六、结论与改进')
    h2('6.1 本次实验支持的结论')
    para('本项目在一份 STM32F103ZC 固件中运行六个业务任务，完成了从仿真输入、控制决策到声光指令、显示和记录的全过程。最关键的改进是把测距有效性从距离数值中分离。用相同的无回波刺激对照两次运行后，可以直接看到旧版进入待机，而新版保留原亮度，且不会把探头失效计为休息。')
    para('保持久坐记录也改善了现场可解释性。按静音后仍能查看告警发生的原因。若有效离座持续 3 分钟，只改变亮度上限。离座满 10 分钟后，才清除累计提醒。这三个动作可以分别通过距离有效位、在座累计值和待机标志复核。')
    h2('6.2 仍需在实物上验证的环节')
    tab('表 6-1　下一轮验证顺序',['优先级','待验证问题','方法与判据'],[
      ['第一步','晶振及串口时序','先核对芯片丝印与外部时钟。用仪器检查 TIM6 和串口位宽。切换到备用时钟后重新测量串口位宽。'],
      ['第二步','测距覆盖与离座歧义','以卷尺给定反射面位置，分别测试空椅、书本遮挡、侧身和衣物。统计有效率与偏差。'],
      ['第三步','灯具增益与工作面照度','固定灯高和环境，逐档记录占空比和工作面照度。每档配色单独拟合增益。'],
      ['第四步','I²C 共享与断电恢复','一边刷新屏幕一边保存参数，比较重启读回与初始设置。记录异常应答和重试次数。'],
      ['第五步','风扇与无线模块','测启动电流和供电波动，核对实机风扇启停，再验证手机与蓝牙模块的命令往返。']], [2.1,4.15,9.45])
    h2('6.3 优先改进方向')
    para('如果实物只能增加一个模块，先补测距探头并验证安装位置，确认日常活动与离座能够区分。照度标定可借用实验室仪器。若同一组 PWM 指令在不同灯高下偏差较大，先采用按灯高、配色分别标定的增益表，再判断是否需要增加工作面传感器。')
    para('软件方面，下一步把番茄计时改为按内核节拍差值累加，再用 25 分钟正常速度对照秒表。为复核已加入的总线互斥保护，应在显示刷新期间触发参数保存，统计写失败次数、读回错误和最长等待时间。')

    section('附录 A　实板复测工作页')
    para('实验日期 __________　操作人 __________　板卡编号 __________　芯片丝印 __________')
    para('先按原理图确认供电和电平，断电接线后再上电。记录仪器型号、探头到参考平面的几何位置和环境条件。保留每一次原始记录及失败读数，计算均值时同时注明有效样本数。')
    tab('表 A-1　测距与边界复测，单位为 cm',['参考位置','第 1 次','第 2 次','第 3 次','有效数','均值偏差','告警或异常'],[[x,'','','','','',''] for x in ['20','29','30','31','55','120','155','遮挡 / 拔线']],[2.65,1.7,1.7,1.7,1.8,2.6,3.55])
    para('对有效样本计算平均偏差，即测量均值减参考距离。遮挡行只记录有效性、告警和亮度。若把超时填成零再参与均值，统计结果会产生人为偏差。')
    tab('表 A-2　固定位置的工作面照度记录',['配色档','灯高 / cm','关灯 / lx','25% / lx','50% / lx','75% / lx','100% / lx'],[[x,'','','','','',''] for x in ['专注','暖光','休息']],[2.0,2.3,2.35,2.22,2.22,2.23,2.38])
    para('按同一位置满亮与关灯读数之差除以 100 估算 k，利用 25%、50%、75% 三个中间点检验线性近似。若不同档位的误差同向偏大，应检查遮光、环境变化和分压换算，再决定是否修正增益。')
    h2('A.1 现场证据清单')
    para('□　板卡和接线全景，能辨认芯片与模块型号。\n□　串口日志与计时起止点，能够对应一次完整操作。\n□　同一工况的参考仪器读数、板端显示和原始文件编号。\n□　测距失效、温度故障、重启恢复三个过程的实际结果。',False)
    line('本页留给实物联调。分项记录及模块核对方法见工程内的《实板接线与标定记录》。')

    section('参考资料与复现索引')
    para('以下条目分别用于说明设计背景、硬件约束、内核来源与仿真方法。开源参考、项目代码和本次测试记录各有独立来源。电子版可点击条目查阅。')
    links=[
      ('[1] 国家卫生健康委．小学生防控近视手册，小学生篇，第 16 问．用于了解近距离学习的休息建议。','https://www.nhc.gov.cn/cms-search/downFiles/4a992129a03045be8ad974723a240764.pdf'),
      ('[2] Fu Q, et al. An Embedded Smart Desk Lamp with Dynamic Following, Height-Compensated Adaptive Dimming, and Sitting-Posture Monitoring. Sensors, 2026, 26(22), 7163. DOI 10.3390/s26227163.','https://www.mdpi.com/1424-8220/26/22/7163'),
      ('[3] TAOtao-66-hub. STM32 FreeRTOS EnvLogger. GitHub，项目选型参考，提交 611819c8。','https://github.com/TAOtao-66-hub/stm32-freertos-envlogger/tree/611819c85aeb294aa0e27fc608bbec223b9c5488'),
      ('[4] STMicroelectronics. STM32F103xC / xD / xE high-density performance line. DS5792，器件数据手册。','https://www.st.com/resource/en/datasheet/stm32f103zd.pdf'),
      ('[5] OpenHarmony. LiteOS-M 内核源码与 Cortex-M3 架构说明。','https://github.com/openharmony/kernel_liteos_m/blob/master/README_zh.md'),
      ('[6] Analog Devices. DS18B20 Programmable Resolution 1-Wire Digital Thermometer. Data Sheet, Rev. 6.','https://www.analog.com/en/products/ds18b20.html'),
      ('[7] Microchip Technology. 24LC02B, 2-Kbit I²C Serial EEPROM. 产品资料与器件手册。','https://www.microchip.com/en-us/product/24lc02b'),
      ('[8] Antmicro. Renode Documentation. Time framework and virtual time.','https://renode.readthedocs.io/en/latest/advanced/time_framework.html'),
      ('[9] ElecFreaks. Ultrasonic Ranging Module HC-SR04. 触发条件与脉宽换算。','https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf'),
      ('[10] STMicroelectronics. RM0008. 时钟树、定时器与 I²C 寄存器。','https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf')]
    for label,url in links:task_link(url,label)
    h2('复现索引')
    tab('表 B-1　对照实验与原始材料',['材料','工程内位置','用途'],[
      ['固件与日志','firmware/MDK-ARM','Keil 工程、编译日志、AXF、HEX、映射文件'],
      ['测试摘要','tests/results/sil_verification_summary.json','逐项判定、输入序列、堆栈数据与固件摘要'],
      ['完整帧序列','tests/results/telemetry_trace.json','复查触发和恢复时刻'],
      ['故障对照','tests/results/echo_before.json 与 echo_after.json','两版的固件摘要、刺激起止点及回传帧'],
      ['网页联调','tests/results/web_session.csv','本次网页接收时间、原始状态与场景标记'],
      ['主机边界测试','firmware/tests','应用和驱动回归记录'],
      ['引脚配置','hardware/EyeCare_ZC','CubeMX 工程、管脚表见上级目录'],
      ['安装位置','hardware/layout/StudyBoard.html','离线旋转、缩放与顶视图'],
      ['独立引脚试验','simulation/model/output','中断、回波、遥测与寄存器记录']], [3.1,6.55,6.05])
    doc.core_properties.title='基于 STM32 与 OpenHarmony LiteOS-M 的智能护眼学习桌面伴侣'
    doc.core_properties.author='课程设计小组'
    finalize(doc)
    doc.save(REPORT_DOCX)

def build_planning_sheet():
    doc=Document()
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin,sec.right_margin=Cm(2),Cm(2)
    sec.top_margin,sec.bottom_margin=Cm(1.7),Cm(1.65)
    def head(s,big=False):
        p=doc.add_paragraph()
        p.paragraph_format.space_after=Pt(7)
        if big:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p.add_run(s),15 if big else 11.5,'宋体',bold=True)
    head('西南交通大学《智能嵌入式系统实践 S》综合性实验设计规划表',True)
    head('智能护眼学习桌面伴侣　/　STM32F103ZCT6 与 OpenHarmony LiteOS-M')
    add_styled_table(doc,['项目','方案与验收目标'],[
        ['使用情景','固定书桌上的阅读、短时俯身和中途离座。照度变化时平滑调光，连续过近时提醒，传感器失效时保留已有计时并提示检查。'],
        ['主控与任务','按 256 KiB Flash 和 48 KiB SRAM 设计，内核堆 24 KiB。六个任务负责调光、温度、距离、计时、界面和通信。'],
        ['现有板卡优先','先用按键、进度灯、数码管、RGB、蜂鸣器和电机接口。光敏、旋钮、测距、温度、OLED、EEPROM 与蓝牙按实际库存核对，优先借用。'],
        ['功能验收','近距连续 5 秒提醒。无回波不计离座。有效离座 3 分钟限亮、10 分钟重置。温度在回差带内保持原状态，连续三次错误关闭演示电机。'],
        ['评分准备','按 11 类片上外设整理对应驱动。完整配置计划使用 A 类 4 项、B 类 4 项、C 类 3 项。实物使用情况和内核认定以课程验收为准。']], [3.2,13.7])
    head('一、模块分工与交叉核对（按实际组员填写）')
    add_styled_table(doc,['成员 / 学号','负责模块','实现工作','交叉核对'],[
        ['A　________','系统与内核','启动、向量、堆栈与 Keil 构建','核对映像和测试摘要一致'],
        ['B　________','光照与温度','调光、旋钮、温控与故障关断','核对标定条件和回差序列'],
        ['C　________','距离与交互','中值滤波、在座计时、番茄钟、显示','核对遮挡和静音后状态'],
        ['D　________','通信与验证','串口协议、网页场景、测试和记录','核对两种 CSV 与视频画面']], [3.35,3.15,5.85,4.55])
    head('二、阶段与提交依据')
    add_styled_table(doc,['阶段','操作与检查','交付证据'],[
        ['1　设计','核对引脚与器件分布，区分实板接线和三维安装方案。','本表、接口表、器件清单'],
        ['2　实现','用 CubeMX 复核 144 脚，Keil 构建并检查任务、告警及恢复。','Keil 工程、构建日志和映像'],
        ['3　仿真','完成 14 项应用与 10 项引脚检查，另做两版对照和四个网页场景。','原始遥测、CSV、结果图与录屏'],
        ['4　上板','按板卡丝印和原理图复核，逐项接入并标定，将结果补入报告。','接线照片、仪器记录和原始波形，待实测']], [2.8,8.7,5.4])
    p=doc.add_paragraph('组别 __________　指导教师 __________　计划验收日期 __________　组员确认 __________')
    p.paragraph_format.space_before=Pt(5)
    for r in p.runs:set_run_font(r,10)
    finalize(doc)
    doc.save(PLAN_DOCX)

if __name__=='__main__':
    build_planning_sheet()
    build_full_report()

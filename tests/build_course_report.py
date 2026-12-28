"""Build the comprehensive SWJTU embedded systems course design report (.docx) and planning sheet (.docx)."""
import csv
from copy import deepcopy
import json
import pathlib
import re
from docx import Document
from docx.text.paragraph import Paragraph
from docx.text.run import Run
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

def grid_table(tbl):
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        line = OxmlElement('w:' + edge)
        line.set(qn('w:val'), 'single')
        line.set(qn('w:sz'), '4')
        line.set(qn('w:color'), '000000')
        borders.append(line)
    tbl._tbl.tblPr.insert_element_before(borders, 'w:tblLayout', 'w:tblLook')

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

def column_alignments(headers, rows):
    left, center = WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER
    if headers[0] == '资源':
        return [left] * len(headers)
    if headers[0] in {'对象', '位号', '内核时钟', '环境光标度 / lx', '序号', '运行条件'}:
        return [center] * len(headers)
    return [center if max((len(str(value)) for value in column), default=0) <= 12 else left
            for column in zip(headers, *rows)]


def align_form(table, alignments):
    for row in table.rows:
        for cell, alignment in zip(row._tr.tc_lst, alignments):
            for element in cell.p_lst:
                p = Paragraph(element, table)
                p.alignment = alignment
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.left_indent = Pt(0)
                p.paragraph_format.right_indent = Pt(0)


def add_styled_table(doc, headers, rows, col_widths_cm, size_pt=9.5):
    alignments = column_alignments(headers, rows)
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.autofit = False
    for col,width in zip(tbl.columns,col_widths_cm): col.width=Cm(width)
    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for ci, h in enumerate(headers):
        c = tbl.cell(0, ci)
        c.width = Cm(col_widths_cm[ci])
        set_cell_text(c, h, size_pt=size_pt, east='宋体', bold=True,
                      align=alignments[ci])
    for ri, row in enumerate(rows):
        row_trPr = tbl.rows[ri + 1]._tr.get_or_add_trPr()
        row_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for ci, val in enumerate(row):
            c = tbl.cell(ri + 1, ci)
            c.width = Cm(col_widths_cm[ci])
            s_val = str(val)
            set_cell_text(c, s_val, size_pt=size_pt, east='宋体', bold=False, align=alignments[ci])
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(1)
    p_sp.paragraph_format.line_spacing = Pt(5)


def superscript_citations(doc):
    """Format numeric references in prose and tables before adding the bibliography."""
    citation = re.compile(r'(\[\d+\])')
    for element in doc.element.body.iter(qn('w:p')):
        paragraph = Paragraph(element, doc)
        for run in paragraph.runs:
            if not citation.search(run.text):
                continue
            for part in citation.split(run.text):
                if not part:
                    continue
                piece = Run(deepcopy(run._r), paragraph)
                piece.text = part
                if citation.fullmatch(part):
                    piece.font.name = 'Times New Roman'
                    piece.font.superscript = True
                run._r.addprevious(piece._r)
            element.remove(run._r)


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

    # Only the anonymised form layout is distributed with the public report.
    front = parse_xml((ROOT / 'tests/report/front_forms.xml').read_bytes())
    form_start = len(doc.paragraphs)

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
    para('晚自习时，窗外光线逐渐变暗，学生俯身查阅资料，随后离开座位接水。桌面设备需在光线变暗时平滑补光，短时俯身不立即报警，离座后降低亮度。若探头被书挡住，程序还须区分“没有回波”和“人已离开”。')
    para('系统以 STM32F103ZCT6 为主控，运行 OpenHarmony LiteOS-M，经 CMSIS-RTOS2 创建调光、温控、测距、专注计时、显示和通信六个任务。光敏电阻用于估算补光需求。DS18B20 温度传感器测量环境温度，控制风扇启停。NTC 热敏电阻感知灯板温升，用于限制补光占空比。')
    para('探头未收到回波时，程序暂停累计在座时间并保留记录，连续近距与离座计时归零。静音后停止蜂鸣与近距红光，保留告警标志和进度灯提示。连续有效离座满十分钟才清除久坐记录。')
    para(f'Keil 编译的 ARM 固件在 Renode 中通过 {total} 项应用回归，记录 {sil["telemetry_frames"]:,} 帧遥测。无回波对照中，原版调光占空比由 53% 降至 {pre["bright"]}%，新版保持 {post["bright"]}%。另完成 10 项数字引脚检查与 10 步灯板热保护试验。环境光固定为 80 lx 时，向热敏通道注入满量程故障值 4095，占空比指令由 40% 降至 10%。仿真还验证了 CRC 失配时拒绝保存 CSV、任务心跳缺失时 IWDG 复位及 CAN 虚拟节点接收告警的过程。照度、温升与输出电压待实板标定。')
    h2('1.1 主要成果与复核入口')
    tab('表 1-1　从实验现象追溯到代码和数据',['核对内容','实现位置','直接证据'],[
      ['无回波与离座的区分','app_posture.c','echo_before.json、echo_after.json'],
      ['风扇的启停门限','app_temp.c、bsp_ds18b20.c','温度序列与告警时延，见图 5-5 和表 5-4'],
      ['仿真固件的版本核对','MDK-ARM / Objects','AXF 摘要与测试记录中的散列值'],
      ['热敏限亮与恢复','app_light.c、bsp_guard.c','guard.json、图 5-8 和表 5-7'],
      ['时钟源选择与跨日','bsp_rtc.c','rtc.json、表 5-9'],
      ['采样、显示与参数读回','bsp_adc_dma.c、bsp_i2c_oled.c','bus.json、表 5-10'],
      ['CRC、IWDG、CAN 仿真', 'app_comm.c、bsp_guard.c、bsp_can_test.c', '表 5-11']], [5.3,5.0,5.4])

    section('二、设计方案与场景选择')
    h2('2.1 桌面设备的感知范围')
    para('实验板置于书桌边缘，测距探头朝向使用者上身，仅测量波束内反射面距离。翻书的手、抬高的书本或身体偏离波束均会改变回波。即使测得 29 cm 稳定读数，也无法换算眼睛与书页间距。系统仅提示“距探头过近”，由使用者自行决定是否调整坐姿。')
    para('参考国家卫生健康委学生近视防控手册中近距离学习后安排休息的做法[1]，本设计将 40 分钟在座提醒和连续离座 10 分钟清零设为演示规则。主方案未接入红外或摄像头等识别设备，程序无法判断在座者是否在阅读，也不能确认离座后是否远眺。')
    h2('2.2 对照其他实现，限定课程范围')
    para('Fu 等人的桌灯系统采用视觉跟踪、灯臂调节与距离补偿[2]。灯高变化会影响补光增益。课程板没有现成的跟踪机构，本设计将固定灯高与朝向作为标定前提，重点处理输入失效、计时连续性和故障恢复。')
    tab('表 2-1　备选方案的功能、代价与取舍',['路线','能直接复用的内容','为本课题所作的取舍'],[
      ['环境记录器[3]','FreeRTOS 任务、本地告警、历史导出','可作记录功能参考。完整复刻还需外部 Flash 和显示器。'],
      ['跟踪式桌灯[2]','灯高补偿、独立感知与执行分工','不增加摄像头和机械臂。改用固定几何和一组标定记录。'],
      ['本项目','现有板载声光输出、按键与电机驱动','把光、温度、距离按需接入，无线通道可用有线串口先验证协议。']], [3.5,5.2,7.0])
    h2('2.3 一段可重复的晚自习过程')
    para('先将环境光设为 450 lx、距离设为 55 cm、室温设为 25.4 ℃。把环境光降至 80 lx，观察补光占空比升至 70%，再改变热敏分压读数，观察限亮和恢复过程。随后模拟短时俯身、持续靠近和无回波，核对提醒与计时状态。最后将距离调至 155 cm，开启 60 倍演示，分别记录进入待机和久坐计时清零的时刻。')

    section('三、硬件与软件总体设计')
    h2('3.1 板级接口与模拟输入的边界')
    para('固件分为应用、内核接口和板级驱动三部分。实物模式从 ADC 缓冲、温度总线和输入捕获读取数据。仿真模式在驱动层注入光照、热敏分压、回波宽度及温度暂存器内容，上层沿用相同的判断与输出代码。Renode 运行同一份 ARM 映像，网页负责发送激励并显示返回值。')
    picture('03_01_path.png','图 3-1　引脚激励、串口注入与实板输入的验证范围',15.5)
    h2('3.2 主板复用与分阶段接入')
    tab('表 3-1　按最低可用功能安排接线',['阶段','接入与操作','可验收结果'],[
      ['基础板','先接 USB 调试与串口，按键切页，试运行番茄钟。','核对按键、数码管、LED 和蜂鸣器。'],
      ['距离与调光','核对光敏分压、旋钮、超声波接口和 RGB 极性。','测量距离偏差，记录照度随占空比的变化。'],
      ['温控与限亮', '先核实 PC1 分压、PA4 测试点，再接温度探头、风扇和 OLED。', '固定环境光，分别改变环境温度与热敏分压读数，观察风扇状态和占空比限幅。']], [3.0,6.8,5.9])
    para('板载 RGB 仅用于展示调光规律与告警。若用作实际阅读光源，需外接独立灯具及驱动并复测工作面照度分布。')

    section('3.3　引脚分配与资源核对')
    para('对照芯片资料[4]和 board_pins.h 核对引脚。PB8 接蜂鸣器，PB6、PB7 留给 I²C1。PA8 锁存段码，PB13～PB15 输出互补 PWM。PA4 作为调光监测点，见图 4-2。')
    tab('表 3-2　接线位置、固件用途及实物检查点',['对象','端口与引脚','固件用途','上板先查'],[
      ['发光二极管','PF0～PF7','专注进度与报警','灯序与有效电平'],
      ['独立按键 KB1～4','PE0、PE1、PD6、PD7','下降沿 EXTI，低电平按下','单次按压只触发一次'],
      ['全彩LED','PB13～PB15','TIM1 三路互补 PWM','共阳极性与限流'],
      ['蜂鸣器','PB8','TIM4_CH3 变频提示','静音时无持续音'],
      ['风扇','PD12、PD13','经 L9110S 开关电机','电源、共地与停机状态'],
      ['数码管','PA5、PA7、PA8，PF8～15','SPI1 移位、锁存，TIM2 扫描','段码、位序和重影'],
      ['模拟输入','PA2、PA3、PC1','ADC1 三路扫描，DMA1 通道 1','光敏、旋钮、热敏分压'],
      ['传感器（温度）','PG11','单总线读取 DS18B20，控制风扇','上拉、供电与引脚方向'],
      ['超声波测距','PC0、PC6','触发脉冲与 TIM8_CH1 回捕','回波电平、盲区和安装角度'],
      ['显示与参数','PB6、PB7','I²C1 总线共用，地址 0x3C、0x50','先确认地址与上拉电压'],
      ['日志串口','PA9、PA10','USART1，DMA1 通道 4 发送','实际传输与轮询回退'],
      ['控制串口','PB10、PB11','USART3 指令接收','模块速率和收发交叉'],
      ['仿真桥','PC10、PC11','UART4 传输状态与显存','实物启动默认低速遥测'],
      ['时间基准','TIM6、RTC','基本定时中断与日志时间戳','时钟源与走时误差'],
      ['模拟监测','PA4','DAC1 将限亮后的指令转为模拟电压','高阻表测量，见图 4-2']], [2.75,4.0,5.0,3.95])
    h2('3.3.1　芯片片上外设与嵌入式实验板资源')
    para('主控 STM32F103ZCT6 运行 OpenHarmony LiteOS-M[5]。GPIO 控制进度灯，外部中断响应按键。定时器（基本）提供时基，定时器（PWM）驱动调光，定时器（捕捉）测回波脉宽。DMA 搬运 ADC 采样数据和 USART1 发送数据，UART 传命令与遥测，DAC 输出监测信号。IIC 连接 OLED 和 EEPROM，SPI 发送数码管段码，CAN 负责自检与告警。RTC 提供日志时间戳，CRC 校验导出数据，任务心跳缺失时由 IWDG 触发复位。')
    para('PA2 接光敏电阻，用于调光。PG11 接 DS18B20 温度传感器，依据室温控制风扇。PC1 接 NTC 热敏电阻，依据灯板温升限制亮度。表 5-8 列出逐项操作，时钟和总线验证见 5.10 节。')

    section('3.4　核对 STM32F103ZCT6 的 144 个管脚')
    para('在 STM32CubeMX 6.3.0 中加载 EyeCare_ZC.ioc，导出物理管脚清单。按脚号、端口名和信号三项与器件库逐行对照，144 个位置全部匹配。图中左上角的圆点对应 1 脚，沿左边向下编号。每侧 36 脚，四角依次为 1、37、73、109 脚。')
    picture('03_02_pinout.png','图 3-2　LQFP144 封装顶视图。引脚位置取自 STM32CubeMX，颜色按项目用途分组',15.6)
    para('本版共分配 44 个应用引脚、2 个 SWD 引脚和 4 个晶振引脚。PC1 对应 27 脚，PA4 对应 40 脚。PB2 兼作 BOOT1，需连同 BOOT0 核对启动电平。106 脚为 NC。')
    para('CubeMX 引脚和时钟检查通过，导入时出现 16 条 DMA 可选参数提示。对照配置文件和驱动确认，ADC1 经 DMA1 通道 1 循环采样，USART1 经通道 4 发送。实际采样顺序及传输时序留待实板核对。')
    section('3.4.1　器件分区与安装方向')
    para('课程资料未提供可量取位置的实验板机械图。为核对探头朝向、屏幕视线与开关操作空间，按 192 mm × 120 mm 假定板框绘制布置方案。图中不含铜箔走线，模块尺寸和插座间隙待实物复测。')
    picture('layout_view.png','图 3-3　桌面伴侣装配方案。前侧双探头朝向使用者，显示内容仅作占位',14.3)
    picture('03_04_placement.png','图 3-4　器件分布顶视图。左侧布置输入与显示，主控居中，右侧布置风扇及其驱动',13.3)
    section('3.4.2　装配坐标与传感器接口')
    para('以图 3-4 左上板角为原点，向右为 X 正向，向前缘为 Y 正向，以下均为建议中心坐标。模块采用矩形包络，预留安装柱位置。原实验板上已有的器件保持原位，新增探头可以固定在独立支架上。')
    positions=json.loads((ROOT/'hardware/layout/placements.json').read_text(encoding='utf8'))
    use={'U1','OLED1','DS1','U4','R1','RV1','M1','US1'}
    tab('表 3-3　主要器件的中心与占位外廓，单位为 mm',['位号','器件','X','Y','宽 × 深','接入点或封装'],[
      [r['id'],r['n'],r['x'],r['z'],f"{r['w']} × {r['h']}",r['pins']] for r in positions if r['id'] in use],[1.75,3.6,1.35,1.35,2.2,5.45])
    para('温度探头靠近左侧边缘以避开风扇直吹，光敏电阻避开 RGB 直射。热敏电阻分压由 PC1 取样，安装时贴近灯板，图中未另设焊盘。主控塑封本体宽 20 mm，含外伸引脚的标称外廓宽 22 mm[4]。')
    picture('03_05_circuits.png','图 3-5　两路传感器与主控的建议接法。电阻标称值用于设计核算',15.4)
    para('超声波模块采用 5 V 供电[6]。若 Echo 输出为 5.0 V，RE1 与 RE2 构成分压，PC6 端标称电压为 5.0 × 3.3 / (2.2 + 3.3) = 3.0 V。此数值忽略负载和电阻误差。接入前检查模块输入门限、回波电压和脉冲边沿，必要时使用电平转换器。')
    para('DS18B20 采用独立 3.3 V 供电，数据线通过 4.7 kΩ 上拉[7]。OLED 和 EEPROM 共用的 I²C 上拉也应核实电源电压，避免模块自带上拉并联后阻值过低。')

    section('3.5　任务调度与存储预算')
    para('启动代码先配置时钟和外设，之后依次初始化内核、创建共享状态锁、登记六个线程并启动调度。保留 STM32 的中断向量表，PendSV 负责上下文切换，SysTick 进入调度后驱动内核节拍。TIM6 单独产生毫秒计数并支持短延时。')
    task_data=[('调光','高于普通',1536,'80 ms','按光敏、旋钮和热敏输入更新 PWM 与 DAC'),('温控','普通',1536,'400 / 800 ms','向探头下发转换命令，随后读取'),('距离','高于普通',1536,'200 ms','回波有效性、滤波、近距与在座计时'),('专注','普通',1536,'50 ms','按键、倒计时、周期记录'),('显示','低于普通',2048,'100 ms','组织显存、进度灯与声光输出'),('通信','普通',2560,'50 ms','处理指令、历史及遥测输出')]
    tab('表 3-4　线程配置与本轮仿真末次读取的栈峰值',['线程','优先级','栈 / B','峰值','循环安排','主要工作'],[[a,b,c,f'{stk_list[i]}%',e,f] for i,(a,b,c,e,f) in enumerate(task_data)], [1.65,2.2,1.6,1.5,2.8,5.95])
    para('调光与距离线程优先级稍高，便于按期更新亮度和采样窗口。显示线程优先级较低。表中时间为代码设定的周期或等待量，实际执行间隔还含总线等待与调度开销。')
    h2('3.6 存储占用与堆栈余量')
    para(f'目标 SRAM 为 49,152 B，链接占用 {total_sram_b:,} B，静态空间余 {49152-total_sram_b:,} B。链接占用已含内核预留的 24,576 B 堆，六个线程合计 {sum(t[2] for t in task_data):,} B 的运行栈均从堆内分配。')
    para(f'本轮内核报告空闲堆 {kern["heap_free"]:,} B、峰值用量 {kern["heap_peak"]:,} B，{task_data[stk_list.index(max(stk_list))][0]}线程占用比例最高，峰值约 {max(stk_list)}%。增加协议长度、图片缓冲或嵌套调用后，需重新读取。')
    h2('3.7 关键接口的并发关系')
    para('调光、温控、距离、计时任务各自维护局部变量，发布结果时通过互斥锁更新共享状态。通信任务先复制一份状态，再在锁外格式化遥测。OLED 和 EEPROM 共用 I²C1，显示线程在整帧刷新期间持有总线互斥锁，参数写入则在同一把锁下完成跨页传输。启动读取发生在调度器启动前。实物联调时需反复切页并保存参数，核对写入结果。')

    section('3.8　启动时钟与总线异常处理')
    para('外部晶振启动失败时，原工程仍按 72 MHz 配置定时器与波特率。若实际内核频率为 64 MHz，而计数器仍按 72 分频，目标 1 μs 计数步长会变为 1.125 μs，测距结果随之偏小。修改后的启动代码先核对时钟切换状态，再统一计算各外设的分频值[8]。')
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
    para('ADC1 依次采样 PA2 光敏、PA3 旋钮和 PC1 热敏分压，对应通道 2、3 和 11，由 DMA1 循环写入三个采样值。光敏码按反向线性关系映射到 0～1,200 lx，旋钮设定手动调光占空比。灯板热敏分压保留原码，控制方法见 4.6 节。实物照度需在固定灯高下标定。')
    formula_line('E = round[(4095 − ADC) × 1200 / 4095]')
    para('设目标值为 L，环境光标度为 E，灯具每增加一个亮度百分点的补光增益暂取 k = 6 lx。自动模式按下式计算需求，固件对正值使用整数除法。若环境光已经达到目标，先令需求为零，避免无符号减法下溢。')
    formula_line('D = min{100, floor[max(0, L − E) / 6]}')
    para('以 L = 500、E = 180 为例，差值为 320，整数除法得到 53%。若上次输出为 50%，两者只差 3 个百分点，位于死区内，程序保持 50%。若上次输出为 20%，偏差超出死区，下一次只升到 28%。因此，同一个输入在不同历史条件下可能出现 50% 或 53%，这是后文两组仿真数据略有差异的原因。')
    tab('表 4-1　控制优先顺序与可见结果',['顺序','决策','输出含义'],[
      ['1　确定来源','自动模式按模型计算，手动模式使用旋钮或远程设值。','旋钮变化超过 2 个百分点后取消远程覆盖。'],
      ['2　应用待机','确认连续离座后取原需求与 10% 中的较小值。','若本来只需 5%，待机不会反而调亮。'],
      ['3　限速与配色','常规调光每 80 ms 最多变化 8 个百分点，超出热敏上限时立即限幅。','名义配比为 100/95/100、100/78/42、100/55/18。'],
      ['4　提示叠加','近距且未静音时，部分周期改用红色提示。','叠加提示后，三路输出占空比仍分别受热敏上限约束。']], [3.0,6.6,6.1])
    para('TIM1 在 72 MHz 时钟、预分频值 71、重装值 99 下输出 10 kHz 标称 PWM 载波。色温、总光通量与频闪需接入具体光源和驱动电路另测。')

    section('4.2　距离有效性与连续计时')
    para('超声波驱动经 PC0 发出触发脉冲，由 PC6 捕获有效回波的上升沿与下降沿。应用等待约 20 ms 后按 (脉宽微秒数 + 29) / 58 取整，并将可显示距离限制在 5～200 cm。回波缺失、捕获异常或超时均直接记为无效，不填入替代距离。')
    tab('表 4-2　距离输入与状态转移',['输入条件','计时与提示','灯光和记录'],[
      ['有效且低于 30 cm','近距持续满 5 s 置位提醒，同时累计在座时间。','未静音时声光提示，历史标志置位 1。'],
      ['有效且为 30～120 cm','取消近距提醒，继续累计在座时间。','退出待机，按原来的亮度策略过渡。'],
      ['有效且高于 120 cm','暂停在座计时。离座满 180 s 待机，满 600 s 才重置久坐。','亮度上限降至 10%，保留原模式。'],
      ['没有有效回波','暂停在座累计，清除连续近距及离座计时，保留已发生的久坐提醒。','解除待机，显示 ERR，历史距离留空并置位 8。'],
      ['无效后首次恢复','用首个有效样本重建五点窗口，重新判断距离。','不沿用遮挡前的近距或离座时长。']], [3.45,6.4,5.85])
    h2('4.2.1 中值滤波与持续时间判定')
    para('稳定的 55 cm 序列中插入单个 12 cm 样本时，排序后第三个数仍为 55。连续出现三个 21 cm 样本，中值才切至 21。按约 200 ms 的采样间隔，切换需约两个采样周期。进入近距状态后还须持续满 5 秒，避免短时俯身取物触发告警。')
    h2('4.2.2 静音与有效休息')
    para('只有相邻两个样本均有效且在座时，才累计在座时间。无效回波会中断离座计时。告警期间由 KB4 控制静音，暂停近距红光与蜂鸣，同时保留告警状态和计时记录。60 倍演示仅加快长时计数，近距 5 秒仍按实际内核节拍计时。')

    section('4.3　温度回差和故障恢复')
    para('板载小风扇采用温度回差控制。若仅设 28.5 ℃ 单一开关点，读数在 28.4 ℃ 与 28.6 ℃ 间波动会导致反复启停。开启点设为 28.5 ℃、关闭点 26.5 ℃，回差区内保持上次状态。两项阈值为课堂实验参数，接入真实负载后需重新确定。')
    tab('表 4-3　风扇回差与故障控制',['前一状态','本次样本','决策与理由'],[
      ['关','27.5 ℃','保持关闭，尚未达到启动点。'],
      ['关','28.5 ℃','开启，比较包含等号。'],
      ['开','27.5 ℃','保持运行，仍高于关闭点。'],
      ['开','26.5 ℃','关闭，比较包含等号。'],
      ['开','连续三次无应答或校验失败','关闭演示电机并设置故障标记。显示端不把旧值当作新温度。'],
      ['故障','恢复到有效读数','清除错误计数，按停机后的新状态与门限重新计算。']], [3.1,4.4,8.2])
    h2('4.3.1 实物测温流程与仿真输入')
    para('DS18B20 支持 9～12 位分辨率[7]。实物路径使用单个器件，先发起转换并让出约 800 ms，再读回 9 字节暂存器，处理后等待约 400 ms。仿真路径直接构造暂存器内容并经过相同的数据校验和温度换算，跳过真实的热响应与转换等待。三次故障的仿真时间不能直接当作上板的最坏响应时间。')
    para('校验先排除全零与全 1 帧，再比较前八字节的 CRC-8 与第九字节。定点值按正负分别加减 8 后除以 16，换算为十分之一摄氏度。对原始值 426 而言，426 × 10 / 16 = 266.25，换算后为 26.6 ℃，处于保持区。显示步长与器件准确度是不同的量。')
    h2('4.3.2 故障停机条件')
    para('温度连续三次读取失败后，程序关停风扇，数码管显示 Err-t，OLED 提示故障。恢复有效温度后，从停机状态重新比较启停门限。该策略用于桌面演示电机，其他负载应根据冷却需要确定保护方式。在 29.5 ℃、风扇运转时注入校验错误，风扇停转。恢复正常数据后，风扇重新启动，降至 25.4 ℃ 后停转。')

    section('4.4　专注计时、显示与历史记录')
    para('番茄钟默认专注 25 分钟、休息 5 分钟，由 KB2 启动、暂停和续计。专注结束时完成次数加一并转为休息配色，休息结束即回到空闲。KB4 在告警期间优先控制静音。无告警时，暂停状态下按 KB4 重置，其他状态下按 KB4 切换三档配色。')
    picture('04_01_oled.png','图 4-1　固件显存解码结果，依次为首页、近距告警、专注与内核状态',13.7)
    para('图中栈峰值取自截图时刻，表 3-4 则为测试末次读取值。倒计时改用 1 kHz 内核节拍差，代替按 50 ms 固定累计。启动时清零累计量，暂停时保留不足一秒的余量，续计不含暂停时间。加速越过专注阶段的多余时间则转入休息。RTC 驱动为时钟和日志提供时刻，不影响倒计时。')
    h2('4.4.1 参数和历史分开保存')
    para('EEPROM 参数区共 10 字节。前 9 字节存标识、模式、配色、照度目标和两段时长，末字节使总和模 256 为零。跨越 8 字节页边界时拆分写入[9]。上电读取时还检查范围。历史记录只占用 RAM 中的 64 个环形槽，约每 10 秒或发生关键变化时写入，写满后覆盖最早记录。需要保存的实验应及时导出。')

    section('4.5　串口协议与仿真网页')
    para('USART1 服务于状态查询与历史导出，USART3 解析控制命令，UART4 接收仿真刺激并返回遥测与显存。网页沿用图 3-3、图 3-4 的布局。按下 KB1 切到手动模式，再拖动 RV1，观察回传的旋钮百分比与亮度变化。OLED 显示固件显存，风扇按启停信号转动，动画转速仅作示意。')
    tab('表 4-4　课堂演示的最小指令集',['通道','指令示例','观察点'],[
      ['UART4','SIM LUX 180','注入环境光，观察 lux 与 bright 的变化。'],
      ['UART4','SIM DIST 0 / 55 / 155','分别注入无回波、在座和有效远距。每次只传一个数。'],
      ['UART4','SIM TEMP 295','温度单位为 0.1 ℃，对应 29.5 ℃。'],
      ['UART4','SIM TFAULT 2','注入校验失败。1 代表无应答，0 恢复。'],
      ['USART3','MODE AUTO / BRIGHT 60','自动调光或远程指定 60% 亮度。'],
      ['USART3','POMO SET 2 1','将专注和休息分别设为 2、1 分钟。'],
      ['USART3','SPEED 60 / SPEED 1','加速演示长时逻辑或恢复正常倍率。'],
      ['UART4', 'SIM WDG ONCE', '写入 g_testMode 测试标记后生效，持续抑制 0 号调光心跳'],
      ['UART4', 'SIM CAN 1、SIM CAN 0', '打开或退出 CAN1 主动通知，字段变化后发 0x321 标准数据帧'],
      ['USART1','STATUS / GUARD / EXPORT CSV','查询状态、执行自检或导出环形历史。']], [2.4,5.45,7.85])
    h2('4.5.1 固件历史与网页遥测')
    para('固件历史用于核查几分钟内的故障记录，网页遥测收集打开页面后的实时帧并记录接收时间、数据段和场景标签，用于分析故障前后几秒的亮度与状态。各段 tick 从当次固件启动起算，重启前后不可直接相减。USART1 接收 EXPORT CSV 后导出九列历史数据，表头首字节至末行 CRLF 经片上 CRC 按大端每 4 字节一组计算，末组不足低位补零。设备在 CSV_END 后附 [CRC] 行，rows 为数据行数，bytes 为不含补零与标志行的有效字节数，区别于网页自身生成的遥测 CSV。')
    h2('4.5.2 串口带宽与显存传输')
    para('115200 bit/s、8N1 下每字节至少占 10 位，理想吞吐量约 11,520 B/s，按 20 Hz 输出时单周期仅 576 B。128 × 64 单色显存原始大小达 1,024 B，编码为十六进制文本后更长。实板启动仅低频报告状态，收到 SIM 命令后才启用仿真推送。网关拒收长度不符的显存帧并等待下一帧刷新。')

    section('4.6\u3000灯板热敏限亮与运行保护设计')
    para('风扇开启后桌面空气可能降温，持续工作的灯板却仍在发热。PG11 上的 DS18B20 负责检测环境温度、控制风扇，PC1 采集灯板热敏分压，单独限制补光占空比。安装前需对照《实验七》核查分压接法和跳线，并确认热敏元件的位置能反映灯板温升。')
    picture('04_02_ntc.png','图 4-2\u3000热敏分压与亮度监测点。PA4 接高阻测量端，电压表与主板共地',15.45)
    para('图 4-2 中，NTC 接在分压电路的下臂。设其阻值为 R，单位为 kΩ。当分压电源与参考电压相同时，ADC 原码约为 4095 × R / (10 ＋ R)。两臂电阻均为 10 kΩ 时，读数约为 2048。随着温度升高，阻值和读数一同下降。若上下臂互换，判定方向也要随之调整。')
    para('原码为 33～1200 时，占空比上限为 40%，升至 1500～4062 时解除限制。回差区间 1201～1499 保持此前的限亮状态。原码落入 0～32 或 4063～4095 时，程序优先按故障处理，立即将上限降至 10%。故障后若直接回到回差区，上限为 40%。恢复时每轮最多增加 8 个百分点。实板门限需按温升曲线标定。')
    tab('表 4-5\u3000DAC 监测、记录校验与异常处理机制',['外设', '触发条件', '程序动作与观察点'],[
      ['DAC 通道 1','每轮调光','将受限后的基础占空比换算为 12 位码并送至 PA4，用高阻表核对输出变化。'],
      ['CRC 计算单元', '启动或导出 CSV 时', '用于启动记录校验，并对固件导出 CSV 九列表头与数据行计算 32 位校验值。'],
      ['BKP 备份寄存器','供电正常时启动','DR1 存启动计数，DR2、DR3 存校验值，保持备份域供电并在复位后检查读回值。'],
      ['PWR 电压检测','写入每页之前','PVD 选择 2.9 V 档，低压标志有效时停止后续写入，已写页面不回滚。'],
      ['独立看门狗', '6 任务心跳周期核验', '六个任务均更新心跳时才喂狗，任一心跳持续停止致连续停喂超时后触发系统复位。'],
      ['CAN1 控制器', '自检命令或告警变化', 'USART1 下 GUARD 负责片内回环自检，CAN1 主动发送用于字段变化时外发状态帧。']], [4.0,3.65,8.05])
    para('表中 GUARD 命令用于 CAN1 片内回环自检，主动告警则由独立虚拟节点接收。3 项仿真试验见 5.11 节。')

    section('五、测试方法与结果分析')
    h2('5.1　构建、仿真和采样条件')
    para('以 Keil µVision 中的 EyeCare_LiteOSM 工程为构建入口，使用 ARM Compiler 6.16 编译和链接。编译日志报告 0 个错误、0 个警告。公开版将调试信息和编译注释中的本机目录等长替换。公开映像与测试原件的入口和加载段一致，两份文件的 SHA-256 对照见 tests/results/image_provenance.json。')
    tab('表 5-1　Keil 构建结果与芯片预算',['项目','计算过程','本次结果','意义'],[
     ['代码与只读数据',f'{code_b:,} + {ro_b:,}',f'{total_ro_b:,} B','只读内容合计'],
     ['Flash 估算','上项加初始化数据 '+str(rw_b)+' B',f'{total_flash_b:,} B',f'约占 256 KiB 的 {100*total_flash_b/262144:.1f}%'],
     ['SRAM',f'{rw_b:,} + {zi_b:,}',f'{total_sram_b:,} B',f'约占 48 KiB 的 {100*total_sram_b/49152:.1f}%'],
     ['任务使用的堆','0x6000', '24 KiB','包含在静态内存中']], [3.75,4.65,3.05,4.25])
    para('仿真与链接均将 SRAM 设为 0xC000（48 KiB），两版固件的对照试验采用相同配置。仿真器提供 Cortex-M3 虚拟时间与外设模型[10]，ADC 等部分寄存器采用标记值或数据注入。总线波形和电气参数需在实板上测量。')
    picture('05_01_kernel.png','图 5-1　一次完整仿真会话的输入输出与任务栈水位',15.6)
    para(f'取基线阶段最后 30 帧计算，遥测平均间隔为 {m["telemetry"]["mean_period_ms"]} ms，对应频率约为 {m["telemetry"]["rate_hz"]:.2f} Hz。时钟源字段为 {kern["rtc_source"]}，表示程序使用毫秒计数作为后备时基。配置载入标志也为 {kern["eeprom_cfg_loaded"]}，主回归未验证 EEPROM 上电读回。')
    line('测试原件 SHA-256　'+sil['axf_sha256'])

    section('5.2　相同遮挡条件下的两版固件对照')
    windows = sorted({f"{(v['restore_tick'] - v['fault_tick']) / 1000:.2f}" for v in (old, new)})
    window = '～'.join(windows)
    para(f'复现条件为自动调光、环境光标度 180 lx、有效距离 55 cm、温度 25.4 ℃，长时计数开启 60 倍演示。等待输出稳定后，在 UART4 发送 SIM DIST 0，使驱动收到无效回波。保持约 {window} 秒，再恢复 55 cm。两次试验都从同一份 48 KiB 平台描述加载，仅更换固件映像。')
    picture('05_02_compare.png','图 5-2　无回波期间的亮度与待机标志。灰色区间表示故障注入',15.4)
    tab('表 5-2　恢复有效距离之前的最后一帧',['观察项','原版','定稿版','判断'],[
        ['距离字段',f'{pre["dist"]} cm','distok = 0','新版保留最近一次读数但标为失效。'],
        ['待机标志',str(pre['stby']),str(post['stby']),'无有效回波不触发离座待机。'],
        ['亮度指令',f'{snap(old,"fault_tick")["bright"]}% → {pre["bright"]}%',f'{snap(new,"fault_tick")["bright"]}% → {post["bright"]}%','未因遮挡降低亮度。'],
        ['在座累计',f'{pre["seat_s"]} s',f'{post["seat_s"]} s','比较同一次试验内的变化，不横比两版初值。']], [3.0,3.0,3.1,6.6])
    para('原版捕获失败时写入 180 cm，使滑动中值变为远距并启动离座计时。新版在滤波前检查有效性，失效期间既不累计离座，也不计为休息。')
    para('人离开后如果背景过远，探头可能持续没有回波，设备就不会自动降亮度。部署时应实测空椅、后墙和反射板的位置，确保无人场景可以返回稳定的有效远距值。')

    section('5.3　从静音、失效到一次有效休息')
    loss=m['echo_loss']
    para(f'久坐测试中，在座累计达 {m["sedentary_trigger_seated_s"]} s 时首次提醒。按下 KB4 后声音关闭，久坐标志仍为 1，在座时长 {loss["muted_seated_s"]} s。随后将长时计数调至 60 倍并注入无回波信号，连续 {loss["invalid_window_ms"]} ms 观察期内在座时长保持在 {loss["held_seated_s"]} s。')
    picture('05_03_rest.png','图 5-3　同一段遥测中的在座时间与灯光变化，横轴为固件时间',15.4)
    para(f'将输入改为 155 cm 的有效回波后，离座计时从零开始。系统先进入待机、调暗灯光，随后才将久坐计时清零。从第一帧有效远距读数到清零共用时 {loss["rest_reset_ms_60x"]} ms。按 60 倍速折算，600 秒对应 10 秒，两者相差 {abs(loss["rest_reset_ms_60x"]-10000)} ms。恢复 55 cm 输入后，补光占空比逐步回升。')
    h2('5.3.1 近距边界与中断')
    para(f'距离保持在门限值 30 cm 超过 5 秒时，近距标志仍为 0。调至 29 cm 持续约 3.5 秒后中断回波约 1.1 秒。恢复 29 cm 后前 3.4 秒内未报警，约 {m["threshold"]["renewed_alarm_ms"]} ms 后才触发新告警，表明回波中断会使近距计时归零并重新累计持续时间。')
    h2('5.3.2 和正常离座对比')
    para(f'在另一组无故障离座试验中，调光指令从起始的 {stby_m["active_pct"]}% 降至待机时的 {stby_m["standby_pct"]}%。从发送远距指令到收到待机标志耗时约 {stby_m["away_to_standby_ms_at_60x"]} ms，回座后回到原指令值附近约需 {stby_m["restore_ms"]} ms。这里的百分比仅代表输出指令，不能直接折算设备节电比例。')

    section('5.4　调光、温控与近距试次')
    picture('05_04_light.png','图 5-4　八档环境光扫描及从 520 lx 降至 100 lx 的阶跃响应',15.5)
    curve=m['dimming_curve']
    header=['环境光标度 / lx']+[str(c['ambient_lux']) for c in curve]
    tab('表 5-3　模型与返回亮度逐点对照',header,[
      ['整数需求 / %']+[str(c['expected_pct']) for c in curve],
      ['亮度指令 / %']+[str(c['duty_pct']) for c in curve],
      ['模型合成值 / lx']+[str(int(c['desk_lux_model'])) for c in curve]], [3.3]+[1.55]*8)
    para(f'当环境输入为 20 lx 时，整数需求为 80%，实际指令为 {curve[-1]["duty_pct"]}%，差值在死区内。模型照度为 {int(curve[-1]["desk_lux_model"])} lx，与目标相差 {abs(500-int(curve[-1]["desk_lux_model"]))} lx。550 lx 这一点已经超过目标，即使完全关闭补光也无法把环境光降到 500 lx，故不计入可补偿区的相对误差。阶跃试验的 10%～90% 上升时间为 {st_m["rise_10_90_ms"]} ms。')
    picture('05_05_temp.png','图 5-5　风扇回差与近距触发延时。右图虚线为五次试验均值',15.5)
    para(f'温度从 29.2 ℃ 降至 26.6 ℃ 时，风扇仍在运转，继续降至 26.4 ℃ 才停止。另做五次近距试验，每次将距离保持在 21 cm。告警延时为 {ne["latency_min_ms"]}～{ne["latency_max_ms"]} ms，平均为 {ne["latency_mean_ms"]:.0f} ms。计时从发送指令前的最后一帧开始，包含输入生效、滤波和遥测回传所需的时间。')

    section('5.5　十四项回归及判定条件')
    para('表 5-4 采用同一次自动测试采集的数据。测试程序在自动化运行前检查虚拟串口是否已占用，防止误连旧实例。每项判定都保留在 tests/verify_all.py，原始数据位于 tests/results。下表将通过条件与实际读数分列。')
    outcomes=[
      ('启动与内核','六栈均在 0～80% 之间，遥测 15～25 Hz',f'基线 {m["telemetry"]["rate_hz"]:.2f} Hz，空闲堆 {kern["heap_free"]} B'),
      ('前馈调光','模型指令偏差不超过 3 个百分点，阶跃可稳定',f'最大差 {max(abs(d["duty_pct"]-d["expected_pct"]) for d in curve)} 个百分点，末值 {st_m["duty_final"]}%'),
      ('按键与配色','旋钮约 80%，暖光满足 R > G > B','RGB 为 '+ ' / '.join(map(str,m['warm_rgb']))),
      ('过近判决','持续 5 次均报警，短时及毛刺均不报',f'持续 {ne["detected"]}/5，短时 {ne["false_alarms"]}/5，毛刺 {ne["spike_alarms"]}/10'),
      ('温控故障','九步开关状态匹配，两种故障均检出，恢复有效',f'校验 {tmp_m["crc_fault_detect_ms"]} ms，无应答 {tmp_m["presence_fault_detect_ms"]} ms'),
      ('离座与回座','离座进入待机，回座恢复原亮度附近',f'{stby_m["active_pct"]}% → {stby_m["standby_pct"]}%，恢复 {stby_m["restore_ms"]} ms'),
      ('久坐提醒','首次提醒的在座累计至少 2,400 s',str(m['sedentary_trigger_seated_s'])+' s'),
      ('专注计时','依次进入休息和空闲，休息配色生效','2 + 1 分钟，60 倍演示'),
      ('日志导出','导出九列 CSV 且主机 CRC 一致，末行改一位与删末行异常均可检出',f"导出 {len(csv_rows)-1} 行共 {m['csv_crc']['bytes']} 字节，校验一致且两种异常样本均检出"),
      ('静音动作','切换静音，久坐标志和累计保留',f'静音后仍有 {loss["muted_seated_s"]} s'),
      ('超时冻结','无回波超过加速待机时长，仍不进入待机',f'观察窗 {loss["invalid_window_ms"]} ms，累计未变'),
      ('休息重置','有效离座满十分钟清零，再确认回座',f'60 倍下 {loss["rest_reset_ms_60x"]} ms'),
      ('无效值处理','置位 8 的历史行距离字段为空',f'{sum(bool(int(r[-1]) & 8) for r in csv_rows[1:])} 行符合条件'),
      ('边界与复位','30 cm 不报，29 cm 在失效恢复后重新计时',f'重新触发 {m["threshold"]["renewed_alarm_ms"]} ms')]
    tab('表 5-4　固件级软件在环回归',['编号','项目','主要判据','本轮观察','结果'],[
        [f'{i:02}',a,b,c,'通过' if summary[f'TC-{i:02}']['pass'] else '失败'] for i,(a,b,c) in enumerate(outcomes,1)],[1.2,2.55,5.55,4.95,1.45])
    para('另用主机测试桩运行距离与按键任务的实际 C 源码，覆盖 12 个基础场景，包括计数器回绕、调度抖动和未加速的 180 秒待机边界。主机测试用可控时间推进，验证分支逻辑，与上述 14 项仿真分开统计。')
    para('本轮仅做五次长时近距、五次短时近距与十次脉冲刺激，不足以估计不同身高、衣物材质和桌面环境中的误报率。')

    section('5.6　页面联调与可追溯记录')
    web=json.loads((RES_DIR/'web_verification.json').read_text(encoding='utf-8'))
    webrows=list(csv.DictReader((RES_DIR/'web_session.csv').read_text(encoding='utf-8-sig').splitlines()))
    picture('05_06_web.png','图 5-6　三维仿真台。US1 无回波时，固件标记测距失效，在位计时暂停',15.25)
    red_frames=sum(r['near']=='1' and (r['r'],r['g'],r['b'])==('90','8','8') for r in webrows)
    para(f'在宽度为 1,600 和 390 像素的窗口中检查页面布局。专注、无回波、过近和温度故障 {len(web["scenes"])} 组操作均收到对应的遥测数据。网页导出的 {len(webrows)} 帧中，有 {red_frames} 帧在过近告警期间给出 90%、8%、8% 的红、绿、蓝占空比。图中 D9 随三路输出变化，亮度栏显示基础补光值。表 5-5 取自另一次运行。')
    history = csv_rows[1:]
    failed = next(i for i,r in enumerate(history) if int(r[8]) & 4 and history[i-1][6] == '1')
    loss_row = next(r for r in history if r[8] == '10')
    away_row = next(r for r in history if r[8] == '2' and r[4] == '155')
    start = next(i for i,r in enumerate(history) if r[7]=='FOCUS')
    excerpt = [*history[failed-1:failed+2],
               next(r for r in history if r[8]=='2'), loss_row, away_row,
               next(r for r in history if r[8]=='2' and r[3]=='10'),
               history[start], next(r for r in history[start:] if r[7]=='BREAK'),
               next(r for r in history[start:] if r[7]=='IDLE')]
    assert len({r[0] for r in excerpt})==10
    tab('表 5-5　自动回归导出的固件历史节选，空白表示没有有效距离',['序号','时刻','光标度','亮度 %','距 cm','温度 ℃','风扇','计时状态','标志'],excerpt,[1.2,2.2,1.6,1.5,1.5,1.7,1.4,3.0,1.6])
    para('标志位 1、2、4 和 8 分别表示近距、久坐、温度故障和无有效距离。标志为 10 时，距离栏留空，久坐告警仍在。恢复 155 cm 有效回波后，标志回到 2，直至连续休息达到规定时长。温度故障行保留最近一次有效读数。')

    section('5.7　不发送 SIM 指令的数字引脚试验')
    para('为核实驱动中断入口，另建独立 Renode 平台。模型检测 PC0 宽度不少于 10 μs 的触发脉冲，延迟 300 μs 后在 PC6 输出模拟回波，脉宽按目标距离乘以 58 μs/cm 计算[6]。固件经 TIM8_CH1 捕获双边沿，UART4 仅接收固件状态。')
    proof=json.loads((ROOT/'simulation/model/output/summary.json').read_text(encoding='utf8'))
    assert checked(proof['axf_sha256']) and all(proof['checks'].values())
    edges = list(csv.DictReader((ROOT/'simulation/model/output/echo.csv').read_text(encoding='utf-8-sig').splitlines()))
    widths = [[int(r['width_us']) for r in edges if r['command_cm']==str(d)] for d in (55,21,155)]
    counts = [len(values) for values in widths]
    ranges = [str(min(values)) if min(values) == max(values) else f'{min(values)}～{max(values)}' for values in widths]
    assert all(abs(w - 58*d) <= 3 for values,d in zip(widths,(55,21,155)) for w in values)
    assert sum(counts) == proof['pulse_pairs']
    picture('05_07_capture.png','图 5-7　上图为捕获中断的入口时差，下图为固件遥测。两幅图的时间起点不同',15.45)
    tab('表 5-6　独立引脚激励与观察结果',['输入','观测位置','本次记录与解释'],[
      ['55 / 21 / 155 cm','PC6 与 TIM8',f'分别捕获 {ranges[0]}、{ranges[1]}、{ranges[2]} μs，对应 {counts[0]}、{counts[1]}、{counts[2]} 对边沿。'],
      ['停止返回脉冲','UART4 遥测','连续三帧距离无效，在位时间保持 9 s。'],
      ['两次按下 KB1','PE0 和 EXTI0','入口间隔 13 ms，处于 30 ms 消抖窗内，模式切换一次。'],
      ['切换调光模式','TIM1 比较寄存器','0.8 s 时为 8 / 7 / 8，1.8 s 时为 50 / 47 / 50。数值为寄存器读数。'],
      ['依次按 KB2、KB3、KB4','PE1、PD6、PD7','分别记录到中断，遥测可见开始专注、翻页和静音。']], [4.0,3.65,8.05])
    para(f'{proof["virtual_ms"]/1000:.1f} s 虚拟时间内，模型记录 {proof["triggers"]} 次触发（脉宽 {proof["trig_min_us"]}～{proof["trig_max_us"]} μs），捕获 {proof["pulse_pairs"]} 对边沿，其余 {proof["triggers"]-proof["pulse_pairs"]} 次处于预设无回波阶段，独立检查 {len(proof["checks"])} 项均通过。因未接温度器件，温度故障不用于判断距离告警。该试验不能复现实际声场、供电噪声或传感器电平。')

    guard = json.loads((RES_DIR/'guard.json').read_text(encoding='utf-8'))
    cases = guard['cases']
    assert checked(guard['axf_sha256']) and len(cases) == 10
    assert all(t['can'] and t['valid'] and t['dac'] == (4095*t['bright']+50)//100 for t in cases)
    section('5.8\u3000相同热敏读数下的两种补光指令')
    para('自动调光模式下，目标照度设为 500 lx，环境光固定为 80 lx，算得补光需求为 (500 − 80) / 6 = 70%。经 UART4 依次输入 10 个热敏原码，待输出稳定后从 USART1 读取 GUARD 响应。图中横轴按输入顺序排列，各步的时间间隔并不相等。')
    picture('05_08_guard.png','图 5-8\u3000热敏输入与补光指令。浅色竖带标出第 3 步和第 5 步',15.45)
    para('第 3 步与第 5 步读数均为 1350，补光指令分别为 40% 和 70%。前者由 1200 回升，限亮未解除。后者从 1500 降至 1350，程序保留已解除限亮的状态。第 7 步注入满量程故障值 4095 后降至 10%。第 8 步回到 1350 仍未达解除门限，仅恢复至 40%。')
    tab('表 5-7\u3000自检记录与故障注入结果',['复核对象', '验证方式', '本轮记录'],[
      ['亮度与 DAC','ARM 固件仿真','70%、40%、10% 分别写入 2867、1638、410，十步中 RGB 各通道均未越限。'],
      ['启动与告警','ARM 固件仿真','十次读取均为 boots = 1、valid = 1、can = 1，回环载荷与当次限值、调光指令一致。'],
      ['欠压写保护','主机寄存器桩','在写第 1 页前或第 2 页前触发低压标志，分别写入 0 页和 1 页。全程正常时写入 2 页。'],
      ['备份记录','主机寄存器桩','连续模拟两次正常启动、一次低压启动与一次记录损坏，计数依次为 1、2、2、1。'],
      ['任务心跳','仿真与主机桩',f'十步中刷新计数从 {cases[0]["feeds"]} 增至 {cases[-1]["feeds"]}，轮流缺少一个任务心跳时，六种情况均停止刷新。']], [4.0,3.65,8.05])
    para('原始读数见 tests/results/guard.json，主机测试记录见 firmware/tests/host_checks.txt。仿真阶段仅核对 DAC、备份域和电源控制寄存器的读写，PA4 输出电压、实际欠压阈值、复位保持及看门狗超时还需上板实测。')

    section('5.9\u3000嵌入式实验板资源逐项验收')
    para('表 5-8 按板卡资源列出操作和判据。网页记录 web_session.csv 只含 25.4 ℃ 和 29.5 ℃ 两个温度值。风扇回差和静音结果分别见 sil_verification_summary.json 中的 TC-05 和 TC-10，热敏限亮数据取自 guard.json。上板复核时先复位，关闭仿真输入，再逐项操作实物。')
    tab('表 5-8\u3000按课程类别整理的 11 项资源与验收方法',['资源', '操作', '观察与判定'],[
      ['A\u3000发光二极管','启动专注，再靠近','空闲和专注初期均亮首灯，专注时逐级点亮，告警时交替显示 0xAA。'],
      ['A\u3000独立按键','依次按四个键','核对调光模式、专注启停、页面和告警静音，消抖测试见表 5-6。'],
      ['A\u3000蜂鸣器','近距告警后静音','近距试验中蜂鸣指令为 2200 Hz。另在久坐试验中按 KB4，静音后久坐记录仍保留。'],
      ['A\u3000风扇','先升温，再降温','在 29.2 ℃ 启动，降至 26.6 ℃ 仍运转，26.4 ℃ 停机。另在 29.5 ℃ 核对故障停机与恢复。'],
      ['B　传感器（温度）','升温并注入故障','PG11 接 DS18B20 温度传感器，按室温控制风扇。连续三次读错后风扇停转，数码管显示 Err-t，OLED 提示故障。'],
      ['B　传感器（热敏）','固定光照，改变温升','PC1 接 NTC 热敏电阻。固定环境光为 80 lx，从热、冷两侧进入回差区，核对灯板限亮 40% 和正常补光 70%。'],
      ['B　传感器（光敏）','遮光再移开遮挡','PA2 接光敏电阻。输入从 450 lx 降至 80 lx，补光指令由 8% 增至 70%。'],
      ['B\u3000数码管','启动和暂停专注','显示由时分秒切换为剩余分秒，暂停时读数保持不变。检查位序、段码及重影。'],
      ['B\u3000全彩LED','切换配色与近距提示','无告警且未暂停时，按 KB4 切换配色。近距红光为 90%、8%、8%，限亮时受上限约束。'],
      ['C\u3000超声波测距','遮挡与移远目标','无回波时距离标为无效，收到 155 cm 有效回波后才累计离座时长。'],
      ['C\u3000OLED','按 KB3 翻页','对照图 4-1 核对首页、计时页与内核页，再检查热敏限亮提示能否恢复。']], [4.0,3.65,8.05])
    near_frames = [r for r in webrows if r['near'] == '1']
    sound = next(r for r in near_frames if r['buzz']=='2200' and r['r']=='90')
    flash = next(r for r in near_frames if r['leds']=='170' and int(r['tick'])>=int(sound['tick']))
    when = '同一帧中' if flash['tick'] == sound['tick'] else f'到 {flash["tick"]} ms 时'
    para(f'记录中，tick = {sound["tick"]} ms 时，距离为 {sound["dist"]} cm，蜂鸣指令为 2200 Hz，三路占空比为 90%、8%、8%。{when}，进度灯掩码为 170，即 0xAA。各任务的刷新周期不同，复核时还要查看相邻帧。')
    para('记录中 rtcsrc 和 cfg 均为 0，RTC 与 EEPROM 的独立试验见 5.10 节。')

    section('5.10　RTC 走时与外设交叉验证')
    rtc = json.loads((ROOT/'simulation/peripherals/output/rtc.json').read_text(encoding='utf-8'))
    assert checked(rtc['axf_sha256'])
    clocks = rtc['cases']
    assert [c['rtcsrc'] for c in clocks] == [1, 2, 0]
    assert all(c['time_sequence'][:4] == ['23:59:58','23:59:59','00:00:00','00:00:01'] for c in clocks)
    para('主回归和网页仿真中，rtcsrc 均为 0，系统依靠毫秒计数走时。另建 Renode 平台运行同一份 Keil 映像，为 STM32F1 的 RTC 分频和计数寄存器补充虚拟时钟。')
    h2('5.10.1　设时与跨日')
    para('向 USART3 发送 TIME 23:59:58，收到 OK RTC_SET 后，核对 UART4 返回的时间和时钟源。此时距零时 86,398 秒。三组显示均依次经过 23:59:59、00:00:00 和 00:00:01。表 5-9 列出发完设时命令 4.2 秒后的计数器读数。')
    tab('表 5-9　同一固件在三种虚拟时钟条件下的跨日结果',
        ['运行条件','输入频率 / Hz','分频值 PRL','rtcsrc','计数值 CNT','走时依据'],
        [[label, f'{c["input_hz"]:,}', f'{c["prescaler"]:,}', c["rtcsrc"], f'{c["cnt_after"]:,}', source]
         for label,c,source in zip(['外部低速时钟','内部低速时钟','启动时停钟'],clocks,['LSE','LSI','毫秒计数'])],
        [3.1,2.95,2.65,1.65,2.8,2.55])
    para('两组时钟按输入频率除以 (PRL ＋ 1) 后均为 1 Hz。计数值增至 86,402，显示时刻对 86,400 秒取余。停钟组的计数器停在 86,398，显示依靠毫秒计数继续更新。')
    line('原始记录　simulation/peripherals/output/rtc.json 及同目录下的三组 UART4 日志。')
    h2('5.10.2　计时与数据传输')
    para('主机用可控时基推进专注任务，另测 6 个场景。计数器回绕时，启动后 999 ms 仍剩 1,500 s，到 1,000 ms 才减一秒。在当前秒已过 733 ms 时暂停 3,534 ms，恢复后再过 267 ms 才减一秒。常速下，25 分钟专注和 5 分钟休息在累计 1,800 秒时结束。另设专注 2 分钟、休息 1 分钟，采用 60 倍速。跨过专注结束点 41 ms 后，已计入休息阶段 2.46 秒，显示剩余 58 秒。')
    bus = json.loads((ROOT/'simulation/peripherals/output/bus.json').read_text(encoding='utf-8'))
    assert checked(bus['axf_sha256']) and len(bus['checks']) == 10 and all(bus['checks'].values())
    assert bus['adc_rank_order'] == [2,3,11] and bus['usart3_command'] == 'LUX 560'
    pre, post = bus['snapshots']['cool'], bus['snapshots']['reboot']
    tab('表 5-10　独立总线模型的 10 项检查结果',['通路','激励','观察结果'],[
      ['ADC1 与 DMA1','两组三通道输入','通道 2、3、11 共搬运 6 个半字。旋钮由 80% 调至 20%，热敏上限由 40% 恢复为 100%。'],
      ['USART1 与 DMA1','两次启动',f'通道 4 搬运 {pre["dma_usart1_bytes"] + post["dma_usart1_bytes"]} 字节，与启动日志相符。'],
      ['SPI1 与数码管','温度故障','段码 79 50 50 40 78 00 00 00 对应 Err-t。'],
      ['I²C1 与 OLED','刷新屏幕',f'复位前 0x3C 收到 {pre["oled_pages"]} 页，每页 128 字节。'],
      ['I²C1 与 EEPROM','设为 560 lx 后复位','0x50 先写 8 字节，次页再写 2 字节。模型保留数据，复位后 cfg 由 0 变为 1，目标恢复为 560 lx。']], [3.65,3.65,8.4])
    line('复核材料　simulation/peripherals/output/bus.json 和 firmware/tests/host_checks.txt。')
    para('试验采用理想时钟和总线事务模型。实际走时误差、采样精度、总线波形和输出电压需在实板上测量。')

    crc = m['csv_crc']
    assert crc['valid'] and crc['reference'] == crc['device']
    rows, size = crc['rows'], crc['bytes']
    assert rows == len(csv_rows)-1 and size == sum(len(','.join(r).encode('utf-8')) + 2 for r in csv_rows)
    correct, changed, dropped = crc['device'], crc['bit_flipped'], crc['last_row_removed']
    assert correct != changed and correct != dropped
    diagnostic = json.loads((ROOT/'simulation/diagnostics/output/summary.json').read_text(encoding='utf-8'))
    assert checked(diagnostic['axf_sha256']) and all(diagnostic['checks'].values())
    wdg = diagnostic['watchdog']
    elapsed = wdg['elapsed_ms']
    assert elapsed == wdg['reset_ms'] - wdg['last_feed_ms'] and wdg['iwdg'] == 1 and wdg['resumed'] > 0
    cause = f'0x{wdg["csr"]:08X}'
    frames = diagnostic['can']['frames']
    n_frames = len(frames)
    assert all(row['id'] == 0x321 and row['dlc'] == 4 for row in frames)
    values = [(r['flags'], r['cap'], r['bright'], r['fan']) for r in frames]
    assert values[-2:] == [(8,10,10,1),(0,10,10,1)]
    active, clear = values[-2][0], values[-1][0]
    web = json.loads((RES_DIR/'validation.json').read_text(encoding='utf-8'))
    assert checked(web['axf_sha256']) and not web['errors']
    assert [(r['stage'], r['download']) for r in web['crc']] == [('ok',True),('bad',False),('ok',True)]
    assert web['crc'][0]['bytes'] == web['crc'][1]['bytes'] and web['crc'][1]['local'] != web['crc'][1]['remote']
    web_ms = web['wdg']['timeoutMs']
    assert 6000 < web_ms < 6800 and web['wdg']['csr'] == wdg['csr'] and web['wdg']['tick'] > web['wdg']['tickAfter']
    assert [r['cap'] for r in web['frames']] == [100,40,100]
    assert all(r['tx'] == r['rx'] and r['frame']['id'] == 0x321 and r['frame']['dlc'] == 4 for r in web['frames'])
    section('5.11\u3000记录校验、看门狗复位与 CAN 告警仿真')
    h2('5.11.1\u3000导出 CSV 的 CRC 校验与拒收')
    para('主回归 TC-09 与网页试验由同一固件分次运行，导出行数可不同。前者经 USART1 发 EXPORT CSV 导出九列历史数据，主机重算 CRC 与原值一致，末行改一位或删末行均可检出。后者导出历史数据校验通过，改接收副本一字节保持等长时校验失败并禁存，重读后恢复。')
    h2('5.11.2\u3000IWDG 多任务心跳与复位仿真')
    para('独立 Renode 试验台写入 g_testMode 测试标记 0x45435453，IWDG 仿真由 UART4 发 SIM WDG ONCE 屏蔽调光任务心跳，六个任务心跳不全即停喂。看门狗模型在 40 kHz 虚拟时钟下理论超时为 (999 + 1) × 256 / 40000 = 6.4 秒。到期触发复位，重启读 RCC_CSR 为 0x20000003，第 29 位 IWDGRSTF 置位，清除后恢复刷新。')
    h2('5.11.3\u3000CAN 告警与独立虚拟节点仿真')
    para('CAN1 仿真经 UART4 发 SIM CAN 1 开启主动通知，标称速率 500 kbit/s。报文采用标识符 0x321 的标准数据帧，4 字节依次为告警标志、热敏亮度上限、基础补光占空比与风扇状态。字段变化即发帧，独立虚拟节点收帧，发 SIM CAN 0 停止。')
    tab('表 5-11\u3000CRC、IWDG 与 CAN 仿真验证', ['验证外设', '仿真输入条件', '观察结果与记录'], [
      ['CRC', '重算 CRC，检验末行翻转一位与删末行', f'导出 {rows} 行共 {size} 字节，原校验值 {correct} 与主机一致，末行改一位得 {changed}、去末行得 {dropped} 均检出不匹配。'],
      ['IWDG', '发仿真指令受控抑制调光任务心跳', f'独立与网页分别经 {elapsed} ms、{web_ms} ms 复位，重启读 RCC_CSR 原值 {cause}，清除标志后恢复喂狗。'],
      ['CAN1', '注入无回波故障后恢复 55 cm 回波', f'独立试验虚拟节点收 {n_frames} 帧，末两帧依次为无回波(8,10,10,1)与恢复后(0,10,10,1)。'],
    ], [1.8,5.0,8.9])
    line('TC-09 结果见 tests/results/sil_verification_summary.json，网页测试另见 tests/results/validation.json')
    line('独立诊断记录见 simulation/diagnostics/output/summary.json')
    para('网页操作另将 NTC 原码由 2048 调至 1100，再调至 2048，亮度上限先降至 40% 再恢复 100%，期间无回波故障标志始终为 0。视频、网页与独立测试均基于同一固件另取会话，实板还需验证时钟、复位延时与收发波形。')

    section('六、结论与改进')
    h2('6.1 本次实验支持的结论')
    para('在相同的无回波输入下，原版固件将补光占空比由 53% 降至 10%，新版保持 53%。程序仅在收到连续有效远距回波后进入待机，避免因回波丢失而误调暗灯光。环境光固定为 80 lx（补光需求 70%）的试验中，模拟灯板升温后占空比限制在 40%，向热敏通道注入满量程故障值 4095 后进一步降至 10%。')
    para('静音后告警标志仍指示提醒原因。连续有效离座 3 分钟进入待机并限亮，满 10 分钟才清除久坐记录。CRC 用于检测导出历史数据的改动，IWDG 在任务停滞时超时复位，CAN 主动同步告警状态。')
    h2('6.2 仍需在实物上验证的环节')
    tab('表 6-1　下一轮验证顺序',['优先级','待验证问题','方法与判据'],[
      ['第一步','晶振及串口时序','先核对芯片丝印与外部时钟。用仪器检查 TIM6 和串口位宽。切换到备用时钟后重新测量串口位宽。'],
      ['第二步','测距覆盖与离座歧义','以卷尺给定反射面位置，分别测试空椅、书本遮挡、侧身和衣物。统计有效率与偏差。'],
      ['第三步','灯板温升与补光','固定灯高，记录照度、NTC 原码与实测温度，高阻表测 PA4，核对升温、降温及故障三条路径。'],
      ['第四步','供电与启动恢复','测低压标志、跨页写入与参数读回，保持备份供电，暂停单个任务观察复位与启动计数。'],
      ['第五步','环境测温与显示','改变环境温度使风扇启停，同步切换 OLED 页面与数码管，检查串扰、供电和显示稳定性。']], [2.1,4.15,9.45])
    h2('6.3 优先改进方向')
    para('实板调试先核对热敏分压、光敏、温度探头与显示模块，优先借用缺少的测距探头或 OLED，保留原按键与风扇接口。若板载热敏元件远离灯板，先实测其温升响应，再决定是否补接贴近灯板的热敏电阻。')
    para('为复核倒计时的长期误差，计划在实板上以正常速度运行 25 分钟并与秒表比较。在连续切换显示页面期间发出保存指令，记录总线等待时间。断电后重新上电，核对 EEPROM 读回值和备用供电下的时钟保持情况。')

    body_table_count = len(doc.tables)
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

    superscript_citations(doc)
    section('参考资料与复现索引')
    para('以下条目分别用于说明设计背景、硬件约束、内核来源与仿真方法。开源参考、项目代码和本次测试记录各有独立来源。电子版可点击条目查阅。')
    links=[
      ('[1] 国家卫生健康委．小学生防控近视手册，小学生篇，第 16 问．用于了解近距离学习的休息建议。','https://www.nhc.gov.cn/cms-search/downFiles/4a992129a03045be8ad974723a240764.pdf'),
      ('[2] Fu Q, et al. An Embedded Smart Desk Lamp with Dynamic Following, Height-Compensated Adaptive Dimming, and Sitting-Posture Monitoring. Sensors, 2026, 26(22), 7163. DOI 10.3390/s26227163.','https://www.mdpi.com/1424-8220/26/22/7163'),
      ('[3] TAOtao-66-hub. STM32 FreeRTOS EnvLogger. GitHub，项目选型参考，提交 611819c8。','https://github.com/TAOtao-66-hub/stm32-freertos-envlogger/tree/611819c85aeb294aa0e27fc608bbec223b9c5488'),
      ('[4] STMicroelectronics. STM32F103xC / xD / xE high-density performance line. DS5792，器件数据手册。','https://www.st.com/resource/en/datasheet/stm32f103zd.pdf'),
      ('[5] OpenHarmony. LiteOS-M 内核源码与 Cortex-M3 架构说明。','https://github.com/openharmony/kernel_liteos_m/blob/master/README_zh.md'),
      ('[6] ElecFreaks. Ultrasonic Ranging Module HC-SR04. 触发条件与脉宽换算。','https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf'),
      ('[7] Analog Devices. DS18B20 Programmable Resolution 1-Wire Digital Thermometer. Data Sheet, Rev. 6.','https://www.analog.com/en/products/ds18b20.html'),
      ('[8] STMicroelectronics. RM0008. 时钟、定时器、I²C、DAC、CRC、BKP、PWR、IWDG 与 bxCAN 寄存器。','https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf'),
      ('[9] Microchip Technology. 24LC02B, 2-Kbit I²C Serial EEPROM. 产品资料与器件手册。','https://www.microchip.com/en-us/product/24lc02b'),
      ('[10] Antmicro. Renode Documentation. Time framework and virtual time.','https://renode.readthedocs.io/en/latest/advanced/time_framework.html')]
    for label,url in links:task_link(url,label)
    h2('复现索引')
    tab('表 B-1　对照实验与原始材料',['材料','工程内位置','用途'],[
      ['固件与日志','firmware/MDK-ARM','Keil 工程、编译日志、AXF、HEX、映射文件'],
      ['测试摘要','tests/results/sil_verification_summary.json','逐项判定、输入序列、堆栈数据与固件摘要'],
      ['完整帧序列','tests/results/telemetry_trace.json','复查触发和恢复时刻'],
      ['故障对照','tests/results/echo_before.json 与 echo_after.json','两版的固件摘要、刺激起止点及回传帧'],
      ['网页联调','tests/results/web_session.csv','本次网页接收时间、原始状态与场景标记'],
      ['热敏限亮','tests/results/guard.json','十步试验的占空比、DAC 原码和 CAN 回环结果'],
      ['CRC、IWDG、CAN', 'simulation/diagnostics/output', '3 项外设 Renode 仿真原始记录'],
      ['主机边界测试','firmware/tests','应用和驱动回归记录'],
      ['引脚配置','hardware/EyeCare_ZC','CubeMX 工程、管脚表见上级目录'],
      ['安装位置','hardware/layout/StudyBoard.html','离线旋转、缩放与顶视图'],
      ['数字外设','simulation/model/output 与 simulation/peripherals/output','中断、回波、时钟及总线检查']], [3.1,6.55,6.05])
    doc.core_properties.title='基于 STM32 与 OpenHarmony LiteOS-M 的智能护眼学习桌面伴侣'
    doc.core_properties.author='课程设计小组'
    for i, tbl in enumerate(doc.tables):
        if i < body_table_count:
            three_line_table(tbl)
        else:
            grid_table(tbl)
    finalize(doc)
    # Insert the original forms after typesetting the report body.
    for node in reversed(list(front)):
        doc.element.body.insert(form_start, node)
    scores, members = doc.tables[:2]
    for row,title in ((2,'芯片片上外设利用分'),(7,'嵌入式实验板资源利用分')):
        label = scores.cell(row,0).paragraphs[0].runs[0]
        label.text = title.replace('芯片片上','芯片片上\n')
        label.bold = True
        if row == 2:
            label.add_break()
    scores.rows[5]._tr.addnext(deepcopy(scores.rows[5]._tr))
    criteria = [
        '在两版固件中注入相同的无回波信号，比较待机和计时状态。固定环境光，从升温和降温两个方向进入回差区，检查限亮及故障恢复。',
        'GPIO、外部中断（2分）',
        '定时器（基本）、定时器（PWM）、定时器（捕捉）（3分）',
        'UART、SPI、IIC（3分）',
        'RTC、DMA、ADC、DAC（4分）',
        'CRC、IWDG、CAN（3分）',
        '鸿蒙操作系统（华为基座）（5分）',
        'A 类\u3000发光二极管、独立按键、蜂鸣器、风扇（4分）',
        'B 类\u3000传感器（温度、热敏、光敏）（6 分）',
        'B 类\u3000数码管、全彩LED（4分）',
        'C 类\u3000超声波测距、OLED（6分）',
    ]
    for i, criterion in enumerate(criteria, 1):
        set_cell_text(scores.cell(i, 1), criterion, 10.5)
    for i in (2, 8):
        set_cell_text(scores.cell(i, 2), '20 分', 12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for i, label in enumerate('ABCD', 1):
        set_cell_text(members.cell(i, 0), '成员 ' + label, 14, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell_text(members.cell(i, 2), '10分', 14, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.paragraphs[11].text = '注　成员代号与规划表一致。小组设计分和总分由教师核定。'
    set_run_font(doc.paragraphs[11].runs[0], 10.5)
    center = WD_ALIGN_PARAGRAPH.CENTER
    for form in (scores, members):
        for i, row in enumerate(form.rows):
            for j, cell in enumerate(row._tr.tc_lst):
                if i == 0 or (form is scores and j == 0):
                    for element in cell.p_lst:
                        for run in Paragraph(element, form).runs:
                            set_run_font(run, 12, east='黑体', bold=True)
    align_form(scores, [center, WD_ALIGN_PARAGRAPH.LEFT, center])
    align_form(members, [center] * 4)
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
        ['使用情景','晚自习时，短暂俯身不触发提醒。探头未收到回波时，暂停累计在座时长，保留已有记录。环境光变暗时增加补光，灯板过热时优先限亮。'],
        ['主控与任务','STM32F103ZCT6 运行 OpenHarmony LiteOS-M。六个任务负责调光、温控、测距、专注计时、显示和通信。'],
        ['传感器接线','PG11 接 DS18B20 温度传感器，按室温控制风扇。PC1 接 NTC 热敏电阻，限制灯板亮度。PA2 接光敏电阻，控制补光。'],
        ['功能验收','连续过近 5 秒后提醒，有效离座 3 分钟后待机，满 10 分钟清零久坐计时。环境光为 80 lx 时，原码从 1200、1500 分别调至 1350，预期占空比分别为 40%、70%。'],
        ['芯片片上外设利用分','含 GPIO、外部中断、定时器（基本）、定时器（PWM）、定时器（捕捉）、UART、SPI、IIC、RTC、DMA、ADC、DAC 共 12 类各 1 分， CRC循环冗余校验计算单元、IWDG独立看门狗、CAN控制器各 1 分，加鸿蒙操作系统（华为基座）5 分，合计 20 分。'],
        ['嵌入式实验板资源利用分','A 类发光二极管、独立按键、蜂鸣器、风扇计 4 分。B 类传感器（温度、热敏、光敏）、数码管、全彩LED 计 10 分。C 类超声波测距、OLED 计 6 分，资源项自评 20 分。']], [4.2,12.7], size_pt=11)
    head('一、模块分工与交叉核对')
    add_styled_table(doc,['拟负责人','负责模块','实现工作','交叉核对'],[
        ['成员 A','系统与内核','启动校验、内核调度与任务心跳','核对 RTC 与 IWDG 复位'],
        ['成员 B','光照与温度','光敏调光、温控与热敏限亮','核对标定条件和回差序列'],
        ['成员 C','距离与交互','中值滤波、在座计时、番茄钟、显示','核对倒计时和静音后状态'],
        ['成员 D','通信与验证','串口、记录导出、CAN 通知与页面','核对 CRC 校验与 CAN 收发']], [3.35,3.15,5.85,4.55], size_pt=11)
    head('二、阶段与提交依据')
    add_styled_table(doc,['阶段','操作与检查','交付证据'],[
        ['1　设计','核对引脚与器件分布，区分实板接线和三维安装方案。','本表、接口表、器件清单'],
        ['2　实现','用 CubeMX 复核 144 脚，Keil 构建后检查任务、告警及恢复。','Keil 工程、构建日志和映像'],
        ['3　仿真','验收 14 项应用、10 项引脚、10 步热敏、RTC 及总线模型，并核对 CRC 校验、IWDG 复位与 CAN 节点。','遥测、总线记录、图表和录屏'],
        ['4　上板','对照原理图核查 PC1 和 PA4，测量温升及 DAC 输出电压，检查欠压保护和复位行为。','接线照片、仪器记录和原始波形']], [2.8,8.7,5.4], size_pt=11)
    p=doc.add_paragraph('成员代号与《综合设计报告》成绩单一致。各模块按表中分工交叉核对。')
    p.paragraph_format.space_before=Pt(5)
    for r in p.runs:set_run_font(r,10)
    # Retain the planning form grid.
    for tbl in doc.tables:
        grid_table(tbl)
    finalize(doc)
    doc.save(PLAN_DOCX)

if __name__=='__main__':
    build_planning_sheet()
    build_full_report()

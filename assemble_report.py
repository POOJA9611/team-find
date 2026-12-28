# assemble_report.py
import os
import re
import shutil
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

from section_front_matter import FRONT_MATTER_MD
from section_ch1_ch2 import CH1_CH2_MD
from section_ch3_ch4_ch5 import CH3_CH4_CH5_MD
from section_ch6_ch7 import CH6_CH7_MD
from section_ch8_ch9_appendices import CH8_CH9_APPENDICES_MD

UNI_LOGO_PATH = os.path.abspath("assets/image1.png")
COLLEGE_LOGO_PATH = os.path.abspath("assets/image4.png")

def set_cell_margins(cell, top=120, bottom=120, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_shading(cell, color_hex):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_table_borders(table, color="D3D3D3", sz="4", val="single"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>\n'
        f'  <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def add_cover_page(doc, is_inner=False):
    # Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(8)
    p_title.paragraph_format.space_after = Pt(10)
    p_title.paragraph_format.line_spacing = 1.15
    r_title = p_title.add_run("STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM")
    r_title.font.name = 'Times New Roman'
    r_title.font.size = Pt(15)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(0, 0, 0)

    # Subtitle
    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(4)
    r_sub = p_sub.add_run("A project report submitted in partial fulfillment of the requirements for the award of degree of\n")
    r_sub.font.name = 'Times New Roman'
    r_sub.font.size = Pt(11)
    
    r_deg = p_sub.add_run("BACHELOR OF COMPUTER APPLICATIONS\n")
    r_deg.font.name = 'Times New Roman'
    r_deg.font.size = Pt(13)
    r_deg.font.bold = True
    
    r_of = p_sub.add_run("of\n")
    r_of.font.name = 'Times New Roman'
    r_of.font.size = Pt(11)
    
    r_uni = p_sub.add_run("Dr. Manmohan Singh Bengaluru City University")
    r_uni.font.name = 'Times New Roman'
    r_uni.font.size = Pt(12)
    r_uni.font.bold = True

    # University Logo
    if os.path.exists(UNI_LOGO_PATH):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(8)
        p_img.add_run().add_picture(UNI_LOGO_PATH, width=Inches(4.5))

    # Candidate
    p_by = doc.add_paragraph()
    p_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_by.paragraph_format.space_before = Pt(4)
    p_by.paragraph_format.space_after = Pt(2)
    r_by = p_by.add_run("By\n")
    r_by.font.name = 'Times New Roman'
    r_by.font.size = Pt(11)
    r_name = p_by.add_run("POOJA R\n")
    r_name.font.name = 'Times New Roman'
    r_name.font.size = Pt(13)
    r_name.font.bold = True
    r_usn = p_by.add_run("U18GH24S0163")
    r_usn.font.name = 'Times New Roman'
    r_usn.font.size = Pt(12)
    r_usn.font.bold = True

    # Guide
    p_guide = doc.add_paragraph()
    p_guide.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_guide.paragraph_format.space_before = Pt(4)
    p_guide.paragraph_format.space_after = Pt(6)
    r_g1 = p_guide.add_run("Under the Guidance of\n")
    r_g1.font.name = 'Times New Roman'
    r_g1.font.size = Pt(11)
    r_g2 = p_guide.add_run("Mrs. TEJASVINI K")
    r_g2.font.name = 'Times New Roman'
    r_g2.font.size = Pt(12)
    r_g2.font.bold = True

    # College Logo
    if os.path.exists(COLLEGE_LOGO_PATH):
        p_cimg = doc.add_paragraph()
        p_cimg.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cimg.paragraph_format.space_before = Pt(4)
        p_cimg.paragraph_format.space_after = Pt(6)
        p_cimg.add_run().add_picture(COLLEGE_LOGO_PATH, width=Inches(1.5))

    # College Details
    p_col = doc.add_paragraph()
    p_col.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_col.paragraph_format.space_before = Pt(2)
    p_col.paragraph_format.space_after = Pt(2)
    p_col.paragraph_format.line_spacing = 1.15
    
    r_cname = p_col.add_run("SESHADRIPURAM COLLEGE\n")
    r_cname.font.name = 'Times New Roman'
    r_cname.font.size = Pt(13)
    r_cname.font.bold = True
    
    r_caddr = p_col.add_run("# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020\n"
                           "Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University\n"
                           "Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956\n"
                           "ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++\n"
                           "Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in\n")
    r_caddr.font.name = 'Times New Roman'
    r_caddr.font.size = Pt(9.5)
    
    r_year = p_col.add_run("2026 - 27")
    r_year.font.name = 'Times New Roman'
    r_year.font.size = Pt(11)
    r_year.font.bold = True

def markdown_to_docx(md_text, output_docx_path):
    doc = docx.Document()
    
    # Page setup: Standard A4 with 1-inch margins
    sections = doc.sections
    for section in sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    # Styles
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Calibri'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(32, 34, 56)

    # PAGE 1: Outer Cover Page
    add_cover_page(doc, is_inner=False)
    doc.add_page_break()

    # PAGE 2: Inner Cover Page
    add_cover_page(doc, is_inner=True)
    doc.add_page_break()

    # Parse remaining body starting from Certificate
    # Find start of Certificate in md_text
    cert_marker = "## CERTIFICATE"
    if cert_marker in md_text:
        body_text = md_text[md_text.index(cert_marker):]
    else:
        body_text = md_text

    lines = body_text.split('\n')
    i = 0
    in_code_block = False
    code_lines = []
    in_table = False
    table_lines = []

    PAGE_BREAK_HEADINGS = {
        "DECLARATION", "ACKNOWLEDGEMENT", "ABSTRACT",
        "TABLE OF CONTENTS", "LIST OF FIGURES", "LIST OF TABLES"
    }

    def flush_table(lines_to_flush):
        if not lines_to_flush:
            return
        parsed_rows = []
        for l in lines_to_flush:
            raw_cells = [c.strip() for c in l.split('|')[1:-1]]
            if raw_cells and not all(re.match(r'^:?-+:?$', c) for c in raw_cells):
                parsed_rows.append(raw_cells)

        if not parsed_rows:
            return

        cols = max(len(r) for r in parsed_rows)
        tbl = doc.add_table(rows=len(parsed_rows), cols=cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl, "C0C0C0", "4", "single")

        for row_idx, r_data in enumerate(parsed_rows):
            row = tbl.rows[row_idx]
            is_header = (row_idx == 0)
            for col_idx in range(cols):
                cell = row.cells[col_idx]
                cell_text = r_data[col_idx] if col_idx < len(r_data) else ""
                clean_text = re.sub(r'\*\*(.*?)\*\*', r'\1', cell_text)
                clean_text = clean_text.replace('&nbsp;', ' ')
                clean_text = clean_text.replace('<br>', '\n')
                
                cell.text = clean_text
                set_cell_margins(cell, top=120, bottom=120, left=140, right=140)
                
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.15
                
                if is_header:
                    set_cell_shading(cell, "29265B")
                    for run in p.runs:
                        run.font.name = 'Calibri'
                        run.font.size = Pt(10)
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
                else:
                    if row_idx % 2 == 1:
                        set_cell_shading(cell, "F7F8FC")
                    for run in p.runs:
                        run.font.name = 'Calibri'
                        run.font.size = Pt(9.5)
                        run.font.color.rgb = RGBColor(32, 34, 56)

        doc.add_paragraph()

    def flush_code(lines_to_flush):
        if not lines_to_flush:
            return
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        set_cell_shading(cell, "F2F3F8")
        set_cell_margins(cell, top=140, bottom=140, left=180, right=180)
        set_table_borders(tbl, "D0D4E4", "6", "single")

        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.05
        
        full_code = '\n'.join(lines_to_flush)
        run = p.add_run(full_code)
        run.font.name = 'Consolas'
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(41, 38, 91)
        doc.add_paragraph()

    # Prepend Certificate Header with College Logo
    if os.path.exists(COLLEGE_LOGO_PATH):
        p_cert_logo = doc.add_paragraph()
        p_cert_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cert_logo.paragraph_format.space_before = Pt(4)
        p_cert_logo.paragraph_format.space_after = Pt(4)
        p_cert_logo.add_run().add_picture(COLLEGE_LOGO_PATH, width=Inches(1.4))

    p_c_head = doc.add_paragraph()
    p_c_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_c_head.paragraph_format.space_before = Pt(2)
    p_c_head.paragraph_format.space_after = Pt(12)
    p_c_head.paragraph_format.line_spacing = 1.15
    r_ch1 = p_c_head.add_run("SESHADRIPURAM COLLEGE\n")
    r_ch1.font.name = 'Times New Roman'
    r_ch1.font.size = Pt(13)
    r_ch1.font.bold = True
    r_ch2 = p_c_head.add_run("# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020\n"
                            "Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University\n"
                            "Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956\n"
                            "ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++\n"
                            "Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in")
    r_ch2.font.name = 'Times New Roman'
    r_ch2.font.size = Pt(9.5)

    while i < len(lines):
        line = lines[i]

        # Code block boundaries
        if line.strip().startswith('```'):
            if in_code_block:
                in_code_block = False
                flush_code(code_lines)
                code_lines = []
            else:
                if in_table:
                    flush_table(table_lines)
                    table_lines = []
                    in_table = False
                in_code_block = True
                code_lines = []
            i += 1
            continue

        if in_code_block:
            code_lines.append(line)
            i += 1
            continue

        # Tables
        if line.strip().startswith('|') and line.strip().endswith('|'):
            in_table = True
            table_lines.append(line.strip())
            i += 1
            continue
        elif in_table:
            flush_table(table_lines)
            table_lines = []
            in_table = False

        stripped = line.strip()

        # Page Breaks / Horizontal rules
        if stripped == '---':
            i += 1
            continue

        if not stripped:
            i += 1
            continue

        # Check for Chapter or Section Page Break Triggers
        if stripped.startswith('# CHAPTER') or stripped.startswith('# APPENDIX'):
            doc.add_page_break()
            h = doc.add_heading(level=1)
            h.paragraph_format.space_before = Pt(16)
            h.paragraph_format.space_after = Pt(6)
            run = h.add_run(stripped[2:])
            run.font.name = 'Calibri'
            run.font.size = Pt(22)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
            i += 1
            continue

        clean_heading_title = stripped.lstrip('#').strip().upper()
        if clean_heading_title in PAGE_BREAK_HEADINGS:
            doc.add_page_break()

        # Headings
        if stripped.startswith('# '):
            h = doc.add_heading(level=1)
            h.paragraph_format.space_before = Pt(18)
            h.paragraph_format.space_after = Pt(8)
            run = h.add_run(stripped[2:])
            run.font.name = 'Calibri'
            run.font.size = Pt(20)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
        elif stripped.startswith('## '):
            h = doc.add_heading(level=2)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(6)
            run = h.add_run(stripped[3:])
            run.font.name = 'Calibri'
            run.font.size = Pt(16)
            run.font.bold = True
            run.font.color.rgb = RGBColor(73, 69, 154)
        elif stripped.startswith('### '):
            h = doc.add_heading(level=3)
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(4)
            run = h.add_run(stripped[4:])
            run.font.name = 'Calibri'
            run.font.size = Pt(13)
            run.font.bold = True
            run.font.color.rgb = RGBColor(32, 34, 56)
        elif stripped.startswith('#### '):
            h = doc.add_heading(level=4)
            h.paragraph_format.space_before = Pt(8)
            h.paragraph_format.space_after = Pt(2)
            run = h.add_run(stripped[5:])
            run.font.name = 'Calibri'
            run.font.size = Pt(11.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
        elif stripped.startswith('- ') or stripped.startswith('* '):
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            content = stripped[2:]
            parts = re.split(r'(\*\*.*?\*\*)', content)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.bold = True
                else:
                    p.add_run(part)
        elif re.match(r'^\d+\.\s', stripped):
            p = doc.add_paragraph(style='List Number')
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            content = re.sub(r'^\d+\.\s', '', stripped)
            parts = re.split(r'(\*\*.*?\*\*)', content)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.bold = True
                else:
                    p.add_run(part)
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.15
            parts = re.split(r'(\*\*.*?\*\*)', stripped)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.bold = True
                elif part.startswith('*') and part.endswith('*'):
                    r = p.add_run(part[1:-1])
                    r.italic = True
                else:
                    p.add_run(part)

        i += 1

    if in_table:
        flush_table(table_lines)
    if in_code_block:
        flush_code(code_lines)

    doc.save(output_docx_path)
    print(f"[+] DOCX successfully generated: {output_docx_path}")

def main():
    print("[*] Assembling full project report markdown...")
    full_md = (
        FRONT_MATTER_MD + "\n\n" +
        CH1_CH2_MD + "\n\n" +
        CH3_CH4_CH5_MD + "\n\n" +
        CH6_CH7_MD + "\n\n" +
        CH8_CH9_APPENDICES_MD
    )

    md_output_path = r"C:\Users\KITS\Desktop\pooja\PROJECT_REPORT.md"
    with open(md_output_path, "w", encoding="utf-8") as f:
        f.write(full_md)
    print(f"[+] Full Markdown report saved: {md_output_path}")

    docx_output_path = r"C:\Users\KITS\Desktop\pooja\PROJECT_REPORT.docx"
    print("[*] Converting markdown to formatted Word DOCX document with logos and page breaks...")
    markdown_to_docx(full_md, docx_output_path)

    # Also copy to Desktop root for instant single-click access
    desktop_copy_path = r"C:\Users\KITS\Desktop\POOJA_PROJECT_REPORT.docx"
    shutil.copyfile(docx_output_path, desktop_copy_path)
    print(f"[+] Desktop copy updated: {desktop_copy_path}")
    print("[+] All deliverables successfully generated!")

if __name__ == "__main__":
    main()

# build_perfect_doc.py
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

UNI_LOGO = os.path.abspath("assets/image1.png")
COLLEGE_LOGO = os.path.abspath("assets/image4.png")

def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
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

def remove_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>\n'
        f'  <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'  <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'  <w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'  <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'  <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'  <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>\n'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def add_cover_page(doc):
    # Title (Bold, Centered)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run("STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True

    # Subtitle
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("A project report submitted in partial fulfillment of the requirements for the award of degree of\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    
    r = p.add_run("BACHELOR OF COMPUTER APPLICATIONS\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(13)
    r.font.bold = True
    
    r = p.add_run("of\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    
    r = p.add_run("Dr. Manmohan Singh Bengaluru City University")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True

    # University Logo
    if os.path.exists(UNI_LOGO):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(6)
        p_logo.paragraph_format.space_after = Pt(6)
        p_logo.add_run().add_picture(UNI_LOGO, width=Inches(4.4))

    # Candidate
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("By\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r = p.add_run("POOJA R\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(13)
    r.font.bold = True
    r = p.add_run("U18GH24S0163")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True

    # Guide
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Under the Guidance of\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r = p.add_run("Mrs. TEJASVINI K")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(12)
    r.font.bold = True

    # College Logo
    if os.path.exists(COLLEGE_LOGO):
        p_clogo = doc.add_paragraph()
        p_clogo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_clogo.paragraph_format.space_before = Pt(4)
        p_clogo.paragraph_format.space_after = Pt(4)
        p_clogo.add_run().add_picture(COLLEGE_LOGO, width=Inches(1.35))

    # College Details
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    
    r = p.add_run("SESHADRIPURAM COLLEGE\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(13)
    r.font.bold = True
    
    r = p.add_run("# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020\n"
                  "Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University\n"
                  "Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956\n"
                  "ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++\n"
                  "Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9.5)
    
    r = p.add_run("2026 - 27")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r.font.bold = True

def add_certificate_page(doc):
    # College Logo
    if os.path.exists(COLLEGE_LOGO):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(4)
        p_logo.paragraph_format.space_after = Pt(4)
        p_logo.add_run().add_picture(COLLEGE_LOGO, width=Inches(1.3))

    # College Letterhead
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run("SESHADRIPURAM COLLEGE\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(13)
    r.font.bold = True
    r = p.add_run("# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020\n"
                  "Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University\n"
                  "Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956\n"
                  "ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++\n"
                  "Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(9.5)

    # Heading: CERTIFICATE
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("CERTIFICATE")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(15)
    r.font.bold = True

    # Cert text (JUSTIFIED)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(36)
    p.paragraph_format.line_spacing = 1.3
    r = p.add_run("This is to Certify that ")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r_name = p.add_run("POOJA R")
    r_name.font.name = 'Times New Roman'
    r_name.font.size = Pt(11.5)
    r_name.font.bold = True
    r = p.add_run(" bearing ")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r_usn = p.add_run("U18GH24S0163")
    r_usn.font.name = 'Times New Roman'
    r_usn.font.size = Pt(11.5)
    r_usn.font.bold = True
    r = p.add_run(" has completed her Fifth semester project work entitled ")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r_title = p.add_run('“STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM"')
    r_title.font.name = 'Times New Roman'
    r_title.font.size = Pt(11.5)
    r_title.font.bold = True
    r = p.add_run(" as a partial fulfillment for the award of Bachelor of Computer Applications degree, during the academic year 2026 - 27 under my supervision.")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)

    # Signatures Table (Borderless, 2 Columns)
    tbl = doc.add_table(rows=2, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(tbl)
    
    # Row 0: Titles
    c0 = tbl.cell(0, 0)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p0.add_run("Signature of Internal Guide\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r.font.bold = True
    r = p0.add_run("Mrs. Tejasvini K")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)

    c1 = tbl.cell(0, 1)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p1.add_run("Signature of HOD\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)
    r.font.bold = True
    r = p1.add_run("Prof. Rajeswari V")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)

    # Spacing between guide/hod and examiners
    tbl.rows[0].height = Inches(0.9)

    # Row 1: Examiners
    c2 = tbl.cell(1, 0)
    p2 = c2.paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p2.paragraph_format.space_before = Pt(36)
    r = p2.add_run("External Examiner: ........................................")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(10.5)

    c3 = tbl.cell(1, 1)
    p3 = c3.paragraphs[0]
    p3.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p3.paragraph_format.space_before = Pt(36)
    r = p3.add_run("Internal Examiner: .........................................")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(10.5)

def add_declaration_page(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(20)
    r = p.add_run("DECLARATION")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(15)
    r.font.bold = True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(24)
    p.paragraph_format.line_spacing = 1.3
    r = p.add_run("I, ")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r = p.add_run("POOJA R")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True
    r = p.add_run(", student of Fifth semester BCA, Seshadripuram College, bearing USN ")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r = p.add_run("U18GH24S0163")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True
    r = p.add_run(' hereby declare that the project entitled "STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM" has been carried out by me under the supervision of Internal Guide Mrs. TEJASVINI K, Assistant Professor and submitted in partial fulfillment of the requirements for the award of the Degree of Bachelor of Computer Applications by the Dr. Manmohan Singh Bengaluru City University during the academic year 2026-27. This report has not been submitted to any other Organization/University for any award of degree or certificate.')
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)

    # Name and Signature (Right aligned)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(48)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("Name:       POOJA R")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(24)
    r = p.add_run("Signature:  ____________________")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)

def add_acknowledgement_page(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("ACKNOWLEDGEMENT")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(15)
    r.font.bold = True

    ack_paragraphs = [
        "I take this opportunity to first express my heartfelt gratitude to God for providing me with the strength, wisdom, and perseverance to successfully complete my project and this report.",
        "I would also like to sincerely thank my parents for their constant support, encouragement, and belief in me throughout this journey. Their guidance and motivation have been a strong foundation for my achievements.",
        "First and foremost, I am extremely thankful to Maj Dr. Anandappa I, Principal, Seshadripuram College, for providing me with the platform and encouragement to take up this project as part of my academic curriculum.",
        "I extend my heartfelt thanks to Prof. Rajeswari V, Head of the Department of Computer Science, for her constant support, motivation, and for facilitating a smooth academic environment.",
        "I would also like to express my deep appreciation to my project guide Mrs. TEJASVINI K, Assistant Professor, for her invaluable guidance, continuous feedback, and encouragement throughout the course of the project. Her insights and support played a crucial role in successfully completing this experience.",
        "Lastly, I thank all faculty members of the Department of Computer Science and my peers for their cooperation, suggestions, and encouragement."
    ]

    for text in ack_paragraphs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(text)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(11)

    # Signature block (Right aligned)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(30)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("POOJA R\n")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11.5)
    r.font.bold = True
    r = p.add_run("U18GH24S0163")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(11)

def add_abstract_page(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("ABSTRACT")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(15)
    r.font.bold = True

    abs_paragraphs = [
        "The Student Project Finder & Originality Checker is a secure, full-stack web-based platform designed to streamline student project discovery, automate conceptual originality verification, and assemble balanced project teams for Seshadripuram College and institutions affiliated with Dr. Manmohan Singh Bengaluru City University. The platform directly replaces fragmented departmental spreadsheets, informal social messaging coordination, and unverified project synopses with a centralized, verified digital repository.",
        "The system is implemented using Python 3.12 and the Flask web framework, backed by a resilient dual-persistence engine utilizing MySQL Community Server 8.0 with an automated, zero-configuration SQLite3 local storage fallback (student_project_finder.sqlite). The core application provides five functional modules: a Canonical Skill Profile Builder capturing student competencies into a normalized relational matrix; a Dual-Role Authentication Gateway; an Algorithmic Teammate Matchmaker ranking candidates via mathematical skill overlap ratio; a Repository & External Originality Checker computing Jaccard Word-Token Similarity on non-stopword tokens against both college projects and public GitHub repositories with prominent academic integrity disclaimers; and a Lightweight Team Kanban Workspace tracking milestone task progression (to_do, in_progress, completed) with team finalization and portfolio publishing.",
        "To safeguard academic integrity, the platform strictly enforces a Zero-Source-Code Exposure Policy (no code uploads, no code viewing, and no code downloads), allowing students to discover conceptual architectures, problem statements, and technology stacks without enabling code plagiarism. Submissions and team invitations are governed with atomic transactional safety.",
        "The frontend is developed using responsive semantic HTML5, custom responsive CSS3 utilizing a Deep Indigo design architecture, and Vanilla JavaScript, communicating with the backend via secure HTTP requests with CSRF protection. Comprehensive automated testing across 26 unit and integration test suites (17 functional module suites and 9 role-isolation suites) validated 100% operational reliability across all modules, achieving zero ID collisions, zero code leaks, and 100% test pass rate."
    ]

    for text in abs_paragraphs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(text)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(11)

def parse_markdown_and_build_doc(md_text, output_docx_path):
    doc = docx.Document()
    
    # Page setup: Standard A4 with 1-inch margins
    for section in doc.sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    # Normal Style: Times New Roman, 11pt, Justified
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Times New Roman'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(32, 34, 56)

    # 1. OUTER COVER PAGE
    add_cover_page(doc)
    doc.add_page_break()

    # 2. INNER COVER PAGE
    add_cover_page(doc)
    doc.add_page_break()

    # 3. CERTIFICATE
    add_certificate_page(doc)
    doc.add_page_break()

    # 4. DECLARATION
    add_declaration_page(doc)
    doc.add_page_break()

    # 5. ACKNOWLEDGEMENT
    add_acknowledgement_page(doc)
    doc.add_page_break()

    # 6. ABSTRACT
    add_abstract_page(doc)
    doc.add_page_break()

    # Parse remaining body starting from TABLE OF CONTENTS
    toc_marker = "## TABLE OF CONTENTS"
    if toc_marker in md_text:
        body_text = md_text[md_text.index(toc_marker):]
    else:
        body_text = md_text

    lines = body_text.split('\n')
    i = 0
    in_code_block = False
    code_lines = []
    in_table = False
    table_lines = []

    PAGE_BREAK_HEADINGS = {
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
        set_table_borders(tbl, "B0B0B0", "4", "single")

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
                set_cell_margins(cell, top=100, bottom=100, left=130, right=130)
                
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.15

                # Alignments for table columns
                if col_idx == 0 or (cols > 2 and col_idx == cols - 1):
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                
                if is_header:
                    set_cell_shading(cell, "29265B")
                    for run in p.runs:
                        run.font.name = 'Times New Roman'
                        run.font.size = Pt(10)
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
                else:
                    if row_idx % 2 == 1:
                        set_cell_shading(cell, "F7F8FC")
                    for run in p.runs:
                        run.font.name = 'Times New Roman'
                        run.font.size = Pt(9.5)
                        run.font.color.rgb = RGBColor(32, 34, 56)

        doc.add_paragraph()

    def flush_code(lines_to_flush):
        if not lines_to_flush:
            return
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        set_cell_shading(cell, "F4F5FA")
        set_cell_margins(cell, top=120, bottom=120, left=160, right=160)
        set_table_borders(tbl, "D0D4E4", "6", "single")

        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.05
        
        full_code = '\n'.join(lines_to_flush)
        run = p.add_run(full_code)
        run.font.name = 'Consolas'
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(41, 38, 91)
        doc.add_paragraph()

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
            h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            h.paragraph_format.space_before = Pt(18)
            h.paragraph_format.space_after = Pt(4)
            run = h.add_run(stripped[2:])
            run.font.name = 'Times New Roman'
            run.font.size = Pt(18)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
            i += 1
            continue

        clean_heading_title = stripped.lstrip('#').strip().upper()
        if clean_heading_title in PAGE_BREAK_HEADINGS:
            doc.add_page_break()
            h = doc.add_heading(level=2)
            h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(12)
            run = h.add_run(clean_heading_title)
            run.font.name = 'Times New Roman'
            run.font.size = Pt(15)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
            i += 1
            continue

        # Other Headings
        if stripped.startswith('## '):
            h = doc.add_heading(level=2)
            # If it's chapter title subtitle (like "## INTRODUCTION" or "## LITERATURE SURVEY")
            if any(stripped[3:].upper().startswith(k) for k in ["INTRODUCTION", "LITERATURE SURVEY", "SOFTWARE REQUIREMENTS", "SYSTEM DESIGN", "DETAILED DESIGN", "IMPLEMENTATION", "SOFTWARE TESTING", "CONCLUSION", "FUTURE ENHANCEMENTS", "BIBLIOGRAPHY", "USER MANUAL", "TEST EXECUTION"]):
                h.alignment = WD_ALIGN_PARAGRAPH.CENTER
                h.paragraph_format.space_before = Pt(2)
                h.paragraph_format.space_after = Pt(14)
                run = h.add_run(stripped[3:])
                run.font.name = 'Times New Roman'
                run.font.size = Pt(15)
                run.font.bold = True
                run.font.color.rgb = RGBColor(41, 38, 91)
            else:
                h.alignment = WD_ALIGN_PARAGRAPH.LEFT
                h.paragraph_format.space_before = Pt(12)
                h.paragraph_format.space_after = Pt(6)
                run = h.add_run(stripped[3:])
                run.font.name = 'Times New Roman'
                run.font.size = Pt(14)
                run.font.bold = True
                run.font.color.rgb = RGBColor(73, 69, 154)
        elif stripped.startswith('### '):
            h = doc.add_heading(level=3)
            h.alignment = WD_ALIGN_PARAGRAPH.LEFT
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(4)
            run = h.add_run(stripped[4:])
            run.font.name = 'Times New Roman'
            run.font.size = Pt(12.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor(32, 34, 56)
        elif stripped.startswith('#### '):
            h = doc.add_heading(level=4)
            h.alignment = WD_ALIGN_PARAGRAPH.LEFT
            h.paragraph_format.space_before = Pt(8)
            h.paragraph_format.space_after = Pt(2)
            run = h.add_run(stripped[5:])
            run.font.name = 'Times New Roman'
            run.font.size = Pt(11.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor(41, 38, 91)
        elif stripped.startswith('- ') or stripped.startswith('* '):
            p = doc.add_paragraph(style='List Bullet')
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            content = stripped[2:]
            parts = re.split(r'(\*\*.*?\*\*)', content)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.name = 'Times New Roman'
                    r.bold = True
                else:
                    r = p.add_run(part)
                    r.font.name = 'Times New Roman'
        elif re.match(r'^\d+\.\s', stripped):
            p = doc.add_paragraph(style='List Number')
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            content = re.sub(r'^\d+\.\s', '', stripped)
            parts = re.split(r'(\*\*.*?\*\*)', content)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.name = 'Times New Roman'
                    r.bold = True
                else:
                    r = p.add_run(part)
                    r.font.name = 'Times New Roman'
        else:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.2
            parts = re.split(r'(\*\*.*?\*\*)', stripped)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    r = p.add_run(part[2:-2])
                    r.font.name = 'Times New Roman'
                    r.bold = True
                elif part.startswith('*') and part.endswith('*'):
                    r = p.add_run(part[1:-1])
                    r.font.name = 'Times New Roman'
                    r.italic = True
                else:
                    r = p.add_run(part)
                    r.font.name = 'Times New Roman'

        i += 1

    if in_table:
        flush_table(table_lines)
    if in_code_block:
        flush_code(code_lines)

    doc.save(output_docx_path)
    print(f"[+] Perfectly aligned DOCX successfully generated: {output_docx_path}")

def main():
    print("[*] Assembling markdown with exact alignment...")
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
    print(f"[+] Markdown saved: {md_output_path}")

    # Generate document to a fresh staging file first to avoid Word file lock
    staging_docx_path = r"C:\Users\KITS\Desktop\pooja\POOJA_PROJECT_REPORT_UPDATED.docx"
    print("[*] Generating Word DOCX with exact academic alignments & logos...")
    parse_markdown_and_build_doc(full_md, staging_docx_path)

    # Save to primary locations
    targets = [
        r"C:\Users\KITS\Desktop\pooja\POOJA_PROJECT_REPORT_FINAL.docx",
        r"C:\Users\KITS\Desktop\POOJA_PROJECT_REPORT_FINAL.docx",
        r"C:\Users\KITS\Desktop\POOJA_PROJECT_REPORT.docx",
        r"C:\Users\KITS\Desktop\pooja\PROJECT_REPORT.docx"
    ]

    for t in targets:
        try:
            shutil.copyfile(staging_docx_path, t)
            print(f"[+] Updated file: {t}")
        except PermissionError:
            print(f"[-] Note: {t} is currently open in Word. Updated copy saved at {staging_docx_path}.")

    # Update artifact copy if directory exists
    artifact_path = r"C:\Users\KITS\.gemini\antigravity\brain\3b5cfc5c-c6c4-46c4-817b-9b7b1f68b6ef\PROJECT_REPORT.md"
    if os.path.exists(os.path.dirname(artifact_path)):
        shutil.copyfile(md_output_path, artifact_path)
        print(f"[+] Artifact updated: {artifact_path}")
    print("[+] All deliverables completed with identical alignments!")

if __name__ == "__main__":
    main()

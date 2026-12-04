"""
Script to convert COS Analysis Project Documentation from Markdown to Word format.
"""

import re
import sys
import os

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    DOCX_AVAILABLE = True
except ImportError:
    print("⚠️  python-docx not installed. Installing...")
    try:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx"])
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        DOCX_AVAILABLE = True
        print("✅ python-docx installed successfully")
    except Exception as e:
        print(f"❌ Error installing python-docx: {e}")
        print("Please install manually: pip install python-docx")
        DOCX_AVAILABLE = False
        sys.exit(1)
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

def add_hyperlink(paragraph, text, url):
    """Add a hyperlink to a paragraph."""
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), r_id)
    
    new_run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    
    # Set hyperlink style
    c = OxmlElement('w:color')
    c.set(qn('w:val'), '0563C1')
    rPr.append(c)
    
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rPr.append(u)
    
    new_run.append(rPr)
    new_run.text = text
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    
    return hyperlink

def parse_markdown_to_word(md_file_path, docx_file_path):
    """Convert markdown file to Word document."""
    
    # Read markdown file
    with open(md_file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Create Word document
    doc = Document()
    
    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    
    lines = content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        # Skip empty lines
        if not line:
            i += 1
            continue
        
        # Handle headers
        if line.startswith('# '):
            # H1
            p = doc.add_heading(line[2:], level=1)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            i += 1
        elif line.startswith('## '):
            # H2
            p = doc.add_heading(line[3:], level=2)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            i += 1
        elif line.startswith('### '):
            # H3
            p = doc.add_heading(line[4:], level=3)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            i += 1
        elif line.startswith('#### '):
            # H4
            p = doc.add_heading(line[5:], level=4)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            i += 1
        elif line.startswith('---'):
            # Horizontal rule - add a paragraph with border
            p = doc.add_paragraph()
            p_format = p.paragraph_format
            p_format.space_after = Pt(12)
            p_format.space_before = Pt(12)
            i += 1
        elif line.startswith('```'):
            # Code block
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1  # Skip closing ```
            
            # Add code block as formatted text
            p = doc.add_paragraph()
            p_format = p.paragraph_format
            p_format.left_indent = Inches(0.5)
            p_format.space_after = Pt(6)
            run = p.add_run('\n'.join(code_lines))
            run.font.name = 'Consolas'
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0, 0, 0)
        elif line.startswith('- ') or line.startswith('* '):
            # Bullet list
            bullet_text = line[2:].strip()
            p = doc.add_paragraph(bullet_text, style='List Bullet')
            i += 1
        elif line.startswith('1. ') or re.match(r'^\d+\. ', line):
            # Numbered list
            numbered_text = re.sub(r'^\d+\. ', '', line)
            p = doc.add_paragraph(numbered_text, style='List Number')
            i += 1
        elif line.startswith('|'):
            # Table - collect all table rows
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                table_lines.append(lines[i].strip())
                i += 1
            
            # Parse table
            if len(table_lines) >= 2:
                # Skip separator row (second row with ---)
                headers = [cell.strip() for cell in table_lines[0].split('|') if cell.strip()]
                if len(headers) > 0:
                    table = doc.add_table(rows=1, cols=len(headers))
                    table.style = 'Light Grid Accent 1'
                    
                    # Add header row
                    header_cells = table.rows[0].cells
                    for j, header in enumerate(headers):
                        header_cells[j].text = header
                        header_cells[j].paragraphs[0].runs[0].font.bold = True
                    
                    # Add data rows
                    for row_line in table_lines[2:]:  # Skip header and separator
                        cells = [cell.strip() for cell in row_line.split('|') if cell.strip()]
                        if len(cells) == len(headers):
                            row = table.add_row()
                            for j, cell in enumerate(cells):
                                row.cells[j].text = cell
        else:
            # Regular paragraph
            # Process inline formatting
            paragraph_text = line
            
            # Handle bold (**text**)
            paragraph_text = re.sub(r'\*\*(.*?)\*\*', r'\1', paragraph_text)
            
            # Handle code (`text`)
            paragraph_text = re.sub(r'`([^`]+)`', r'\1', paragraph_text)
            
            # Handle links [text](url)
            links = re.findall(r'\[([^\]]+)\]\(([^\)]+)\)', paragraph_text)
            if links:
                p = doc.add_paragraph()
                parts = re.split(r'\[([^\]]+)\]\(([^\)]+)\)', paragraph_text)
                for part in parts:
                    if part in [link[0] for link in links]:
                        # This is link text, find the URL
                        for link_text, link_url in links:
                            if part == link_text:
                                add_hyperlink(p, link_text, link_url)
                                break
                    else:
                        if part.strip():
                            p.add_run(part)
            else:
                p = doc.add_paragraph(paragraph_text)
            
            # Make bold text bold
            for run in p.runs:
                if '**' in run.text:
                    # Split and make parts bold
                    parts = re.split(r'(\*\*.*?\*\*)', run.text)
                    run.text = ''
                    for part in parts:
                        if part.startswith('**') and part.endswith('**'):
                            bold_run = p.add_run(part[2:-2])
                            bold_run.bold = True
                        elif part:
                            p.add_run(part)
                    # Remove original run if we've added new ones
                    if parts:
                        p._p.remove(run._r)
            
            i += 1
    
    # Save document
    doc.save(docx_file_path)
    print(f"✅ Successfully converted {md_file_path} to {docx_file_path}")

if __name__ == "__main__":
    import os
    from datetime import datetime
    
    # File paths
    md_file = r"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_PROJECT_DOCUMENTATION.md"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    docx_file = rf"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_PROJECT_DOCUMENTATION_{timestamp}.docx"
    
    if os.path.exists(md_file):
        parse_markdown_to_word(md_file, docx_file)
        print(f"\n📄 Word document saved to: {docx_file}")
    else:
        print(f"❌ Error: Markdown file not found: {md_file}")

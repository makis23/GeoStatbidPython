"""
Simple script to convert the simplified COS documentation to Word format.
"""

import re
from datetime import datetime

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    DOCX_AVAILABLE = True
except ImportError:
    print("Installing python-docx...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx", "-q"])
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    DOCX_AVAILABLE = True

def convert_md_to_word(md_file, docx_file):
    """Convert simplified markdown to Word document."""
    
    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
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
        
        if not line:
            i += 1
            continue
        
        # Headers
        if line.startswith('# '):
            doc.add_heading(line[2:], level=1)
            i += 1
        elif line.startswith('## '):
            doc.add_heading(line[3:], level=2)
            i += 1
        elif line.startswith('### '):
            doc.add_heading(line[3:], level=3)
            i += 1
        elif line.startswith('---'):
            p = doc.add_paragraph()
            p_format = p.paragraph_format
            p_format.space_after = Pt(12)
            i += 1
        elif line.startswith('```'):
            # Code block
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1
            
            p = doc.add_paragraph()
            p_format = p.paragraph_format
            p_format.left_indent = Inches(0.5)
            p_format.space_after = Pt(6)
            run = p.add_run('\n'.join(code_lines))
            run.font.name = 'Consolas'
            run.font.size = Pt(9)
        elif line.startswith('- ') or line.startswith('* '):
            text = line[2:].strip()
            # Remove markdown formatting
            text = text.replace('**', '')
            text = text.replace('`', '')
            doc.add_paragraph(text, style='List Bullet')
            i += 1
        elif re.match(r'^\d+\. ', line):
            text = re.sub(r'^\d+\. ', '', line)
            text = text.replace('**', '')
            text = text.replace('`', '')
            doc.add_paragraph(text, style='List Number')
            i += 1
        else:
            # Regular paragraph
            text = line
            # Remove markdown formatting but keep structure
            text = text.replace('**', '')
            text = text.replace('`', '')
            text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)  # Remove links, keep text
            
            p = doc.add_paragraph()
            
            # Handle bold text (simple approach)
            parts = re.split(r'(\*\*.*?\*\*)', text)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    run = p.add_run(part[2:-2])
                    run.bold = True
                elif part:
                    p.add_run(part)
            
            i += 1
    
    doc.save(docx_file)
    print(f"✅ Successfully converted to: {docx_file}")

if __name__ == "__main__":
    md_file = r"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_SIMPLE_DOCUMENTATION.md"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    docx_file = rf"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_SIMPLE_DOCUMENTATION_{timestamp}.docx"
    
    import os
    if os.path.exists(md_file):
        convert_md_to_word(md_file, docx_file)
        print(f"\n📄 Word document saved!")
    else:
        print(f"❌ Error: File not found: {md_file}")

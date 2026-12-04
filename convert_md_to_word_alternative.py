"""
Alternative script to convert Markdown to Word using pypandoc (if available)
or providing instructions for manual conversion.
"""

import os
import sys
from datetime import datetime

def convert_with_pypandoc(md_file, docx_file):
    """Try to convert using pypandoc."""
    try:
        import pypandoc
        pypandoc.convert_file(md_file, 'docx', outputfile=docx_file)
        print(f"✅ Successfully converted using pypandoc: {docx_file}")
        return True
    except ImportError:
        print("⚠️  pypandoc not installed")
        return False
    except Exception as e:
        print(f"❌ Error with pypandoc: {e}")
        return False

def convert_with_docx(md_file, docx_file):
    """Convert using python-docx (manual parsing)."""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        
        # Read markdown
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        doc = Document()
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
            elif line.startswith('#### '):
                doc.add_heading(line[4:], level=4)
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
                run = p.add_run('\n'.join(code_lines))
                run.font.name = 'Consolas'
                run.font.size = Pt(9)
            elif line.startswith('- ') or line.startswith('* '):
                doc.add_paragraph(line[2:].strip(), style='List Bullet')
                i += 1
            elif line.startswith('|'):
                # Table - simplified handling
                table_lines = []
                while i < len(lines) and lines[i].strip().startswith('|'):
                    table_lines.append(lines[i].strip())
                    i += 1
                
                if len(table_lines) >= 2:
                    headers = [cell.strip() for cell in table_lines[0].split('|') if cell.strip()]
                    if len(headers) > 0:
                        table = doc.add_table(rows=1, cols=len(headers))
                        table.style = 'Light Grid Accent 1'
                        
                        header_cells = table.rows[0].cells
                        for j, header in enumerate(headers):
                            header_cells[j].text = header
                            header_cells[j].paragraphs[0].runs[0].font.bold = True
                        
                        for row_line in table_lines[2:]:
                            cells = [cell.strip() for cell in row_line.split('|') if cell.strip()]
                            if len(cells) == len(headers):
                                row = table.add_row()
                                for j, cell in enumerate(cells):
                                    row.cells[j].text = cell
            else:
                # Regular paragraph - remove markdown formatting
                text = line
                text = text.replace('**', '')  # Remove bold markers
                text = text.replace('`', '')   # Remove code markers
                # Remove links but keep text
                text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
                doc.add_paragraph(text)
                i += 1
        
        doc.save(docx_file)
        print(f"✅ Successfully converted using python-docx: {docx_file}")
        return True
    except ImportError:
        print("⚠️  python-docx not installed")
        return False
    except Exception as e:
        print(f"❌ Error with python-docx: {e}")
        return False

if __name__ == "__main__":
    import re
    
    md_file = r"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_PROJECT_DOCUMENTATION.md"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    docx_file = rf"C:\Users\User\Documents\GeoStatbidPython\COS_ANALYSIS_PROJECT_DOCUMENTATION_{timestamp}.docx"
    
    if not os.path.exists(md_file):
        print(f"❌ Error: Markdown file not found: {md_file}")
        sys.exit(1)
    
    # Try pypandoc first (best quality)
    if convert_with_pypandoc(md_file, docx_file):
        print(f"\n📄 Word document saved to: {docx_file}")
    # Fall back to python-docx
    elif convert_with_docx(md_file, docx_file):
        print(f"\n📄 Word document saved to: {docx_file}")
    else:
        print("\n❌ Could not convert. Please install one of:")
        print("   pip install pypandoc  (requires pandoc installed)")
        print("   pip install python-docx")
        print("\nOr use an online converter or Word's built-in import feature.")

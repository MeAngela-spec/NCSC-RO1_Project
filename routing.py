"""Fill NCSC routing sheets with consistent document text and compact batch rows."""
import copy
import io
import math
import textwrap
from datetime import datetime
from zipfile import ZipFile
from lxml import etree

NS = {"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W = "{"+NS["w"]+"}"
FONT = "Arial"
FONT_SIZE = "20"  # OOXML half points: 10 pt for every filled field.
ROW_BUDGET = 330  # Leave room for the original letterhead, table headings and complete action legend.

def printed_date(value):
    text = str(value or "")
    for format in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, format).strftime("%d %b\n%Y")
        except ValueError:
            pass
    return text


def put_cell(cell, value, bold=False, align=None):
    """Replace cell content, retaining cell geometry and setting a common font."""
    paragraphs = cell.findall("w:p", NS)
    paragraph = paragraphs[0] if paragraphs else etree.SubElement(cell, W+"p")
    prior = cell.find(".//w:rPr", NS)
    props = copy.deepcopy(prior) if prior is not None else etree.Element(W+"rPr")
    for other in paragraphs[1:]:
        cell.remove(other)
    for child in list(paragraph):
        if child.tag != W+"pPr":
            paragraph.remove(child)
    pprops = paragraph.find("w:pPr", NS)
    if pprops is None:
        pprops = etree.Element(W+"pPr")
        paragraph.insert(0, pprops)
    spacing = pprops.find("w:spacing", NS)
    if spacing is None:
        spacing = etree.SubElement(pprops, W+"spacing")
    for key, val in {"before":"0", "after":"0", "line":"240", "lineRule":"auto"}.items():
        spacing.set(W+key, val)
    snap = pprops.find("w:snapToGrid",NS)
    if snap is None:
        snap=etree.SubElement(pprops,W+"snapToGrid")
    snap.set(W+"val","0")
    if align:
        justify = pprops.find("w:jc", NS)
        if justify is None:
            justify = etree.SubElement(pprops, W+"jc")
        justify.set(W+"val", align)
    for key in ("rFonts", "sz", "szCs", "b", "bCs", "color"):
        for old in props.findall("w:"+key, NS):
            props.remove(old)
    fonts = etree.SubElement(props, W+"rFonts")
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(W+key, FONT)
    for key in ("sz", "szCs"):
        etree.SubElement(props, W+key).set(W+"val", FONT_SIZE)
    for key in ("b", "bCs"):
        etree.SubElement(props, W+key).set(W+"val", "1" if bold else "0")
    etree.SubElement(props, W+"color").set(W+"val", "000000")
    run = etree.SubElement(paragraph, W+"r")
    run.append(props)
    for index, line in enumerate(str(value or "").split("\n")):
        if index:
            etree.SubElement(run, W+"br")
        text = etree.SubElement(run, W+"t")
        text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        text.text = line


def _height(values, widths):
    return 36  # The supplied template uses eleven 720-twip (36 pt) routing rows.

def _row_parts(values, widths):
    """Continue long text in later routing rows at the original font and row height."""
    wrapped = [[part for line in value.split("\n") for part in
                (textwrap.wrap(line,width=max(4,int((width-8)/5.5)),replace_whitespace=False,
                               drop_whitespace=False) or [""])] for value,width in zip(values,widths)]
    for offset in range(0,max(map(len,wrapped)),2):
        yield ["\n".join(lines[offset:offset+2]) if len(lines)>2 else
               values[index] if index!=5 or offset==0 else ""
               for index,lines in enumerate(wrapped)]

def format_row(row, values, widths):
    props = row.find("w:trPr",NS)
    if props is None:
        props=etree.Element(W+"trPr");row.insert(0,props)
    height = props.find("w:trHeight",NS)
    if height is None:
        height=etree.SubElement(props,W+"trHeight")
    height.set(W+"val",str(int(_height(values,widths)*20)))
    height.set(W+"hRule","exact")
    if props.find("w:cantSplit",NS) is None:
        etree.SubElement(props,W+"cantSplit")
    for cell,text in zip(row.findall("w:tc",NS),values):
        put_cell(cell,text,align="center")
        cell_props=cell.find("w:tcPr",NS)
        valign=cell_props.find("w:vAlign",NS)
        if valign is None:
            valign=etree.SubElement(cell_props,W+"vAlign")
        valign.set(W+"val","center")
        margins=cell_props.find("w:tcMar",NS)
        if margins is None:
            margins=etree.SubElement(cell_props,W+"tcMar")
        for side in ("top","bottom","left","right"):
            item=margins.find("w:"+side,NS)
            if item is None:
                item=etree.SubElement(margins,W+side)
            item.set(W+"w","80");item.set(W+"type","dxa")


def combined_sheet(template, rows, subject="SELECTED DOCUMENTS", reference=None):
    """Fill complete copies of the original grid, including its handwriting rows."""
    with ZipFile(template) as source:
        root=etree.fromstring(source.read("word/document.xml"))
        body=root.find("w:body",NS)
        original=[copy.deepcopy(child) for child in body if child.tag!=W+"sectPr"]
        section=body.find("w:sectPr",NS)
        table=[child for child in original if child.tag==W+"tbl"][1]
        models=table.findall("w:tr",NS)[2:]
        widths=[int(cell.find("w:tcPr/w:tcW",NS).get(W+"w"))/20 for cell in models[0].findall("w:tc",NS)]
        header_cells=[child for child in original if child.tag==W+'tbl'][0].findall('w:tr',NS)[1].findall('w:tc',NS)
        ref_width=int(header_cells[1].find('w:tcPr/w:tcW',NS).get(W+'w'))/20
        ref_characters=max(8,int((ref_width-8)/5.5))
        def header_lines(refs):
            return sum(max(1,math.ceil((len(ref)+(7 if i==0 else 0))/ref_characters)) for i,ref in enumerate(refs))
        pages,current,references=[],[],[]
        print_time=datetime.now().strftime("%I:%M %p")
        physical_rows=0
        for entry in rows:
            row={**entry,'time':str(entry.get('time') or print_time)}
            ref=str(entry.get('reference') or reference or '')
            values=[str(row.get(key,"") or '') for key in ("from","sign","to","date","time","note","received")]
            for fields in _row_parts(values,widths):
                physical_rows+=1
                if physical_rows>500:raise ValueError('This printout exceeds 500 physical routing rows. Shorten remarks or print fewer documents at a time.')
                if len(current)>=len(models) or (current and ref and ref not in references and (len(references)>=4 or header_lines(references+[ref])>3)):
                    pages.append((current,references));current,references=[],[]
                if ref and header_lines([ref])>3:raise ValueError('A source reference is too long for the slip header. Review the worksheet reference mapping.')
                current.append(fields)
                if ref and ref not in references:references.append(ref)
        if current:pages.append((current,references))
        if not pages:pages=[([],[])]
        for child in list(body):
            if child is not section:body.remove(child)
        for index,(values,refs) in enumerate(pages):
            page=[copy.deepcopy(child) for child in original]
            if index:
                if page[0].tag==W+'p':
                    props=page[0].find('w:pPr',NS)
                    if props is None:props=etree.Element(W+'pPr');page[0].insert(0,props)
                    if props.find('w:pageBreakBefore',NS) is None:etree.SubElement(props,W+'pageBreakBefore')
                else:
                    paragraph=etree.Element(W+'p');props=etree.SubElement(paragraph,W+'pPr')
                    etree.SubElement(props,W+'pageBreakBefore')
                    spacing=etree.SubElement(props,W+'spacing')
                    for key,value in {'before':'0','after':'0','line':'1','lineRule':'exact'}.items():spacing.set(W+key,value)
                    body.insert(body.index(section),paragraph)
            tables=[child for child in page if child.tag==W+"tbl"]
            heads=tables[0].findall("w:tr",NS)[1].findall("w:tc",NS)
            put_cell(heads[0],"SUBJECT  : "+subject,bold=True)
            put_cell(heads[1],"DRN  : "+(reference if reference is not None else "\n".join(refs)),bold=True)
            data_table=tables[1];existing=data_table.findall("w:tr",NS)
            for header in existing[:2]:
                props=header.find("w:trPr",NS)
                if props is None:props=etree.Element(W+"trPr");header.insert(0,props)
                if props.find("w:tblHeader",NS) is None:etree.SubElement(props,W+"tblHeader")
            for old in existing[2:]:data_table.remove(old)
            for row_index,model in enumerate(models):
                row=copy.deepcopy(model)
                format_row(row,values[row_index] if row_index<len(values) else [""]*7,widths)
                data_table.append(row)
            for child in page:body.insert(body.index(section),child)
        output=io.BytesIO()
        with ZipFile(output,"w") as destination:
            for info in source.infolist():
                destination.writestr(info,etree.tostring(root,xml_declaration=True,encoding="UTF-8",standalone=True)
                    if info.filename=="word/document.xml" else source.read(info.filename))
        return output.getvalue()

"""Helpers shared by the Review 1 document builders (python-docx on the SRM templates)."""
import copy, re
import docx
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

UP = "/mnt/user-data/uploads/"
OUT = "/home/claude/maintainiq/docs/review1/"
DIA = OUT + "diagrams/"
SHOT = "/home/claude/maintainiq/docs/screenshots/"
FONT = "Times New Roman"


def set_font(run, size=12, bold=None, italic=None, color=None, name=FONT):
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)
    run.font.size = Pt(size)
    if bold is not None: run.bold = bold
    if italic is not None: run.italic = italic
    if color: run.font.color.rgb = RGBColor.from_string(color)


def add_runs(p, text, size=12, bold=False, italic=False):
    """Text with **bold** and `code` markup."""
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not part: continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); set_font(r, size, True, italic)
        elif part.startswith("`"):
            r = p.add_run(part[1:-1]); set_font(r, size - 1, bold, italic, name="Courier New")
        else:
            r = p.add_run(part); set_font(r, size, bold, italic)


def clear_body(doc, keep=1):
    """Remove everything after the first `keep` body elements except sectPr."""
    body = doc.element.body
    kids = [k for k in body.iterchildren() if k.tag != qn("w:sectPr")]
    for k in kids[keep:]:
        body.remove(k)


def _bullet_numbering(doc):
    part = doc.part.numbering_part.element
    if part.xpath('//w:num[@w:numId="90"]'):
        return
    ab = OxmlElement("w:abstractNum"); ab.set(qn("w:abstractNumId"), "90")
    ml = OxmlElement("w:multiLevelType"); ml.set(qn("w:val"), "hybridMultilevel"); ab.append(ml)
    for lvl_i, (ch, left) in enumerate([("\u2022", 540), ("\u2013", 900)]):
        lvl = OxmlElement("w:lvl"); lvl.set(qn("w:ilvl"), str(lvl_i))
        for tag, val in (("w:start", "1"), ("w:numFmt", "bullet"), ("w:lvlText", ch), ("w:lvlJc", "left")):
            e = OxmlElement(tag); e.set(qn("w:val"), val); lvl.append(e)
        ppr = OxmlElement("w:pPr"); ind = OxmlElement("w:ind")
        ind.set(qn("w:left"), str(left)); ind.set(qn("w:hanging"), "270"); ppr.append(ind); lvl.append(ppr)
        rpr = OxmlElement("w:rPr"); rf = OxmlElement("w:rFonts")
        for a in ("w:ascii", "w:hAnsi", "w:cs"): rf.set(qn(a), FONT)
        rpr.append(rf); lvl.append(rpr)
        ab.append(lvl)
    first_num = part.find(qn("w:num"))
    if first_num is not None: first_num.addprevious(ab)
    else: part.append(ab)
    num = OxmlElement("w:num"); num.set(qn("w:numId"), "90")
    a = OxmlElement("w:abstractNumId"); a.set(qn("w:val"), "90"); num.append(a)
    part.append(num)


class Writer:
    def __init__(self, doc, width_twips=9026):
        self.doc = doc; self.W = width_twips
        _bullet_numbering(doc)
        self.fig = 0

    def _outline(self, p, lvl):
        ppr = p._p.get_or_add_pPr(); o = OxmlElement("w:outlineLvl"); o.set(qn("w:val"), str(lvl)); ppr.append(o)

    def title(self, text, size=16):
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text); set_font(r, size, True)
        p.paragraph_format.space_after = Pt(6)
        return p

    def h1(self, text):
        p = self.doc.add_paragraph(); r = p.add_run(text); set_font(r, 14, True)
        pf = p.paragraph_format; pf.space_before = Pt(14); pf.space_after = Pt(6); pf.keep_with_next = True
        self._outline(p, 0); return p

    def h2(self, text):
        p = self.doc.add_paragraph(); r = p.add_run(text); set_font(r, 12, True)
        pf = p.paragraph_format; pf.space_before = Pt(10); pf.space_after = Pt(4); pf.keep_with_next = True
        self._outline(p, 1); return p

    def h3(self, text):
        p = self.doc.add_paragraph(); r = p.add_run(text); set_font(r, 12, True, True)
        pf = p.paragraph_format; pf.space_before = Pt(6); pf.space_after = Pt(3); pf.keep_with_next = True
        return p

    def p(self, text, size=12, italic=False, align=None, after=6, bold=False, keep=False):
        p = self.doc.add_paragraph(); add_runs(p, text, size, bold, italic)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(0)
        if keep: p.paragraph_format.keep_with_next = True
        p.alignment = align if align is not None else WD_ALIGN_PARAGRAPH.JUSTIFY
        return p

    def bullets(self, items, size=12, level=0):
        for it in items:
            p = self.doc.add_paragraph(); add_runs(p, it, size)
            ppr = p._p.get_or_add_pPr(); n = OxmlElement("w:numPr")
            il = OxmlElement("w:ilvl"); il.set(qn("w:val"), str(level)); n.append(il)
            ni = OxmlElement("w:numId"); ni.set(qn("w:val"), "90"); n.append(ni); ppr.append(n)
            p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    def table(self, header, rows, widths, size=10.5, header_fill="E7E6E6", bold_first_col=False):
        t = self.doc.add_table(rows=0, cols=len(header))
        tbl = t._tbl; tblPr = tbl.tblPr
        for tag in ("w:tblStyle",):
            e = tblPr.find(qn(tag))
            if e is not None: tblPr.remove(e)
        b = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4")
            e.set(qn("w:space"), "0"); e.set(qn("w:color"), "808080"); b.append(e)
        tblPr.append(b)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        mar = OxmlElement("w:tblCellMar")
        for side, v in (("top", 30), ("left", 80), ("bottom", 30), ("right", 80)):
            e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
        tblPr.append(mar)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None: tw = OxmlElement("w:tblW"); tblPr.append(tw)
        tw.set(qn("w:w"), str(sum(widths))); tw.set(qn("w:type"), "dxa")
        order = ["tblStyle","tblpPr","tblOverlap","bidiVisual","tblStyleRowBandSize","tblStyleColBandSize","tblW","jc","tblCellSpacing","tblInd","tblBorders","shd","tblLayout","tblCellMar","tblLook","tblCaption","tblDescription"]
        kids = list(tblPr)
        for k in kids: tblPr.remove(k)
        kids.sort(key=lambda e: order.index(e.tag.split("}")[1]) if e.tag.split("}")[1] in order else 99)
        for k in kids: tblPr.append(k)
        grid = tbl.find(qn("w:tblGrid"))
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths): gc.set(qn("w:w"), str(w))

        def add_row(cells, head=False):
            r = t.add_row()
            if head:
                trpr = r._tr.get_or_add_trPr(); h = OxmlElement("w:tblHeader"); trpr.append(h)
            trpr = r._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trpr.append(cs)
            for i, (c, txt) in enumerate(zip(r.cells, cells)):
                c.width = Emu(widths[i] * 635)
                tcPr = c._tc.get_or_add_tcPr()
                tcw = tcPr.find(qn("w:tcW"))
                if tcw is None: tcw = OxmlElement("w:tcW"); tcPr.append(tcw)
                tcw.set(qn("w:w"), str(widths[i])); tcw.set(qn("w:type"), "dxa")
                if head:
                    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), header_fill); tcPr.append(sh)
                lines = txt if isinstance(txt, list) else str(txt).split("\n")
                first = True
                for ln in lines:
                    p = c.paragraphs[0] if first else c.add_paragraph(); first = False
                    add_runs(p, ln, size, bold=head or (bold_first_col and i == 0))
                    p.paragraph_format.space_after = Pt(1); p.paragraph_format.space_before = Pt(0)
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_row(header, True)
        for row in rows: add_row(row)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def figure(self, png, width_in, legend=None, caption=None):
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(png, width=Inches(width_in))
        if caption:
            c = self.p(caption, 10.5, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=4, keep=bool(legend))
        if legend:
            self.p("**Legend.** " + legend, 10.5, after=8)

    def page_break(self):
        from docx.enum.text import WD_BREAK
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

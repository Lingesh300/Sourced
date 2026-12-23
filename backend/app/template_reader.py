"""Short-lived worker. Never persist the reference or return its text."""
import io
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

GROUPS = (
    ("education", "academic background", "academic qualifications", "academics"),
    ("skills", "technical skills", "key skills", "core competencies", "technologies"),
    ("experience", "work experience", "professional experience", "internships", "employment history"),
    ("projects", "personal projects", "selected projects", "academic projects"),
    ("certificates", "certifications", "achievements", "achievements and certificates", "awards"),
)
HEADINGS = {name:i for i, group in enumerate(GROUPS) for name in group}


def word(data):
    from lxml import etree as xml
    ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    with ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        if (len(names)>200 or len(set(names))!=len(names) or '[Content_Types].xml' not in names
                or any('vbaproject' in n.lower() for n in names)):
            raise ValueError
        info = z.getinfo('word/document.xml')
        if info.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or info.flag_bits & 1:
            raise ValueError
        with z.open(info) as stream:
            body = stream.read(2_000_001)
        if len(body)>2_000_000:
            raise ValueError
    root = xml.fromstring(body, xml.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
    if root.getroottree().docinfo.doctype or root.tag!=ns+'document':
        raise ValueError
    for p in root.iter(ns+'p'):
        text = ''.join(t.text or '' for t in p.iter(ns+'t')).strip()
        if not text:
            continue
        def attr(tag, name='val'):
            node = p.find('.//'+ns+tag)
            return node.get(ns+name) if node is not None else None
        size = int(attr('sz') or 36)//2
        divider = {'single':'l', 'double':'d'}.get(attr('bottom'), 'b' if attr('shd','fill') else 'n')
        yield text, attr('jc')=='center', size, attr('color'), divider


def pdf(data):
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    with pdfium.PdfDocument(data) as doc:
        if not 1<=len(doc)<=6:
            raise ValueError
        for page in doc:
            tp = page.get_textpage()
            count = tp.count_chars()
            if count>24000:
                raise ValueError
            # Use actual character indices. Extracted Unicode offsets may differ.
            start = 0
            for i in range(count+1):
                if i<count and raw.FPDFText_GetUnicode(tp,i) not in (10,13):
                    continue
                first, start = start, i+1
                if first==i:
                    continue
                text = tp.get_text_range(first,i-first).strip()
                if not text:
                    continue
                x = tp.get_charbox(first)[0]
                end = tp.get_charbox(i-1)[2]
                centered = abs(x+end-page.get_width())<page.get_width()*.09
                size = round(raw.FPDFText_GetFontSize(tp,first))
                import ctypes
                rgba = [ctypes.c_uint() for _ in range(4)]
                color = None
                if raw.FPDFText_GetFillColor(tp,first,*[ctypes.byref(c) for c in rgba]):
                    color = ''.join('%02x'%c.value for c in rgba[:3])
                yield text, centered, size, color, 'l'
            tp.close()
            page.close()


def extract(data):
    if data.startswith(b'%PDF-'):
        rows = pdf(data)
    elif data.startswith(b'PK\x03\x04'):
        rows = word(data)
    else:
        raise ValueError
    order = []
    ink = '111111'
    for index, (text, centered, size, color, rule) in enumerate(rows):
        if index==0:
            align, points = int(centered), max(16,min(size,24))
        label = ' '.join(re.findall('[a-z]+',text.lower()))
        if label not in HEADINGS or HEADINGS[label] in order:
            continue
        if not order:
            divider = rule
            if color and re.fullmatch('[0-9a-fA-F]{6}',color):
                r,g,b = bytes.fromhex(color)
                if .21*r+.72*g+.07*b < 120:
                    ink = color.lower()
        order.append(HEADINGS[label])
    if len(order)<2:
        raise ValueError
    return f"ref1_{align}{points}{divider}_{ink}_" + ''.join(map(str,order))


if __name__=='__main__':
    try:
        if sys.platform.startswith('linux'):
            import resource
            resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
            resource.setrlimit(resource.RLIMIT_CPU,(5,5))
        print(extract(sys.stdin.buffer.read()))
    except Exception:
        sys.exit(1)

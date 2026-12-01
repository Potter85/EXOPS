"""Exercise real local PDF rendering without network or a PDF browser plug-in."""
import shutil
import struct
import unittest
import webops as w


def sample_pdf():
    objects=[
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Count 2 /Kids [3 0 R 4 0 R] >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 500] /Contents 5 0 R >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 500 400] /Contents 5 0 R >>',
        b'<< /Length 0 >>\nstream\n\nendstream',
    ]
    data=b'%PDF-1.4\n'; offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data+=str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
    xref=len(data);data+=b'xref\n0 6\n0000000000 65535 f \n'
    for off in offsets[1:]: data+=f'{off:010d} 00000 n \n'.encode()
    data+=b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+str(xref).encode()+b'\n%%EOF\n'
    return data

@unittest.skipUnless(shutil.which('pdfinfo') and shutil.which('pdftoppm'),'poppler-utils is unavailable')
class PdfRenderTests(unittest.TestCase):
    def test_pages_render_as_real_images(self):
        data=sample_pdf(); self.assertEqual(w.pdf_page_count(data),2)
        first=w.pdf_page_image(data,1); second=w.pdf_page_image(data,2)
        self.assertEqual(first[:8],b'\x89PNG\r\n\x1a\n');self.assertEqual(second[:8],b'\x89PNG\r\n\x1a\n')
        self.assertLess(struct.unpack('>II',first[16:24])[0],struct.unpack('>II',first[16:24])[1])
        self.assertGreater(struct.unpack('>II',second[16:24])[0],struct.unpack('>II',second[16:24])[1])
    def test_invalid_page_and_bad_document(self):
        with self.assertRaises(w.e.Error): w.pdf_page_image(sample_pdf(),0)
        with self.assertRaises(w.e.Error): w.pdf_page_count(b'not a PDF')
        with self.assertRaises(w.e.Error): w.pdf_page_image(sample_pdf(),3)

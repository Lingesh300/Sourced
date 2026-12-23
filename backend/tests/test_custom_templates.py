from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app
from app.documents import session
from app.resume import render_pdf


class CustomTemplates(TestCase):
    route = '/api/v1/resume-templates/custom'
    row = dict(candidate='Private Example',contact='private@example.invalid',
               lines=[dict(section=s,text='Confidential') for s in ['experience','projects','education']])

    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        app.dependency_overrides[session] = lambda: ('student','fixture')
        self.addCleanup(app.dependency_overrides.pop,session,None)
        beta = patch.dict('os.environ', TEMPLATE_BETA_USERS='student')
        beta.start()
        self.addCleanup(beta.stop)

    def test_import_reopen_and_render(self):
        for fmt in ('docx','pdf'):
            with self.subTest(fmt=fmt):
                source = render_pdf(self.row,fmt,'project-first')
                result = self.client.post(self.route,content=source)
                self.assertEqual(result.status_code,200,result.text)
                self.assertIn('no-store',result.headers['cache-control'])
                self.assertNotIn('private',result.text.lower())
                self.assertNotIn('Confidential',result.text)
                layout = result.json()
                self.assertEqual(layout['order'][:3], ['projects','experience','education'])
                self.assertTrue(layout['centered'])
                self.assertEqual(layout['name_size'],21)
                self.assertEqual(layout['accent'],'#284e36')
                key = layout['key']
                self.assertEqual(self.client.get(self.route,params=dict(key=key)).json()['layout'],layout)
                draft = dict(candidate='New Candidate', contact='', lines=[
                    dict(section=s,text='Original draft') for s in ('education','skills','projects')])
                pdf = PdfReader(BytesIO(render_pdf(draft,'pdf',key)))
                doc = Document(BytesIO(render_pdf(draft,'docx',key)))
                for text in (pdf.pages[0].extract_text(),' '.join(p.text for p in doc.paragraphs)):
                    self.assertLess(text.index('PROJECTS'),text.index('EDUCATION'))
                    self.assertIn('SKILLS',text)
                    self.assertIn('NEW CANDIDATE',text)
                    self.assertNotIn('Confidential',text)

    def test_access(self):
        app.dependency_overrides[session] = lambda: ('other','fixture')
        self.assertFalse(self.client.get(self.route).json()['allowed'])
        self.assertEqual(self.client.post(self.route,content=b'bad').status_code,403)
        with patch('app.resume.get_owned') as owned:
            path='/api/v1/drafts/11111111-1111-4111-8111-111111111111/'
            for method,suffix in [('get','preview.pdf'),('post','export.pdf'),('post','export.docx')]:
                response=self.client.request(method,path+suffix+'?template=ref1_118l_111111_01')
                self.assertEqual(response.status_code,403)
            owned.assert_not_called()
        app.dependency_overrides.pop(session)
        self.assertEqual(self.client.post(self.route,content=b'bad').status_code,401)

    def test_invalid_files(self):
        fake=BytesIO()
        with ZipFile(fake,'w') as z:
            z.writestr('[Content_Types].xml','')
            z.writestr('word/document.xml',b'X'*2000001)
        for content,status in [(b'other',415),(b'X'*3145729,413),(fake.getvalue(),422),
                               (b'%PDF-corrupt',422),(b'PK\x03\x04',422),
                               (render_pdf(dict(self.row,lines=[]),'pdf'),422)]:
            self.assertEqual(self.client.post(self.route,content=content).status_code,status)
        self.assertEqual(self.client.get(self.route,params={'key':'ref1_118l_222222_00'}).status_code,422)

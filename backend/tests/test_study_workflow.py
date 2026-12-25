"""Application workflow with a synthetic identity and in-memory storage."""
import json
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.documents import session
from app import jobs, resume

ID = '33333333-3333-4333-8333-333333333333'
DRAFT = '/api/v1/drafts/'+ID


class StudyFlow(TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.job = dict(id=ID, user_id='student', title='Developer', revision=1, kept=[ID],
                        description='Required: React and SQL\nPreferred: Java')
        self.row = {}
        self.exports = []
        self.enterContext(patch.object(jobs,'remote',return_value=[self.job]))
        self.enterContext(patch.object(resume,'all_rows',return_value=[]))
        self.enterContext(patch.object(resume,'facts',return_value={
            ID:dict(kind='Project',label='Planner',text='Planner (React)',formal_text='Planner (React)')}))
        self.enterContext(patch.object(resume,'remote',side_effect=self.store))
        app.dependency_overrides[session] = lambda: ('student','test')
        self.addCleanup(app.dependency_overrides.pop,session,None)

    def store(self,path,token,body=None,method=None,**kwargs):
        if path=='/auth/v1/user':
            return {}
        if path=='/rest/v1/resume_downloads':
            self.exports.append(json.loads(body))
            return []
        if body:
            if not self.row:
                self.row.update(id=ID,user_id='student',revision=0,approved=False)
            self.row.update(json.loads(body))
        return [self.row.copy()] if self.row else []

    def test_guidance(self):
        project=dict(id=ID,details=dict(title='Planner',tools=['React']),extracted=dict(tools=['React']),tier='Normal')
        pending=dict(id='pending',filename='Java.pdf',state='reading',category='Course completion')
        with patch.object(jobs,'all_rows',side_effect=[[project],[pending]]):
            view=jobs.matches(self.job,'test')
        gaps={r['name']:r for r in view['gaps']}
        self.assertNotIn('React',gaps)
        self.assertIn('pending certificate',gaps['Java']['direction'])
        self.assertIn('join',gaps['SQL']['direction'].lower())
        self.assertEqual(set(view['drills']),{'Java','SQL','React'})

    def test_approval_practice_exports(self):
        draft=self.client.post('/api/v1/jobs/'+ID+'/drafts').json()
        self.assertEqual(self.client.post(DRAFT+'/export.pdf').status_code,409)
        self.assertEqual(self.client.post(DRAFT+'/approve',json={'revision':0}).status_code,422)
        line=draft['lines'][0]
        payload=dict(candidate='Example Student',contact='',revision=0,lines=[
            dict(section='summary',text='I build React projects.'),
            dict(id=line['id'],section='projects',text=line['text'])])
        self.assertEqual(self.client.put(DRAFT,json=payload).status_code,200)
        self.assertEqual(self.client.post(DRAFT+'/approve',json={'revision':1}).status_code,200)
        data=self.client.get(DRAFT+'/practice?revision=2').json()
        self.assertIn(('SQL','JD only'),[(c['topic'],c['status']) for c in data['cards']])
        self.assertEqual(self.client.get(DRAFT+'/practice?revision=1').status_code,409)
        for fmt,header in [('pdf',b'%PDF'),('docx',b'PK')]:
            response=self.client.post(DRAFT+'/export.'+fmt)
            self.assertTrue(response.content.startswith(header),response.status_code)
        self.assertEqual(len(self.exports),2)

import json
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.documents import session
from app import interview as iv

ID='11111111-1111-4111-8111-111111111111'
PATH='/api/v1/drafts/'+ID+'/practice'
LINES=[dict(text='Java developer', section='summary'),
       dict(text='Nimir - React project',section='projects',supported=True)]
REVIEW=dict(observation='Clear example',improve='Explain the test',follow_up='How would it fail?')


class Practice(TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.addCleanup(self.client.close)
        app.dependency_overrides[session]=lambda:('student','private-token')
        self.addCleanup(app.dependency_overrides.pop,session,None)
        self.row=dict(user_id='student',job_id=ID,revision=2,approved=True,lines=LINES,
                      candidate='Private Student',contact='hidden@example.org')
        self.job=dict(user_id='student',description='Role at PrivateCorp requiring Java and SQL')
        self.enterContext(patch.object(iv,'get_owned',return_value=self.row))
        self.enterContext(patch.object(iv,'present',side_effect=lambda row,token:row))
        self.enterContext(patch.object(iv,'owned',return_value=self.job))
        self.enterContext(patch.dict('os.environ',INTERVIEW_BETA_USERS='student',
                                    INTERVIEW_CHAT_URL='https://fixture.invalid/v1/chat/completions',
                                    INTERVIEW_TOKEN='server-secret'))
        self.conn=self.enterContext(patch.object(iv.http.client,'HTTPSConnection')).return_value
        self.response=self.conn.getresponse.return_value
        self.response.status=200
        self.response.read.return_value=json.dumps({'choices':[{'message':{'content':json.dumps(REVIEW)}}]}).encode()
        self.enterContext(patch.object(iv,'recent',{}))

    def submit(self,**patches):
        data=dict(card='line-1',revision=2,consent=True,answer='I tested a failure. hidden@example.org')
        return self.client.post(PATH+'/feedback',json={**data,**patches})

    def test_plan(self):
        result=self.client.get(PATH+'?revision=2')
        self.assertEqual(result.status_code,200)
        self.assertIn('no-store',result.headers['cache-control'])
        cards=result.json()['cards']
        self.assertEqual(cards[0]['topic'],'Java')
        self.assertIn(('SQL','JD only'),[(c['topic'],c['status']) for c in cards])
        self.assertTrue(any('Nimir' in c['context'] for c in cards))
        self.assertFalse(any(c['topic']=='JavaScript' for c in cards))
        self.conn.request.assert_not_called()

    def test_privacy(self):
        result=self.submit()
        self.assertEqual(result.json(),REVIEW)
        payload=self.conn.request.call_args.args[2]
        for private in ['Nimir','PrivateCorp','Private Student','hidden@example.org','server-secret','private-token']:
            self.assertNotIn(private,payload)

    def test_access(self):
        self.assertEqual(self.submit(consent=False).status_code,403)
        self.assertEqual(self.submit(revision=1).status_code,409)
        self.assertEqual(self.submit(card='invented').status_code,404)
        with patch.dict('os.environ',INTERVIEW_BETA_USERS=''):
            self.assertEqual(self.submit().status_code,403)
            self.assertFalse(self.client.get(PATH+'?revision=2').json()['ai'])
        self.job['user_id']='another'
        self.assertEqual(self.submit().status_code,404)
        self.row['approved']=False
        self.assertEqual(self.submit().status_code,409)
        self.row['user_id']='another'
        self.assertEqual(self.submit().status_code,404)
        app.dependency_overrides.pop(session)
        self.assertEqual(self.submit().status_code,401)
        self.conn.request.assert_not_called()

    def test_provider_error_and_limit(self):
        self.response.read.return_value=b'not json'
        self.assertEqual(self.submit().status_code,503)
        self.response.status=503
        for _ in range(4):
            self.assertEqual(self.submit().status_code,503)
        self.assertEqual(self.submit().status_code,429)
        self.assertEqual(self.conn.request.call_count,5)

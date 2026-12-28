import os
import time
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import membership as m
from app.main import app
from app.documents import session
from app.custom_templates import permitted


class Monthly(TestCase):
    def setUp(self):
        self.client=TestClient(app)
        app.dependency_overrides[session]=lambda:('tester','stub')
        self.addCleanup(app.dependency_overrides.pop,session)
        self.addCleanup(self.client.close)
        self.enterContext(patch.dict(os.environ,VERCEL_ENV='preview',SOURCED_BILLING_MODE='test',
            BILLING_TEST_USERS='tester',RAZORPAY_KEY_ID='rzp_test_fixture',
            RAZORPAY_KEY_SECRET='fixture',RAZORPAY_MONTHLY_PLAN='plan_123'))
        self.account=self.enterContext(patch.object(m,'request_project',return_value={'user_metadata':{}}))
        self.api=self.enterContext(patch.object(m,'provider'))

    def test_closed(self):
        for config in [{'VERCEL_ENV':'production'},{'RAZORPAY_KEY_ID':'rzp_live_fixture'},
                       {'BILLING_TEST_USERS':'other'},{'SOURCED_BILLING_MODE':''}]:
            with patch.dict(os.environ,config):
                self.assertEqual(self.client.post('/api/v1/membership/checkout').status_code,403)
        self.api.assert_not_called()

    def test_monthly(self):
        self.api.side_effect=[dict(period='monthly',interval=1),dict(id='sub_1',short_url='https://rzp.io/test')]
        result=self.client.post('/api/v1/membership/checkout')
        self.assertEqual(result.json()['id'],'sub_1')
        self.assertNotIn('tester',str(self.api.call_args))

    def test_access(self):
        self.account.return_value={'user_metadata':{'sourced_test_subscription':'sub_1'}}
        subscription=dict(id='sub_1',plan_id='plan_123',status='active',paid_count=1,
                          current_start=time.time()-1,current_end=time.time()+100,notes=dict(account=m.owner('tester')))
        self.api.return_value=subscription
        self.assertTrue(permitted(('tester','stub')))
        for bad in [dict(current_end=1),dict(paid_count=0),dict(status='cancelled'),
                    dict(notes={'account':m.owner('other')}),dict(plan_id='plan_2')]:
            self.api.return_value={**subscription,**bad}
            self.assertFalse(permitted(('tester','stub')))

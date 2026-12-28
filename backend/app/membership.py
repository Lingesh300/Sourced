"""Web subscription sandbox. Never accept production keys or enable paid inference."""
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Response
from .documents import session
from .supabase_api import request_project

router = APIRouter(prefix="/api/v1/membership")


def enabled(uid):
    return (os.getenv("VERCEL_ENV") != "production"
            and os.getenv("SOURCED_BILLING_MODE") == "test"
            and uid in os.getenv("BILLING_TEST_USERS","").split(",")
            and bool(re.fullmatch(r"rzp_test_[A-Za-z0-9]+",os.getenv("RAZORPAY_KEY_ID","")))
            and bool(os.getenv("RAZORPAY_KEY_SECRET"))
            and bool(re.fullmatch(r"plan_[A-Za-z0-9]+",os.getenv("RAZORPAY_MONTHLY_PLAN",""))))


def provider(path, payload=None):
    key = os.environ["RAZORPAY_KEY_ID"]
    secret = os.environ["RAZORPAY_KEY_SECRET"]
    if not key.startswith("rzp_test_"):
        raise HTTPException(403, "Live checkout disabled.")
    auth = base64.b64encode(f"{key}:{secret}".encode()).decode()
    conn = http.client.HTTPSConnection("api.razorpay.com", timeout=8)
    try:
        conn.request("POST" if payload else "GET", "/v1/"+path,
                     json.dumps(payload) if payload else None,
                     {"Authorization":"Basic "+auth,"Content-Type":"application/json"})
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError
        data = json.loads(res.read(32768))
        if not isinstance(data,dict):
            raise ValueError
        return data
    except (OSError,ValueError,http.client.HTTPException):
        raise HTTPException(503,"Payment sandbox unavailable.") from None
    finally:
        conn.close()


def owner(uid):
    return hmac.new(os.environ["RAZORPAY_KEY_SECRET"].encode(),
                    ("sourced-test:"+uid).encode(),hashlib.sha256).hexdigest()


def active(identity):
    uid,token = identity
    if not enabled(uid):
        return False
    account = request_project("/auth/v1/user",token=token)
    # This reference is user-editable. The provider must confirm ownership and payment.
    ref = (account.get("user_metadata") or {}).get("sourced_test_subscription")
    if not isinstance(ref,str) or not re.fullmatch(r"sub_[A-Za-z0-9]+",ref):
        return False
    sub = provider("subscriptions/"+ref)
    return (sub.get("id")==ref and sub.get("plan_id")==os.environ["RAZORPAY_MONTHLY_PLAN"]
            and sub.get("status")=="active" and (sub.get("paid_count") or 0)>0
            and (sub.get("current_start") or 0)<=time.time()<(sub.get("current_end") or 0)
            and (sub.get("notes") or {}).get("account")==owner(uid))


@router.get("")
def status(response:Response, identity=Depends(session)):
    response.headers["Cache-Control"]="private, no-store"
    return {"sandbox":enabled(identity[0]),"active":active(identity)}


@router.post("/checkout")
def checkout(response:Response, identity=Depends(session)):
    response.headers["Cache-Control"]="private, no-store"
    if not enabled(identity[0]) or active(identity):
        raise HTTPException(403,"Test checkout unavailable.")
    plan = os.environ["RAZORPAY_MONTHLY_PLAN"]
    info = provider("plans/"+plan)
    if info.get("period")!="monthly" or info.get("interval")!=1:
        raise HTTPException(409,"Expected a monthly test plan.")
    result = provider("subscriptions",{"plan_id":plan,"total_count":12,"customer_notify":0,
                                      "notes":{"account":owner(identity[0])}})
    url = urlsplit(result.get("short_url") or "")
    if (url.scheme!="https" or url.netloc not in ("rzp.io","rzp.io.in","razorpay.com")
            or not re.fullmatch(r"sub_[A-Za-z0-9]+",result.get("id",""))):
        raise HTTPException(502,"Invalid test checkout.")
    return {"id":result["id"],"url":url.geturl()}

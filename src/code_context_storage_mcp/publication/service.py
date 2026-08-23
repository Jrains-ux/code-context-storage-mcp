import hashlib, json, time, uuid
from .contracts import PublishResult

def _validate(request):
    for key in ("run_id","repository_id","source_snapshot_id","source_version","target_type","target_ref","content","idempotency_key"):
        if not getattr(request,key): raise ValueError(f"{key} is required")

def publish_one(store, request, adapter, max_retries=3):
    _validate(request)
    existing=store.db.execute('SELECT * FROM publication_run WHERE target_type=? AND idempotency_key=?',(request.target_type,request.idempotency_key)).fetchone()
    digest=hashlib.sha256(request.content.encode()).hexdigest()
    if existing:
        row=store.dec(existing)
        if row.get("content_hash") and row["content_hash"] != digest: raise ValueError("IDEMPOTENCY_CONFLICT")
        if row["status"] in {"published","failed"} and not row.get("retryable"): return PublishResult(row["publish_run_id"],row["target_type"],row["status"],bool(row["retryable"]),row["retry_count"],row.get("external_request_id"),row.get("target_version"),row.get("error",{}).get("code") if row.get("error") else None,row.get("error",{}).get("message") if row.get("error") else None,request.idempotency_key)
        publish_id=row["publish_run_id"]; retry_count=row["retry_count"]
    else:
        publish_id="publish-"+uuid.uuid4().hex; retry_count=0
        with store.db:
            store.db.execute('''INSERT INTO publication_run (publish_run_id,run_id,repository_id,source_snapshot_id,source_version,target_type,target_ref,idempotency_key,content,content_hash,status,retryable,retry_count) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',(publish_id,request.run_id,request.repository_id,request.source_snapshot_id,request.source_version,request.target_type,request.target_ref,request.idempotency_key,request.content,digest,"accepted",0,0))
    while True:
        response=adapter.publish(request)
        retryable=bool(response.get("retryable"))
        if response.get("status")=="published" or not retryable or retry_count >= max_retries: break
        retry_count += 1; time.sleep(2 ** (retry_count-1))
    status=response.get("status","failed")
    error={"code":response.get("error_code"),"message":response.get("error_message")} if status != "published" else None
    with store.db:
        store.db.execute('''UPDATE publication_run SET status=?,retryable=?,retry_count=?,external_request_id=?,target_version=?,error_json=? WHERE publish_run_id=?''',(status,int(retryable),retry_count,response.get("external_request_id"),response.get("target_version"),store.enc(error) if error else None,publish_id))
    return PublishResult(publish_id,request.target_type,status,retryable,retry_count,response.get("external_request_id"),response.get("target_version"),response.get("error_code"),response.get("error_message"),request.idempotency_key)

#!/usr/bin/env python3
"""Minimal JSON-RPC bridge used only by Code Mining adapter tests."""
import json,sys
request=json.loads(sys.stdin.readline())
print(json.dumps({'jsonrpc':'2.0','id':request['id'],'result':{'committed':True,'method':request['method']}}))

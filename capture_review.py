"""Narrow review from exact caller-captured visible TargetURI cues.
Does not fetch, authenticate, modify, or publish any documentation.
"""
from direction_review import review,sha
import re
SOURCE={"Used to specify the location (URI) of the file to copy from a remote server to the device.":"REMOTE_TO_DEVICE",
        "Used to enter the location (URI) of the file to copy from the device to a remote server.":"DEVICE_TO_REMOTE"}
RULE={"String containing the URI of the source file":"SOURCE",
      "String specifying the destination URI on the remote server.":"DESTINATION"}
SCOPE={"Transfer/Copy":("2.5","4.3"),"Upload File(s)":(("5.4","5.22"),"10.1")}

def capture_review(*,requested_version,capture,draft=None):
    if type(capture) is not dict or set(capture)!={"edition","url","heading","direction_text","input_rule_text","operation","mx_min","parameter"}:
        raise ValueError("invalid capture contract")
    if any(type(v) is not str or not v.strip() or len(v)>240 for v in capture.values()):
        raise ValueError("invalid bounded capture field")
    if capture["heading"]!="Target URI" or capture["parameter"]!="TargetURI":
        raise ValueError("unrecognized section or parameter")
    edition=capture["edition"]
    operation=capture["operation"]
    scope=SCOPE.get(operation)
    if scope is None or edition not in ((scope[0],) if isinstance(scope[0],str) else scope[0]) or capture["mx_min"]!=scope[1]:
        raise ValueError("unrecognized version/operation/prerequisite")
    if capture["direction_text"] not in SOURCE or capture["input_rule_text"] not in RULE:
        raise ValueError("unrecognized exact source cue")
    evidence=dict(edition=edition,url=capture["url"],operation=operation,direction=SOURCE[capture["direction_text"]],input_rule_role=RULE[capture["input_rule_text"]])
    result=review(requested_version=requested_version,evidence=evidence,draft=draft)
    out={"schema":"target-uri-capture-review/v1","source_projection_sha256":sha(capture),"projection_kind":"CALLER_CAPTURED_VISIBLE_CUES","review":result,"source_authenticity_verified":False,"full_document_verified":False,"publication_approved":False}
    out["trace_sha256"]=sha(out)
    return out

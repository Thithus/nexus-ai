"""Opt-in desktop inventory. No Azure credentials are requested by NEXUS."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID
from fastapi import HTTPException
from pydantic import Field
from .schemas import Strict

class Request(Strict):
    action:Literal["demo","account","inventory"]
    consent:bool=Field(default=False,strict=True)
    approval:str=Field(default="",max_length=100)

SAMPLE=[
    ("training","eastus","Microsoft.Compute/virtualMachines"),
    ("training","eastus","Microsoft.Compute/disks"),
    ("training","eastus","Microsoft.Network/virtualNetworks"),
    ("training","eastus","Microsoft.Network/networkInterfaces"),
    ("training","eastus","Microsoft.Network/publicIPAddresses"),
    ("practice","centralindia","Microsoft.Storage/storageAccounts"),
    ("practice","centralindia","Microsoft.OperationalInsights/workspaces"),
]
REVIEWS={
    "microsoft.compute/virtualmachines":"Check VM power state, compute usage and included hours in Azure.",
    "microsoft.compute/disks":"Review managed disk size and attachment. Storage can remain after compute stops.",
    "microsoft.network/publicipaddresses":"Check public IP allocation and SKU against the current rate.",
    "microsoft.storage/storageaccounts":"Review stored data, operations and outbound transfers.",
    "microsoft.operationalinsights/workspaces":"Check log ingestion volume and retention settings.",
    "microsoft.web/serverfarms":"Review the App Service plan tier and instance count.",
    "microsoft.sql/servers/databases":"Review database tier, capacity and storage.",
    "microsoft.network/natgateways":"Review gateway hours and processed data.",
}
ACCOUNT_QUERY="{id:id,name:name,state:state,cloud:environmentName,tenant:tenantId}"
RESOURCE_QUERY="[].{group:resourceGroup,location:location,kind:type}"

def locate():
    if os.name=="nt":
        for root in ("ProgramW6432","ProgramFiles","ProgramFiles(x86)"):
            directory=os.environ.get(root)
            if directory:
                file=Path(directory)/"Microsoft SDKs"/"Azure"/"CLI2"/"wbin"/"az.cmd"
                if file.is_absolute() and file.is_file():
                    return file
    raise HTTPException(409,"Live review requires the Microsoft Azure CLI installed in Program Files on Windows. Practice mode is available.")

def run_cli(subscription=None):
    exe=locate()
    args=(["account","show","--query",ACCOUNT_QUERY] if subscription is None else
          ["resource","list","--subscription",str(UUID(subscription)),"--query",RESOURCE_QUERY])
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("NEXUS_")}
    env.update(AZURE_CORE_COLLECT_TELEMETRY="no",AZURE_CORE_ONLY_SHOW_ERRORS="yes",
               AZURE_EXTENSION_USE_DYNAMIC_INSTALL="no",AZURE_CORE_NO_COLOR="yes",
               AZURE_AUTO_UPGRADE_ENABLE="no",PYTHONIOENCODING="utf-8")
    try:
        proc=subprocess.run([str(exe),*args,"--output","json","--only-show-errors"],
            cwd=exe.parent,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            timeout=45,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if len(proc.stdout)>4_000_000:
            raise HTTPException(413,"Inventory too large for this personal dashboard.")
        return json.loads(proc.stdout.decode("utf-8-sig"))
    except (ValueError,OSError,subprocess.SubprocessError):
        raise HTTPException(503,"Azure CLI read failed. Check az login, the selected subscription, connectivity and existing read access. No permission change is needed for practice mode.") from None

def account():
    info=run_cli()
    try:
        sid=str(UUID(str(info["id"])))
        tenant=str(UUID(str(info["tenant"])))
        if info["cloud"]!="AzureCloud" or info["state"]!="Enabled" or not isinstance(info["name"],str):
            raise ValueError()
        return sid,tenant,info["name"][:120]
    except (KeyError,TypeError,ValueError):
        raise HTTPException(409,"Select an enabled public Azure subscription in Azure CLI before continuing.") from None

def summarize(rows,demo):
    if not isinstance(rows,list) or len(rows)>5000:
        raise HTTPException(422,"Expected a personal inventory of up to 5,000 resources.")
    regions=Counter()
    kinds=Counter()
    groups=set()
    checks=[]
    for row in rows:
        if not isinstance(row,dict):
            raise HTTPException(422,"Unexpected resource entry.")
        kind,location,group=(row.get(k) for k in ("kind","location","group"))
        if not isinstance(kind,str) or not re.fullmatch(r"[\w./-]{1,200}",kind):
            raise HTTPException(422,"Unexpected Azure resource type.")
        if isinstance(group,str) and group.strip():
            groups.add(group.casefold())
        regions[location.lower() if isinstance(location,str) and re.fullmatch(r"[\w -]{1,64}",location) else "unspecified"]+=1
        kinds[kind]+=1
    for kind,n in sorted(kinds.items()):
        suggestion=REVIEWS.get(kind.lower())
        if suggestion:
            checks.append(dict(kind=kind,count=n,step=suggestion))
    plan=[c["step"] for c in checks[:8]]
    plan.extend(["Review unflagged services and any resources outside this account view.",
                 "Check actual usage, remaining credits and billing status in the Azure portal."])
    return dict(demo=demo,created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                total=len(rows),groups=len(groups),regions=regions,types=kinds,checks=checks,plan=plan)

def install(app,db):
    lock=Lock()
    pending=None

    @app.post("/api/azure/review")
    def review(p:Request):
        nonlocal pending
        if p.action=="demo":
            return summarize([dict(group=g,location=l,kind=k) for g,l,k in SAMPLE],True)
        if not p.consent:
            raise HTTPException(403,"Confirm this Azure read first.")
        if not lock.acquire(False):
            raise HTTPException(409,"A review is already running.")
        try:
            if p.action=="account":
                pending=None
                sid,tenant,name=account()
                key=secrets.token_hex(24)
                pending=(key,monotonic()+120,sid,tenant)
                db.audit("azure.account","checked")
                return dict(name=name,suffix=sid[-6:],approval=key)
            prev,pending=pending,None
            if not prev or monotonic()>=prev[1] or not secrets.compare_digest(prev[0].encode(),p.approval.encode()):
                raise HTTPException(409,"Confirmation expired. Check the account again.")
            sid,tenant,_=account()
            if (sid,tenant)!=prev[2:]:
                raise HTTPException(409,"Azure selection changed. Check the account again.")
            result=summarize(run_cli(sid),False)
            db.audit("azure.inventory","read")
            return result
        finally:
            lock.release()

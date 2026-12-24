"""Bounded host intent queue for one physical NLP-BUS connection.
No network listener, no MCU event claims, no model authorization mechanism.
Only an operator constructs policies and binds endpoints to trusted callers.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from collections import deque
from threading import Condition, Thread, Event
import copy
import json
import time
import math
import re
import uuid
from nlp_mcp_inventory import Scope, schema, MCPServer
from nlp_batch import BatchUncertain
from nlp_inventory import _node, I2C_PINS
from nlp_mcp_scope_ops import OPS

READ_METADATA = "inventory"
POLL_KINDS = ("resources", "i2c_addresses")
MAX_ARGS = 16 * 1024
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}\Z")

def check_id(value):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ValueError("ID must be a nonempty 1..96-character ASCII identifier")
    return value

def duration(value, lo, hi):
    if type(value) not in (int,float) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f"Duration must be between {lo} and {hi} seconds")
    return float(value)

def checked_object(value):
    if not isinstance(value,dict):raise ValueError("Arguments must be an object")
    try:
        encoded=json.dumps(value,ensure_ascii=True,allow_nan=False,separators=(",",":"))
    except (TypeError,ValueError,RecursionError) as exc:raise ValueError("Invalid JSON arguments") from exc
    if len(encoded)>MAX_ARGS:raise ValueError("Arguments exceed 16 KiB bound")
    return json.loads(encoded)

@dataclass(frozen=True)
class Policy:
    scope: Scope
    poll_resources: frozenset[int]=frozenset()
    poll_i2c: frozenset[int]=frozenset()
    def __post_init__(self):
        object.__setattr__(self,"poll_resources",frozenset(_node(n) for n in self.poll_resources))
        object.__setattr__(self,"poll_i2c",frozenset(_node(n) for n in self.poll_i2c))
        if not self.poll_resources <= set(self.scope.nodes):raise PermissionError("Polling node outside startup scope")
        if not self.poll_i2c <= self.scope.i2c:raise PermissionError("I2C polling needs separate verified electrical scan scope")

@dataclass
class Job:
    request_id: str
    tool: str
    args: dict
    targets: tuple
    accepted: float
    deadline: float
    state: str="queued"
    started: float|None=None
    outcome: dict|None=None
    ready: Event=field(default_factory=Event)

@dataclass
class Subscription:
    id: str
    kind: str
    node: int
    interval: float
    next_due: float
    state: str="active"
    previous: dict|None=None
    failed: bool=False
    running: bool=False

class QueueFull(RuntimeError):pass

class IntentScheduler:
    """Single worker owns every transaction and cleanup; round-robin per agent.
    Caller must not independently use the inventory/serial link while running.
    Scope instances transfer exclusive ownership to scheduler on construction.
    """
    def __init__(self, policies, inv_factory, *, max_queue=32, per_agent=8,
                 ledger_limit=256, event_limit=128, subscription_limit=4):
        if not isinstance(policies,dict) or not 1<=len(policies)<=32:
            raise ValueError("Operator must provide 1..32 agent policies")
        for value,lo,hi in ((max_queue,1,128),(per_agent,1,max_queue),(ledger_limit,max_queue,4096),
                            (event_limit,1,1024),(subscription_limit,1,16)):
            if type(value) is not int or not lo<=value<=hi:raise ValueError("Invalid scheduler capacity")
        self.policies=dict(policies);self.factory=inv_factory
        self.max_queue=max_queue;self.per_agent=per_agent;self.ledger_limit=ledger_limit
        self.event_limit=event_limit;self.subscription_limit=subscription_limit
        scopes=set();claimed={};shared_uncertain=set()
        for agent,p in self.policies.items():
            check_id(agent)
            if not isinstance(p,Policy) or id(p.scope) in scopes:raise ValueError("Each agent needs a distinct startup Scope")
            scopes.add(id(p.scope));s=p.scope;ops=s.ops
            if ops.owned or ops.uncertain:raise ValueError("Only unused startup scopes can transfer ownership")
            pins=set(ops.gpio_in|ops.gpio_out|ops.adc|s.ow)
            pins.update((n,pin) for n in s.i2c|{n for n,_ in ops.i2c} for pin in I2C_PINS)
            for pair in pins:
                if pair in claimed:raise PermissionError("Active electrical scope overlaps another agent")
                claimed[pair]=agent
            ops.uncertain=shared_uncertain
        self.uncertain=shared_uncertain
        self.blocked_polls=set()
        self.cv=Condition();self.agents=deque(self.policies)
        self.queues={a:deque() for a in self.policies};self.jobs={a:{} for a in self.policies}
        self.subs={a:{} for a in self.policies};self.events={a:deque(maxlen=event_limit) for a in self.policies}
        self.event_id={a:0 for a in self.policies};self.pending=0;self.stopping=False
        self.inventory=None;self.cleanup_errors=[];self.worker_error=None;self.closed=Event()
        self.thread=Thread(target=self._worker,name="nlp-single-bus-worker",daemon=True);self.thread.start()
    def bind(self, agent):
        """Operator-only. Never expose this method as a model-callable tool."""
        if agent not in self.policies:raise PermissionError("Unknown operator-authorized agent")
        return AgentSession(self,agent)
    def _inventory(self):
        if self.inventory is None:self.inventory=self.factory()
        return self.inventory
    def _targets(self, agent, tool, args):
        scope=self.policies[agent].scope
        if not isinstance(tool,str):raise ValueError("Tool name must be a string")
        if tool not in {t["name"] for t in scope.tools()}:raise PermissionError("Tool disabled by startup scope")
        if tool in OPS:
            targets=(_node(args.get("node")),)
        else:
            translated=scope._checked_args(tool,args)
            targets=tuple(translated["nodes"])
        if len(targets)>8:raise ValueError("Scheduler permits at most 8 nodes per request; split into bounded intents")
        if any(n not in scope.nodes for n in targets):raise PermissionError("Target outside agent scope")
        return targets
    def _submit(self, agent, request_id, tool, args, timeout):
        check_id(request_id);args=checked_object(args);timeout=duration(timeout,.05,120)
        targets=self._targets(agent,tool,args)
        now=time.monotonic()
        with self.cv:
            if self.stopping:raise RuntimeError("Scheduler is closing")
            if request_id in self.jobs[agent]:raise ValueError("Request ID already accepted; query status, never re-execute")
            if len(self.jobs[agent])>=self.ledger_limit:raise QueueFull("Request ledger full; operator must end session")
            if self.pending>=self.max_queue or len(self.queues[agent])>=self.per_agent:raise QueueFull("Bounded queue full; request not accepted")
            job=Job(request_id,tool,args,targets,now,now+timeout)
            self.jobs[agent][request_id]=job;self.queues[agent].append(job);self.pending+=1
            self.cv.notify_all();return self._status(job)
    @staticmethod
    def _status(job):
        out={"request_id":job.request_id,"tool":job.tool,"targets":list(job.targets),"status":job.state,
             "automatic_retry_allowed":False,"deadline_elapsed":time.monotonic()>job.deadline}
        if job.outcome is not None:out.update(copy.deepcopy(job.outcome))
        return out
    def _get(self,agent,rid):
        check_id(rid)
        try:return self.jobs[agent][rid]
        except KeyError:raise ValueError("Unknown request ID in this agent session") from None
    def _query(self,agent,rid,wait=0):
        wait=duration(wait,0,120)
        with self.cv:job=self._get(agent,rid)
        if wait:job.ready.wait(wait)
        with self.cv:return self._status(job)
    def _finish_locked(self,job,state,outcome):
        job.state=state;job.outcome=outcome;job.ready.set()
    def _cancel(self,agent,rid):
        with self.cv:
            job=self._get(agent,rid)
            if job.state=="queued":
                self.queues[agent].remove(job);self.pending-=1
                self._finish_locked(job,"cancelled_before_start",{"execution_started":False})
            elif job.state=="running":
                return dict(self._status(job),cancel_effective=False,detail="In-flight hardware transaction cannot safely be interrupted")
            self.cv.notify_all();return self._status(job)
    def _subscribe(self,agent,sid,kind,node,interval):
        check_id(sid);node=_node(node)
        if kind not in POLL_KINDS:raise ValueError("Unsupported observation; only resources and I2C ACK polling")
        interval=duration(interval,2 if kind=="resources" else 10,300)
        policy=self.policies[agent];allowed=policy.poll_resources if kind=="resources" else policy.poll_i2c
        if node not in allowed:raise PermissionError("Polling not authorized in operator startup policy")
        with self.cv:
            if self.stopping:raise RuntimeError("Scheduler is closing")
            subs=self.subs[agent]
            if (agent,kind,node) in self.blocked_polls:raise PermissionError("Prior active poll failed; operator recovery and new scheduler session required")
            if sid in subs:raise ValueError("Subscription ID already used; no duplicate polling")
            if len(subs)>=128 or sum(s.state=="active" for s in subs.values())>=self.subscription_limit:raise QueueFull("Subscription limit reached")
            if any(s.state=="active" and s.kind==kind and s.node==node for s in subs.values()):raise ValueError("Duplicate active target observation")
            sub=Subscription(sid,kind,node,interval,time.monotonic());subs[sid]=sub;self.cv.notify_all()
            return {"subscription_id":sid,"status":"active","kind":kind,"node":node,"interval_s":interval,
                    "source":"host_poll_derived","best_effort":True,"not_mcu_unsolicited":True}
    def _unsubscribe(self,agent,sid):
        check_id(sid)
        with self.cv:
            s=self.subs[agent].get(sid)
            if s is None:raise ValueError("Unknown subscription ID")
            s.state="stopped";self.cv.notify_all()
            return {"subscription_id":sid,"status":"stopped","inflight_finishes_safely":s.running}
    def _event(self,agent,sub,kind,**payload):
        self.event_id[agent]+=1
        self.events[agent].append(dict(event_id=self.event_id[agent],subscription_id=sub.id,node=sub.node,
            kind=kind,source="host_poll_derived",not_mcu_unsolicited=True,observed_monotonic_s=time.monotonic(),**payload))
    def _events(self,agent,after,limit):
        if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=128:raise ValueError("Invalid event cursor or limit")
        with self.cv:
            if after>self.event_id[agent]:raise ValueError("Event cursor ahead of this agent session; start with after=0")
            records=self.events[agent];first=records[0]["event_id"] if records else self.event_id[agent]+1
            selected=[copy.deepcopy(e) for e in records if e["event_id"]>after][:min(limit,self.event_limit)]
            return {"events":selected,"oldest_retained":first,"latest_event_id":self.event_id[agent],
                "cursor_gap":after<first-1,"next_after":selected[-1]["event_id"] if selected else after,
                "source":"host_poll_derived"}
    def _next_locked(self):
        # Round-robin across nonempty agent queues, FIFO within each.
        for _ in range(len(self.agents)):
            agent=self.agents[0];self.agents.rotate(-1)
            q=self.queues[agent]
            while q:
                job=q.popleft();self.pending-=1
                if time.monotonic()>=job.deadline:
                    self._finish_locked(job,"expired_before_start",{"execution_started":False});continue
                job.state="running";job.started=time.monotonic();return agent,job
        # Poll only during idle command time; no catch-up bursts, one scan at a time.
        now=time.monotonic();due=[(s.next_due,a,s) for a,subs in self.subs.items() for s in subs.values() if s.state=="active" and s.next_due<=now]
        if due:
            _,agent,sub=min(due,key=lambda x:x[0]);sub.running=True;return agent,sub
        return None
    def _run_job(self,agent,job):
        scope=self.policies[agent].scope
        try:
            # Mutable claim-state checks stay inside the serial worker, not submit threads.
            if job.tool!=READ_METADATA and any(scope.ops.node_uncertain(n) for n in job.targets):
                raise PermissionError("Prior uncertain operation on target; operator recovery required")
            result=scope.call(self._inventory,job.tool,job.args)
            uncertain=any(scope.ops.node_uncertain(n) for n in job.targets) and job.tool!=READ_METADATA
            late=time.monotonic()>job.deadline
            state="uncertain" if uncertain else "completed_after_deadline" if late else "completed"
            outcome={"execution_started":True,"result":result,"operator_recovery_required":uncertain}
        except Exception as exc:
            uncertain=isinstance(exc,BatchUncertain) or (job.tool!=READ_METADATA and any(scope.ops.node_uncertain(n) for n in job.targets)) or (job.tool!=READ_METADATA and isinstance(exc,(TimeoutError,OSError)) and not isinstance(exc,PermissionError))
            if uncertain and job.tool!=READ_METADATA:
                self.uncertain.update((n,"scheduler_outcome") for n in job.targets)
            state="uncertain" if uncertain else "refused_or_failed"
            outcome={"execution_started":True,"detail":str(exc),"operator_recovery_required":uncertain}
        with self.cv:
            self._finish_locked(job,state,outcome);self.cv.notify_all()
    @staticmethod
    def _observation(result,sub):
        rec=result["nodes"][0]
        if rec["node"]!=sub.node or rec["status"]!="observed" or rec["errors"]:raise RuntimeError("Observation unavailable; no disappearance established")
        if sub.kind=="resources":
            info=rec["resources"]
            if info["source"]!="live":raise RuntimeError("Cached inventory is not new observation")
            return {"api_version":info["api_version"],"feature_mask":info["feature_mask"],
                    "maps":info["maps"],"generic_gpio_mask":info["generic_gpio_mask"],
                    "pin_modes":[[p["pin"],p["owner"],p["mode"]] for p in info["pins"]],
                    "ownership_is_electrical_wiring":False,"snapshot_atomic":info["snapshot_atomic"]}
        probe=next((p for p in rec["probes"] if p["interface"]=="i2c"),None)
        if probe is None or probe["status"] not in ("observed","no_response_observed") or probe["cleanup"]!="release_acknowledged" or probe["errors"]:
            raise RuntimeError("I2C observation or release unconfirmed; addresses unknown")
        return {"ack_addresses":sorted(d["address"] for d in probe["devices"]),"identity":"not_established"}
    def _poll(self,agent,sub):
        scope=self.policies[agent].scope
        try:
            tool,args=("inventory",{"nodes":[sub.node],"fresh":True}) if sub.kind=="resources" else ("i2c_address_scan",{"node":sub.node})
            observed=self._observation(scope.call(self._inventory,tool,args),sub)
            with self.cv:
                if sub.state=="active":
                    if sub.previous is None:self._event(agent,sub,"baseline",observation=observed)
                    elif observed!=sub.previous or sub.failed:self._event(agent,sub,"changed" if observed!=sub.previous else "recovered",before=sub.previous,after=observed,observation_gap=sub.failed)
                    sub.previous=copy.deepcopy(observed);sub.failed=False
        except Exception as exc:
            if sub.kind=="i2c_addresses" and isinstance(exc,(BatchUncertain,TimeoutError,OSError)) and not isinstance(exc,PermissionError):
                self.uncertain.add((sub.node,"scheduler_poll_outcome"))
            with self.cv:
                if sub.kind=="i2c_addresses":self.blocked_polls.add((agent,sub.kind,sub.node))
                if sub.state=="active":
                    if not sub.failed:self._event(agent,sub,"unavailable",detail=str(exc),absence_not_established=True)
                    sub.failed=True
                    if sub.kind=="i2c_addresses":
                        self.blocked_polls.add((agent,sub.kind,sub.node));sub.state="paused";self._event(agent,sub,"poll_paused",detail="No automatic active scan retry after failed observation; operator inspect before a new scheduler session")
        finally:
            with self.cv:sub.running=False;sub.next_due=time.monotonic()+sub.interval;self.cv.notify_all()
    def _worker(self):
        try:
            while True:
                with self.cv:
                    if self.stopping:break
                    item=self._next_locked()
                    if item is None:
                        deadlines=[s.next_due for subs in self.subs.values() for s in subs.values() if s.state=="active"]
                        self.cv.wait(max(0,min(deadlines)-time.monotonic()) if deadlines else None);continue
                agent,obj=item
                if isinstance(obj,Job):self._run_job(agent,obj)
                else:self._poll(agent,obj)
        except BaseException as exc:
            self.worker_error=f"{type(exc).__name__}: {exc}"
        finally:
            with self.cv:
                self.stopping=True
                for agent,jobs in self.jobs.items():
                    for job in jobs.values():
                        if job.state=="queued":self._finish_locked(job,"cancelled_before_start",{"execution_started":False,"detail":"Worker stopped"})
                        elif job.state=="running":
                            if job.tool!=READ_METADATA:self.uncertain.update((n,"scheduler_worker_failure") for n in job.targets)
                            self._finish_locked(job,"uncertain",{"execution_started":True,"operator_recovery_required":True,"detail":"Worker stopped during execution"})
                for q in self.queues.values():q.clear()
                self.pending=0
                self.cv.notify_all()
            for p in self.policies.values():
                for pair in p.scope.ops.owned:
                    if p.scope.ops.node_uncertain(pair[0]):
                        self.uncertain.add(pair)
                        self.cleanup_errors.append(f"Node {pair[0]} pin {pair[1]} not released: prior uncertainty, operator recovery required")
                try:self.cleanup_errors.extend(p.scope.close(self.inventory))
                except Exception as exc:self.cleanup_errors.append(str(exc))
            self.closed.set()
    def close(self,timeout=10):
        timeout=duration(timeout,0,120)
        with self.cv:
            self.stopping=True
            for q in self.queues.values():
                while q:self._finish_locked(q.popleft(),"cancelled_before_start",{"execution_started":False,"detail":"Scheduler closing"})
            self.pending=0
            for subs in self.subs.values():
                for s in subs.values():s.state="stopped"
            self.cv.notify_all()
        done=self.closed.wait(timeout)
        return {"closed":done,"cleanup_errors":list(self.cleanup_errors) if done else [],"worker_error":self.worker_error if done else None,"detail":"Do not close/reuse the serial connection until closed is true" if not done else "Worker stopped; owner may close serial connection"}

class AgentSession:
    """Bound endpoint; caller identity never appears as a model tool argument."""
    def __init__(self,scheduler,agent):self._s=scheduler;self._a=agent
    def submit(self,rid,tool,args,timeout=30):return self._s._submit(self._a,rid,tool,args,timeout)
    def status(self,rid,wait=0):return self._s._query(self._a,rid,wait)
    def cancel(self,rid):return self._s._cancel(self._a,rid)
    def subscribe(self,sid,kind,node,interval):return self._s._subscribe(self._a,sid,kind,node,interval)
    def unsubscribe(self,sid):return self._s._unsubscribe(self._a,sid)
    def events(self,after=0,limit=32):return self._s._events(self._a,after,limit)
    def tools(self):return self._s.policies[self._a].scope.tools()

class ScheduledMCPScope:
    """Facade for existing MCPServer. One server per trusted agent endpoint.
    No cross-process broker; separate stdio processes must NOT open same COM.
    """
    def __init__(self, session):self.session=session
    def tools(self):
        scoped=self.session.tools();names=[t["name"] for t in scoped]
        ident={"type":"string","minLength":1,"maxLength":96}
        policy=self.session._s.policies[self.session._a]
        tools=scoped+[
            schema("intent_submit","Queue one typed scoped hardware request; use intent_status, never resubmit same ID.",
                {"request_id":ident,"tool":{"type":"string","enum":names},"arguments":{"type":"object"},"timeout_s":{"type":"number","minimum":.05,"maximum":120,"default":30}},["request_id","tool","arguments"],False),
            schema("intent_status","Read this agent's request state/result; running after a deadline may still complete.",{"request_id":ident,"wait_s":{"type":"number","minimum":0,"maximum":30,"default":0}},["request_id"],True),
            schema("intent_cancel","Cancel queued request only; never interrupt an in-flight MCU operation.",{"request_id":ident},["request_id"],False),
            schema("observe_subscribe","Opt-in host polling, only preauthorized resource or verified I2C ACK scopes; not MCU unsolicited events.",{"subscription_id":ident,"kind":{"type":"string","enum":list(POLL_KINDS)},"node":{"type":"integer"},"interval_s":{"type":"number","minimum":2,"maximum":300}},["subscription_id","kind","node","interval_s"],False),
            schema("observe_unsubscribe","Stop future polls; in-flight transaction finishes safely.",{"subscription_id":ident},["subscription_id"],False),
            schema("observe_events","Read retained host-derived observations; no physical action.",{"after":{"type":"integer","minimum":0,"default":0},"limit":{"type":"integer","minimum":1,"maximum":128,"default":32}},[],True)]
        if not (policy.poll_resources or policy.poll_i2c):return [t for t in tools if t["name"] not in ("observe_subscribe","observe_unsubscribe","observe_events")]
        types=[]
        if policy.poll_resources:types.append("resources")
        if policy.poll_i2c:types.append("i2c_addresses")
        spec=next(t["inputSchema"]["properties"] for t in tools if t["name"]=="observe_subscribe")
        spec["kind"]["enum"]=types;spec["node"]["enum"]=sorted(policy.poll_resources|policy.poll_i2c)
        return tools
    def call(self,_factory,name,args):
        a=checked_object(args);s=self.session
        schemas={t["name"]:t["inputSchema"] for t in self.tools()}
        if name not in schemas:raise PermissionError("Tool disabled")
        sch=schemas[name]
        if not set(sch["required"])<=set(a) or set(a)-set(sch["properties"]):raise ValueError("Invalid tool arguments")
        if name=="intent_submit":return s.submit(a["request_id"],a["tool"],a["arguments"],a.get("timeout_s",30))
        if name=="intent_status":return s.status(a["request_id"],duration(a.get("wait_s",0),0,30))
        if name=="intent_cancel":return s.cancel(a["request_id"])
        if name=="observe_subscribe":return s.subscribe(a["subscription_id"],a["kind"],a["node"],a["interval_s"])
        if name=="observe_unsubscribe":return s.unsubscribe(a["subscription_id"])
        if name=="observe_events":return s.events(a.get("after",0),a.get("limit",32))
        rid="direct:"+uuid.uuid4().hex;s.submit(rid,name,a,30);return s.status(rid,30)
    def server(self):return MCPServer(self,lambda:None)

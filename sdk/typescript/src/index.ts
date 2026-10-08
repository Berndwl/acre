export type ExecutionMode = "MANAGED" | "BYO_EXECUTOR" | "managed" | "byo_executor";
export type CapabilityMode = "EXPLICIT"|"GROUPS"|"AUTO"|"HYBRID"|"explicit"|"groups"|"auto"|"hybrid";
export type OperationClass = "READ"|"CREATE"|"UPDATE"|"DELETE"|"EXECUTE"|"UNKNOWN";
export type RunStatus = "CREATED"|"RUNNING"|"WAITING_FOR_EXECUTOR"|"WAITING_FOR_USER"|"WAITING_FOR_AUTHORIZATION"|"WAITING_FOR_OBSERVATION"|"REPAIRING"|"VERIFIED_SUCCESS"|"VERIFIED_PARTIAL"|"VERIFIED_FAILURE"|"BLOCKED"|"ABSTAINED"|"CANCELLED";
export interface CapabilityPolicy { allowedOperations?:OperationClass[]; deniedOperations?:OperationClass[]; maxAutoCandidates?:number; allowHighImpact?:boolean; retrievalStrategy?:"LEXICAL"|"SEMANTIC"|"HYBRID"; }
export interface RunRequest { goal:string; executionMode?:ExecutionMode; capabilities?:string[]; capabilityMode?:CapabilityMode; capabilityGroups?:string[]; capabilityPolicy?:CapabilityPolicy; context?:Record<string,unknown>; semanticPolicy?:"AUTO"|"NO_MODEL"|"LOCAL_ONLY"; policy?:Record<string,unknown>; }
export interface RunOptions { onEvent?:(event:TraceEvent)=>void|Promise<void>; }
export interface PendingAction { action_id:string; capability:string; arguments:Record<string,unknown>; purpose:string; idempotency_key?:string; side_effect?:string; }
export interface AcreRun { run_id:string; goal?:string; capabilities?:string[]; status:RunStatus; result:Record<string,unknown>; pending_action?:PendingAction; usage:Record<string,number>; links:Record<string,string>; }
export interface AcreRunHandle extends AcreRun { trace(view?:"summary"|"full"):Promise<any>; events():AsyncGenerator<TraceEvent>; state():Promise<any>; evidence():Promise<EvidenceResponse>; frontier():Promise<FrontierResponse>; cancel():Promise<AcreRunHandle>; resume(request?:RunRequest,idempotencyKey?:string):Promise<AcreRunHandle>; }
export interface Capability {
  id:string; name?:string; description?:string; domain?:string; operationClass?:OperationClass; operation_class?:OperationClass;
  entities?:string[]; tags?:string[]; semanticRoles?:string[]; semantic_roles?:string[]; discoveryEnabled?:boolean; discovery_enabled?:boolean; discoveryExamples?:string[]; discovery_examples?:string[];
  arguments?:Record<string,unknown>; argument_schema?:Record<string,unknown>;
  output?:Record<string,unknown>; output_schema?:Record<string,unknown>;
  sideEffect?:string; side_effect?:string; expectedEffects?:Array<Record<string,unknown>>; expected_effects?:Array<Record<string,unknown>>;
  verification?:Record<string,unknown>; verificationCapability?:string; preconditions?:Array<Record<string,unknown>>;
  authoritativeFor?:string[]; authoritative_for?:string[]; idempotency?:Record<string,unknown>; reversibility?:Record<string,unknown>;
  risk?:string; metadata?:Record<string,unknown>; workspaceId?:string; workspace_id?:string; [key:string]:unknown;
}
export interface Executor { id:string; type:string; configuration?:Record<string,unknown>; credential_ref?:string; workspace_id?:string; }
export interface EvidenceItem { evidence_id:string; subject:string; predicate:string; value:unknown; unit?:string; status:string; source:Record<string,unknown>; canonical?:Record<string,unknown>; }
export interface EvidenceResponse { items:EvidenceItem[]; }
export interface FrontierResponse { required:number; satisfied:number; missing:string[]; recommended_next_requirement?:string; complete:boolean; }
export interface TraceEvent { event_id:string; run_id:string; sequence:number; type:string; timestamp:string; data:Record<string,unknown>; provenance:Record<string,unknown>; }
export type V2RunStatus = RunStatus|"WAITING_FOR_EVENT"|"EXPERIMENTING"|"REPLANNING";
export interface V2Requirement {
  id:string; type:string; description:string; target?:Record<string,unknown>; status?:string; depends_on?:string[];
  capability_id?:string; capability_query?:string; arguments?:Record<string,unknown>; priority?:number; optional?:boolean;
}
export interface V2RunRequest {
  goal:string; executionMode?:ExecutionMode; capabilityMode?:CapabilityMode; capabilities?:string[]; capabilityGroups?:string[];
  capabilityPolicy?:Record<string,unknown>; learningPolicy?:Record<string,unknown>; attentionPolicy?:Record<string,unknown>;
  budgets?:Record<string,unknown>; context?:Record<string,unknown>; state?:Record<string,unknown>; requirements?:V2Requirement[];
  hypotheses?:Array<Record<string,unknown>>; workspaceId?:string;
}
export interface V2PendingAction {
  id:string; run_id:string; requirement_id:string; capability_id:string; arguments:Record<string,unknown>;
  control_mode:string; status:string; idempotency_key?:string;
}
export interface V2Run {
  run_id:string; workspace_id:string; goal:string; status:V2RunStatus; execution_mode:string; capability_mode:string;
  capabilities:string[]; result:Record<string,unknown>; current_step:number; budgets:Record<string,unknown>;
  progress:Record<string,unknown>; question?:Record<string,unknown>; pending_action?:V2PendingAction; links:Record<string,string>;
}
export interface V2RunHandle extends V2Run {
  state():Promise<any>; trace():Promise<any>; events():AsyncGenerator<TraceEvent>; frontier():Promise<any>;
  evidence():Promise<any>; hypotheses():Promise<any>; plan():Promise<any>; cancel():Promise<V2RunHandle>; resume():Promise<V2RunHandle>;
}
export interface LocalExecutionContext { runId:string; actionId:string; capabilityId:string; attempt:number; abortSignal:AbortSignal; idempotencyKey:string; metadata:Record<string,unknown>; }
export type LocalCapabilityHandler<TArgs=Record<string,unknown>,TResult=Record<string,unknown>> = (args:TArgs,context:LocalExecutionContext)=>Promise<TResult>|TResult;
export interface LocalCapabilityRegistration<TArgs=Record<string,unknown>,TResult=Record<string,unknown>> {
  capability:Capability; handler:LocalCapabilityHandler<TArgs,TResult>; timeoutMs?:number; maxConcurrency?:number;
  sanitizeResult?:(result:TResult)=>Record<string,unknown>; groups?:string[];
}
export interface CapabilityGroup { id:string; name:string; description?:string; capabilityIds?:string[]; capability_ids?:string[]; tags?:string[]; metadata?:Record<string,unknown>; workspaceId?:string; workspace_id?:string; }
export interface CapabilityDiscoveryRequest { query:string; groups?:string[]; allowedOperations?:OperationClass[]; deniedOperations?:OperationClass[]; topK?:number; strategy?:"LEXICAL"|"SEMANTIC"|"HYBRID"; allowHighImpact?:boolean; workspaceId?:string; }
export interface LocalRegistrationInfo { capabilityId:string; sideEffect:string; registered:true; timeoutMs:number; remoteSync:boolean; }

type LocalEntry = LocalCapabilityRegistration<any,any> & { definition:Record<string,any>; remoteSync:boolean; active:number; queue:Array<()=>void> };
const TERMINAL = new Set<RunStatus>(["VERIFIED_SUCCESS","VERIFIED_PARTIAL","VERIFIED_FAILURE","BLOCKED","ABSTAINED","CANCELLED"]);
const ACTIVE = new Set<RunStatus>(["CREATED","RUNNING","REPAIRING"]);
const V2_TERMINAL = new Set<V2RunStatus>(["VERIFIED_SUCCESS","VERIFIED_PARTIAL","VERIFIED_FAILURE","BLOCKED","ABSTAINED","CANCELLED"]);

function stable(value:any):string {
  if(Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if(value && typeof value==="object") return `{${Object.keys(value).sort().map(key=>JSON.stringify(key)+":"+stable(value[key])).join(",")}}`;
  return JSON.stringify(value);
}
function capabilityPayload(capability:Capability):Record<string,any> {
  return {
    id:capability.id, name:capability.name||null, description:capability.description||capability.id, domain:capability.domain||"custom",
    operation_class:String(capability.operation_class||capability.operationClass||"UNKNOWN").toUpperCase(), entities:capability.entities||[], tags:capability.tags||[],
    semantic_roles:capability.semantic_roles||capability.semanticRoles||[], discovery_enabled:capability.discovery_enabled??capability.discoveryEnabled??true,
    discovery_examples:capability.discovery_examples||capability.discoveryExamples||[],
    argument_schema:capability.argument_schema||capability.arguments||{}, output_schema:capability.output_schema||capability.output||{},
    side_effect:String(capability.side_effect||capability.sideEffect||"READ_ONLY").toUpperCase(),
    executor:{}, preconditions:capability.preconditions||[], expected_effects:capability.expected_effects||capability.expectedEffects||[],
    verification:capability.verification||(capability.verificationCapability?{capability:capability.verificationCapability}:{}),
    authoritative_for:capability.authoritative_for||capability.authoritativeFor||[], idempotency:capability.idempotency||{},
    reversibility:capability.reversibility||{}, risk:capability.risk||"LOW", metadata:capability.metadata||{},
    workspace_id:capability.workspace_id||capability.workspaceId||"local"
  };
}

function comparableRemote(remote:Record<string,any>):Record<string,any> {
  return {
    id:remote.id, name:remote.name||null, description:remote.description, domain:remote.domain, operation_class:remote.operation_class||"UNKNOWN",
    entities:remote.entities||[], tags:remote.tags||[], semantic_roles:remote.semantic_roles||[], discovery_enabled:remote.discovery_enabled??true,
    discovery_examples:remote.discovery_examples||[], argument_schema:remote.argument_schema||{}, output_schema:remote.output_schema||{},
    side_effect:remote.side_effect, preconditions:remote.preconditions||[], expected_effects:remote.expected_effects||[],
    verification:remote.verification||(remote.verification_capability?{capability:remote.verification_capability}:{}), authoritative_for:remote.authoritative_for||[], idempotency:remote.idempotency||{},
    reversibility:remote.reversibility||{}, risk:remote.risk||"LOW", metadata:remote.metadata||{}, workspace_id:remote.workspace_id||"local"
  };
}

function providedFields(capability:Capability):string[] {
  const fields=["id"];
  if("description" in capability)fields.push("description");if("domain" in capability)fields.push("domain");
  if("name" in capability)fields.push("name");if("operationClass" in capability||"operation_class" in capability)fields.push("operation_class");
  if("entities" in capability)fields.push("entities");if("tags" in capability)fields.push("tags");
  if("semanticRoles" in capability||"semantic_roles" in capability)fields.push("semantic_roles");
  if("discoveryEnabled" in capability||"discovery_enabled" in capability)fields.push("discovery_enabled");
  if("discoveryExamples" in capability||"discovery_examples" in capability)fields.push("discovery_examples");
  if("arguments" in capability||"argument_schema" in capability)fields.push("argument_schema");
  if("output" in capability||"output_schema" in capability)fields.push("output_schema");
  if("sideEffect" in capability||"side_effect" in capability)fields.push("side_effect");
  if("preconditions" in capability)fields.push("preconditions");if("expectedEffects" in capability||"expected_effects" in capability)fields.push("expected_effects");
  if("verification" in capability||"verificationCapability" in capability)fields.push("verification");
  if("authoritativeFor" in capability||"authoritative_for" in capability)fields.push("authoritative_for");
  for(const field of ["idempotency","reversibility","risk","metadata"])if(field in capability)fields.push(field);
  if("workspaceId" in capability||"workspace_id" in capability)fields.push("workspace_id");
  return fields;
}

function definitionDiff(local:Capability,remote:Record<string,any>):Record<string,{local:any;remote:any}> {
  const expected=capabilityPayload(local),actual=comparableRemote(remote),diff:Record<string,{local:any;remote:any}>={};
  for(const field of providedFields(local))if(stable(expected[field])!==stable(actual[field]))diff[field]={local:expected[field],remote:actual[field]};
  return diff;
}

function validateSchema(schema:Record<string,any>|undefined,value:any,path="$"):string[] {
  if(!schema||Object.keys(schema).length===0)return [];
  const issues:string[]=[];const type=schema.type;
  const validType=!type||type==="object"&&value!==null&&typeof value==="object"&&!Array.isArray(value)||type==="array"&&Array.isArray(value)||
    type==="string"&&typeof value==="string"||type==="integer"&&Number.isInteger(value)||type==="number"&&typeof value==="number"&&Number.isFinite(value)||
    type==="boolean"&&typeof value==="boolean"||type==="null"&&value===null;
  if(!validType)return [`${path} must be ${type}`];
  if(schema.enum&&!schema.enum.some((item:any)=>stable(item)===stable(value)))issues.push(`${path} is not an allowed value`);
  if(type==="object"&&value!==null){
    for(const key of schema.required||[])if(!(key in value))issues.push(`${path}.${key} is required`);
    for(const [key,child] of Object.entries(schema.properties||{}))if(key in value)issues.push(...validateSchema(child as Record<string,any>,value[key],`${path}.${key}`));
    if(schema.additionalProperties===false)for(const key of Object.keys(value))if(!(key in (schema.properties||{})))issues.push(`${path}.${key} is not supported`);
  }
  if(type==="array"&&schema.items)for(let index=0;index<value.length;index++)issues.push(...validateSchema(schema.items,value[index],`${path}[${index}]`));
  return issues;
}

export class AcreError extends Error {
  readonly status:number;readonly body:any;
  constructor(status:number,body:any){super(body?.error?.message||body?.detail?.error?.message||`ACRE HTTP ${status}`);this.status=status;this.body=body;}
}
export class AcreLocalExecutionError extends Error {
  readonly code:string;readonly retryable:boolean;readonly details:Record<string,unknown>;readonly runId?:string;readonly actionId?:string;
  constructor(value:{code:string;message:string;retryable?:boolean;details?:Record<string,unknown>;runId?:string;actionId?:string}){super(value.message);this.code=value.code;this.retryable=!!value.retryable;this.details=value.details||{};this.runId=value.runId;this.actionId=value.actionId;}
}
export class AcreCapabilityDefinitionConflict extends Error {
  readonly code="CAPABILITY_DEFINITION_CONFLICT";readonly capabilityId:string;readonly diff:Record<string,{local:any;remote:any}>;
  constructor(capabilityId:string,diff:Record<string,{local:any;remote:any}>){super(`Capability ${capabilityId} conflicts with the registered server definition.`);this.code="CAPABILITY_DEFINITION_CONFLICT";this.capabilityId=capabilityId;this.diff=diff;}
}

class LocalCapabilityRegistry {
  private entries=new Map<string,LocalEntry>();
  private client:AcreClient;
  constructor(client:AcreClient){this.client=client;}
  register<TArgs=Record<string,unknown>,TResult=Record<string,unknown>>(registration:LocalCapabilityRegistration<TArgs,TResult>):LocalRegistrationInfo {
    if(!registration.capability?.id)throw new TypeError("Local capability id is required.");
    if(typeof registration.handler!=="function")throw new TypeError("Local capability handler is required.");
    const definition=capabilityPayload(registration.capability);const existing=this.entries.get(registration.capability.id);
    if(existing&&stable(existing.definition)!==stable(definition))throw new AcreCapabilityDefinitionConflict(registration.capability.id,{definition:{local:definition,remote:existing.definition}});
    const entry:LocalEntry={...registration,definition,remoteSync:existing?.remoteSync||false,active:existing?.active||0,queue:existing?.queue||[]};
    this.entries.set(registration.capability.id,entry);return this.info(entry);
  }
  registerHandler(capability:string,handler:LocalCapabilityHandler):void {
    this.entries.set(capability,{capability:{id:capability},handler,definition:capabilityPayload({id:capability}),remoteSync:false,active:0,queue:[]});
  }
  async unregister(capabilityId:string,options:{removeRemote?:boolean}={}):Promise<boolean>{const existed=this.entries.delete(capabilityId);if(options.removeRemote&&existed)await this.client.capabilities.delete(capabilityId);return existed;}
  has(capabilityId:string):boolean{return this.entries.has(capabilityId);}
  list():LocalRegistrationInfo[]{return [...this.entries.values()].map(entry=>this.info(entry));}
  get(capabilityId:string):LocalEntry|undefined{return this.entries.get(capabilityId);}
  async sync(capabilityIds?:string[]):Promise<LocalRegistrationInfo[]>{
    const ids=capabilityIds||[...this.entries.keys()];
    for(const id of ids){const entry=this.entries.get(id);if(!entry)continue;
      try{const response=await this.client.capabilities.get(id);const diff=definitionDiff(entry.capability,response.capability||response);if(Object.keys(diff).length)throw new AcreCapabilityDefinitionConflict(id,diff);}
      catch(error){if(error instanceof AcreError&&error.status===404)await this.client.capabilities.create(entry.definition);else throw error;}
      for(const groupId of entry.groups||[]){const response=await this.client.capabilityGroups.get(groupId);const group=response.capability_group||response;
        const members=[...new Set([...(group.capability_ids||[]),id])];if(members.length!==(group.capability_ids||[]).length)await this.client.capabilityGroups.update(groupId,{...group,capability_ids:members});}
      entry.remoteSync=true;
    }
    return this.list();
  }
  private info(entry:LocalEntry):LocalRegistrationInfo{return {capabilityId:entry.capability.id,sideEffect:entry.definition.side_effect,registered:true,timeoutMs:entry.timeoutMs||30_000,remoteSync:entry.remoteSync};}
}

export class AcreClient {
  readonly options:{baseUrl:string;apiKey?:string;fetch?:typeof fetch;localExecution?:{maxConcurrency?:number;resultReportAttempts?:number}};
  readonly local:LocalCapabilityRegistry;
  private legacyCallbacks=new Map<string,LocalCapabilityHandler>();
  private executing=new Map<string,Promise<AcreRunHandle>>();private outcomes=new Map<string,Record<string,unknown>>();private reported=new Set<string>();
  private controllers=new Map<string,AbortController>();private eventControllers=new Set<AbortController>();private seenEvents=new Map<string,Set<number>>();
  private disposed=false;private globalActive=0;private globalQueue:Array<()=>void>=[];
  constructor(options:{baseUrl:string;apiKey?:string;fetch?:typeof fetch;localExecution?:{maxConcurrency?:number;resultReportAttempts?:number}}){this.options=options;this.local=new LocalCapabilityRegistry(this);}

  async request(path:string,init:RequestInit={}) {
    if(this.disposed)throw new AcreLocalExecutionError({code:"SDK_DISPOSED",message:"The ACRE client has been disposed."});
    const transport=this.options.fetch||fetch;const headers:Record<string,string>={"Content-Type":"application/json",...(init.headers as Record<string,string>||{})};
    if(this.options.apiKey)headers["X-ACRE-API-Key"]=this.options.apiKey;
    const response=await transport(this.options.baseUrl.replace(/\/$/,"")+path,{...init,headers});
    let body:any={};try{body=await response.json();}catch{body={};}
    if(!response.ok)throw new AcreError(response.status,body);return body;
  }
  private groupPayload(value:CapabilityGroup){return {id:value.id,name:value.name,description:value.description||"",capability_ids:value.capability_ids||value.capabilityIds||[],tags:value.tags||[],metadata:value.metadata||{},workspace_id:value.workspace_id||value.workspaceId||"local"};}
  private runPayload(request:RunRequest){const capabilityPolicy=request.capabilityPolicy;return {goal:request.goal,execution_mode:String(request.executionMode||"MANAGED").toUpperCase(),capabilities:request.capabilities||[],
    capability_mode:request.capabilityMode?String(request.capabilityMode).toUpperCase():undefined,capability_groups:request.capabilityGroups||[],capability_policy:capabilityPolicy?{
      allowed_operations:capabilityPolicy.allowedOperations,denied_operations:capabilityPolicy.deniedOperations,max_auto_candidates:capabilityPolicy.maxAutoCandidates,
      allow_high_impact:capabilityPolicy.allowHighImpact,retrieval_strategy:capabilityPolicy.retrievalStrategy}: {},context:request.context||{},semantic_policy:request.semanticPolicy||"AUTO",policy:request.policy||{}};}
  private v2RunPayload(request:V2RunRequest){return {
    goal:request.goal,execution_mode:String(request.executionMode||"MANAGED").toUpperCase(),capability_mode:String(request.capabilityMode||"EXPLICIT").toUpperCase(),
    capabilities:request.capabilities||[],capability_groups:request.capabilityGroups||[],capability_policy:request.capabilityPolicy||{},
    learning_policy:request.learningPolicy||{},attention_policy:request.attentionPolicy||{},budgets:request.budgets||{},context:request.context||{},
    state:request.state||{},requirements:request.requirements||[],hypotheses:request.hypotheses||[],workspace_id:request.workspaceId||"local"
  };}
  private decorate(run:AcreRun):AcreRunHandle{return Object.assign(run,{
    trace:(view:"summary"|"full"="summary")=>this.runs.trace(run.run_id,view),events:()=>this.events(run.run_id),state:()=>this.runs.state(run.run_id),
    evidence:()=>this.runs.evidence(run.run_id),frontier:()=>this.runs.frontier(run.run_id),cancel:async()=>this.decorate(await this.runs.cancel(run.run_id)),
    resume:(request?:RunRequest,idempotencyKey?:string)=>this.runs.resume(run.run_id,request,idempotencyKey),
  });}
  private decorateV2(run:V2Run):V2RunHandle{return Object.assign(run,{
    state:()=>this.v2.runs.state(run.run_id),trace:()=>this.v2.runs.trace(run.run_id),events:()=>this.v2Events(run.run_id),
    frontier:()=>this.v2.runs.frontier(run.run_id),evidence:()=>this.v2.runs.evidence(run.run_id),hypotheses:()=>this.v2.runs.hypotheses(run.run_id),
    plan:()=>this.v2.runs.plan(run.run_id),cancel:()=>this.v2.runs.cancel(run.run_id),resume:()=>this.v2.runs.resume(run.run_id),
  });}

  readonly runs={
    create:async(request:RunRequest):Promise<AcreRunHandle>=>this.decorate(await this.request("/v1/runs",{method:"POST",body:JSON.stringify(this.runPayload(request))})),
    get:async(id:string):Promise<AcreRunHandle>=>this.decorate(await this.request(`/v1/runs/${id}`)),
    cancel:async(id:string):Promise<AcreRunHandle>=>this.decorate(await this.request(`/v1/runs/${id}/cancel`,{method:"POST"})),
    input:async(id:string,selection:string):Promise<AcreRunHandle>=>this.decorate(await this.request(`/v1/runs/${id}/input`,{method:"POST",body:JSON.stringify({selection})})),
    resume:async(id:string,request?:RunRequest,idempotencyKey?:string):Promise<AcreRunHandle>=>this.decorate(await this.request(`/v1/runs/${id}/resume`,{method:"POST",headers:idempotencyKey?{"Idempotency-Key":idempotencyKey}:{},body:JSON.stringify(request?this.runPayload(request):{})})),
    trace:async(id:string,view:"summary"|"full"="summary")=>this.request(`/v1/runs/${id}/trace?view=${view}`),
    events:(id:string)=>this.events(id),state:async(id:string)=>this.request(`/v1/runs/${id}/state`),
    evidence:async(id:string):Promise<EvidenceResponse>=>this.request(`/v1/runs/${id}/evidence`),frontier:async(id:string):Promise<FrontierResponse>=>this.request(`/v1/runs/${id}/frontier`),
    run:async(request:RunRequest,options:RunOptions={}):Promise<AcreRunHandle>=>{
      const mode=String(request.executionMode||"MANAGED").toUpperCase();
      if(mode==="BYO_EXECUTOR")await this.local.sync(request.capabilities);
      return this.continueRun(await this.runs.create(request),options);
    },
    runWithLocalExecutors:async(request:RunRequest,options:RunOptions={}):Promise<AcreRunHandle>=>{
      const run=await this.runs.create({...request,executionMode:"BYO_EXECUTOR"});return this.continueRun(run,options,true);
    }
  };

  readonly actions={
    prepare:async(value:{capability:string;arguments?:Record<string,unknown>;execution_mode?:ExecutionMode;run_id?:string})=>this.request("/v1/actions/prepare",{method:"POST",body:JSON.stringify(value)}),
    get:async(id:string)=>this.request(`/v1/actions/${id}`),execute:async(id:string,idempotencyKey?:string)=>this.request(`/v1/actions/${id}/execute`,{method:"POST",headers:idempotencyKey?{"Idempotency-Key":idempotencyKey}:{}}),
    result:async(id:string,value:Record<string,unknown>):Promise<AcreRunHandle>=>this.decorate(await this.request(`/v1/actions/${id}/result`,{method:"POST",body:JSON.stringify(value)})),
    verify:async(id:string,value:Record<string,unknown>={})=>this.request(`/v1/actions/${id}/verify`,{method:"POST",body:JSON.stringify(value)}),
    repair:async(id:string)=>this.request(`/v1/actions/${id}/repair`,{method:"POST"}),authorize:async(id:string)=>this.request(`/v1/actions/${id}/authorize`,{method:"POST"}),
  };
  readonly capabilities={list:async()=>this.request("/v1/capabilities"),create:async(value:Capability|Record<string,unknown>)=>this.request("/v1/capabilities",{method:"POST",body:JSON.stringify(value)}),get:async(id:string)=>this.request(`/v1/capabilities/${encodeURIComponent(id)}`),update:async(id:string,value:Capability)=>this.request(`/v1/capabilities/${encodeURIComponent(id)}`,{method:"PUT",body:JSON.stringify(value)}),delete:async(id:string)=>this.request(`/v1/capabilities/${encodeURIComponent(id)}`,{method:"DELETE"}),
    discover:async(value:CapabilityDiscoveryRequest)=>this.request("/v1/capabilities/discover",{method:"POST",body:JSON.stringify({query:value.query,groups:value.groups||[],allowed_operations:value.allowedOperations||["READ"],denied_operations:value.deniedOperations||[],top_k:value.topK||8,strategy:value.strategy||"HYBRID",allow_high_impact:value.allowHighImpact||false,workspace_id:value.workspaceId||"local"})})};
  readonly capabilityGroups={list:async(workspaceId="local")=>this.request(`/v1/capability-groups?workspace_id=${encodeURIComponent(workspaceId)}`),
    create:async(value:CapabilityGroup)=>this.request("/v1/capability-groups",{method:"POST",body:JSON.stringify(this.groupPayload(value))}),
    get:async(id:string,workspaceId="local")=>this.request(`/v1/capability-groups/${encodeURIComponent(id)}?workspace_id=${encodeURIComponent(workspaceId)}`),
    update:async(id:string,value:CapabilityGroup)=>this.request(`/v1/capability-groups/${encodeURIComponent(id)}`,{method:"PUT",body:JSON.stringify(this.groupPayload(value))}),
    delete:async(id:string,workspaceId="local")=>this.request(`/v1/capability-groups/${encodeURIComponent(id)}?workspace_id=${encodeURIComponent(workspaceId)}`,{method:"DELETE"})};
  readonly executors={
    register:(capability:string,callback:LocalCapabilityHandler)=>{this.legacyCallbacks.set(capability,callback);this.local.registerHandler(capability,callback);},
    getLocal:(capability:string)=>this.legacyCallbacks.get(capability),list:async()=>this.request("/v1/executors"),create:async(value:Executor)=>this.request("/v1/executors",{method:"POST",body:JSON.stringify(value)}),
    get:async(id:string)=>this.request(`/v1/executors/${encodeURIComponent(id)}`),update:async(id:string,value:Executor)=>this.request(`/v1/executors/${encodeURIComponent(id)}`,{method:"PUT",body:JSON.stringify(value)}),delete:async(id:string)=>this.request(`/v1/executors/${encodeURIComponent(id)}`,{method:"DELETE"}),
  };

  /** Explicit v2 surface. Existing v1 methods remain unchanged and are never redirected. */
  readonly v2={
    runs:{
      create:async(request:V2RunRequest):Promise<V2RunHandle>=>this.decorateV2(await this.request("/v2/runs",{method:"POST",body:JSON.stringify(this.v2RunPayload(request))})),
      get:async(id:string):Promise<V2RunHandle>=>this.decorateV2(await this.request(`/v2/runs/${id}`)),
      cancel:async(id:string):Promise<V2RunHandle>=>this.decorateV2(await this.request(`/v2/runs/${id}/cancel`,{method:"POST"})),
      resume:async(id:string):Promise<V2RunHandle>=>this.decorateV2(await this.request(`/v2/runs/${id}/resume`,{method:"POST"})),
      input:async(id:string,values:Record<string,unknown>):Promise<V2RunHandle>=>this.decorateV2(await this.request(`/v2/runs/${id}/input`,{method:"POST",body:JSON.stringify({values})})),
      authorize:async(id:string,capabilityId:string):Promise<V2RunHandle>=>this.decorateV2(await this.request(`/v2/runs/${id}/authorize`,{method:"POST",body:JSON.stringify({capability_id:capabilityId})})),
      state:async(id:string)=>this.request(`/v2/runs/${id}/state`),trace:async(id:string)=>this.request(`/v2/runs/${id}/trace`),
      events:(id:string)=>this.v2Events(id),frontier:async(id:string)=>this.request(`/v2/runs/${id}/frontier`),
      evidence:async(id:string)=>this.request(`/v2/runs/${id}/evidence`),hypotheses:async(id:string)=>this.request(`/v2/runs/${id}/hypotheses`),
      plan:async(id:string)=>this.request(`/v2/runs/${id}/plan`),
      run:async(request:V2RunRequest):Promise<V2RunHandle>=>{
        if(String(request.executionMode||"MANAGED").toUpperCase()==="BYO_EXECUTOR")await this.local.sync(request.capabilities);
        return this.continueV2Run(await this.v2.runs.create(request));
      }
    },
    skills:{
      list:async(workspaceId="local")=>this.request(`/v2/skills?workspace_id=${encodeURIComponent(workspaceId)}`),
      create:async(value:Record<string,unknown>)=>this.request("/v2/skills",{method:"POST",body:JSON.stringify(value)}),
      get:async(id:string)=>this.request(`/v2/skills/${encodeURIComponent(id)}`),
      replace:async(id:string,value:Record<string,unknown>)=>this.request(`/v2/skills/${encodeURIComponent(id)}`,{method:"PUT",body:JSON.stringify(value)}),
      delete:async(id:string)=>this.request(`/v2/skills/${encodeURIComponent(id)}`,{method:"DELETE"}),
      validate:async(id:string,value:Record<string,unknown>)=>this.request(`/v2/skills/${encodeURIComponent(id)}/validate`,{method:"POST",body:JSON.stringify(value)})
    },
    knowledge:{
      list:async(workspaceId="local",environment?:string)=>this.request(`/v2/knowledge?workspace_id=${encodeURIComponent(workspaceId)}${environment?`&environment=${encodeURIComponent(environment)}`:""}`),
      get:async(id:string)=>this.request(`/v2/knowledge/${encodeURIComponent(id)}`),
      query:async(value:Record<string,unknown>)=>this.request("/v2/knowledge/query",{method:"POST",body:JSON.stringify(value)})
    },
    events:{publish:async(value:Record<string,unknown>)=>this.request("/v2/events",{method:"POST",body:JSON.stringify(value)})},
    health:async()=>this.request("/v2/health")
  };

  private async continueV2Run(run:V2RunHandle):Promise<V2RunHandle>{
    while(true){
      if(V2_TERMINAL.has(run.status)||["WAITING_FOR_USER","WAITING_FOR_AUTHORIZATION","WAITING_FOR_OBSERVATION","WAITING_FOR_EVENT"].includes(run.status))return run;
      if(run.status==="WAITING_FOR_EXECUTOR"){
        const action=run.pending_action;if(!action)throw new AcreLocalExecutionError({code:"LOCAL_PENDING_ACTION_MISSING",message:"The v2 run is waiting for an executor but has no pending action.",runId:run.run_id});
        const entry=this.local.get(action.capability_id);if(!entry)throw new AcreLocalExecutionError({code:"LOCAL_HANDLER_NOT_REGISTERED",message:`No local handler is registered for ${action.capability_id}.`,runId:run.run_id,actionId:action.id});
        const compatible:PendingAction={action_id:action.id,capability:action.capability_id,arguments:action.arguments||{},purpose:"EXECUTE",idempotency_key:action.idempotency_key};
        const payload=await this.invokeHandler(run as unknown as AcreRunHandle,compatible,entry);
        run=this.decorateV2(await this.request(`/v2/runs/${run.run_id}/actions/${action.id}/result`,{method:"POST",body:JSON.stringify({result:payload})}));
        continue;
      }
      if(["CREATED","RUNNING","REPAIRING","REPLANNING","EXPERIMENTING"].includes(run.status)){await new Promise(resolve=>setTimeout(resolve,25));run=await this.v2.runs.get(run.run_id);continue;}
      return run;
    }
  }

  private async continueRun(run:AcreRunHandle,options:RunOptions,legacy=false):Promise<AcreRunHandle>{
    while(true){
      if(TERMINAL.has(run.status)||["WAITING_FOR_USER","WAITING_FOR_AUTHORIZATION","WAITING_FOR_OBSERVATION"].includes(run.status))return run;
      if(run.status==="WAITING_FOR_EXECUTOR"){
        const action=run.pending_action;if(!action)throw new AcreLocalExecutionError({code:"LOCAL_PENDING_ACTION_MISSING",message:"The run is waiting for an executor but has no pending action.",runId:run.run_id});
        const entry=this.local.get(action.capability);
        if(!entry)throw new AcreLocalExecutionError({code:"LOCAL_HANDLER_NOT_REGISTERED",message:`No local handler is registered for ${action.capability}.`,runId:run.run_id,actionId:action.action_id});
        run=await this.dispatch(run,action,entry);continue;
      }
      if(ACTIVE.has(run.status)){run=await this.waitForServer(run,options);continue;}
      return run;
    }
  }

  private async waitForServer(run:AcreRunHandle,options:RunOptions):Promise<AcreRunHandle>{
    try{for await(const event of this.events(run.run_id)){const seen=this.seenEvents.get(run.run_id)||new Set<number>();this.seenEvents.set(run.run_id,seen);if(!seen.has(event.sequence)){seen.add(event.sequence);await options.onEvent?.(event);}const current=await this.runs.get(run.run_id);if(!ACTIVE.has(current.status))return current;}}
    catch{await new Promise(resolve=>setTimeout(resolve,50));}
    return this.runs.get(run.run_id);
  }

  private dispatch(run:AcreRunHandle,action:PendingAction,entry:LocalEntry):Promise<AcreRunHandle>{
    const existing=this.executing.get(action.action_id);if(existing)return existing;
    const task=this.dispatchOnce(run,action,entry).finally(()=>this.executing.delete(action.action_id));this.executing.set(action.action_id,task);return task;
  }

  private async dispatchOnce(run:AcreRunHandle,action:PendingAction,entry:LocalEntry):Promise<AcreRunHandle>{
    if(this.reported.has(action.action_id))return this.runs.get(run.run_id);
    let payload=this.outcomes.get(action.action_id);
    if(!payload){
      const argumentSchema=(entry.definition.argument_schema||{}) as Record<string,any>;const issues=validateSchema(argumentSchema,action.arguments||{});
      if(issues.length)payload=this.failure("LOCAL_ARGUMENT_VALIDATION_FAILED","Local capability arguments did not match the registered schema.",false,{issues});
      else payload=await this.invokeHandler(run,action,entry);
      this.outcomes.set(action.action_id,payload);
    }
    return this.reportOutcome(run,action,payload);
  }

  private async invokeHandler(run:AcreRunHandle,action:PendingAction,entry:LocalEntry):Promise<Record<string,unknown>>{
    await this.acquire(entry);const controller=new AbortController();this.controllers.set(action.action_id,controller);const timeoutMs=entry.timeoutMs||30_000;
    const context:LocalExecutionContext={runId:run.run_id,actionId:action.action_id,capabilityId:action.capability,attempt:1,abortSignal:controller.signal,idempotencyKey:action.idempotency_key||action.action_id,metadata:entry.capability.metadata||{}};
    let timer:ReturnType<typeof setTimeout>|undefined;
    try{
      const timeout=new Promise((_,reject)=>{timer=setTimeout(()=>{controller.abort();reject(new AcreLocalExecutionError({code:"LOCAL_HANDLER_TIMEOUT",message:`Local handler exceeded ${timeoutMs}ms.`,retryable:true,runId:run.run_id,actionId:action.action_id}));},timeoutMs);});
      const raw=await Promise.race([Promise.resolve(entry.handler(action.arguments,context)),timeout]);
      const result=entry.sanitizeResult?entry.sanitizeResult(raw):raw;
      if(!result||typeof result!=="object"||Array.isArray(result))throw new AcreLocalExecutionError({code:"LOCAL_RESULT_VALIDATION_FAILED",message:"Local handlers must return a structured object.",runId:run.run_id,actionId:action.action_id});
      const issues=validateSchema(entry.definition.output_schema,result);if(issues.length)throw new AcreLocalExecutionError({code:"LOCAL_RESULT_VALIDATION_FAILED",message:"Local callback result did not match the registered output schema.",details:{issues},runId:run.run_id,actionId:action.action_id});
      return {executor_result:{status:"SUCCESS"},observed_state:result as Record<string,unknown>};
    }catch(error){const local=error instanceof AcreLocalExecutionError?error:new AcreLocalExecutionError({code:"LOCAL_HANDLER_FAILED",message:error instanceof Error?error.message:String(error),retryable:false,runId:run.run_id,actionId:action.action_id});return this.failure(local.code,local.message,local.retryable,local.details);}
    finally{if(timer)clearTimeout(timer);this.controllers.delete(action.action_id);this.release(entry);}
  }

  private failure(code:string,message:string,retryable:boolean,details:Record<string,unknown>={}):Record<string,unknown>{return {executor_result:{status:"FAILED",error:{code,message,retryable,details}},observed_state:{}};}
  private async reportOutcome(run:AcreRunHandle,action:PendingAction,payload:Record<string,unknown>):Promise<AcreRunHandle>{
    const attempts=Math.max(1,this.options.localExecution?.resultReportAttempts||3);let last:unknown;
    for(let attempt=1;attempt<=attempts;attempt++)try{const next=await this.actions.result(action.action_id,payload);this.reported.add(action.action_id);this.outcomes.delete(action.action_id);return next;}
    catch(error){last=error;try{const current=await this.runs.get(run.run_id);if(current.pending_action?.action_id!==action.action_id){this.reported.add(action.action_id);this.outcomes.delete(action.action_id);return current;}}catch{}if(attempt<attempts)await new Promise(resolve=>setTimeout(resolve,25*attempt));}
    throw new AcreLocalExecutionError({code:"LOCAL_RESULT_REPORT_FAILED",message:last instanceof Error?last.message:String(last),retryable:true,runId:run.run_id,actionId:action.action_id});
  }

  private async acquire(entry:LocalEntry):Promise<void>{
    const globalLimit=Math.max(1,this.options.localExecution?.maxConcurrency||8),localLimit=Math.max(1,entry.maxConcurrency||globalLimit);
    if(this.globalActive>=globalLimit)await new Promise<void>(resolve=>this.globalQueue.push(resolve));
    if(entry.active>=localLimit)await new Promise<void>(resolve=>entry.queue.push(resolve));
    this.globalActive++;entry.active++;
  }
  private release(entry:LocalEntry):void{this.globalActive=Math.max(0,this.globalActive-1);entry.active=Math.max(0,entry.active-1);entry.queue.shift()?.();this.globalQueue.shift()?.();}

  async *events(runId:string):AsyncGenerator<TraceEvent>{
    yield* this.eventsAt(`/v1/runs/${runId}/events`);
  }
  async *v2Events(runId:string):AsyncGenerator<TraceEvent>{
    yield* this.eventsAt(`/v2/runs/${runId}/events`);
  }
  private async *eventsAt(path:string):AsyncGenerator<TraceEvent>{
    const transport=this.options.fetch||fetch;const headers:Record<string,string>={};if(this.options.apiKey)headers["X-ACRE-API-Key"]=this.options.apiKey;
    const controller=new AbortController();this.eventControllers.add(controller);const response=await transport(this.options.baseUrl.replace(/\/$/,"")+path,{headers,signal:controller.signal});
    if(!response.ok||!response.body){this.eventControllers.delete(controller);throw new Error(`SSE failed: ${response.status}`);}
    const reader=response.body.getReader();const decoder=new TextDecoder();let buffer="";
    try{while(true){const {done,value}=await reader.read();buffer+=decoder.decode(value||new Uint8Array(),{stream:!done});const blocks=buffer.split("\n\n");buffer=blocks.pop()||"";for(const block of blocks){const line=block.split("\n").find(row=>row.startsWith("data: "));if(line)yield JSON.parse(line.slice(6));}if(done)break;}if(buffer){const line=buffer.split("\n").find(row=>row.startsWith("data: "));if(line)yield JSON.parse(line.slice(6));}}
    finally{this.eventControllers.delete(controller);try{await reader.cancel();}catch{}}
  }
  dispose():void{this.disposed=true;for(const controller of [...this.controllers.values(),...this.eventControllers])controller.abort();this.controllers.clear();this.eventControllers.clear();this.globalQueue.splice(0).forEach(resolve=>resolve());}
}

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Runtime.CompilerServices;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;

namespace Acre.Client;

/// <summary>Connection settings for an ACRE Public API v1.1 endpoint.</summary>
public sealed record AcreClientOptions(Uri BaseUrl, string? ApiKey = null, HttpClient? HttpClient = null);
public enum ExecutionMode { Managed, ByoExecutor }
public enum CapabilityMode { Explicit, Groups, Auto, Hybrid }
public enum OperationClass { Read, Create, Update, Delete, Execute, Unknown }
public enum AcreResponseMode { Raw, Answer, Auto }
public enum AcreRunAnswerStatus { Answered, Partial, InsufficientEvidence, NeedsUserInput }
public enum AcreDecisionStatus { Decided, Ambiguous, InsufficientEvidence, NeedsUserInput, NotApplicable, Blocked }
public sealed record AcreResponseOptions(AcreResponseMode Mode = AcreResponseMode.Raw);
public sealed record AcreAnswerOutputOptions(bool Enabled = true,string? Locale = null,string Style = "STANDARD");
public sealed record AcreDecisionOption(string Id,string Description,Dictionary<string,object?>? Metadata = null);
public sealed record AcreDecisionOutputOptions(string Question,IReadOnlyList<AcreDecisionOption> Options,bool Enabled = true,
    bool AllowAbstain = true,double MinimumConfidence = 0.65,bool NormalizePrior = true);
public sealed record AcreOutputOptions(AcreAnswerOutputOptions? Answer = null,AcreDecisionOutputOptions? Decision = null);
public sealed record AcreRunAnswer(
    [property:JsonPropertyName("status")] string Status,
    [property:JsonPropertyName("text")] string? Text,
    [property:JsonPropertyName("evidence_refs")] IReadOnlyList<string> EvidenceRefs,
    [property:JsonPropertyName("missing_requirements")] IReadOnlyList<string>? MissingRequirements = null,
    [property:JsonPropertyName("generation")] string? Generation = null,
    [property:JsonPropertyName("model")] string? Model = null);
public sealed record AcreRunDecision(
    [property:JsonPropertyName("status")] string Status,
    [property:JsonPropertyName("selected_option_id")] string? SelectedOptionId,
    [property:JsonPropertyName("confidence")] double? Confidence,
    [property:JsonPropertyName("probabilities")] IReadOnlyDictionary<string,double> Probabilities,
    [property:JsonPropertyName("prediction_set")] IReadOnlyList<string> PredictionSet,
    [property:JsonPropertyName("evidence_refs")] IReadOnlyList<string> EvidenceRefs,
    [property:JsonPropertyName("missing_requirements")] IReadOnlyList<string> MissingRequirements,
    [property:JsonPropertyName("provider")] string? Provider = null,
    [property:JsonPropertyName("model")] string? Model = null,
    [property:JsonPropertyName("confidence_kind")] string? ConfidenceKind = null);
public sealed record AcreRunOutputs(
    [property:JsonPropertyName("answer")] AcreRunAnswer? Answer = null,
    [property:JsonPropertyName("decision")] AcreRunDecision? Decision = null);
public sealed record CapabilityPolicy(IReadOnlyList<OperationClass>? AllowedOperations = null,IReadOnlyList<OperationClass>? DeniedOperations = null,
    int MaxAutoCandidates = 8,bool AllowHighImpact = false,string RetrievalStrategy = "HYBRID");
public sealed record CapabilityGroup(string Id,string Name,string Description,IReadOnlyList<string> CapabilityIds,
    IReadOnlyList<string>? Tags = null,Dictionary<string,object?>? Metadata = null,string WorkspaceId = "local");
public sealed record CapabilityDiscoveryRequest(string Query,IReadOnlyList<string>? Groups = null,
    IReadOnlyList<OperationClass>? AllowedOperations = null,IReadOnlyList<OperationClass>? DeniedOperations = null,int TopK = 8,string Strategy = "HYBRID",
    bool AllowHighImpact = false,string WorkspaceId = "local");
/// <summary>Starts one bounded Run. Raw responses remain the default.</summary>
public sealed record RunRequest(string Goal, IReadOnlyList<string>? Capabilities = null, ExecutionMode ExecutionMode = ExecutionMode.Managed,
    Dictionary<string,object?>? Context = null, string SemanticPolicy = "AUTO", Dictionary<string,object?>? Policy = null,
    CapabilityMode? CapabilityMode = null,IReadOnlyList<string>? CapabilityGroups = null,CapabilityPolicy? CapabilityPolicy = null,
    AcreResponseOptions? Response = null,AcreOutputOptions? Outputs = null);
public sealed record GoalRequest(string Objective,IReadOnlyList<string>? Capabilities=null,string Kind="ACHIEVEMENT",
    ExecutionMode ExecutionMode=ExecutionMode.Managed,string SemanticPolicy="AUTO",CapabilityMode? CapabilityMode=null,
    IReadOnlyList<string>? CapabilityGroups=null,Dictionary<string,object?>? CapabilityPolicy=null,
    Dictionary<string,object?>? Policies=null,Dictionary<string,object?>? LearningPolicy=null,
    Dictionary<string,object?>? AttentionPolicy=null,Dictionary<string,object?>? Budgets=null,
    Dictionary<string,object?>? Context=null,Dictionary<string,object?>? State=null,
    IReadOnlyList<Dictionary<string,object?>>? Requirements=null,IReadOnlyList<Dictionary<string,object?>>? Hypotheses=null,
    string WorkspaceId="local");
public sealed record GoalResult([property:JsonPropertyName("goal_id")] string GoalId,string Objective,string Kind,string Status,int Revision,
    [property:JsonPropertyName("active_run_id")] string? ActiveRunId,Dictionary<string,string> Links);
public sealed record PendingAction([property:JsonPropertyName("action_id")] string ActionId, string Capability,
    Dictionary<string,object?> Arguments, string Purpose);
/// <summary>A bounded Run result, optionally including a grounded answer.</summary>
public sealed record RunResult([property:JsonPropertyName("run_id")] string RunId, string Status,
    Dictionary<string,object?> Result, [property:JsonPropertyName("pending_action")] PendingAction? PendingAction,
    Dictionary<string,double> Usage, Dictionary<string,string> Links,
    [property:JsonPropertyName("answer")] AcreRunAnswer? Answer = null,
    [property:JsonPropertyName("outputs")] AcreRunOutputs? Outputs = null);
public sealed record TraceEvent([property:JsonPropertyName("event_id")] string EventId,
    [property:JsonPropertyName("run_id")] string RunId, int Sequence, string Type, DateTimeOffset Timestamp,
    Dictionary<string,object?> Data, Dictionary<string,object?> Provenance);

/// <summary>
/// Application-owned per-Run values supplied only to local callbacks. Values
/// in this object are never serialized by the SDK.
/// </summary>
public sealed class AcreLocalContext {
    readonly Dictionary<Type,object> values=new();
    public void Set<T>(T value) where T:class { if(value is null)throw new ArgumentNullException(nameof(value));values[typeof(T)]=value; }
    public T? Get<T>() where T:class { object value;return values.TryGetValue(typeof(T),out value)?(T)value:null; }
    public T GetRequired<T>() where T:class => Get<T>()??throw new InvalidOperationException($"Local context does not contain {typeof(T).FullName}.");
}
public sealed record AcreRunExecutionOptions(AcreLocalContext? LocalContext = null);
public sealed record AcreLocalExecutionContext(string RunId,string ActionId,string CapabilityId,string IdempotencyKey,AcreLocalContext LocalContext);
public sealed record AcreCapabilityDefinition(string Id,string Description,OperationClass OperationClass=OperationClass.Unknown,
    Dictionary<string,object?>? Arguments=null,Dictionary<string,object?>? Output=null,string SideEffect="READ_ONLY",
    IReadOnlyList<string>? AuthoritativeFor=null,string Domain="custom",Dictionary<string,object?>? Metadata=null);
public delegate Task<Dictionary<string,object?>> AcreLocalCapabilityHandler(Dictionary<string,object?> arguments,AcreLocalExecutionContext context,CancellationToken cancellationToken);
public sealed record AcreLocalCapabilityRegistration(AcreCapabilityDefinition Capability,AcreLocalCapabilityHandler Handler);

/// <summary>Provider-neutral client for ACRE Runs, Goals, actions and capabilities.</summary>
public sealed class AcreClient : IDisposable {
    readonly bool ownsHttpClient;
    internal readonly HttpClient Http; public RunsClient Runs { get; } public GoalsClient Goals { get; } public ActionsClient Actions { get; }
    public CapabilitiesClient Capabilities { get; } public ResourcesClient CapabilityGroups { get; } public ResourcesClient Executors { get; }
    public LocalExecutorRegistry Local { get; }
    public LocalExecutorRegistry LocalExecutors => Local;
    public AcreClient(AcreClientOptions options) { ownsHttpClient=options.HttpClient is null;Http=options.HttpClient??new HttpClient();Http.BaseAddress=options.BaseUrl;
        if(options.ApiKey is not null)Http.DefaultRequestHeaders.Add("X-ACRE-API-Key",options.ApiKey);Runs=new RunsClient(this);
        Goals=new GoalsClient(this);Actions=new ActionsClient(this);Capabilities=new CapabilitiesClient(this);CapabilityGroups=new ResourcesClient(this,"capability-groups");Executors=new ResourcesClient(this,"executors");Local=new LocalExecutorRegistry(this); }
    public void Dispose(){if(ownsHttpClient)Http.Dispose();}
}
/// <summary>Registers process-local capability metadata and callback implementations.</summary>
public sealed class LocalExecutorRegistry {
    sealed record Entry(AcreCapabilityDefinition Capability,AcreLocalCapabilityHandler Handler,string Definition);
    readonly Dictionary<string,Entry> entries=new();readonly AcreClient client;
    internal LocalExecutorRegistry(AcreClient client)=>this.client=client;
    public void Register(AcreLocalCapabilityRegistration registration){
        if(string.IsNullOrWhiteSpace(registration.Capability.Id))throw new ArgumentException("Local capability id is required.");
        var definition=JsonSerializer.Serialize(Payload(registration.Capability));Entry existing;
        if(entries.TryGetValue(registration.Capability.Id,out existing)&&existing.Definition!=definition)throw new InvalidOperationException($"Capability {registration.Capability.Id} is already registered with a different definition.");
        entries[registration.Capability.Id]=new Entry(registration.Capability,registration.Handler,definition);
    }
    public void Register(string capability,Func<Dictionary<string,object?>,CancellationToken,Task<Dictionary<string,object?>>> callback)=>
        Register(new AcreLocalCapabilityRegistration(new AcreCapabilityDefinition(capability,capability),
            (arguments,_context,cancellationToken)=>callback(arguments,cancellationToken)));
    internal bool TryGet(string capability,out AcreLocalCapabilityHandler? callback){Entry entry;if(entries.TryGetValue(capability,out entry)){callback=entry.Handler;return true;}callback=null;return false;}
    internal async Task SyncAsync(IEnumerable<string>? capabilities,CancellationToken ct){
        var ids=capabilities==null?entries.Keys:capabilities;
        foreach(var id in ids){Entry entry;if(!entries.TryGetValue(id,out entry))continue;
            try{using(await client.Capabilities.GetAsync(id,ct)){} }
            catch(AcreException error) when(error.StatusCode==404){using(await client.Capabilities.CreateAsync(Payload(entry.Capability),ct)){} }
        }
    }
    static object Payload(AcreCapabilityDefinition value)=>new{id=value.Id,description=value.Description,domain=value.Domain,
        operation_class=value.OperationClass.ToString().ToUpperInvariant(),argument_schema=value.Arguments??new(),output_schema=value.Output??new(),
        side_effect=value.SideEffect,authoritative_for=value.AuthoritativeFor??Array.Empty<string>(),metadata=value.Metadata??new()};
}
public sealed class RunsClient {
    readonly AcreClient client; static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web){PropertyNameCaseInsensitive=true};
    internal RunsClient(AcreClient client)=>this.client=client;
    public async Task<RunResult> CreateAsync(RunRequest request,CancellationToken ct=default) {
        var payload=Payload(request);
        var response=await AcreHttp.PostJsonAsync(client.Http,"/v1/runs",payload,Json,ct);return await Read(response,ct); }
    static object Payload(RunRequest request){
        if(request.CapabilityMode==Acre.Client.CapabilityMode.Explicit&&(request.Capabilities is null||request.Capabilities.Count==0))throw new ArgumentException("Explicit capability mode requires at least one capability.",nameof(request));
        var responseMode=(request.Response?.Mode??AcreResponseMode.Raw).ToString().ToUpperInvariant();
        return new {goal=request.Goal,capabilities=request.Capabilities??Array.Empty<string>(),execution_mode=request.ExecutionMode==ExecutionMode.Managed?"MANAGED":"BYO_EXECUTOR",
        capability_mode=request.CapabilityMode?.ToString().ToUpperInvariant(),capability_groups=request.CapabilityGroups??Array.Empty<string>(),capability_policy=request.CapabilityPolicy is null?(object)new{}:new{
            allowed_operations=request.CapabilityPolicy.AllowedOperations?.Select(x=>x.ToString().ToUpperInvariant()),denied_operations=request.CapabilityPolicy.DeniedOperations?.Select(x=>x.ToString().ToUpperInvariant()),
            max_auto_candidates=request.CapabilityPolicy.MaxAutoCandidates,allow_high_impact=request.CapabilityPolicy.AllowHighImpact,retrieval_strategy=request.CapabilityPolicy.RetrievalStrategy},
        context=request.Context??new(),semantic_policy=request.SemanticPolicy,policy=request.Policy??new(),response=new{mode=responseMode},
        outputs=request.Outputs is null?(object)new{}:new{
            answer=request.Outputs.Answer is null?null:new{enabled=request.Outputs.Answer.Enabled,locale=request.Outputs.Answer.Locale,style=request.Outputs.Answer.Style.ToUpperInvariant()},
            decision=request.Outputs.Decision is null?null:new{enabled=request.Outputs.Decision.Enabled,question=request.Outputs.Decision.Question,
                options=request.Outputs.Decision.Options.Select(x=>new{id=x.Id,description=x.Description,metadata=x.Metadata??new()}),
                allow_abstain=request.Outputs.Decision.AllowAbstain,minimum_confidence=request.Outputs.Decision.MinimumConfidence,
                normalize_prior=request.Outputs.Decision.NormalizePrior}
        }};}
    public async Task<RunResult> GetAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.GetAsync($"/v1/runs/{id}",ct),ct);
    public async Task<RunResult> RunAsync(RunRequest request,CancellationToken ct=default) { var run=await CreateAsync(request,ct);while(run.Status=="CREATED"||run.Status=="RUNNING"||run.Status=="REPAIRING"){await Task.Delay(25,ct);run=await GetAsync(run.RunId,ct);}return run; }
    public Task<RunResult> AnswerAsync(RunRequest request,CancellationToken ct=default)=>RunAsync(request with {
        Outputs=new AcreOutputOptions(request.Outputs?.Answer??new AcreAnswerOutputOptions(),request.Outputs?.Decision)},ct);
    public Task<RunResult> AnswerAsync(RunRequest request,AcreRunExecutionOptions executionOptions,CancellationToken ct=default)=>RunAsync(request with {
        Outputs=new AcreOutputOptions(request.Outputs?.Answer??new AcreAnswerOutputOptions(),request.Outputs?.Decision)},executionOptions,ct);
    public Task<RunResult> DecideAsync(RunRequest request,CancellationToken ct=default){
        if(request.Outputs?.Decision is null)throw new ArgumentException("DecideAsync requires Outputs.Decision.",nameof(request));
        return RunAsync(request with {Outputs=new AcreOutputOptions(null,request.Outputs.Decision)},ct);
    }
    public Task<RunResult> DecideAsync(RunRequest request,AcreRunExecutionOptions executionOptions,CancellationToken ct=default){
        if(request.Outputs?.Decision is null)throw new ArgumentException("DecideAsync requires Outputs.Decision.",nameof(request));
        return RunAsync(request with {Outputs=new AcreOutputOptions(null,request.Outputs.Decision)},executionOptions,ct);
    }
    public async Task<RunResult> RunAsync(RunRequest request,AcreRunExecutionOptions executionOptions,CancellationToken ct=default) {
        if(request.ExecutionMode!=ExecutionMode.ByoExecutor)return await RunAsync(request,ct);
        await client.Local.SyncAsync(request.Capabilities,ct);
        return await RunLocalAsync(request,executionOptions,ct);
    }
    public async Task<RunResult> RunWithLocalExecutorsAsync(RunRequest request,CancellationToken ct=default) {
        return await RunLocalAsync(request with {ExecutionMode=ExecutionMode.ByoExecutor},new AcreRunExecutionOptions(),ct); }
    async Task<RunResult> RunLocalAsync(RunRequest request,AcreRunExecutionOptions executionOptions,CancellationToken ct) {
        var localContext=executionOptions.LocalContext??new AcreLocalContext();
        var run=await CreateAsync(request with {ExecutionMode=ExecutionMode.ByoExecutor},ct);
        while(run.Status=="WAITING_FOR_EXECUTOR") { var action=run.PendingAction??throw new InvalidOperationException("Missing pending action");
            if(!client.LocalExecutors.TryGet(action.Capability,out var callback)||callback is null)throw new InvalidOperationException($"No executor for {action.Capability}");
            var context=new AcreLocalExecutionContext(run.RunId,action.ActionId,action.Capability,action.ActionId,localContext);
            var observed=await callback(action.Arguments,context,ct);var response=await AcreHttp.PostJsonAsync(client.Http,$"/v1/actions/{action.ActionId}/result",new{executor_result=new{status="SUCCESS"},observed_state=observed},Json,ct);run=await Read(response,ct); }
        return run; }
    public async IAsyncEnumerable<TraceEvent> EventsAsync(string runId,[EnumeratorCancellation]CancellationToken ct=default) {
        using var response=await client.Http.GetAsync($"/v1/runs/{runId}/events",HttpCompletionOption.ResponseHeadersRead,ct);response.EnsureSuccessStatusCode();
        using var stream=await response.Content.ReadAsStreamAsync();using var reader=new StreamReader(stream);string? line;
        while((line=await reader.ReadLineAsync())is not null){ct.ThrowIfCancellationRequested();if(!line.StartsWith("data: ",StringComparison.Ordinal))continue;var evt=JsonSerializer.Deserialize<TraceEvent>(line.Substring(6),Json);if(evt is not null)yield return evt;} }
    public async Task<JsonDocument> TraceAsync(string runId,string view="summary",CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/runs/{runId}/trace?view={Uri.EscapeDataString(view)}",ct));
    public async Task<JsonDocument> StateAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/runs/{runId}/state",ct));
    public async Task<JsonDocument> EvidenceAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/runs/{runId}/evidence",ct));
    public async Task<JsonDocument> FrontierAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/runs/{runId}/frontier",ct));
    public async Task<RunResult> ResumeAsync(string runId,RunRequest request,string? idempotencyKey=null,CancellationToken ct=default) {
        var payload=Payload(request);
        using var message=new HttpRequestMessage(HttpMethod.Post,$"/v1/runs/{runId}/resume"){Content=AcreHttp.JsonContent(payload,Json)};
        if(idempotencyKey is not null)message.Headers.Add("Idempotency-Key",idempotencyKey);
        return await Read(await client.Http.SendAsync(message,ct),ct); }
    public async Task<RunResult> ResumeAsync(string runId,string? idempotencyKey=null,CancellationToken ct=default) {
        using var message=new HttpRequestMessage(HttpMethod.Post,$"/v1/runs/{runId}/resume"){Content=AcreHttp.JsonContent(new{},Json)};
        if(idempotencyKey is not null)message.Headers.Add("Idempotency-Key",idempotencyKey);
        return await Read(await client.Http.SendAsync(message,ct),ct); }
    public async Task<RunResult> CancelAsync(string runId,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/runs/{runId}/cancel",null,ct),ct);
    public async Task<RunResult> InputAsync(string runId,string selection,CancellationToken ct=default)=>await Read(await AcreHttp.PostJsonAsync(client.Http,$"/v1/runs/{runId}/input",new{selection},Json,ct),ct);
    static async Task<RunResult> Read(HttpResponseMessage response,CancellationToken ct){using(response){var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonSerializer.Deserialize<RunResult>(text,Json)??throw new JsonException("Invalid ACRE run response");}}
}
public sealed class GoalsClient {
    readonly AcreClient client;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web){PropertyNameCaseInsensitive=true};
    internal GoalsClient(AcreClient client)=>this.client=client;
    static object Payload(GoalRequest value)=>new{objective=value.Objective,kind=value.Kind,capabilities=value.Capabilities??Array.Empty<string>(),
        execution_mode=value.ExecutionMode==ExecutionMode.Managed?"MANAGED":"BYO_EXECUTOR",semantic_policy=value.SemanticPolicy,
        capability_mode=value.CapabilityMode?.ToString().ToUpperInvariant(),capability_groups=value.CapabilityGroups??Array.Empty<string>(),
        capability_policy=value.CapabilityPolicy??new(),policies=value.Policies??new(),learning_policy=value.LearningPolicy??new(),
        attention_policy=value.AttentionPolicy??new(),budgets=value.Budgets??new(),context=value.Context??new(),state=value.State??new(),
        requirements=value.Requirements??Array.Empty<Dictionary<string,object?>>(),hypotheses=value.Hypotheses??Array.Empty<Dictionary<string,object?>>(),workspace_id=value.WorkspaceId};
    static async Task<GoalResult> Read(HttpResponseMessage response,CancellationToken ct){using(response){var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonSerializer.Deserialize<GoalResult>(text,Json)??throw new JsonException("Invalid ACRE goal response");}}
    public async Task<GoalResult> CreateAsync(GoalRequest value,CancellationToken ct=default)=>await Read(await AcreHttp.PostJsonAsync(client.Http,"/v1/goals",Payload(value),Json,ct),ct);
    public async Task<GoalResult> GetAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.GetAsync($"/v1/goals/{Uri.EscapeDataString(id)}",ct),ct);
    public async Task<GoalResult> PauseAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/pause",null,ct),ct);
    public async Task<GoalResult> ResumeAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/resume",null,ct),ct);
    public async Task<GoalResult> CancelAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/cancel",null,ct),ct);
    public async Task<JsonDocument> StateAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/goals/{Uri.EscapeDataString(id)}/state",ct));
    public async Task<JsonDocument> FrontierAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/goals/{Uri.EscapeDataString(id)}/frontier",ct));
    public async Task<JsonDocument> PlanAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/goals/{Uri.EscapeDataString(id)}/plan",ct));
    public async Task<JsonDocument> RunsAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/goals/{Uri.EscapeDataString(id)}/runs",ct));
    public async Task<JsonDocument> PublishEventAsync(string id,object value,CancellationToken ct=default){using(var response=await AcreHttp.PostJsonAsync(client.Http,$"/v1/goals/{Uri.EscapeDataString(id)}/events",value,Json,ct)){var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}}
}
public sealed class ActionsClient {
    readonly AcreClient client;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web);
    internal ActionsClient(AcreClient client)=>this.client=client;
    async Task<JsonDocument> Send(string path,HttpMethod method,object? value,CancellationToken ct){using var request=new HttpRequestMessage(method,path){Content=value is null?null:AcreHttp.JsonContent(value,Json)};using var response=await client.Http.SendAsync(request,ct);var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
    public Task<JsonDocument> PrepareAsync(object value,CancellationToken ct=default)=>Send("/v1/actions/prepare",HttpMethod.Post,value,ct);
    public async Task<JsonDocument> GetAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/actions/{Uri.EscapeDataString(id)}",ct));
    public Task<JsonDocument> ExecuteAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/execute",HttpMethod.Post,null,ct);
    public Task<JsonDocument> ResultAsync(string id,object value,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/result",HttpMethod.Post,value,ct);
    public Task<JsonDocument> VerifyAsync(string id,object? value=null,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/verify",HttpMethod.Post,value??new{},ct);
    public Task<JsonDocument> RepairAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/repair",HttpMethod.Post,null,ct);
    public Task<JsonDocument> AuthorizeAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/authorize",HttpMethod.Post,null,ct);
}
public sealed class ResourcesClient {
    readonly AcreClient client;readonly string resource;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web);
    internal ResourcesClient(AcreClient client,string resource){this.client=client;this.resource=resource;}
    async Task<JsonDocument> Send(string path,HttpMethod method,object? value,CancellationToken ct){using var request=new HttpRequestMessage(method,path){Content=value is null?null:AcreHttp.JsonContent(value,Json)};using var response=await client.Http.SendAsync(request,ct);var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
    public async Task<JsonDocument> ListAsync(CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/{resource}",ct));
    public async Task<JsonDocument> GetAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await AcreHttp.GetStringAsync(client.Http,$"/v1/{resource}/{Uri.EscapeDataString(id)}",ct));
    public Task<JsonDocument> CreateAsync(object value,CancellationToken ct=default)=>Send($"/v1/{resource}",HttpMethod.Post,value,ct);
    public Task<JsonDocument> UpdateAsync(string id,object value,CancellationToken ct=default)=>Send($"/v1/{resource}/{Uri.EscapeDataString(id)}",HttpMethod.Put,value,ct);
    public Task<JsonDocument> DeleteAsync(string id,CancellationToken ct=default)=>Send($"/v1/{resource}/{Uri.EscapeDataString(id)}",HttpMethod.Delete,null,ct);
}
public sealed class CapabilitiesClient {
    readonly AcreClient client;readonly ResourcesClient resources;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web);
    internal CapabilitiesClient(AcreClient client){this.client=client;resources=new ResourcesClient(client,"capabilities");}
    public Task<JsonDocument> ListAsync(CancellationToken ct=default)=>resources.ListAsync(ct);
    public Task<JsonDocument> GetAsync(string id,CancellationToken ct=default)=>resources.GetAsync(id,ct);
    public Task<JsonDocument> CreateAsync(object value,CancellationToken ct=default)=>resources.CreateAsync(value,ct);
    public Task<JsonDocument> UpdateAsync(string id,object value,CancellationToken ct=default)=>resources.UpdateAsync(id,value,ct);
    public Task<JsonDocument> DeleteAsync(string id,CancellationToken ct=default)=>resources.DeleteAsync(id,ct);
    public async Task<JsonDocument> DiscoverAsync(CapabilityDiscoveryRequest value,CancellationToken ct=default){var payload=new{query=value.Query,groups=value.Groups??Array.Empty<string>(),
        allowed_operations=(value.AllowedOperations??new[]{OperationClass.Read}).Select(x=>x.ToString().ToUpperInvariant()),denied_operations=(value.DeniedOperations??Array.Empty<OperationClass>()).Select(x=>x.ToString().ToUpperInvariant()),
        top_k=value.TopK,strategy=value.Strategy,allow_high_impact=value.AllowHighImpact,workspace_id=value.WorkspaceId};using var response=await AcreHttp.PostJsonAsync(client.Http,"/v1/capabilities/discover",payload,Json,ct);
        var text=await AcreHttp.ReadStringAsync(response,ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
}
internal static class AcreHttp {
    internal static HttpContent JsonContent(object value,JsonSerializerOptions options)=>
        new StringContent(JsonSerializer.Serialize(value,options),Encoding.UTF8,"application/json");
    internal static async Task<HttpResponseMessage> PostJsonAsync(HttpClient http,string path,object value,JsonSerializerOptions options,CancellationToken ct) {
        using(var content=JsonContent(value,options))return await http.PostAsync(path,content,ct).ConfigureAwait(false);
    }
    internal static async Task<string> ReadStringAsync(HttpResponseMessage response,CancellationToken ct) {
        ct.ThrowIfCancellationRequested();var text=await response.Content.ReadAsStringAsync().ConfigureAwait(false);ct.ThrowIfCancellationRequested();return text;
    }
    internal static async Task<string> GetStringAsync(HttpClient http,string path,CancellationToken ct) {
        using(var response=await http.GetAsync(path,ct).ConfigureAwait(false)) {
            var text=await ReadStringAsync(response,ct).ConfigureAwait(false);
            if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);
            return text;
        }
    }
}
public sealed class AcreException : Exception {
    public AcreException(int statusCode,string responseBody):base($"ACRE HTTP {statusCode}: {responseBody}"){StatusCode=statusCode;ResponseBody=responseBody;}
    public int StatusCode{get;}
    public string ResponseBody{get;}
}

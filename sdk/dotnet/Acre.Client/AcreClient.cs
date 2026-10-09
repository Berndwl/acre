using System.Net.Http.Json;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Acre.Client;

public sealed record AcreClientOptions(Uri BaseUrl, string? ApiKey = null, HttpClient? HttpClient = null);
public enum ExecutionMode { Managed, ByoExecutor }
public enum CapabilityMode { Explicit, Groups, Auto, Hybrid }
public enum OperationClass { Read, Create, Update, Delete, Execute, Unknown }
public sealed record CapabilityPolicy(IReadOnlyList<OperationClass>? AllowedOperations = null,IReadOnlyList<OperationClass>? DeniedOperations = null,
    int MaxAutoCandidates = 8,bool AllowHighImpact = false,string RetrievalStrategy = "HYBRID");
public sealed record CapabilityGroup(string Id,string Name,string Description,IReadOnlyList<string> CapabilityIds,
    IReadOnlyList<string>? Tags = null,Dictionary<string,object?>? Metadata = null,string WorkspaceId = "local");
public sealed record CapabilityDiscoveryRequest(string Query,IReadOnlyList<string>? Groups = null,
    IReadOnlyList<OperationClass>? AllowedOperations = null,IReadOnlyList<OperationClass>? DeniedOperations = null,int TopK = 8,string Strategy = "HYBRID",
    bool AllowHighImpact = false,string WorkspaceId = "local");
public sealed record RunRequest(string Goal, IReadOnlyList<string>? Capabilities = null, ExecutionMode ExecutionMode = ExecutionMode.Managed,
    Dictionary<string,object?>? Context = null, string SemanticPolicy = "AUTO", Dictionary<string,object?>? Policy = null,
    CapabilityMode? CapabilityMode = null,IReadOnlyList<string>? CapabilityGroups = null,CapabilityPolicy? CapabilityPolicy = null);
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
public sealed record RunResult([property:JsonPropertyName("run_id")] string RunId, string Status,
    Dictionary<string,object?> Result, [property:JsonPropertyName("pending_action")] PendingAction? PendingAction,
    Dictionary<string,double> Usage, Dictionary<string,string> Links);
public sealed record TraceEvent([property:JsonPropertyName("event_id")] string EventId,
    [property:JsonPropertyName("run_id")] string RunId, int Sequence, string Type, DateTimeOffset Timestamp,
    Dictionary<string,object?> Data, Dictionary<string,object?> Provenance);

public sealed class AcreClient {
    internal readonly HttpClient Http; public RunsClient Runs { get; } public GoalsClient Goals { get; } public ActionsClient Actions { get; }
    public CapabilitiesClient Capabilities { get; } public ResourcesClient CapabilityGroups { get; } public ResourcesClient Executors { get; }
    public LocalExecutorRegistry LocalExecutors { get; } = new();
    public AcreClient(AcreClientOptions options) { Http=options.HttpClient??new HttpClient();Http.BaseAddress=options.BaseUrl;
        if(options.ApiKey is not null)Http.DefaultRequestHeaders.Add("X-ACRE-API-Key",options.ApiKey);Runs=new RunsClient(this);
        Goals=new GoalsClient(this);Actions=new ActionsClient(this);Capabilities=new CapabilitiesClient(this);CapabilityGroups=new ResourcesClient(this,"capability-groups");Executors=new ResourcesClient(this,"executors"); }
}
public sealed class LocalExecutorRegistry {
    readonly Dictionary<string,Func<Dictionary<string,object?>,CancellationToken,Task<Dictionary<string,object?>>>> callbacks=new();
    public void Register(string capability,Func<Dictionary<string,object?>,CancellationToken,Task<Dictionary<string,object?>>> callback)=>callbacks[capability]=callback;
    internal bool TryGet(string capability,out Func<Dictionary<string,object?>,CancellationToken,Task<Dictionary<string,object?>>>? callback)=>callbacks.TryGetValue(capability,out callback);
}
public sealed class RunsClient {
    readonly AcreClient client; static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web){PropertyNameCaseInsensitive=true};
    internal RunsClient(AcreClient client)=>this.client=client;
    public async Task<RunResult> CreateAsync(RunRequest request,CancellationToken ct=default) {
        var payload=Payload(request);
        var response=await client.Http.PostAsJsonAsync("/v1/runs",payload,Json,ct);return await Read(response,ct); }
    static object Payload(RunRequest request)=>new {goal=request.Goal,capabilities=request.Capabilities??Array.Empty<string>(),execution_mode=request.ExecutionMode==ExecutionMode.Managed?"MANAGED":"BYO_EXECUTOR",
        capability_mode=request.CapabilityMode?.ToString().ToUpperInvariant(),capability_groups=request.CapabilityGroups??Array.Empty<string>(),capability_policy=request.CapabilityPolicy is null?(object)new{}:new{
            allowed_operations=request.CapabilityPolicy.AllowedOperations?.Select(x=>x.ToString().ToUpperInvariant()),denied_operations=request.CapabilityPolicy.DeniedOperations?.Select(x=>x.ToString().ToUpperInvariant()),
            max_auto_candidates=request.CapabilityPolicy.MaxAutoCandidates,allow_high_impact=request.CapabilityPolicy.AllowHighImpact,retrieval_strategy=request.CapabilityPolicy.RetrievalStrategy},
        context=request.Context??new(),semantic_policy=request.SemanticPolicy,policy=request.Policy??new()};
    public async Task<RunResult> GetAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.GetAsync($"/v1/runs/{id}",ct),ct);
    public async Task<RunResult> RunAsync(RunRequest request,CancellationToken ct=default) { var run=await CreateAsync(request,ct);while(run.Status is "CREATED" or "RUNNING" or "REPAIRING"){await Task.Delay(25,ct);run=await GetAsync(run.RunId,ct);}return run; }
    public async Task<RunResult> RunWithLocalExecutorsAsync(RunRequest request,CancellationToken ct=default) {
        var run=await CreateAsync(request with {ExecutionMode=ExecutionMode.ByoExecutor},ct);
        while(run.Status=="WAITING_FOR_EXECUTOR") { var action=run.PendingAction??throw new InvalidOperationException("Missing pending action");
            if(!client.LocalExecutors.TryGet(action.Capability,out var callback)||callback is null)throw new InvalidOperationException($"No executor for {action.Capability}");
            var observed=await callback(action.Arguments,ct);var response=await client.Http.PostAsJsonAsync($"/v1/actions/{action.ActionId}/result",new{executor_result=new{status="SUCCESS"},observed_state=observed},Json,ct);run=await Read(response,ct); }
        return run; }
    public async IAsyncEnumerable<TraceEvent> EventsAsync(string runId,[EnumeratorCancellation]CancellationToken ct=default) {
        using var stream=await client.Http.GetStreamAsync($"/v1/runs/{runId}/events",ct);using var reader=new StreamReader(stream);string? line;
        while((line=await reader.ReadLineAsync(ct))is not null){if(!line.StartsWith("data: "))continue;var evt=JsonSerializer.Deserialize<TraceEvent>(line[6..],Json);if(evt is not null)yield return evt;} }
    public async Task<JsonDocument> TraceAsync(string runId,string view="summary",CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/runs/{runId}/trace?view={view}",ct));
    public async Task<JsonDocument> StateAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/runs/{runId}/state",ct));
    public async Task<JsonDocument> EvidenceAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/runs/{runId}/evidence",ct));
    public async Task<JsonDocument> FrontierAsync(string runId,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/runs/{runId}/frontier",ct));
    public async Task<RunResult> ResumeAsync(string runId,RunRequest request,string? idempotencyKey=null,CancellationToken ct=default) {
        var payload=Payload(request);
        using var message=new HttpRequestMessage(HttpMethod.Post,$"/v1/runs/{runId}/resume"){Content=JsonContent.Create(payload,options:Json)};
        if(idempotencyKey is not null)message.Headers.Add("Idempotency-Key",idempotencyKey);
        return await Read(await client.Http.SendAsync(message,ct),ct); }
    public async Task<RunResult> ResumeAsync(string runId,string? idempotencyKey=null,CancellationToken ct=default) {
        using var message=new HttpRequestMessage(HttpMethod.Post,$"/v1/runs/{runId}/resume"){Content=JsonContent.Create(new{},options:Json)};
        if(idempotencyKey is not null)message.Headers.Add("Idempotency-Key",idempotencyKey);
        return await Read(await client.Http.SendAsync(message,ct),ct); }
    public async Task<RunResult> CancelAsync(string runId,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/runs/{runId}/cancel",null,ct),ct);
    public async Task<RunResult> InputAsync(string runId,string selection,CancellationToken ct=default)=>await Read(await client.Http.PostAsJsonAsync($"/v1/runs/{runId}/input",new{selection},Json,ct),ct);
    static async Task<RunResult> Read(HttpResponseMessage response,CancellationToken ct){var text=await response.Content.ReadAsStringAsync(ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonSerializer.Deserialize<RunResult>(text,Json)??throw new JsonException("Invalid ACRE run response");}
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
    static async Task<GoalResult> Read(HttpResponseMessage response,CancellationToken ct){var text=await response.Content.ReadAsStringAsync(ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonSerializer.Deserialize<GoalResult>(text,Json)??throw new JsonException("Invalid ACRE goal response");}
    public async Task<GoalResult> CreateAsync(GoalRequest value,CancellationToken ct=default)=>await Read(await client.Http.PostAsJsonAsync("/v1/goals",Payload(value),Json,ct),ct);
    public async Task<GoalResult> GetAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.GetAsync($"/v1/goals/{Uri.EscapeDataString(id)}",ct),ct);
    public async Task<GoalResult> PauseAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/pause",null,ct),ct);
    public async Task<GoalResult> ResumeAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/resume",null,ct),ct);
    public async Task<GoalResult> CancelAsync(string id,CancellationToken ct=default)=>await Read(await client.Http.PostAsync($"/v1/goals/{Uri.EscapeDataString(id)}/cancel",null,ct),ct);
    public async Task<JsonDocument> StateAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/goals/{Uri.EscapeDataString(id)}/state",ct));
    public async Task<JsonDocument> FrontierAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/goals/{Uri.EscapeDataString(id)}/frontier",ct));
    public async Task<JsonDocument> PlanAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/goals/{Uri.EscapeDataString(id)}/plan",ct));
    public async Task<JsonDocument> RunsAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/goals/{Uri.EscapeDataString(id)}/runs",ct));
    public async Task<JsonDocument> PublishEventAsync(string id,object value,CancellationToken ct=default){var response=await client.Http.PostAsJsonAsync($"/v1/goals/{Uri.EscapeDataString(id)}/events",value,Json,ct);return JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));}
}
public sealed class ActionsClient {
    readonly AcreClient client;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web);
    internal ActionsClient(AcreClient client)=>this.client=client;
    async Task<JsonDocument> Send(string path,HttpMethod method,object? value,CancellationToken ct){using var request=new HttpRequestMessage(method,path){Content=value is null?null:JsonContent.Create(value,options:Json)};var response=await client.Http.SendAsync(request,ct);var text=await response.Content.ReadAsStringAsync(ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
    public Task<JsonDocument> PrepareAsync(object value,CancellationToken ct=default)=>Send("/v1/actions/prepare",HttpMethod.Post,value,ct);
    public async Task<JsonDocument> GetAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/actions/{Uri.EscapeDataString(id)}",ct));
    public Task<JsonDocument> ExecuteAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/execute",HttpMethod.Post,null,ct);
    public Task<JsonDocument> ResultAsync(string id,object value,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/result",HttpMethod.Post,value,ct);
    public Task<JsonDocument> VerifyAsync(string id,object? value=null,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/verify",HttpMethod.Post,value??new{},ct);
    public Task<JsonDocument> RepairAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/repair",HttpMethod.Post,null,ct);
    public Task<JsonDocument> AuthorizeAsync(string id,CancellationToken ct=default)=>Send($"/v1/actions/{Uri.EscapeDataString(id)}/authorize",HttpMethod.Post,null,ct);
}
public sealed class ResourcesClient {
    readonly AcreClient client;readonly string resource;static readonly JsonSerializerOptions Json=new(JsonSerializerDefaults.Web);
    internal ResourcesClient(AcreClient client,string resource){this.client=client;this.resource=resource;}
    async Task<JsonDocument> Send(string path,HttpMethod method,object? value,CancellationToken ct){using var request=new HttpRequestMessage(method,path){Content=value is null?null:JsonContent.Create(value,options:Json)};var response=await client.Http.SendAsync(request,ct);var text=await response.Content.ReadAsStringAsync(ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
    public async Task<JsonDocument> ListAsync(CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/{resource}",ct));
    public async Task<JsonDocument> GetAsync(string id,CancellationToken ct=default)=>JsonDocument.Parse(await client.Http.GetStringAsync($"/v1/{resource}/{Uri.EscapeDataString(id)}",ct));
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
        top_k=value.TopK,strategy=value.Strategy,allow_high_impact=value.AllowHighImpact,workspace_id=value.WorkspaceId};var response=await client.Http.PostAsJsonAsync("/v1/capabilities/discover",payload,Json,ct);
        var text=await response.Content.ReadAsStringAsync(ct);if(!response.IsSuccessStatusCode)throw new AcreException((int)response.StatusCode,text);return JsonDocument.Parse(text);}
}
public sealed class AcreException(int statusCode,string responseBody):Exception($"ACRE HTTP {statusCode}: {responseBody}"){public int StatusCode{get;}=statusCode;public string ResponseBody{get;}=responseBody;}

using System;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Acre.Client;

internal static class Program
{
    private static async Task Main()
    {
        if (string.Equals(Environment.GetEnvironmentVariable("ACRE_RUN_SMOKE"), "true", StringComparison.OrdinalIgnoreCase))
        {
            using (var acre = new AcreClient(new AcreClientOptions(new Uri("http://127.0.0.1:8000"))))
            {
                var result = await acre.Runs.RunAsync(Request());
                Console.WriteLine(result.Status);
            }
            return;
        }

        var handler = new StubHandler();
        using (var http = new HttpClient(handler))
        using (var acre = new AcreClient(new AcreClientOptions(
            new Uri("http://127.0.0.1:8000"),
            HttpClient: http)))
        {
            string? observedCase = null;
            acre.Local.Register(new AcreLocalCapabilityRegistration(
                new AcreCapabilityDefinition("cases.read", "Read the already-authorized case", OperationClass.Read),
                (arguments, context, cancellationToken) =>
                {
                    observedCase = context.LocalContext.GetRequired<AuthorizedCase>().Id;
                    return Task.FromResult(new System.Collections.Generic.Dictionary<string, object?>
                    {
                        ["case.balance"] = 42
                    });
                }));
            var localContext = new AcreLocalContext();
            localContext.Set(new AuthorizedCase("CASE-42", "context-sentinel-never-on-wire"));
            var request = new RunRequest(
                "What is the case balance?",
                new[] { "cases.read" },
                ExecutionMode.ByoExecutor,
                CapabilityMode: CapabilityMode.Explicit,
                Response: new AcreResponseOptions(AcreResponseMode.Answer));
            var result = await acre.Runs.RunAsync(request, new AcreRunExecutionOptions(localContext));
            if (result.Status != "VERIFIED_SUCCESS" || result.Answer?.Text != "Case balance: 42" || observedCase != "CASE-42")
            {
                throw new InvalidOperationException("Acre.Sdk local-context smoke failed.");
            }
            if (handler.SerializedBodies.Contains("context-sentinel-never-on-wire"))
            {
                throw new InvalidOperationException("Local execution context leaked onto the API wire.");
            }
            Console.WriteLine("Acre.Sdk compatibility smoke passed: " + result.Status);
        }
    }

    private sealed class AuthorizedCase
    {
        public AuthorizedCase(string id, string secret) { Id = id; Secret = secret; }
        public string Id { get; }
        public string Secret { get; }
    }

    private static RunRequest Request()
    {
        return new RunRequest(
            "Check invoice INV-2044.",
            new[] { "invoices.get" });
    }

    private sealed class StubHandler : HttpMessageHandler
    {
        public string? LastPath { get; private set; }
        public string SerializedBodies { get; private set; } = string.Empty;

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            LastPath = request.RequestUri == null ? null : request.RequestUri.AbsolutePath;
            var body = request.Content == null
                ? string.Empty
                : await request.Content.ReadAsStringAsync();
            SerializedBodies += body;
            var path = LastPath ?? string.Empty;
            if (request.Method == HttpMethod.Get && path == "/v1/capabilities/cases.read")
            {
                return Json(HttpStatusCode.NotFound, "{\"error\":{\"message\":\"missing\"}}");
            }
            if (request.Method == HttpMethod.Post && path == "/v1/capabilities")
            {
                return Json(HttpStatusCode.OK, "{\"status\":\"REGISTERED\"}");
            }
            if (request.Method == HttpMethod.Post && path == "/v1/runs")
            {
                if (!body.Contains("\"response\":{\"mode\":\"ANSWER\"}")) return Json(HttpStatusCode.BadRequest, "{\"error\":\"response mode missing\"}");
                return Json(HttpStatusCode.OK, "{\"run_id\":\"run_smoke\",\"status\":\"WAITING_FOR_EXECUTOR\",\"result\":{},\"pending_action\":{\"action_id\":\"act_1\",\"capability\":\"cases.read\",\"arguments\":{},\"purpose\":\"EXECUTE\"},\"usage\":{},\"links\":{}}");
            }
            if (request.Method == HttpMethod.Post && path == "/v1/actions/act_1/result")
            {
                return Json(HttpStatusCode.OK, "{\"run_id\":\"run_smoke\",\"status\":\"VERIFIED_SUCCESS\",\"result\":{\"case.balance\":42},\"pending_action\":null,\"usage\":{},\"links\":{},\"answer\":{\"status\":\"ANSWERED\",\"text\":\"Case balance: 42\",\"evidence_refs\":[\"ev_1\"],\"missing_requirements\":[]}}");
            }
            return Json(HttpStatusCode.NotFound, "{\"error\":\"unexpected path\"}");
        }

        private static HttpResponseMessage Json(HttpStatusCode status, string body) => new HttpResponseMessage(status)
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json")
        };
    }
}

using Acre.Client;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

var baseUrl = Environment.GetEnvironmentVariable("ACRE_URL") ?? "http://127.0.0.1:8000";
using var acre = new AcreClient(new AcreClientOptions(new Uri(baseUrl)));

var authorizedCase = new AuthorizedCase("CASE-123", 325000m, 65000m);
var localContext = new AcreLocalContext();
localContext.Set(authorizedCase);

acre.Local.Register(new AcreLocalCapabilityRegistration(
    new AcreCapabilityDefinition(
        "case.read_summary",
        "Read the summary of the case authorized by the host application.",
        OperationClass.Read,
        Arguments: new Dictionary<string, object?>
        {
            ["type"] = "object",
            ["properties"] = new Dictionary<string, object?>(),
            ["additionalProperties"] = false
        },
        Output: new Dictionary<string, object?>
        {
            ["type"] = "object",
            ["properties"] = new Dictionary<string, object?>
            {
                ["mortgage_amount"] = new Dictionary<string, object?> { ["type"] = "number", ["title"] = "Huidig openstaand bedrag", ["x-currency"] = "EUR" },
                ["primary_income"] = new Dictionary<string, object?> { ["type"] = "number", ["title"] = "Primair inkomen", ["x-currency"] = "EUR" }
            },
            ["required"] = new[] { "mortgage_amount", "primary_income" },
            ["additionalProperties"] = false
        },
        SideEffect: "READ_ONLY"),
    (arguments, execution, cancellationToken) =>
    {
        var current = execution.LocalContext.GetRequired<AuthorizedCase>();
        return Task.FromResult(new Dictionary<string, object?>
        {
            ["mortgage_amount"] = current.MortgageAmount,
            ["primary_income"] = current.PrimaryIncome
        });
    }));

var result = await acre.Runs.RunAsync(
    new RunRequest(
        "Wat is het huidige openstaande bedrag?",
        new[] { "case.read_summary" },
        ExecutionMode.ByoExecutor,
        CapabilityMode: CapabilityMode.Explicit,
        Response: new AcreResponseOptions(AcreResponseMode.Answer)),
    new AcreRunExecutionOptions(localContext));

Console.WriteLine(result.Answer?.Text);

internal sealed record AuthorizedCase(string Id, decimal MortgageAmount, decimal PrimaryIncome);

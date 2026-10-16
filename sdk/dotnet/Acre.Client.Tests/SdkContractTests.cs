using Acre.Client;
using Xunit;

namespace Acre.Client.Tests;

public sealed class SdkContractTests
{
    [Fact]
    public void LocalContextReturnsOnlyTheExplicitlyScopedTypedObject()
    {
        var context = new AcreLocalContext();
        var expected = new AuthorizedCase("CASE-42");
        context.Set(expected);

        Assert.Same(expected, context.GetRequired<AuthorizedCase>());
        Assert.Null(context.Get<UnrelatedContext>());
    }

    [Fact]
    public void AnswerModeAndGroundedAnswerAreTyped()
    {
        var request = new RunRequest("What is the balance?", new[] { "case.read" },
            ExecutionMode.ByoExecutor, CapabilityMode: CapabilityMode.Explicit,
            Response: new AcreResponseOptions(AcreResponseMode.Answer));
        var answer = new AcreRunAnswer("ANSWERED", "Balance: 42", new[] { "ev_1" });

        Assert.Equal(AcreResponseMode.Answer, request.Response?.Mode);
        Assert.Equal("ev_1", Assert.Single(answer.EvidenceRefs));
    }

    [Fact]
    public void CombinedAnswerAndDecisionOutputsAreTyped()
    {
        var request = new RunRequest(
            "Determine dossier readiness and the next step",
            new[] { "findesk.dossier.validate" },
            ExecutionMode.ByoExecutor,
            Outputs: new AcreOutputOptions(
                new AcreAnswerOutputOptions(Locale: "nl-NL", Style: "CONCISE"),
                new AcreDecisionOutputOptions(
                    "Which next step is appropriate?",
                    new[]
                    {
                        new AcreDecisionOption("REQUEST_DOCUMENT", "Request a missing document."),
                        new AcreDecisionOption("NO_ACTION", "No action is needed.")
                    })));

        Assert.Equal("nl-NL", request.Outputs?.Answer?.Locale);
        Assert.Equal(2, request.Outputs?.Decision?.Options.Count);
        Assert.Equal(0.65, request.Outputs?.Decision?.MinimumConfidence);
    }

    private sealed record AuthorizedCase(string Id);
    private sealed record UnrelatedContext(string Value);
}

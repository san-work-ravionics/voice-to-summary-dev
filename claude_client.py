"""Creates the Anthropic client used across the app.

On the AWS server, ANTHROPIC_FEDERATION_RULE_ID is set and the client signs in
with the server's IAM role (Workload Identity Federation): no API key is stored.
Elsewhere the SDK's normal lookup applies (ANTHROPIC_API_KEY or `ant auth login`).
"""
import os


def _aws_identity_token():
    import boto3

    sts = boto3.client("sts", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    return sts.get_web_identity_token(
        Audience=["https://api.anthropic.com"],
        SigningAlgorithm="RS256",
        DurationSeconds=900,
    )["WebIdentityToken"]


def make_client():
    import anthropic

    # docker-compose sets these as "" when unset; the SDK needs them absent.
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_FEDERATION_RULE_ID"):
        if not os.environ.get(name):
            os.environ.pop(name, None)

    rule = os.environ.get("ANTHROPIC_FEDERATION_RULE_ID")
    if not rule:
        return anthropic.Anthropic()

    # an API key in the environment would take priority over the federation sign-in
    os.environ.pop("ANTHROPIC_API_KEY", None)
    return anthropic.Anthropic(
        credentials=anthropic.WorkloadIdentityCredentials(
            identity_token_provider=_aws_identity_token,
            federation_rule_id=rule,
            organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=os.environ["ANTHROPIC_SERVICE_ACCOUNT_ID"],
            workspace_id=os.environ.get("ANTHROPIC_WORKSPACE_ID") or None,
        )
    )

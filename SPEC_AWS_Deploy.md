# SPEC — AWS Deployment (on-demand server)

**Updated:** 2026-12-30 (Feature 63)
**Domain:** `voice.ravionics.nl`

The server exists only while it is used. Off: no cost. On: about USD 0.024 an hour with tax.

---

## Architecture

```
Browser → Cloudflare (TLS) → Tunnel "vts-voice" → t3.micro in ap-south-1
                                                    cloudflared → localhost:8743 (app container)
```

- RITA's server and nginx are not in the request path.
- DNS: `voice.ravionics.nl` is a proxied tunnel record. With the server off, Cloudflare shows error 530.
- No Elastic IP; the public address changes each time and is used only for SSH.

## Commands

Run from the repo root on the Mac (in Claude Code: `/voice up|down|status|check`).

| Command | What it does |
|---|---|
| `./voice up` | Creates the server, copies the data to it, starts the latest image and the tunnel, checks `/healthz` |
| `./voice down` | Stops the app, copies the data to `server-data/`, then deletes the server and disk. Stops if the copy fails |
| `./voice backup` | Copies the data from a running server without deleting anything |
| `./voice status` / `check` | Is the server on / are all settings present (no AWS changes) |

`up` and `down` run `terraform apply`, which asks for confirmation: read the plan before typing `yes`.

## Releasing new code

1. Push to `main`. GitHub Actions builds the image and pushes it to GHCR as `:latest`. Nothing is deployed.
2. `./voice up` pulls that image (also works on a server that is already on).

## Settings

`~/.config/vts/vts.env` on the Mac (example: `terraform/vts.env.example`). Never in the repo or Terraform.
A copy is kept on `rita-node` (`~/vts-config/vts.env`, mode 600); `./voice` reads it when the Mac file
leaves a value empty.

| Setting | Used for |
|---|---|
| `GHCR_USER`, `GHCR_PAT` | Pull the private image (`read:packages`) |
| `TUNNEL_TOKEN` | Cloudflare tunnel |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google sign-in (Cloud project 805567778057) |
| `VTS_JWT_SECRET` | Session signing |
| `VTS_BASE_URL` | `https://voice.ravionics.nl`; Google redirect is `/auth/callback` on it |
| `ANTHROPIC_FEDERATION_RULE_ID`, `_ORGANIZATION_ID`, `_SERVICE_ACCOUNT_ID`, `_WORKSPACE_ID` | Claude sign-in; identifiers, not secrets |

## Claude sign-in (no API key)

`claude_client.py` asks AWS STS for an identity token using the server's role and exchanges it with
Anthropic (Workload Identity Federation). Without `ANTHROPIC_FEDERATION_RULE_ID` (local runs) the SDK
uses `ANTHROPIC_API_KEY` or `ant auth login`.

Set up once, by hand; Terraform does not manage these:

| Where | What |
|---|---|
| AWS IAM > Account settings | Outbound identity federation enabled |
| AWS IAM | Managed policy `vts-claude-identity-token` (`sts:GetWebIdentityToken`, audience `https://api.anthropic.com`) attached to `vts-ec2-role`. Must not be inline: the deploy user cannot read inline policies and `terraform plan` would fail |
| Claude Console > Workload identity | Issuer for the account, rule `vts-voice-server` pinned to `arn:aws:iam::852329032043:role/vts-ec2-role`, service account `vts-voice`, workspace `voice-to-summary-workspace` |

If Claude calls fail with 401, the reason is under Workload identity > Authentication events.

## Terraform

`terraform/`: instance (pinned AMI, private IP `10.0.2.14`, metadata hop limit 2 so containers can use
the role), security group, IAM role, key pair, log group `/vts/app`, alarms, alert email.
`server_enabled` switches the instance and its alarms on or off. State is a local file on this Mac.

## Data on the server

`/opt/vts/{audio,phase1..phase8,eval}/output`, `logs`, `run_status` are mounted into the container;
model caches are in the `vts_cache` volume (not backed up, downloaded again when needed).

## Limits of t3.micro (1 GB)

Use Claude for answers. The local and Mistral models do not fit; FAISS may run out of memory (use TF-IDF).

# platform-apps

Every service on the platform has one file here, in its domain's folder. The file says which repository the service comes from, what kind it is and where it runs. This is Hello World's, [`orders/hello-world.yaml`](orders/hello-world.yaml):

```yaml
repositoryId: "1495124721"
profile: http
environments: [development, staging, production]
```

> **Being set up.** No cluster reads this repository yet. The page describes how it will work, and some links lead to pages that are still being written.

**A merge here goes live by itself, production included.** Argo CD in each cluster reads `main` every few minutes.

## Add a service

**A new domain comes first.** Its files do nothing until platform management has handed the domain to each cluster, and nothing reports that. The check cannot see it. Ask an owner before you add the first service in a domain.

1. **Create the repository.** This takes an organization owner's login. Start from [template-container](https://github.com/platform-factory/template-container) or [template-dotnet-webapi](https://github.com/platform-factory/template-dotnet-webapi). Protect its `main` branch with a ruleset that asks for a pull request.
2. **Open one pull request here** that adds `<domain>/<service>.yaml`. The service has the same name as its repository.
3. **Release from your own repository.** Each environment stays empty until `k8s/dev`, `k8s/staging` or `k8s/prod` there names an image.

| Line | Meaning |
|---|---|
| `repositoryId` | GitHub's number for the repository, in quotes. `gh api repos/platform-factory/status-api --jq .id` prints it |
| `profile` | `http` answers web requests. `worker` runs without them. `job` runs once, `cronjob` on a schedule, and a person starts each release of those two |
| `environments` | Any of `development`, `staging` and `production` that [the domain](https://github.com/platform-factory/platform-domains/tree/main/domains) may use |

Only Hello World can publish images today. A second service can be registered but needs its own way to publish.

## Stop a service

**A merge here never stops a running service.** Remove its public address in [edge-config](https://github.com/platform-factory/edge-config), then drop the environment here, or set `environments: []` to retire it. An operator then [removes it from the cluster](https://github.com/platform-factory/platform-config/tree/main/fleet#stop-a-service). Until then it keeps running and keeps taking releases.

Keep the file. It keeps the name taken, and the check refuses a pull request that removes it, a revert included.

**Wrong folder?** In one pull request, set `environments: []` in the old file and add the file in the right folder, with the same ID. Then have the old one removed from the cluster, as above. Until then both run.

## What a file cannot do

The [service chart](https://github.com/platform-factory/platform-config/tree/main/fleet/service) in platform-config decides everything else. A service gets its own name, its domain's namespace, the object types its profile needs and images under its own name. Nothing in a file changes that.

**Nobody else has to approve yet.** The project has one maintainer, who cannot approve their own pull request. Require a second person when one joins.

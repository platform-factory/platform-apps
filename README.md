# platform-apps

Every service on the platform has one file here, in its domain's folder. The file says which repository the service comes from, which path its releases take and which workloads it has. A workload is a part of the service that runs on its own, such as a web server or a worker. This is Hello World's, [`orders/hello-world.yaml`](orders/hello-world.yaml):

```yaml
repositoryId: "1495124721"
pathVersion: reference@1
state: active
workloads:
  hello-world: {profile: http}
```

A service with three workloads, all from one image:

```yaml
repositoryId: "123456"
pathVersion: reference@1
state: active
workloads:
  api: {profile: http}
  worker: {profile: worker}
  migrate: {profile: job}
```

**A merge here goes live by itself, production included.** Argo CD in each cluster reads `main` every few minutes.

## Add a service

**A new domain comes first.** Its files do nothing until platform management has handed the domain to each cluster, and nothing reports that. The check cannot see it. Ask an owner before you add the first service in a domain.

1. **Create the repository.** This takes an organization owner's login. `./pf new` in [platform-domains](https://github.com/platform-factory/platform-domains#start-a-service) writes a filled-in starter and prints the commands for this step and the next. Protect its `main` branch with a ruleset that asks for a pull request.
2. **Open one pull request here** that adds `<domain>/<service>.yaml`. The service has the same name as its repository.
3. **Release from your own repository.** It has a folder per environment and workload, such as `k8s/dev/api`. Nothing runs until that folder names an image.

| Line | Meaning |
|---|---|
| `repositoryId` | GitHub's number for the repository, in quotes. `gh api repos/platform-factory/<service> --jq .id` prints it |
| `pathVersion` | The order in which releases go through environments, from [platform-config](https://github.com/platform-factory/platform-config/tree/main/fleet#environments-and-paths). `reference@1` is development, staging, production. `shared@1` is for tools that every environment shares. [The domain](https://github.com/platform-factory/platform-domains/tree/main/domains) must be allowed in every one of them |
| `state` | `active`, or `retired` for a service that is gone. The file stays, so that nobody can take the name |
| `workloads` | One or more names, each with a `profile` |
| `profile` | `http` answers web requests. `worker` runs without them. `job` runs once, `cronjob` on a schedule, and a person starts each release of those two |

In the cluster, a workload named like its service keeps the plain name, such as `hello-world`. Any other is `<service>--<workload>`, such as `checkout--api`. Renaming a workload makes a new one and leaves the old one running, so choose names you can keep.

**Its image** comes from the [publish workflow](https://github.com/platform-factory/platform-workflows#publish-a-service) that every service shares. The repository has to be [allowed to publish](https://github.com/platform-factory/platform-access#let-a-service-publish-its-image) first.

**A disk or a bucket** is not in this file. The service asks for it in its own repository, and [platform-config](https://github.com/platform-factory/platform-config/tree/main/fleet#disks-and-buckets) has to allow it.

## Stop a service

**A merge here never stops a running service.** Remove its public address in [edge-config](https://github.com/platform-factory/edge-config), then set `state: retired` here. To stop only one workload, remove its line. An operator then [removes it from the cluster](https://github.com/platform-factory/platform-config/tree/main/fleet#stop-a-service). Until then it keeps running and keeps taking releases.

Keep the file. It keeps the name taken, and the check refuses a pull request that removes it, a revert included.

**Wrong folder?** In one pull request, set `state: retired` in the old file and add the file in the right folder, with the same ID. Then have the old one removed from the cluster, as above. Until then both run.

## What a file cannot do

The [service chart](https://github.com/platform-factory/platform-config/tree/main/fleet/service) in platform-config decides everything else. A service gets its own name, its domain's namespace and one image under its own name. Each workload gets its own identity and only the object types its profile needs. Nothing in a file changes that.

**Nobody else has to approve yet.** The project has one maintainer, who cannot approve their own pull request. Require a second person when one joins.

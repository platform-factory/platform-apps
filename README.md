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

**A merge registers the service in every approved environment on its path, including production if listed.** Argo CD reads `main` every few minutes. A starter with `tag: unpublished` deploys nothing. If the service already names a release, registration can put it into production.

## Start your own registry

The four sample files in `orders/` and `observe/` refer to this organization's repositories.

- **New repository.** Before your first push, omit all four samples.
- **GitHub fork.** If you used GitHub's **Fork** button, the samples are already on `main`. The check rejects deletion. Set `state: retired` in each sample you won't run. The check skips its GitHub lookup and keeps the name reserved.

Use your own public repository IDs for every active service, including any shared tools you keep. See the [fork setup](https://github.com/platform-factory/platform-factory/blob/main/docs/installation.md#2-establish-trust-before-creating-clusters).

## Add a service

**A new domain comes first.** Its files do nothing until platform management has handed the domain to each cluster, and nothing reports that. The check cannot see it. Ask an owner before you add the first service in a domain.

1. **Create a public repository.** [Check your Git name and email](https://github.com/platform-factory/platform-factory/blob/main/docs/TRY-IT.md#start-a-new-service) before running `./pf new` in [platform-domains](https://github.com/platform-factory/platform-domains#start-a-service). It makes a local commit and prints the commands to publish the repository and protect `main`. Review the files and commit identity before publishing. Both commands require an organization owner's login here. The [registration check](scripts/check_apps.py) rejects private repositories. An HTTP service still starts with a private endpoint.
2. **Open one pull request here** that adds `<domain>/<service>.yaml`. The service has the same name as its repository.
3. **Publish an image.** Set up the [shared workflow](https://github.com/platform-factory/platform-workflows#publish-a-service) in the service repository. [Publishing access](https://github.com/platform-factory/platform-access#let-a-service-publish-its-image) requires two pull requests and an administrator sync.
4. **Release from your own repository.** Name the published image in the workload's folder for that environment, such as `k8s/dev/api/values.yaml`. [Follow a release](https://github.com/platform-factory/platform-factory/blob/main/docs/design/workload-delivery.md#how-a-release-moves) for promotion and rollback.

| Line | Meaning |
|---|---|
| `repositoryId` | GitHub's number for the repository, in quotes. `gh api repos/platform-factory/<service> --jq .id` prints it |
| `pathVersion` | The order in which releases go through environments, from [platform-config](https://github.com/platform-factory/platform-config/tree/main/fleet#environments-and-paths). `reference@1` is development, staging, production. `shared@1` is for tools that every environment shares. [The domain](https://github.com/platform-factory/platform-domains/tree/main/domains) must be allowed in every one of them |
| `state` | `active`, or `retired` for a service that is gone. The file stays, so that nobody can take the name |
| `workloads` | One or more names, each with a `profile` |
| `profile` | `http` answers web requests. `worker` runs without them. `job` runs once, `cronjob` on a schedule, and a person starts each release of those two |

In the cluster, a workload named like its service keeps the plain name, such as `hello-world`. Any other is `<service>--<workload>`, such as `checkout--api`. Renaming a workload makes a new one and leaves the old one running, so choose names you can keep.

**A disk or a bucket** is not in this file. The service asks for it in its own repository, and [platform-config](https://github.com/platform-factory/platform-config/tree/main/fleet#disks-and-buckets) has to allow it.

## Stop a service

**A merge here never stops a running service.** Remove its public address in [edge-config](https://github.com/platform-factory/edge-config), then set `state: retired` here. To stop only one workload, remove its line. An operator then [removes it from the cluster](https://github.com/platform-factory/platform-config/tree/main/fleet#stop-a-service). Until then it keeps running and keeps taking releases.

Keep the file. It keeps the name taken, and the check refuses a pull request that removes it, a revert included.

**Wrong folder?** In one pull request, set `state: retired` in the old file and add the file in the right folder, with the same ID. Then have the old one removed from the cluster, as above. Until then both run.

## What a file cannot do

The [service chart](https://github.com/platform-factory/platform-config/tree/main/fleet/service) in platform-config decides everything else. A service gets its own name, its domain's namespace and one image under its own name. Each workload gets its own identity and only the object types its profile needs. Nothing in a file changes that.

**Nobody else has to approve yet.** The project has one maintainer, who cannot approve their own pull request. Require a second person when one joins.

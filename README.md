# platform-apps

Every service on the platform has one file here, in its domain's folder. The file says which repository the service comes from, which path its releases take, and which workloads it has. A workload is a part of the service that runs on its own, such as a web server or a worker. The following example is Hello World's file, [`orders/hello-world.yaml`](orders/hello-world.yaml):

```yaml
repositoryId: "1495124721"
pathVersion: reference@1
state: active
workloads:
  hello-world: {profile: http}
```

The following example is a service with three workloads, all from one image:

```yaml
repositoryId: "123456"
pathVersion: reference@1
state: active
workloads:
  api: {profile: http}
  worker: {profile: worker}
  migrate: {profile: job}
```

> **Caution:** A merge registers the service in every approved environment on its path, including production if the path lists it. If the service already names a release, registration can put it into production.

Argo CD reads `main` every few minutes. A starter with `tag: unpublished` deploys nothing.

## Start your own registry

The four sample files in `orders/` and `observe/` refer to this organization's repositories. What you do with them depends on how you copied this repository:

- **New repository.** Before your first push, omit all four samples.
- **GitHub fork.** If you used GitHub's **Fork** button, the samples are already on `main`, and the check rejects their deletion. Set `state: retired` in each sample that you won't run. The check then skips its GitHub lookup and keeps the name reserved.

Use your own public repository IDs for every active service, including any shared tools you keep. For more information, see [Establish trust before creating clusters](https://github.com/platform-factory/platform-factory/blob/main/docs/installation.md#2-establish-trust-before-creating-clusters).

## Add a service

A new domain's files do nothing until platform management has handed the domain to each cluster. Nothing reports that, and the check can't see it. Before you add the first service in a domain, ask an owner to confirm the handoff.

To add a service, follow these steps:

1. [Check your Git name and email](https://github.com/platform-factory/platform-factory/blob/main/docs/TRY-IT.md#start-a-new-service). The next step makes a commit with them.
2. In `platform-domains`, [run `./pf new`](https://github.com/platform-factory/platform-domains#start-a-service). It makes a local commit and prints the commands to publish the repository and protect `main`.
3. Review the files and the commit identity.
4. Run the printed commands that publish the repository and protect `main`. In this organization, both require an organization owner's login. The repository must be public. The [registration check](scripts/check_apps.py) rejects private ones. An HTTP service still starts with a private endpoint.
5. In this repository, open one pull request that adds `DOMAIN/SERVICE.yaml`. Replace `DOMAIN` with the service's domain and `SERVICE` with the service's name, which is the same as its repository's name.
6. In the service repository, set up the [shared publishing workflow](https://github.com/platform-factory/platform-workflows#publish-a-service) and publish an image. [Publishing access](https://github.com/platform-factory/platform-access#let-a-service-publish-its-image) requires two pull requests and an administrator sync.
7. In the service repository, release the image to an environment: name it in the workload's folder for that environment, such as `k8s/dev/api/values.yaml`. For more information about promotion and rollback, see [How a release moves](https://github.com/platform-factory/platform-factory/blob/main/docs/design/workload-delivery.md#how-a-release-moves).

The following table describes the fields in a service file:

| Field | Meaning |
|---|---|
| `repositoryId` | GitHub's number for the repository, in quotes. To print it, run `gh api repos/platform-factory/SERVICE --jq .id`. |
| `pathVersion` | The order in which releases go through environments, from the [paths in `platform-config`](https://github.com/platform-factory/platform-config/tree/main/fleet#environments-and-paths). `reference@1` is development, staging, and production. `shared@1` is for tools that every environment shares. The [domain's record](https://github.com/platform-factory/platform-domains/tree/main/domains) must allow every environment on the path. |
| `state` | `active`, or `retired` for a service that is gone. The file stays, so that nobody can take the name. |
| `workloads` | One or more names, each with a `profile`. |
| `profile` | `http` answers web requests. `worker` runs without them. `job` runs once, and `cronjob` runs on a schedule. A person starts each release of a `job` or `cronjob`. |

In the cluster, a workload with the same name as its service keeps the plain name, such as `hello-world`. Any other workload is named `SERVICE--WORKLOAD`, such as `checkout--api`. Renaming a workload makes a new one and leaves the old one running, so choose names you can keep.

A disk or a bucket isn't in this file. The service asks for it in its own repository, and [`platform-config` has to allow it](https://github.com/platform-factory/platform-config/tree/main/fleet#disks-and-buckets).

## Stop a service

A merge here never stops a running service. To stop one, follow these steps:

1. In [`edge-config`](https://github.com/platform-factory/edge-config), remove the service's public address.
2. In this repository, set `state: retired` in the service's file. To stop only one workload, remove its line instead.
3. Have an operator [remove it from the cluster](https://github.com/platform-factory/platform-config/tree/main/fleet#stop-a-service). Until then, it keeps running and keeps taking releases.

Keep the file, because it keeps the name taken. The check refuses a pull request that removes the file, even if the pull request is a revert.

### Move a service to another folder

If a service's file is in the wrong folder, follow these steps:

1. In one pull request, set `state: retired` in the old file and add a file with the same ID in the right folder.
2. Have an operator remove the old service from the cluster, as in the preceding procedure. Until then, both run.

## Limits of a service file

The [service chart](https://github.com/platform-factory/platform-config/tree/main/fleet/service) in `platform-config` decides everything else. A service gets its own name, its domain's namespace, and one image under its own name. Each workload gets its own identity and only the object types that its profile needs. Nothing in a file changes that.

Nobody else has to approve yet. The project has one maintainer, who can't approve their own pull request. When a second person joins, require their approval.

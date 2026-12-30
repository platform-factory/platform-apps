#!/usr/bin/env python3
"""Check the service files and where they sit.

Every file <domain>/<service>.yaml here lets one repository run in the clusters,
production included, a few minutes after the merge. The chart that reads it
(platform-config, fleet/service) refuses a wrong field. This check refuses the
same mistakes before the merge, and adds what a chart cannot see: other files,
the approved domains, and GitHub.

  [layout]       a service file is exactly <domain>/<service>.yaml. Argo CD's
                 pattern also matches a deeper file, and ignores a .yml. No links
                 and no Git submodules: either can stop Argo CD reading any of it.
  [document]     one YAML mapping, with no key written twice and no line that
                 starts with %, which Argo CD's YAML reader may refuse.
  [fields]       repositoryId, pathVersion, state and workloads, and nothing else.
  [name]         the service's name, which is also its repository and its image.
  [domain]       the folder is a domain in platform-domains. A retired file may
                 outlive its domain, or it would block every later change.
  [state]        active or retired. A retired service keeps its name.
  [path]         a path that platform-config publishes, and the domain may run in
                 every one of its environments. None is skipped.
  [workloads]    at least one, each with a name of its own and one profile: http,
                 worker, job or cronjob.
  [environments] only in a file that still has the format before several workloads,
                 which had one profile and a list of environments.
  [repository-id] a quoted number. Unquoted, YAML tools turn it into 1.49e+09.
  [unique]       no name, repository or Application name is used twice. A retired
                 file frees its repository, and its name for that repository only.
  [deleted]      no file disappears. Set state: retired instead.
  [github]       the repository exists under that ID, is public, and its main
                 branch has a ruleset that asks for a pull request.

  python3 scripts/check_apps.py --domains ../platform-domains \\
    --config ../platform-config [--before ../before]
  python3 scripts/check_apps.py --self-test      # tests/check-fixtures, no network

--repo checks another checkout. The workflow uses it to run main's copy of this
script on a pull request too, which catches a pull request that loosens a rule and
uses it by mistake. The workflow itself still comes from the pull request.
"""

import argparse
import json
import os
import pathlib
import re
import sys
import tempfile
import urllib.error
import urllib.request

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "check-fixtures"
OTHER_FOLDERS = {".git", ".github", "scripts", "tests"}
FIELDS = {"repositoryId", "pathVersion", "state", "workloads"}
# The format before several workloads. Remove it once no file uses it.
OLD_FIELDS = {"repositoryId", "profile", "environments"}
STATES = ("active", "retired")
PROFILES = ("http", "worker", "job", "cronjob")
NAME = re.compile(r"[a-z]([a-z0-9]*(-[a-z0-9]+)*)?")
REPOSITORY_ID = re.compile(r"[1-9][0-9]{0,18}")
PATH_VERSION = re.compile(r"(?=.{1,60}$)[a-z][a-z0-9]*(-[a-z0-9]+)*@[1-9][0-9]{0,3}")
# Helm reads some of these as true or false when they stand alone, so the name would change.
NOT_WORKLOADS = {"default", "y", "n", "yes", "no", "on", "off", "true", "false", "null"}


class NoRepeatedKeys(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key) for key, _ in node.value]
        if len(keys) != len(set(keys)):
            raise yaml.YAMLError("a key is written twice")
        return super().construct_mapping(node, deep)


def approved(platform_domains):
    """{domain: the environments it may run in}, from a platform-domains checkout."""
    files = (platform_domains / "domains").glob("*/domain.yaml")
    return {f.parent.name: yaml.safe_load(f.read_text())["environments"] for f in files}


def published(platform_config):
    """{path version: its environments in order}, from a platform-config checkout."""
    if platform_config is None:
        return {}
    values = yaml.safe_load((platform_config / "fleet" / "dev" / "values.yaml").read_text())
    return values.get("paths") or {}


def is_yaml(path):
    """By name, not by suffix: Python sees no suffix in a file called just ".yaml", Argo CD does."""
    return path.name.lower().endswith((".yaml", ".yml"))


def service_files(repo):
    """Every YAML file that is not part of this repository's own tooling."""
    files = [p for p in sorted(repo.rglob("*")) if is_yaml(p) and not p.is_symlink()]
    return [p.relative_to(repo) for p in files if p.relative_to(repo).parts[0] not in OTHER_FOLDERS]


def valid_name(name):
    return isinstance(name, str) and len(name) <= 40 and bool(NAME.fullmatch(name))


def in_cluster(service, workload):
    """What the cluster calls a workload. The service chart in platform-config decides it."""
    return service if workload == service else f"{service}--{workload}"


def check_repo(repo, domains, paths, before=None):
    """Return (problems, services). problems is a list of (rule, message)."""
    problems, services, earlier = [], [], []

    def refuse(rule, message):
        problems.append((rule, message))

    def check_old(path, domain, service):
        """The format before several workloads. Return whether the service runs anywhere."""
        environments = service["environments"]
        if service["profile"] not in PROFILES:
            refuse("workloads", f"{path}: profile is one of {', '.join(PROFILES)}")
        if not isinstance(environments, list) or len(environments) != len(set(map(str, environments))):
            refuse("environments", f"{path}: environments is a list without repeats")
        else:
            for environment in environments:
                if domain in domains and environment not in domains[domain]:
                    refuse("environments", f"{path}: {domain} may not run in {environment}")
        return bool(environments)

    def check_new(path, domain, name, service):
        """Return whether the service is active."""
        version, workloads = service["pathVersion"], service["workloads"]
        if service["state"] not in STATES:
            refuse("state", f"{path}: state is active or retired")
        active = service["state"] != "retired"
        if not isinstance(version, str) or not PATH_VERSION.fullmatch(version):
            refuse("path", f"{path}: write pathVersion like reference@1")
        elif active and version not in paths:  # A retired service may outlive its path.
            refuse("path", f"{path}: {version} is not published. Choose from {', '.join(sorted(paths)) or 'none, because --config is missing'}")
        elif active:
            for environment in paths[version]:
                if domain in domains and environment not in domains[domain]:
                    refuse("path", f"{path}: {version} goes through {environment}, where {domain} may not run")
        if not isinstance(workloads, dict) or not workloads:
            refuse("workloads", f"{path}: name at least one workload, like api: {{profile: http}}")
            return active
        for workload, settings in workloads.items():
            if not valid_name(workload) or workload in NOT_WORKLOADS:
                refuse("workloads", f"{path}: {workload}: use at most 40 lowercase letters, digits and single hyphens, not default or a word like yes or no")
                continue
            if not isinstance(settings, dict) or set(settings) != {"profile"}:
                refuse("workloads", f"{path}: {workload} needs a profile and nothing else")
            elif settings["profile"] not in PROFILES:
                refuse("workloads", f"{path}: the profile of {workload} is one of {', '.join(PROFILES)}")
            full = f"{domain}-{in_cluster(name, workload)}"
            if len(full) > 53:  # Argo CD uses it as a Helm release name.
                refuse("name", f"{path}: {full} has {len(full)} characters, and the limit is 53")
        return active

    for path in sorted(repo.rglob("*")):
        if path.is_symlink():
            refuse("layout", f"{path.relative_to(repo)}: links are not allowed")
        elif path.parent.parent == repo and path.parent.name in domains and not is_yaml(path):
            refuse("layout", f"{path.relative_to(repo)}: Argo CD never reads this. Name it <service>.yaml")
    if (repo / ".gitmodules").exists():
        refuse("layout", ".gitmodules: Git submodules are not allowed")

    for path in service_files(repo):
        if len(path.parts) != 2 or path.suffix != ".yaml" or not (repo / path).is_file():
            refuse("layout", f"{path}: a service file is exactly <domain>/<service>.yaml")
            continue
        domain, name = path.parts[0], path.stem
        if not valid_name(name) or name in ("default", domain):
            refuse("name", f"{path}: use at most 40 lowercase letters, digits and single hyphens, not default or the domain")
        if len(f"{domain}-{name}") > 53:  # Argo CD uses it as a Helm release name.
            refuse("name", f"{path}: <domain>-<service> has at most 53 characters")
        try:
            text = (repo / path).read_text()
            if any(isinstance(token, yaml.DirectiveToken) for token in yaml.scan(text)):
                raise yaml.YAMLError("a line may not start with %")
            service = yaml.load(text, NoRepeatedKeys)
        except (yaml.YAMLError, ValueError, TypeError, RecursionError) as error:
            refuse("document", f"{path}: {error}")
            continue
        if not isinstance(service, dict):
            refuse("document", f"{path}: must hold one YAML mapping")
            continue
        if set(service) not in (FIELDS, OLD_FIELDS):
            refuse("fields", f"{path}: needs exactly {', '.join(sorted(FIELDS))}")
            continue
        number = service["repositoryId"]
        if set(service) == FIELDS:
            active = check_new(path, domain, name, service)
        else:
            active = check_old(path, domain, service)
        # Only a file main already holds may outlive its domain. A new one is a mistake.
        kept = not active and (before is None or (before / path).exists())
        if domain not in domains and not kept:
            refuse("domain", f"{path}: {domain} is not a domain in platform-domains")
        if not isinstance(number, str) or not REPOSITORY_ID.fullmatch(number):
            refuse("repository-id", f'{path}: write the ID in quotes, like repositoryId: "1495124721"')
        elif active:  # A retired service's repository may be gone.
            services.append((path, name, number))
        for other, other_name, other_number, other_active in earlier:
            both_run = active and other_active
            if name == other_name and (both_run or number != other_number):
                refuse("unique", f"{path}: service name {name} is already used by {other}")
            if number == other_number and both_run:
                refuse("unique", f"{path}: repository {number} is already used by {other}")
            # Argo CD reads only the path, so this clash counts for a retired file too.
            if f"{domain}-{name}" == f"{other.parts[0]}-{other_name}":
                refuse("unique", f"{path}: Application {domain}-{name} is already used by {other}")
        earlier.append((path, name, number, active))

    if before is not None:
        for path in service_files(before):
            if not (repo / path).exists():
                refuse("deleted", f"{path}: keep the file and set state: retired. The name stays taken")
    return problems, services


def github(path):
    """One read of GitHub's public API. None when there is no such thing."""
    request = urllib.request.Request("https://api.github.com" + path)
    if os.getenv("GH_TOKEN"):  # Only for the request limit. It reads nothing private.
        request.add_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def check_github(services, owner, ask=github):
    problems = []
    for path, name, number in services:
        repository = ask(f"/repos/{owner}/{name}")
        # GitHub answers for a renamed repository too, so compare the name it gives back.
        if (
            repository is None
            or repository["private"]
            or repository["full_name"].lower() != f"{owner}/{name}".lower()
        ):
            problems.append(("github", f"{path}: there is no public repository {owner}/{name}. Create it first"))
            continue
        if str(repository["id"]) != number:
            problems.append(("github", f'{path}: {owner}/{name} has another ID. Write repositoryId: "{repository["id"]}"'))
        if repository["archived"] or repository["default_branch"] != "main":
            problems.append(("github", f"{path}: {owner}/{name} must be active, with main as its default branch"))
        rules = ask(f"/repos/{owner}/{name}/rules/branches/main") or []
        if "pull_request" not in {rule["type"] for rule in rules}:
            problems.append(("github", f"{path}: protect main in {owner}/{name} with a ruleset that asks for a pull request. A merge there can reach production"))
    return problems


def self_test():
    """Each bad fixture must be refused by the rule it names, and each good one pass."""
    domains, paths, failed = approved(FIXTURES), published(FIXTURES / "config"), 0
    for case in sorted((FIXTURES / "must-fail").iterdir()) + sorted((FIXTURES / "must-pass").iterdir()):
        before = case / "before"
        problems, _ = check_repo(case / "head", domains, paths, before if before.exists() else None)
        found = {rule for rule, _ in problems}
        expected = case / "expect"
        ok = expected.read_text().strip() in found if expected.exists() else not found
        failed += not ok
        print("ok  " if ok else "FAIL", f"{case.parent.name}/{case.name}: {', '.join(sorted(found)) or 'passed'}")

    # Made here, because this repository may not hold either one.
    for label, name in (("a link", "orders"), ("a Git submodule", ".gitmodules")):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / name
            path.symlink_to("/etc") if label == "a link" else path.write_text("")
            ok = [rule for rule, _ in check_repo(path.parent, domains, paths)[0]] == ["layout"]
        failed += not ok
        print("ok  " if ok else "FAIL", label)

    # The GitHub rule, with prepared answers instead of the network.
    good = {"full_name": "o/api", "id": 7, "private": False, "archived": False, "default_branch": "main"}
    protected = [{"type": "pull_request"}]
    for label, repository, rules, refused in (
        ("real repository", good, protected, False),
        ("no repository", None, protected, True),
        ("private", dict(good, private=True), protected, True),
        ("renamed", dict(good, full_name="o/new"), protected, True),
        ("another ID", dict(good, id=8), protected, True),
        ("archived", dict(good, archived=True), protected, True),
        ("another default branch", dict(good, default_branch="trunk"), protected, True),
        ("unprotected main", good, [], True),
    ):
        def answer(path, repository=repository, rules=rules):
            return rules if path.endswith("/main") else repository

        ok = bool(check_github([("orders/api.yaml", "api", "7")], "o", answer)) == refused
        failed += not ok
        print("ok  " if ok else "FAIL", "github:", label)
    return failed == 0


def main():
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--repo", type=pathlib.Path, default=ROOT, help="the checkout to check, by default this one")
    cli.add_argument("--domains", type=pathlib.Path, help="a checkout of platform-domains")
    # From the environment too, so the workflow can run main's older copy of this script,
    # which has no such option, with the same command.
    config = os.getenv("PLATFORM_CONFIG")
    cli.add_argument("--config", type=pathlib.Path, default=config and pathlib.Path(config),
                     help="a checkout of platform-config, for the published paths. Only a file with a pathVersion needs it")
    cli.add_argument("--before", type=pathlib.Path, help="a checkout of the branch this will merge into")
    cli.add_argument("--owner", default=os.getenv("GITHUB_REPOSITORY_OWNER", "platform-factory"))
    cli.add_argument("--self-test", action="store_true")
    args = cli.parse_args()
    if args.self_test:
        sys.exit(0 if self_test() else 1)
    if args.domains is None:
        cli.error("--domains is required unless --self-test is given")
    problems, services = check_repo(args.repo, approved(args.domains), published(args.config), args.before)
    if not problems:  # A refused name may not even fit in a web address.
        problems = check_github(services, args.owner)
    for rule, message in problems:
        print(f"::error::[{rule}] {message}")  # GitHub shows these lines on the pull request.
    if not problems:
        print(f"ok   {len(services)} service files pass")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

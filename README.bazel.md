# Bazel source build (AMD64)

The owner exports `//:sonic_snmpagent_wheel` (`asyncsnmp-2.1.0-py3-none-any.whl`),
`//:sonic_snmpagent` (the Python source library), and `//:snmp_install`
(`usr/share/snmp/sysDescr_pass.py`, root-owned, mode 0755, timestamp zero).
The TAR preserves the file installation performed by `python3 -m sonic_ax_impl install`.
No DEB package is produced, and existing Make/setup.py/Debian paths remain available.

```sh
bazel build //:sonic_snmpagent_wheel //:snmp_install
(cd tests/bazel && bazel test //:unit_tests //:installed_wheel_test)
```

Use native Debian Trixie AMD64 and Python 3.13 for the test application. The
Common binding's declared Trixie native libraries are not a compatible loader
runtime for an Ubuntu host. CI runs inside the pinned Trixie container.

The wheel preserves setup.py's package selection, package data, version,
Requires-Dist and empty `high_perf` extra. Add new Python files under `src/`;
Bazel selects them directly, and CI compares the complete wheel with setup.py.
Runtime requirements are listed once, in `install-requirements.txt`, which both read.
Update both definitions when changing other package metadata or install destinations.
The install TAR has no native ELF files, so it needs no debug-symbol TAR.

Production applications supply the existing SWSS Common binding and
`sonic-py-common` owner interfaces. Runtime `natsort`, `psutil` and
`python-arptable` inputs are locked in the source module. The historical wheel
metadata declares only psutil and python-arptable; this change preserves that
contract rather than claiming that pip alone supplies the whole SONiC runtime.
Platform-common is an independent `docker-snmp` runtime dependency, not a source
or import dependency of this SNMP wheel.

`tests/bazel` is a separate test application pinned to the merged sonic-buildimage
PR #64 source revision. It reuses py-common, Common and the existing installed-wheel
fixture instead of recreating their rules. That development root is not a production
module dependency. The original suite retains its mocks, data and assertions (419 passing tests and seven existing multi-namespace skips at this baseline); its
legacy `swsssdk` mock adapter is built from the exact owner source revision selected
by that image baseline, as a test-only locked pip input.

The installed test checks all package/data bytes, dependency metadata, the
entrypoint help, AgentX encoding, and the install TAR. A private Redis instance
supplies a hostname to the installed owner's real SysNameMIB; a private snmpd
receives its AgentX registration and answers actual SNMP GET and GETNEXT requests.
Each service uses a temporary socket/configuration and is terminated in cleanup.
This is an installed component test, not a claim that every SNMP Docker path has
already migrated or that physical hardware was exercised. CI retains the exact
wheel/TAR hashes, original test inventory, query responses, module graphs and
generated Bazel lockfiles.

The test-service APT lock uses Debian's existing Trixie snapshots and imports
pinned snmp/snmpd/Redis packages; it does not define another compilation-tool set.
To refresh deliberately, review the snapshots and selections in
`tests/bazel/refresh/MODULE.bazel`, then run:

```sh
(cd tests/bazel/refresh && bazel build @snmp_test_services//snmp @snmp_test_services//snmpd @snmp_test_services//redis-server)
python3 tests/bazel/refresh/export_lock.py
```

Review the changed versions, archive hashes and transitive package closure, then
rerun the installed test. Ordinary builds consume `tests/bazel/apt.lock.json`
directly and do not resolve the refresh workspace.

## Bazel-only merge queue

`Merge readiness` preserves the existing required PR checks, including their
configured app bindings, but requires only `Bazel queue validation` on
`gh-readonly-queue/master/*` commits. The queue check succeeds only after every
job in the existing Bazel workflow succeeds; skipped, cancelled, missing, or
failed jobs do not pass. Bazel remains optional on ordinary PRs.

The trusted reporter runs from the default branch, never from PR or queue
code. It checks both PR-head and test-merge results, preferring matching
test-merge results per producer when present, and reconciles on
check/status and relevant workflow events. Head results from producers
absent on the test-merge commit remain required. Only the event's affected PRs or queue SHA are
reconciled; there are no scheduled or full-repository scans. Manual runs
require a `pull_request` number; rerun the relevant CI workflow to retry
queue reconciliation. A read-only job resolves the publication SHAs first. Report jobs serialize
fresh evaluation and publication by destination SHA across PR-head,
test-merge, and manual events, with independent jobs for unrelated SHAs. Existing PR pipelines,
tests, coverage reporting, Semgrep, and CodeQL remain unchanged. Queue refs
do not run those legacy pipelines or scans; no coverage-app changes are needed.

### Administrator activation after merging

**Activation blocked:** GitHub Actions does not uniquely identify this reporter.
Another workflow can emit a check named `Merge readiness`. Do not replace
existing required checks or activate aggregate enforcement until a separately
trusted reporter identity is configured. This decision is deferred; the steps
below describe the intended rollout, not permission to activate it now.

PRs associated with the same event combine test-merge results conservatively.
Actions checks are bound to their workflow, and independent producers
cannot mask failures. PR reconciliation failures revoke known PR-head statuses without invalidating
independently evaluated queue commits; queue errors are isolated per SHA.
Event PR metadata and an independent associated-PR lookup identify affected
heads without repository-wide discovery, including test-merge-to-head mapping.
Queue readiness requires the latest Bazel merge-group run/attempt to complete
successfully and all configured gates to pass; unfinished or missing gates
cannot reuse an earlier run's success. Run metadata is rechecked after reading
the latest jobs. Delayed events from older executions cannot override
verified completion of the current run. A queue SHA also identified as a PR head in the event payload is blocked
because one status cannot represent both policies independently.
Revocation remains best effort if all target discovery or status writes fail.

1. Run the `Merge readiness` workflow on `master` with a `pull_request`
   number and verify its status on that PR. The new trusted workflow cannot be exercised from this fork PR.
2. In **every** branch protection and ruleset applying to `master`, replace
   the individual required-status entries with only `Merge readiness`, using
   GitHub Actions as the expected source. Keeping the old individual entries
   would make the queue wait for checks that intentionally do not run there.
3. Preserve required reviews and other non-CI protections, then enable
   **Require merge queue**. Use a status-check timeout that accommodates the
   longest existing Bazel job plus runner waiting and reporter reconciliation.
4. Exclude `refs/heads/gh-readonly-queue/master/*` from unrelated broad
   branch-lifecycle rulesets, or provide a suitable queue bypass, so GitHub can
   create, update, and delete its temporary refs.

Azure CI must honor the YAML branch filters, not an override that includes
queue refs.

Keep `PR_CHECKS` in `.github/scripts/merge_readiness.py` synchronized with
future changes to the mandatory PR policy. This is aggregate enforcement:
the original individual required-status settings must be replaced, not retained.

When adding Bazel jobs, also update `queue-validation.needs` in
`.github/workflows/bazel.yml` so the queue gate still requires all of them.

Recommended queue status-check timeout: **180 minutes**.

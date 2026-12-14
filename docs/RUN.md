# Windows 11 and VMware Workstation

For a two-minute review, open [Junction lab](../tools/lab.html) from a **local checkout**. Keep tools/cases.js and tools/film/study.js in place. All 27 settings work offline. Replay the original multi-source session in [Trace inspector](../tools/replay.html) by selecting [demo.jsonl](../submission/evidence/demo.jsonl).

## Native run

Use Windows 11 x64, Python 3.11+ on PATH as python, Windows OpenSSH client, VMware Workstation with vmrun and a private NAT network, and [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere). Deploy the license in myQNX. Install QNX SDP 8.0 Windows host tools, x86_64 target and mkqnximage VMware components using Software Center. The launcher assumes C:\qnx800 unless QNX_BASE is set. Use a short checkout path without spaces. No Linux host is needed.

In VMware Virtual Network Editor check VMnet8. Choose an unused IPv4 address on its subnet outside the DHCP range, excluding the gateway and host. This machine used 192.168.249.71 on a /24. Substitute your address and vmrun location below. From PowerShell in the checkout run

```powershell
.\blindclock.cmd 192.168.249.71 --setup --vmrun "F:\Apps\VMware\vmrun.exe" --serve
```

The command loads qnxsdp-env.bat, creates a dedicated Ed25519 identity under %USERPROFILE%\.ssh\bc-vmware if absent, and creates a headless x86_64 UEFI guest under build\vmware if absent. It uses one vCPU, 1 GiB RAM, VMware NAT and no nested virtualization. The address is configured at creation. Reuse that address on subsequent runs. The script pins the generated SSH host key, builds ten programs, deploys to /tmp/blindclock, runs three trials and computes the replay matrix. Expect several minutes. Keep the development guest on a trusted private network. Never publish build/, guest disks or keys.

Open the [live testbed](http://127.0.0.1:8787/live) to launch the supervised QNX processes. [Fault walkthrough and kernel evidence](TESTBED.md). With the testbed active, close the bridge with Ctrl+C before running any separate daemon tests. Leaving the browser tab does not end the session.

Open [the local lab](http://127.0.0.1:8787/) after the server announces readiness. Each radio change runs two native bc-lab jobs over SSH. The scrubber replays those results locally. The scheduling table always comes from the most recent completed suite. Stop the HTTP server with Ctrl+C. For an already deployed and running guest use the command below or double-click [Live-Testbed.cmd](../Live-Testbed.cmd) on the configured host. The launcher uses 192.168.249.71 by default. Pass another address as the first argument to override it.

```powershell
.\blindclock.cmd 192.168.249.71 --serve-only
```

Omit --serve for tests only. Inspect build/results for the three raw logs, traces, hashes, cases and timings. The checked-in evidence is separate. The guest persists so you can use the [codelab](CODELAB.md). To stop it, close the bridge, use the codelab SSH command, issue `shutdown -b` inside the guest and power off the halted BC guest in VMware. The VMX is build/vmware/local/vmware_files/vmware.vmx.

## Acceptance experiments

The entry point for saved runs is `python tools/acceptance.py`. To collect new measurements, close the bridge and run `python tools/study_build.py` from an SDK prompt. It calls `make -B studies` and records the compiler, flags, input hashes and 18 binary hashes. A native study capture rechecks these before transfer and saves build.json with the launch script digest. Rebuild after changing a source file. Earlier captures include host binary fingerprints and were checked by a separate clean rebuild. Their original collection predates this build manifest. See [process death](ACCEPTANCE.md), [host timing](LINK-RESULTS.md), [clock and motion studies](STUDIES.md) and the [fixed cadence results](CADENCE-RESULTS.md).

## Troubleshooting

* Inspect build/vmware/output/console.log for startup. BIOS mode did not produce reachable networking on the test host. Use UEFI. Verify the NAT subnet, address and VMware services.
* Run `call C:\qnx800\qnxsdp-env.bat`, `qcc -V` and `make -B` in cmd.exe to isolate compiler problems. The compiler target is gcc_ntox86_64, C11 with _QNX_SOURCE, -O2, -Wall and -Wextra. Do not disable assertions.
* The guest runner expects a dedicated VM with no existing blindclock.v2 service. It uses the development image's root account, SCP legacy mode and pinned OpenSSH settings. Check the local public key and host key if login fails.
* The host helper uses the Python standard library. Optional UI tests need Playwright with Chromium. From the project root run `py -3.13 -X utf8 tests/viewer.py`, `py -3.13 tests/lab.py` and, with the guest deployed and port 8787 free, `py -3.13 tests/lab.py --live 192.168.249.71`.

[QNX image generator](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkqnximage.html) · [QNX compiler](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/q/qcc.html)

## Refreshing artifacts

Use --export on a full run to update tools/cases.js with the new offline comparisons and timing results. Review the logs under build/results before updating submission/evidence. For the submission film and single-file interactive player see the [film instructions](../tools/film/README.md). For a separate legacy WebM recording of the single-drive lab use `py -3.13 tools/record.py 192.168.249.71` with Playwright and Chromium installed, a deployed guest, no active daemon and port 8787 free. Output goes to build/BlindClock.webm. The terminal panel streams real SSH output. Timing data comes from the last full run.

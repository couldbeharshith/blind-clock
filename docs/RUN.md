# Build and run BlindClock

**Target** · QNX OS 8.0.0 x86_64 in VMware Workstation, UEFI, one virtual CPU, 1 GiB RAM.

**Toolchain** · Windows 11 x64, QNX SDP 8.0, `qcc -Vgcc_ntox86_64` (GCC 12.2.0), C11 and Make. See the [Makefile](../Makefile).

## 1. Set up the host

- Activate [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere). In QNX Software Center install the Windows host tools, x86_64 target and mkqnximage VMware components. Set `QNX_BASE` if the SDK is outside `C:\qnx800`.
- Install Python 3.11+ as `python` on PATH, Windows OpenSSH Client and VMware Workstation with vmrun. Clone into a short path without spaces.
- Use a dedicated development VM on a private NAT network. In VMware Virtual Network Editor, choose a free VMnet8 address outside the DHCP pool, excluding the host and gateway.

## 2. Build, deploy and test

From PowerShell in the repository root, substitute your address and vmrun path.

```powershell
.\blindclock.cmd 192.168.249.71 --setup --vmrun "F:\Apps\VMware\vmrun.exe" --serve
```

The launcher loads the SDK, creates an SSH key under `%USERPROFILE%\.ssh\bc-vmware`, creates the guest under `build/vmware`, builds ten programs and deploys them to `/tmp/blindclock`. It runs [the native suite](../tools/target.sh) three times. Compare `build/results` with the [sample log](../evidence/run1.log). Omit `--serve` for tests only.

## 3. Stop a sensor

Open the [live testbed](http://127.0.0.1:8787/live). Stop **Roadside**. Object 17 loses precision while LiDAR keeps tracking object 23. Restart Roadside and check that its PID changes while the daemon PID stays the same. The [junction lab](http://127.0.0.1:8787/) runs timing experiments on the guest.

Close the bridge with Ctrl+C before running the [codelab](CODELAB.md) or other daemon tests. To reconnect to a running, deployed guest, use `.\blindclock.cmd 192.168.249.71 --serve-only` with its original address. To shut down, use the codelab SSH command, run `shutdown -b` in the guest and power off the halted VM.

## Offline checks

- Run `python tools/acceptance.py` to verify captured results and `python tools/check.py evidence/demo.jsonl` to check the IPC trace. Open [the viewer](../tools/replay.html) locally and select that trace.
- Run `python tools/film/package.py` and open `build/BlindClock-Interactive.html` in Chrome or Edge. Playback uses recorded data. The [hosted demo](https://blind-clock.vercel.app/) needs no setup.

<details>
<summary>Troubleshooting and additional measurements</summary>

Check `build/vmware/output/console.log`, VMnet8 and VMware services for startup issues. For build errors, run `call C:\qnx800\qnxsdp-env.bat`, `qcc -V` and `make -B` in Command Prompt. Keep assertions enabled.

To build the optional studies, run `python tools/study_build.py` in an SDK prompt. For a fresh instrumented run, install Playwright and Chromium, close the bridge and use a separate checkout. The commands below replace recorded results and lab data.

```powershell
cmd /d /c 'call C:\qnx800\qnxsdp-env.bat && py -3.13 tools\windows.py 192.168.249.71 --setup --vmrun F:\Apps\VMware\vmrun.exe --trace --export --sites --live-test'
py -3.13 tools/film/evidence.py
```

</details>

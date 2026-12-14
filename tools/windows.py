"""Run from a Windows SDP 8.0 prompt against a dedicated VMware guest."""

import argparse, hashlib, http.server, ipaddress, itertools, json, os, re, shutil
import subprocess as sp
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
build = Path.cwd() / 'build'
vm = build / 'vmware'
vmx = vm / 'local/vmware_files/vmware.vmx'
key = Path.home() / '.ssh/bc-vmware'
ssh = Path(os.environ['WINDIR']) / 'System32/OpenSSH'
bins = [
    'blindclockd',
    'bc-demo',
    'bc-test',
    'bc-ipc-test',
    'bc-latency',
    'bc-watch',
    'bc-lab',
    'bc-fault',
    'bc-live',
    'bc-fleet',
]
out = build / 'results'
cases = list(itertools.product([100, 400, 800], [0, 100, 400], [0, 800, 1600]))


def run(*cmd, **kw):
    return sp.run(cmd, check=True, text=True, **kw)


def setup():
    if not vmx.exists():
        key.parent.mkdir(exist_ok=True)
        if not key.exists():
            run(ssh / 'ssh-keygen.exe', '-q', '-t', 'ed25519', '-N', '', '-f', key)
        shutil.copyfile(str(key) + '.pub', build / 'bc.pub')
        vm.mkdir(exist_ok=True)
        run(
            shutil.which('mkqnximage.bat'),
            '--type=vmware',
            '--arch=x86_64',
            '--hostname=bcvm',
            '--cpu=1',
            '--ip=' + ip,
            '--boot-mode=uefi',
            '--ssh-ident=../bc.pub',
            '--noprompt',
            cwd=vm,
        )
    if str(vmx).lower() not in run(args.vmrun, 'list', capture_output=True).stdout.lower():
        conf = re.sub(r'(?im)^vhv.enable.*$', 'vhv.enable = "FALSE"', vmx.read_text())
        if 'ethernet0.checkMACAddress' not in conf:
            conf += '\nethernet0.checkMACAddress = "false"\n'
        vmx.write_text(conf, newline='\n')
        run(args.vmrun, '-T', 'ws', 'start', vmx, 'nogui')


def guest(command, data=None):
    return run(
        ssh / 'ssh.exe',
        *opts,
        'root@' + ip,
        command,
        input=data,
        capture_output=True,
        timeout=90,
    )


def lab(batch, city=False):
    data = ''.join('%d %d %d\n' % case for case in batch)
    result = guest('cd /tmp/blindclock && ./bc-lab' + (' peachtree.csv' if city else ''), data)
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    if [(r['lag'], r['clock'], r['outage']) for r in rows] != batch:
        raise ValueError('unexpected case order')
    return rows


def export_timings():
    timings = []
    for i in range(1, 4):
        matches = re.findall(
            r'READ .*?p50=(\d+) p99=(\d+) max=(\d+)', (out / f'run{i}.log').read_text()
        )
        if len(matches) != 3:
            raise ValueError('missing latency trial')
        timings.append([list(map(int, m)) for m in matches])
    (out / 'timings.json').write_text(json.dumps(timings))


def verify():
    out.mkdir(exist_ok=True)
    for i in range(20):
        try:
            osinfo = guest('uname -a').stdout
            if not re.match(r'QNX \S+ 8\.0\.\S+ .*x86_64', osinfo):
                raise RuntimeError(osinfo)
            break
        except sp.CalledProcessError:
            if i == 19:
                raise
            time.sleep(2)
    print(osinfo)
    guest('mkdir -p /tmp/blindclock && test ! -e /dev/name/local/blindclock.v2')
    script = build / 'target.sh'
    script.write_text(Path('tools/target.sh').read_text(), newline='\n')
    endpoint = 'root@' + ip + ':/tmp/blindclock/'
    run(
        ssh / 'scp.exe',
        '-O',
        *opts,
        *[build / name for name in bins],
        script,
        'tests/peachtree.csv',
        'tests/fleet.csv',
        endpoint,
    )
    guest('cd /tmp/blindclock && chmod 755 blindclockd bc-*')
    for i in range(1, 4):
        result = guest('cd /tmp/blindclock && sh target.sh')
        print(result.stdout)
        (out / f'run{i}.log').write_text(result.stdout + result.stderr)
        trace = out / f'trace{i}.jsonl'
        run(ssh / 'scp.exe', '-O', *opts, endpoint + 'trace.jsonl', trace)
        run('python', 'tools/check.py', trace)
    rows = dict(crossing=lab(cases), city=lab(cases, True))
    (out / 'fleet.csv').write_text(
        guest('cd /tmp/blindclock && ./bc-fleet').stdout, newline='\n'
    )
    (out / 'audit.csv').write_text(
        guest('cd /tmp/blindclock && ./bc-fleet --audit').stdout, newline='\n'
    )
    export_timings()
    (out / 'cases.json').write_text(json.dumps(rows, separators=(',', ':')))
    (out / 'sha256.txt').write_text(
        ''.join(
            hashlib.sha256((build / f).read_bytes()).hexdigest() + '  ' + f + '\n' for f in bins
        )
    )


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        if self.path != '/state':
            super().log_message(*args)

    def do_POST(self):
        if (
            self.headers.get('Host') != '127.0.0.1:8787'
            or self.headers.get('Origin') != 'http://127.0.0.1:8787'
            or self.headers.get('X-BlindClock') != '2'
        ):
            return self.send_error(403)
        if self.path == '/start':
            self.server.live.start()
        elif self.path.startswith('/control/'):
            if not self.server.live.send(self.path[9:]):
                return self.send_error(409)
        else:
            return self.send_error(404)
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.headers.get('Host') != '127.0.0.1:8787':
            return self.send_error(403)
        if self.path == '/live':
            raw = Path('tools/live.html').read_bytes()
            mime = 'text/html; charset=utf-8'
        elif self.path == '/state':
            raw = json.dumps(self.server.live.state()).encode()
            mime = 'application/json'
        elif self.path == '/':
            raw = Path('tools/lab.html').read_bytes()
            mime = 'text/html; charset=utf-8'
        elif self.path in ('/film/study.js', '/film/street.js', '/crossing.js'):
            raw = (Path('tools') / self.path[1:]).read_bytes()
            mime = 'application/javascript'
        elif self.path == '/cases.js':
            raw = (
                b'window.connected=true;window.timings='
                + (out / 'timings.json').read_bytes()
                + b';'
            )
            mime = 'application/javascript'
        elif re.fullmatch(r'/run/(100|400|800)/(0|100|400)/(0|800|1600)', self.path):
            case = tuple(map(int, self.path.split('/')[2:]))
            try:
                raw = json.dumps([lab([case])[0], lab([case], True)[0]]).encode()
            except (sp.SubprocessError, ValueError):
                return self.send_error(503)
            mime = 'application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('ip', type=ipaddress.IPv4Address)
    p.add_argument('--vmrun', default='vmrun')
    p.add_argument(
        '--deployed', action='store_true', help='reuse verified binaries for a new capture'
    )
    p.add_argument('--sites', action='store_true', help='repeat on three other sites')
    p.add_argument('--trace', action='store_true')
    p.add_argument('--setup', action='store_true')
    p.add_argument(
        '--live-test', action='store_true', help='run Playwright on the deployed testbed'
    )
    p.add_argument(
        '--open', action='store_true', help='open the testbed when the server is ready'
    )
    p.add_argument('--serve', action='store_true')
    p.add_argument('--serve-only', action='store_true')
    p.add_argument(
        '--export',
        action='store_true',
        help="refresh the checkout's offline lab after successful tests",
    )
    args = p.parse_args()
    ip = str(args.ip)
    build.mkdir(exist_ok=True)
    if args.setup:
        setup()
    if not vmx.is_file():
        p.error('Create the guest with --setup first.')
    pub = (vm / 'local/misc_files/ssh_host_ed25519_key.pub').read_text()
    (build / 'known').write_text(ip + ' ' + pub)
    opts = [
        '-i',
        key,
        '-o',
        'IdentitiesOnly=yes',
        '-o',
        'BatchMode=yes',
        '-o',
        'ConnectTimeout=4',
        '-o',
        'StrictHostKeyChecking=yes',
        '-o',
        'UserKnownHostsFile=build/known',
        '-c',
        'aes128-ctr',
        '-o',
        'MACs=hmac-sha2-256',
    ]
    if not (args.serve_only or args.deployed):
        run('make', '-B')
        run('python', 'tests/checker.py')
        try:
            verify()
        except sp.CalledProcessError as err:
            print(err.stdout, err.stderr)
            raise
    if args.sites:
        from sites import replicate

        replicate(guest, ssh, opts, ip, out)
    if args.trace:
        from kernel import capture

        capture(guest, ssh, opts, 'root@' + ip + ':/tmp/blindclock/', build, out)
    if args.export:
        if args.serve_only or args.deployed:
            p.error('Export requires a complete run')
        Path('tools/cases.js').write_text(
            'window.cases='
            + (out / 'cases.json').read_text()
            + ';\nwindow.timings='
            + (out / 'timings.json').read_text()
            + ';\n',
            newline='\n',
        )
    if args.serve or args.serve_only or args.live_test:
        from bridge import Session

        with http.server.ThreadingHTTPServer(('127.0.0.1', 8787), Handler) as server:
            server.live = Session(
                [ssh / 'ssh.exe', *opts, 'root@' + ip, 'cd /tmp/blindclock && exec ./bc-live']
            )
            try:
                if args.live_test:
                    from live_check import check

                    check(server, out / 'smoke' if args.deployed else out)
                else:
                    print(
                        'Open http://127.0.0.1:8787/live or http://127.0.0.1:8787/', flush=True
                    )
                    if args.open:
                        import webbrowser

                        webbrowser.open('http://127.0.0.1:8787/live')
                    server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.live.close()

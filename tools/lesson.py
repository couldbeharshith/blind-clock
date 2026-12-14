"""Create an isolated, compilable subscriber exercise from the worked example."""

from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / 'build/wake-lesson.c'
out.parent.mkdir(exist_ok=True)
code = (root / 'examples/wake.c').read_text()
needle = '    if (argc==1) assert(!bc_subscribe(fd,&event,&b));'
if code.count(needle) != 1:
    raise RuntimeError('Worked example changed')
code = code.replace(
    needle, '''    /* TODO In the normal branch, send the registered event to the daemon. */'''
)
code = code.replace(
    '    if (argc==1) {',
    '''    if (argc==1 && result<0 && errno==ETIMEDOUT) {
        puts("No pulse. Which call tells the server about this registered event?");
        return 2;
    }
    if (argc==1) {''',
)
with out.open('x') as f:
    f.write(code)
print('Edit', out)

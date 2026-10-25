import io, re, glob
from collections import Counter
files = ['sections/sec%d.tex' % i for i in range(1, 10)] + ['appendix.tex']
labels = {}
refs = []
BS = chr(92)
print('=== env pairing ===')
for f in files:
    s = io.open(f, encoding='utf-8').read()
    begs = re.findall(BS + BS + r'begin' + BS + r'{(\w+' + BS + r'*?)}', s)
    ends = re.findall(BS + BS + r'end' + BS + r'{(\w+' + BS + r'*?)}', s)
    cb, ce = Counter(begs), Counter(ends)
    bad = {k: (cb[k], ce[k]) for k in set(cb) | set(ce) if cb[k] != ce[k]}
    print(f, dict(sorted(cb.items())), 'MISMATCH: ' + str(bad) if bad else 'OK')
    # brace balance in display math envs
    for m in re.finditer(BS + BS + r'begin' + BS + r'{(equation' + BS + r'*?|align' + BS + r'*?|aligned)}(.*?)' + BS + BS + r'end' + BS + r'{'+BS+r'+1}', s):
        pass
    pat = re.compile(re.escape(BS + 'begin{') + r'(equation\*?|align\*?)' + re.escape('}') + r'(.*?)' + re.escape(BS + 'end{') + r'\1' + re.escape('}'), re.S)
    for m in pat.finditer(s):
        body = m.group(2)
        depth = 0; ok = True; i = 0
        while i < len(body):
            c = body[i]
            if c == BS: i += 2; continue
            if c == '{': depth += 1
            elif c == '}':
                depth -= 1
                if depth < 0: ok = False
            i += 1
        if depth != 0 or not ok:
            print('BRACE-IMBALANCE', f, m.group(1), 'depth=', depth)
    # dollar parity per line (strip comments and escaped $)
    for ln, line in enumerate(s.split('\n'), 1):
        code = re.sub(r'(?<!' + re.escape(BS) + r')%.*$', '', line)
        code = code.replace(BS + '$', '')
        if code.count('$') % 2 == 1:
            print('ODD-$', f, ln, code[:80])
    # labels/refs
    for m in re.finditer(re.escape(BS + 'label{') + r'([^}]+)' + re.escape('}'), s):
        labels.setdefault(m.group(1), []).append(f)
    for m in re.finditer(re.escape(BS + r'(?:eqref|ref)' if False else BS + '(?:eqref|ref){') , s):
        pass
    for m in re.finditer(re.escape(BS) + r'(?:eqref|ref)' + re.escape('{') + r'([^}]+)' + re.escape('}'), s):
        refs.append((f, m.group(1)))
print('=== labels (%d) ===' % len(labels))
dup = {k: v for k, v in labels.items() if len(v) > 1}
print('dup labels:', dup if dup else 'none')
print('=== refs (%d) ===' % len(refs))
dangling = sorted(set((f, r) for f, r in refs if r not in labels))
print('DANGLING refs:', dangling if dangling else 'none')
unref = sorted(l for l in labels if not any(r == l for _, r in refs))
print('unreferenced labels (%d):' % len(unref))
for l in unref: print('  ', l, labels[l])

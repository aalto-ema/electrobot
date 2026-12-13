"""Non-overlapping host time by phase, including pauses and driver waits."""
from time import monotonic


class Timing:
    def __init__(self):
        self.started=self.last=monotonic()
        self.stage='Preparation'
        self.slot=None
        self.totals={}
        self.samples={}

    def switch(self,name,slot=None):
        now=monotonic()
        elapsed=now-self.last
        self.totals[self.stage]=self.totals.get(self.stage,0)+elapsed
        if self.slot is not None:
            row=self.samples.setdefault(str(self.slot),{})
            row[self.stage]=row.get(self.stage,0)+elapsed
        self.stage,self.slot,self.last=name,slot,now
        return now-self.started

    def snapshot(self):
        return dict(elapsed_s=self.switch('Finished'),stages_s=self.totals,slots_s=self.samples)


def report(t,s):
    elapsed=t['elapsed_s']
    count=t['returned']
    rate=3600*count/elapsed if elapsed else 0
    lines=[f'{s.mode}   ·   {elapsed:.2f} s   ·   {count} returns   ·   {rate:.1f} returns/hour',
           'Host elapsed time includes pauses and driver waits. Simulated rates do not predict lab throughput.','']
    totals=t['stages_s']
    for k in sorted(totals,key=totals.get,reverse=True):
        pct=100*totals[k]/(elapsed or 1)
        lines.append(f'{k:<18} {totals[k]:8.2f} s   {pct:5.1f}%   '+('▰'*round(pct/3)))
    lines.extend(['','By slot   ·   seconds'])
    for key,values in t['slots_s'].items():
        lines.append(f'{s.address(int(key))}   {sum(values.values()):.2f}   ·   '+
                     '   '.join(f'{k} {v:.2f}' for k,v in values.items() if v>=.005))
    return '\n'.join(lines)

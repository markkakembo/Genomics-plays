"""Synthetic trial representation audit, not a policy or clinical model."""
from fractions import Fraction as F

def audit(rows):
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError('Need unique groups')
    if any(type(n) is not int or type(b) is not int or n < 0 or b <= 0 for _,n,b in rows):
        raise ValueError('Use nonnegative integer enrolment and positive integer burden')
    n_total=sum(n for _,n,b in rows); b_total=sum(b for _,n,b in rows)
    if not n_total: raise ValueError('No enrolment')
    return [(g,F(n,n_total),F(b,b_total),F(n*b_total,b*n_total)) for g,n,b in rows]

def mismatch(rows):
    return sum((abs(p-q) for _,p,q,_ in audit(rows)),F(0))/2

if __name__ == '__main__':
    import csv, argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv_file'); args=parser.parse_args()
    with open(args.csv_file,newline='',encoding='utf-8') as f:
        rows=[(r['group'],int(r['enrolment']),int(r['burden'])) for r in csv.DictReader(f)]
    for g,p,q,r in audit(rows): print(f'{g}: enrolment={float(p):.1%}, burden={float(q):.1%}, ratio={float(r):.3f}')
    print(f'Share mismatch: {float(mismatch(rows)):.1%}')

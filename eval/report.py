"""Write machine-readable and human-readable result tables."""
import csv
from pathlib import Path

def write_table(directory, name, rows):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    if not rows: return
    columns=list(rows[0])
    with (directory/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns); w.writeheader(); w.writerows(rows)
    def cell(v):
        if isinstance(v,float): return f'{v:.6f}'
        return str(v).replace('|','\\|').replace('\n',' ')
    with (directory/(name+'.md')).open('w',encoding='utf-8') as f:
        f.write('| '+' | '.join(columns)+' |\n| '+' | '.join(['---']*len(columns))+' |\n')
        for row in rows: f.write('| '+' | '.join(cell(row[c]) for c in columns)+' |\n')
